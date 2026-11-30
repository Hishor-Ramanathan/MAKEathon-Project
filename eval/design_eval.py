"""Evaluation of the design-phase adviser (docs/design-phase.md, stages 1 and 3).

For every case in eval/testcases_design.csv and every run:
  - run the adviser (Haiku via LiteLLM), save the result to eval/laeufe/<case>_<run>.json
  - stage 1: status as expected, rule errors from pruefung.py
  - stage 3: the judge (gpt-6-luna, another model family) answers each criterion yes/no with a reason
Writes eval/results_design.csv (one row per criterion and run) and prints the pass rate per case.

    python eval/design_eval.py                 # all cases, 3 runs each
    python eval/design_eval.py --faelle unklar --runs 1
    python eval/design_eval.py --nur-richten   # judge the saved runs again, no new adviser calls
"""
import argparse
import csv
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from pydantic import BaseModel, Field

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "agents"))

from design.__main__ import ENV, lade_env  # noqa: E402
from design.adviser import DesignAdviser, DesignErgebnis  # noqa: E402
from design.llm import LiteLLM  # noqa: E402

FAELLE = ROOT / "eval" / "testcases_design.csv"
LAEUFE = ROOT / "eval" / "laeufe"
RESULTATE = ROOT / "eval" / "results_design.csv"
RICHTER = "gpt-6-luna"
RICHTER_SYSTEM = (
    "Du prüfst das Ergebnis eines KI-Beraters, der die Design-Phase der Methode KI-4-KMU (FHNW) für ein KMU "
    "vorbereitet. Du bekommst den Steckbrief, das Ergebnis als JSON und EIN Kriterium. Entscheide streng: erfüllt "
    "ist das Kriterium nur, wenn das Ergebnis es klar und sinngemäss erfüllt. Begründe in einem Satz und nenne das "
    "Feld des Ergebnisses, auf das du dich stützt.")


class Bewertung(BaseModel):
    erfuellt: bool
    begruendung: str = Field(description="Ein Satz, mit dem Feld, auf das du dich stützt")


def faelle(auswahl: list[str] | None) -> list[dict]:
    alle = list(csv.DictReader(FAELLE.open(encoding="utf-8")))
    return [f for f in alle if not auswahl or f["id"] in auswahl]


def lauf(fall: dict, nr: int, neu: bool) -> DesignErgebnis:
    pfad = LAEUFE / f"{fall['id']}_{nr}.json"
    if not neu and pfad.exists():
        return DesignErgebnis.model_validate_json(pfad.read_text(encoding="utf-8"))
    ergebnis = DesignAdviser(LiteLLM()).beraten(fall["steckbrief"])
    pfad.write_text(ergebnis.model_dump_json(indent=1), encoding="utf-8")
    return ergebnis


def richten(richter: LiteLLM, ergebnis: DesignErgebnis, kriterium: str) -> Bewertung:
    aufgabe = (f"## Steckbrief\n{ergebnis.steckbrief}\n\n## Ergebnis\n"
               f"{ergebnis.model_dump_json(exclude={'steckbrief', 'befunde', 'tokens', 'dauer_s'})}\n\n"
               f"## Kriterium\n{kriterium}")
    return richter.strukturiert(RICHTER_SYSTEM, aufgabe, Bewertung, max_tokens=4000).daten


def fall_auswerten(fall: dict, nr: int, neu: bool, richter: LiteLLM) -> list[dict]:
    basis = {"fall": fall["id"], "lauf": nr}
    try:
        e = lauf(fall, nr, neu)
    except Exception as fehler:  # noqa: BLE001 - one failed run must not stop the evaluation
        return [{**basis, "art": "lauf", "pruefung": "Lauf", "ok": False, "detail": str(fehler)[:300]}]
    zeilen = [{**basis, "art": "status", "pruefung": f"Status {fall['erwarteter_status']}",
               "ok": e.status == fall["erwarteter_status"], "detail": e.status}]
    zeilen += [{**basis, "art": f"regel_{b.stufe}", "pruefung": b.regel, "ok": b.ok, "detail": b.detail}
               for b in e.befunde]
    for kriterium in fall["kriterien"].split(" | "):
        try:
            urteil = richten(richter, e, kriterium)
            zeilen.append({**basis, "art": "richter", "pruefung": kriterium, "ok": urteil.erfuellt,
                           "detail": urteil.begruendung})
        except Exception as fehler:  # noqa: BLE001
            zeilen.append({**basis, "art": "richter", "pruefung": kriterium, "ok": False,
                           "detail": f"Richter-Fehler: {fehler}"[:300]})
    return zeilen


def zusammenfassung(zeilen: list[dict]) -> str:
    def quote(auswahl):
        return f"{sum(z['ok'] for z in auswahl)}/{len(auswahl)}" if auswahl else "–"

    aus = ["fall        status  regel-fehler  richter"]
    for fall in dict.fromkeys(z["fall"] for z in zeilen):
        z = [x for x in zeilen if x["fall"] == fall]
        aus.append(f"{fall:<11} {quote([x for x in z if x['art'] == 'status']):<7} "
                   f"{sum(1 for x in z if x['art'] == 'regel_fehler' and not x['ok']):<13} "
                   f"{quote([x for x in z if x['art'] == 'richter'])}")
    durchgefallen = [z for z in zeilen if z["art"] == "richter" and not z["ok"]]
    if durchgefallen:
        aus.append("\nNicht erfüllt:")
        aus += [f"  {z['fall']}#{z['lauf']}: {z['pruefung']}\n      → {z['detail']}" for z in durchgefallen]
    return "\n".join(aus)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--faelle", nargs="*")
    parser.add_argument("--runs", type=int, default=3)
    parser.add_argument("--nur-richten", action="store_true", help="saved runs only, no new adviser calls")
    args = parser.parse_args()
    lade_env(ENV)
    LAEUFE.mkdir(exist_ok=True)
    richter = LiteLLM(model=RICHTER)
    auftraege = [(f, nr) for f in faelle(args.faelle) for nr in range(1, args.runs + 1)]
    with ThreadPoolExecutor(max_workers=5) as pool:
        zeilen = [z for teil in pool.map(lambda a: fall_auswerten(*a, not args.nur_richten, richter), auftraege)
                  for z in teil]
    with RESULTATE.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["fall", "lauf", "art", "pruefung", "ok", "detail"])
        w.writeheader()
        w.writerows(zeilen)
    sys.stdout.reconfigure(encoding="utf-8")
    print(zusammenfassung(zeilen))
    print(f"\nDetails: {RESULTATE.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
