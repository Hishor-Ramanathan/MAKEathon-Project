# Reifegrad-Raster Pythia (Pythia-Erweiterung, Output von 1.1.1)

Die KI-4-KMU-Methode enthält kein Reifegradmodell. Pythia verankert den Reifegrad im Output von
Schritt 1.1.1 «Überblick über den aktuellen KI-Reifegrad» (Methodenkatalog S. 7) und kennzeichnet ihn
als eigene Erweiterung.

Score pro Dimension = Mittelwert der Quick-Check-Antworten dieser Dimension (Werte 1, 3, 5; Fragen in
`content/quickcheck.json`, seit 18.11.2026 eine pro Dimension). Stufen 2 und 4 entstehen erst, wenn eine
Dimension wieder mehrere Antworten hat (z. B. 1 + 3 = 2.0) oder der Methoden-Fragebogen genauer misst. Stufenname kommt aus dem Tool `maturity_score`:
unter 2.0 **Einsteiger** · unter 3.0 **Entdecker** · unter 4.0 **Anwender** · ab 4.0 **Experte**.

| Dimension | Stufe 1 | Stufe 2 | Stufe 3 | Stufe 4 | Stufe 5 |
|---|---|---|---|---|---|
| Strategie (1.1.1, 1.1.3) | Kein Bild von KI, keine Ziele | Erste Ideen für KI, aber nicht festgehalten, kein Budget | KI-Ziele für 1–2 Produkte oder Prozesse definiert | KI-Ziele in der Strategie verankert, Budget für Pilotprojekte | AI Vision mit Zielen, Budget und BSC-Kennzahlen |
| Daten (1.3.1.1, Kriterium 4 in 1.1.6) | Daten verstreut (Excel, Papier, Mail) | Einzelne Kerndaten in einer Software, viel Handarbeit in Excel | Kerndaten im ERP/CRM, teilweise auswertbar | Kerndaten zentral, Auswertungen ohne grosse Nacharbeit | Datenqualität geregelt, Zugriff per API |
| Prozesse (1.2.1, 1.3.2.1) | Prozesse nicht dokumentiert | Einzelne Abläufe beschrieben, Engpässe gefühlt, nicht gemessen | Kernprozesse dokumentiert, Wissensaufgaben bekannt | Kernprozesse mit ersten Kennzahlen, erster Prozess automatisiert oder mit KI | Prozesse mit KPIs gemessen, KI in mehreren Prozessen |
| Technologie (1.3.1.1, 2.2) | Insellösungen, keine Schnittstellen | Zentrale Software vorhanden, Daten werden von Hand übertragen | ERP/CRM vorhanden, Cloud genutzt | Wichtige Systeme über Schnittstellen verbunden | Integrierte Plattform, KI-Dienste angebunden |
| Skills (1.1.4) | Keine KI-Kenntnisse | Einzelne probieren KI privat aus, ohne Austausch | Einzelne Power-User, erste Schulungen | Mehrere Teams nutzen KI regelmässig, feste Ansprechperson | Eigene KI-Rollen, laufende Weiterbildung |
| Governance (3.1) | Keine Regeln, private ChatGPT-Nutzung | Problem erkannt, mündliche Regeln, nichts schriftlich | KI-Richtlinie, Datenschutz geprüft | Verantwortung für KI geregelt, Kosten und Risiken werden periodisch geprüft | Governance mit Risikomanagement und Monitoring |

**Zum Klären im Team:** Das Tool hat 4 Stufennamen für 5 Stufen. Stufe 1.0–1.9 = Einsteiger,
2.0–2.9 = Entdecker, 3.0–3.9 = Anwender, 4.0–5.0 = Experte. Stufe 4 und 5 teilen sich also
«Experte». Vorschlag: so lassen (einfacher im Pitch), aber im Radar die Zahl 1–5 zeigen.

**Beobachtung aus den Testfällen:** Bei fast allen KMU ist Governance der Blocker (Tool-Regel:
bei Gleichstand gewinnt die spätere Dimension, Governance ist die letzte). Das passt inhaltlich
zu Run 3.1, sollte aber im Pitch nicht als Zufall wirken.
