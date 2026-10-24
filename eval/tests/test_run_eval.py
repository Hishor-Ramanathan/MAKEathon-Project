import csv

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
