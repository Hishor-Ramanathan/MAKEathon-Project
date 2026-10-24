import csv
import io
import json
from dataclasses import replace
from pathlib import Path

import pytest

from eval.run_eval import RESULT_COLUMNS, Answer, Evaluation, TestCase, judge_prompt, load_cases, write_results

HEADER = "id,steckbrief,erwartete_stufen,erwartete_massnahme,erwarteter_quadrant"
CASE = TestCase(id="3", steckbrief="Präzision AG, CNC-Fertigung, 40 Mitarbeitende.",
                erwartete_stufen="2", erwartete_massnahme="PoC Auftragseingang", erwarteter_quadrant="Quick Win")


def test_semicolon_csv_with_bom_from_excel(tmp_path):
    path = tmp_path / "testcases.csv"
    path.write_text("id;steckbrief;erwartete_stufen;erwartete_massnahme;erwarteter_quadrant\n"
                    "3;Präzision AG, CNC-Fertigung, 40 Mitarbeitende.;2;PoC Auftragseingang;Quick Win\n",
                    encoding="utf-8-sig")
    assert load_cases(path) == [CASE]


def test_quoted_steckbrief_may_span_lines(tmp_path):
    path = tmp_path / "testcases.csv"
    path.write_text(f'{HEADER}\n3,"Präzision AG,\nCNC-Fertigung",2,PoC Auftragseingang,Quick Win\n',
                    encoding="utf-8", newline="")
    assert load_cases(path)[0].steckbrief == "Präzision AG,\nCNC-Fertigung"


def test_excel_escaped_quotes_stay_in_their_cell(tmp_path):
    path = tmp_path / "testcases.csv"
    path.write_text(HEADER.replace(",", ";") + '\n3;"Er sagt ""KI"" ist gut; sehr";2;PoC;Quick Win\n', encoding="utf-8")
    assert load_cases(path)[0] == TestCase(id="3", steckbrief='Er sagt "KI" ist gut; sehr', erwartete_stufen="2",
                                           erwartete_massnahme="PoC", erwarteter_quadrant="Quick Win")


def test_empty_excel_rows_are_skipped(tmp_path):
    path = tmp_path / "testcases.csv"
    path.write_text(f"{HEADER}\n3,Präzision AG,2,PoC,Quick Win\n,,,,\n", encoding="utf-8")
    assert len(load_cases(path)) == 1


def test_cp1252_file_from_swiss_excel(tmp_path):
    path = tmp_path / "testcases.csv"
    path.write_text(f"{HEADER}\n3,Präzision AG,2,PoC,Quick Win\n".replace(",", ";"), encoding="cp1252")
    assert load_cases(path)[0].steckbrief == "Präzision AG"


def test_missing_columns_are_named(tmp_path):
    path = tmp_path / "testcases.csv"
    path.write_text("id,steckbrief,erwartete_stufen\n3,Präzision AG,2\n", encoding="utf-8")
    with pytest.raises(ValueError, match="erwartete_massnahme, erwarteter_quadrant"):
        load_cases(path)


def test_empty_field_names_its_line(tmp_path):
    path = tmp_path / "testcases.csv"
    path.write_text(f"{HEADER}\n3,Präzision AG,2,PoC,Quick Win\n4,Muster GmbH,,PoC,Quick Win\n", encoding="utf-8")
    with pytest.raises(ValueError, match="line 3: empty field.*erwartete_stufen"):
        load_cases(path)


def test_empty_file_is_rejected(tmp_path):
    path = tmp_path / "testcases.csv"
    path.write_text("", encoding="utf-8")
    with pytest.raises(ValueError, match="empty"):
        load_cases(path)


def test_judge_failure_keeps_answer_metrics(monkeypatch):
    def failing_judge(case, answer):
        raise TimeoutError("slow")

    evaluation = Evaluation("arn", "baseline", "judge")
    monkeypatch.setattr(evaluation, "ask_baseline", lambda case: Answer("Antwort", tokens=1200, latency_s=4.2))
    monkeypatch.setattr(evaluation, "judge", failing_judge)
    row = evaluation.result_row(CASE, 1, "baseline")
    assert (row["bewertung"], row["tokens"], row["latenz_s"]) == ("fehler", 1200, 4.2)
    assert row["begruendung"].startswith("judge failed")


def test_judge_prompt_carries_all_expectations():
    prompt = judge_prompt(CASE, "Antwort")
    assert all(part in prompt for part in ("Präzision AG", "Stufen: 2", "PoC Auftragseingang", "Quick Win"))


def test_results_sorted_by_case_run_and_system(tmp_path):
    path = tmp_path / "results.csv"
    rows = [{"id": "3", "lauf": 1, "system": s, "bewertung": "passt", "begruendung": "", "tokens": 1, "latenz_s": 1}
            for s in ("pythia", "baseline")]
    write_results(path, rows)
    with path.open(encoding="utf-8") as file:
        written = list(csv.DictReader(file))
    assert list(written[0]) == RESULT_COLUMNS
    assert [r["system"] for r in written] == ["baseline", "pythia"]


def test_numeric_ids_sort_numerically(tmp_path):
    path = tmp_path / "results.csv"
    rows = [{"id": case_id, "lauf": 1, "system": "pythia", "bewertung": "passt", "begruendung": "", "tokens": 1,
             "latenz_s": 1} for case_id in ("10", "x", "9")]
    write_results(path, rows)
    with path.open(encoding="utf-8") as file:
        assert [r["id"] for r in csv.DictReader(file)] == ["9", "10", "x"]


QUICKCHECK = {"Strategie": [3, 3], "Daten": [3, 1], "Qualität": [5]}  # non-ASCII key guards ensure_ascii=False


def test_quickcheck_is_read_from_its_column(tmp_path):
    path = tmp_path / "testcases.csv"
    cell = json.dumps(QUICKCHECK).replace('"', '""')
    path.write_text(f'{HEADER},quickcheck_annahme\n3,Präzision AG,2,PoC,Quick Win,"{cell}"\n', encoding="utf-8")
    assert load_cases(path)[0].quickcheck == QUICKCHECK


def test_quickcheck_column_and_cell_are_optional(tmp_path):
    without_column, empty_cell = tmp_path / "a.csv", tmp_path / "b.csv"
    without_column.write_text(f"{HEADER}\n3,Präzision AG,2,PoC,Quick Win\n", encoding="utf-8")
    empty_cell.write_text(f"{HEADER},quickcheck_annahme\n3,Präzision AG,2,PoC,Quick Win,\n", encoding="utf-8")
    assert load_cases(without_column)[0].quickcheck is None
    assert load_cases(empty_cell)[0].quickcheck is None


@pytest.mark.parametrize("cell", ["{kaputt", "[1, 3]"])
def test_invalid_quickcheck_names_its_line(tmp_path, cell):
    path = tmp_path / "testcases.csv"
    path.write_text(f'{HEADER},quickcheck_annahme\n3,Präzision AG,2,PoC,Quick Win,"{cell}"\n', encoding="utf-8")
    with pytest.raises(ValueError, match="line 2: quickcheck_annahme"):
        load_cases(path)


class FakeRuntime:
    def __init__(self):
        self.payload = None

    def invoke_agent_runtime(self, **request):
        self.payload = json.loads(request["payload"])
        return {"response": io.BytesIO(b'{"kosten": {"tokens": 1, "latenz_s": 1.0}}')}


class FakeBedrock:
    def __init__(self, content):
        self.content = content
        self.messages = None

    def converse(self, **request):
        self.messages = request["messages"]
        return {"output": {"message": {"content": self.content}}, "usage": {"totalTokens": 7},
                "metrics": {"latencyMs": 1500}}


def test_both_systems_get_the_quickcheck(monkeypatch):
    evaluation = Evaluation("arn", "baseline", "judge")
    runtime, bedrock = FakeRuntime(), FakeBedrock([{"text": "Antwort"}])
    monkeypatch.setattr(evaluation, "_runtime", runtime)
    monkeypatch.setattr(evaluation, "_bedrock", bedrock)
    case = replace(CASE, quickcheck=QUICKCHECK)
    evaluation.ask_pythia(case)
    evaluation.ask_baseline(case)
    assert runtime.payload == {"prompt": CASE.steckbrief, "quickcheck": QUICKCHECK}
    assert bedrock.messages[0]["content"][0]["text"] == (
        f"{CASE.steckbrief}\n\nQuick-Check-Antworten (Werte 1/3/5):\n{json.dumps(QUICKCHECK, ensure_ascii=False)}")


def test_case_without_quickcheck_sends_only_the_steckbrief(monkeypatch):
    evaluation = Evaluation("arn", "baseline", "judge")
    runtime, bedrock = FakeRuntime(), FakeBedrock([{"text": "Antwort"}])
    monkeypatch.setattr(evaluation, "_runtime", runtime)
    monkeypatch.setattr(evaluation, "_bedrock", bedrock)
    evaluation.ask_pythia(CASE)
    evaluation.ask_baseline(CASE)
    assert runtime.payload == {"prompt": CASE.steckbrief}
    assert bedrock.messages[0]["content"][0]["text"] == CASE.steckbrief


def test_baseline_joins_text_blocks_after_a_non_text_block(monkeypatch):
    evaluation = Evaluation("arn", "baseline", "judge")
    content = [{"reasoningContent": {"reasoningText": {"text": "..."}}}, {"text": "Teil 1"}, {"text": "Teil 2"}]
    monkeypatch.setattr(evaluation, "_bedrock", FakeBedrock(content))
    assert evaluation.ask_baseline(CASE).text == "Teil 1\nTeil 2"


def test_baseline_without_text_is_an_error(monkeypatch):
    evaluation = Evaluation("arn", "baseline", "judge")
    monkeypatch.setattr(evaluation, "_bedrock", FakeBedrock([{"toolUse": {}}]))
    with pytest.raises(ValueError, match="without text"):
        evaluation.ask_baseline(CASE)


def test_real_testcases_load_with_quickchecks():
    cases = load_cases(Path(__file__).resolve().parents[1] / "testcases.csv")
    assert len(cases) == 15
    assert all(isinstance(case.quickcheck, dict) and case.quickcheck for case in cases)
