# Pythia ontology (Tim)

Die KI-4-KMU-Methode der FHNW als Ontologie, Grundlage für das Tool `kg_query` (Hishor) und für erklärbare Empfehlungen («warum diese Empfehlung»: Schritt-ID, Leitfragen, Vorgänger, Nachfolger, Seite).

Quelle: KI-4-KMU-Methodenkatalog, Entwurf 08.05.2026, 32 Onepager (1.1.1 bis 3.1). Seitenangaben sind PDF-Seiten. Ersetzt die Mini-Ontologie vom 17.10. (Drive 05/Wissensgraph), die noch auf den Dimensionen aus dem Briefing aufbaute.

| Datei | Inhalt |
|---|---|
| `methode.json` | aus dem Katalog extrahiert: pro Schritt Titel, Phase, Ebene, Design-Thinking-Phase, Kurzbeschreibung, Vorbedingung, Leitfragen, Seite, vereinfacht/vertieft |
| `build.py` | baut `pythia.ttl` (OWL, 717 Tripel) und `pythia.json` (Knotenliste für `kg_query`; Kopie in `agents/data/`, weil AgentCore nur `agents/` paketiert) |
| `kompetenzfragen.py` | 5 SPARQL-Kompetenzfragen, alle müssen ein Ergebnis liefern |
| `pythia.ttl`, `pythia.json`, `agents/data/pythia.json` | erzeugt, nicht von Hand ändern |

Klassen: Methodenstruktur (Schritt, Phase, Ebene, Rolle), BMM4AI (Influencer, Assessment, AIVision, Goal, Objective, Strategy mit judges, affectsAchievementOf, quantifies, channelsEffortsTowards), Design-Artefakte (Produkt mit BCG-Quadrant, Capability, Anwendungsoption, Kriterium, Prozess, Wissensaufgabe, Potenzial, Ziel mit BSC-Perspektive, KPI, Quadrant der Wert-Aufwand-Matrix, Umsetzungstyp, Risiko, Mitigation) und die Pythia-Erweiterung Reifegraddimension.

```bash
pip install rdflib
python build.py && python kompetenzfragen.py
```

Hinweise: Die 8 Kriterien für Anwendungsoptionen stammen aus Canvas 1.4 und Praxisleitfaden S. 31; der Katalog-Onepager 1.1.6 nennt Nutzen, Datenlage, Aufwand, Risiko, Integration, Akzeptanz. Die Titel von 1.1.5 und 1.1.6 weichen zwischen Onepager und Fahrplan ab, beide sind erfasst (`titel`, `titel_fahrplan`); `kg_query` liefert den Fahrplan-Titel.
