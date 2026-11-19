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
# Quick-Check answers of case R1 (eval/testcases.csv, column quickcheck_annahme), one per dimension: the value
# R1 gives the question the Quick-Check kept (S1, D1, P2, T1, K1, G1).
QUICKCHECK_ANSWERS = {"Strategie": [3], "Daten": [3], "Prozesse": [1], "Technologie": [3], "Skills": [1],
                      "Governance": [1]}
