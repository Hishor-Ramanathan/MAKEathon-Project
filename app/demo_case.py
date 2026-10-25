"""Demo case GA Weissenstein GmbH (Praxisleitfaden S. 356–358), same profile as eval/testcases.csv, case R1."""

STECKBRIEF = (
    "GA Weissenstein GmbH, Solothurn. Regionaler Kabelnetzbetreiber, ca. 45 Mitarbeitende. "
    "Internet, digitales TV, Mobilfunk und Festnetz über Glasfaser für 32 Gemeinden in SO und BE. "
    "Verkauft Produkte von Quickline, eigener Spielraum begrenzt. "
    "Pain Points: anspruchsvolle Kundschaft im Kundenservice, preissensible junge Zielgruppe, "
    "Differenzierung als lokale Marke. "
    "Kundenservice über Telefon (Audiodateien gespeichert), Mail, Website-FAQ und lokale Shops. "
    "Installationsrapporte teils unstrukturiert mit Bildern, Ablage teils im ERP. "
    "KI bisher nur im WLAN-Produkt."
)
# Quick-Check answers of case R1 (eval/testcases.csv, column quickcheck_annahme); the runtime turns them
# into the Reifegrad in code, so the demo shows the Sollwert 2/3/2/3/2/1 instead of an LLM guess.
QUICKCHECK_ANSWERS = {"Strategie": [3, 1], "Daten": [3, 3], "Prozesse": [3, 1], "Technologie": [3, 3], "Skills": [1, 3],
                      "Governance": [1, 1]}
