"""Offline checks (no model) and one live run with a demo case.

python test_local.py          # offline: tools match the contract in docs/schnittstellen.md
python test_local.py --live   # full run against Bedrock (needs AWS credentials)
"""
import sys

from tools_stub import kg_query_logic, maturity_score_logic, prioritize_logic, roi_calc_logic

GAW = ("GA Weissenstein GmbH, Solothurn: regionaler Kabelnetzbetreiber, ca. 45 Mitarbeitende, versorgt 32 Gemeinden "
       "mit Internet, TV, Mobil und Festnetz ueber Glasfaser, vertreibt Produkte von Quickline (wenig Spielraum fuer "
       "eigene Produkte), lokale Shops. Herausforderungen: Marktforschung zu Mitbewerbern, Differenzierung, sehr "
       "anspruchsvolle Kunden im Kundenservice, preissensitive junge Zielgruppe. Staerken: Kundennaehe, Kundendienst, "
       "Shops, Marke. Anfragen kommen per Telefon (Audiodateien gespeichert), Mail, Webseiten-FAQ und Shop. "
       "Installationsrapporte teils mit Fotos, unstrukturiert, teils im ERP. Bisher KI nur in einer WLAN-Loesung.")


def offline() -> int:
    fails = 0
    r = roi_calc_logic(20, 0.4, 80, 15000, 3000, 46)
    ok = r == {"ersparnis_jahr": 29440, "netto_jahr": 26440, "amortisation_monate": 6.8, "roi_3j": 4.288}
    fails += not ok
    print("roi_calc 29440 / 26440 / 6.8 / 4.288:", "ok" if ok else f"FEHLER {r}")
    m = maturity_score_logic({"Strategie": [1, 3], "Daten": [1, 1], "Prozesse": [3, 3],
                              "Technologie": [3, 1], "Skills": [1, 1], "Governance": [1, 1]})
    ok = m["dimensionen"]["Strategie"] == {"score": 2.0, "stufe": "Entdecker"} and m["blocker"] == "Governance"
    fails += not ok
    print("maturity_score Stufen und Blocker:", "ok" if ok else f"FEHLER {m}")
    p = prioritize_logic([{"name": "A", "kriterien": [4, 5, 6, 8], "auswirkung": 4,
                           "machbarkeit": {"daten": 4, "ressourcen": 3, "aufwand": 4, "risiko": 4}}])
    ok = p["optionen"][0]["quadrant"] == "Quick Win" and p["optionen"][0]["machbarkeit"] == 3.8
    fails += not ok
    print("prioritize Quick Win 3.8:", "ok" if ok else f"FEHLER {p}")
    k = kg_query_logic("1.1.6")
    ok = (k["schritt"] == "1.1.6 Evaluation von KI-Anwendungsoptionen" and len(k["kriterien"]) == 8
          and "fehler" in kg_query_logic("9.9"))
    fails += not ok
    print("kg_query Fahrplan-Titel, 8 Kriterien, unbekannter Schritt:", "ok" if ok else f"FEHLER {k}")
    return fails


if __name__ == "__main__":
    if "--live" in sys.argv:
        from pythia import beraten
        print(beraten(GAW).model_dump_json(indent=2))
    else:
        sys.exit(1 if offline() else 0)
