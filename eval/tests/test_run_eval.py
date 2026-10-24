import csv

from eval.run_eval import RESULT_COLUMNS, TestCase, judge_prompt, load_cases, write_results

CASE = TestCase(id="3", steckbrief="Präzision AG, CNC-Fertigung, 40 Mitarbeitende.",
                erwartete_stufen="2", erwartete_massnahme="PoC Auftragseingang", erwarteter_quadrant="Quick Win")


def test_semicolon_csv_with_bom_from_excel(tmp_path):
    path = tmp_path / "testcases.csv"
    path.write_text("id;steckbrief;erwartete_stufen;erwartete_massnahme;erwarteter_quadrant\n"
                    "3;Präzision AG, CNC-Fertigung, 40 Mitarbeitende.;2;PoC Auftragseingang;Quick Win\n",
                    encoding="utf-8-sig")
    assert load_cases(path) == [CASE]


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
