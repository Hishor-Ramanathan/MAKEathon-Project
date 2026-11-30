"""Live run of the Pythia-Team against Bedrock with a readable summary (issue #44).

python team_live.py                    # GA Weissenstein with the quick-check of case R1
python team_live.py --ohne-quickcheck  # the KI-Expert:in rates all six dimensions herself
python team_live.py --out lauf.json    # full output, e.g. for app/mock_output.json

Needs AWS credentials in the shell (AWS_PROFILE=pythia or exported keys), about 2 to 3 minutes.
"""
import argparse
import os
import sys
import time

os.environ.setdefault("AWS_REGION", "us-east-1")
os.environ.setdefault("AWS_DEFAULT_REGION", "us-east-1")
os.environ.setdefault("KNOWLEDGE_BASE_ID", "DJXTDVIXYB")  # Jessey's pythia-kb, also in .env.example

from team.ablauf import PythiaTeam  # noqa: E402 - after the environment defaults
from test_local import GAW  # noqa: E402

R1_QUICKCHECK = {"Strategie": [3, 1], "Daten": [3, 3], "Prozesse": [3, 1], "Technologie": [3, 3], "Skills": [1, 3],
                 "Governance": [1, 1]}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--ohne-quickcheck", action="store_true")
    parser.add_argument("--out", default="/tmp/pythia_team_lauf.json")
    args = parser.parse_args()

    start = time.perf_counter()
    print("Pythia-Team läuft (GA Weissenstein) ...", flush=True)
    out = PythiaTeam().run(GAW, None if args.ohne_quickcheck else R1_QUICKCHECK)
    print(f"\nFertig nach {time.perf_counter() - start:.0f} s, {out.kosten.tokens:,} Tokens\n".replace(",", "'"))
    for t in out.team:
        print(f"[{t.kuerzel}] {t.rolle} · {t.modell} · {t.latenz_s} s · {t.tokens:,} Tokens".replace(",", "'"))
        print(f"     Schritte {', '.join(t.schritt_ids)}")
        print(f"     {t.ergebnis}")
        for e in t.einwaende:
            print(f"     Einwand: {e}")
    reife = " · ".join(f"{d} {v.score}" for d, v in out.reifegrad)
    print(f"\nReifegrad: {reife}")
    print("Roadmap: " + " | ".join(f"{e.name} ({e.quadrant}, {e.umsetzungstyp})" for e in out.roadmap))
    bc = out.business_case
    if bc:
        amortisation = f"{bc.amortisation_monate} Monate" if bc.amortisation_monate else "keine (Netto-Nutzen negativ)"
        print(f"Business Case: {bc.ersparnis_jahr:,.0f} CHF/Jahr".replace(",", "'")
              + f" · Amortisation {amortisation} · ROI 3 Jahre {bc.roi_3j} · Entscheid {bc.entscheid}")
    print("Nächster Workshop: " + " | ".join(out.naechste_schritte))
    bearbeitet = sum(s.status == "bearbeitet" for s in out.fahrplan.schritte)
    print(f"Fahrplan: {bearbeitet} von {len(out.fahrplan.schritte)} Schritten bearbeitet")
    print(f"\nErgebnis: {out.ergebnis}")
    with open(args.out, "w", encoding="utf-8") as f:
        f.write(out.model_dump_json(indent=2))
    print(f"\nGanzer Output: {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
