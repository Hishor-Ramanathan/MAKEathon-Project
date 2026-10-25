# Pythia agents (Tim)

KI-Adoptionsberaterin für KMU nach der KI-4-KMU-Methode der FHNW. Seit 25.10. (Issue #44) arbeitet Pythia als **Pythia-Team**: sieben Agenten in den Rollen des Methodenkatalogs (S. 4). Jede Rolle hat einen Auftrag, eigene Methodenschritte und eine Liste, was sie anderen überlässt (`team/rollen.py`). Die Schritte pro Rolle stehen in der Ontologie (`pythia_rolle`, Issue #42) und sind immer eine Katalog-Rolle des Schritts.

| Rolle | Auftrag im Team | Methodenschritte | Modell | macht nicht |
|---|---|---|---|---|
| Moderator:in | Ausgangslage erfassen, Schritte festlegen, Synthese für die Geschäftsleitung | 1.1.1–1.1.4, 1.2.4, 1.3.3.6 | Haiku 4.5 | bewertet nichts selbst, rechnet nicht, verschweigt keine Einwände |
| Fachexpert:in | Pain Points und Wissensaufgaben mit Zitaten belegen, Praxischeck der Lösung | 1.2.1, 1.3.2.2 | Haiku 4.5 | keine Fakten ohne Zitat, keine Technik, keine Kosten |
| IT-Leiter:in | IT-Landschaft, Systemkontext, Datenschutz und Betrieb | 1.3.1.1, 1.3.4.2, 3.1 | Haiku 4.5 | keine KI-Anwendungen, keine Kosten, kein Go/No-Go |
| KI-Expert:in | Reifegrad, KI-Anwendungsoptionen, Machbarkeit nach 8 Kriterien, Make or Buy | 1.1.5, 1.1.6, 1.3.2.3 (Reifegrad: Output 1.1.1) | Sonnet 5 (Optionen), Haiku 4.5 (Reifegrad) | keine Auswirkung aufs Geschäft, kein ROI, kein Go/No-Go |
| Manager:in | Auswirkung, Ziele und KPIs, Business Case, Entscheid | 1.2.2, 1.2.3, 1.3.3.4, 1.3.5.1 | Haiku 4.5 | ändert die Machbarkeit nicht, keine Technik, Zahlen nur aus `roi_calc` |
| HCD-Expert:in | Persona, Mensch-KI-Rollenverteilung, Akzeptanz | 1.3.1.3, 1.3.3.3 | Haiku 4.5 | keine Technik, keine Kosten, keine Personennamen |
| Softwareentwickler:in | Zielprozess, Komponenten, Vorgehen, Testhypothese | 2.1, 2.2, 2.3 | Haiku 4.5 | keine Kosten, Stunden oder Preise, keine neuen Optionen |

Ablauf nach dem Fahrplan, im Code gesteuert (`team/ablauf.py`), zwölf Aufgaben in sieben Stufen:

1. Moderator:in: Ausgangslage
2. parallel: Fachexpert:in Problemverständnis · IT-Leiter:in IT-Landschaft · KI-Expert:in Reifegrad (Score im Code mit `maturity_score`, Quick-Check verbindlich)
3. KI-Expert:in: Optionen und Machbarkeit (Tools `kg_query`, Knowledge Base)
4. Manager:in: Auswirkung, Ziele und KPIs; danach `prioritize` im Code, Massnahmen nie auf Rang 1
5. parallel zur besten KI-Option: IT-Leiter:in Systemkontext · HCD-Expert:in Mensch-KI · Softwareentwickler:in Umsetzung · Fachexpert:in Praxischeck
6. Manager:in: Business Case mit `roi_calc` (Zahlen werden aus dem Tool-Aufruf übernommen), Entscheid; Go bei negativem Netto-Nutzen wird im Code zu Iterate
7. Moderator:in: Synthese inklusive Widersprüche zwischen den Rollen

Jede Aufgabe gehört genau einer Rolle. Der System-Prompt besteht aus der Rollenkarte (Katalog-Beschreibung, Auftrag, Schritte, was die Rolle nicht macht) und dem Aufgaben-Prompt in `prompts/team/`. Im Output stehen pro Rolle Ergebnis, Einwände, offene Fragen, die typisierten Details, Modell, Laufzeit und Tokens (`team`), dazu der Status aller 32 Schritte (`fahrplan`), siehe `docs/schnittstellen.md`.

Warum Ablauf im Code statt LLM-Orchestrator: Der erste Lauf mit «Agents as Tools» dauerte 263 s und 134'000 Tokens, der Business Case landete bei der falschen Option (24.10.). Die frühere Pipeline mit vier Agenten (Intake, Assessment, Recommendation, Business Case, Zusammenfassung) bleibt als Fallback mit `"pipeline": "klassisch"` in `pythia.py`.

Abweichung vom Katalog: In der vereinfachten Variante sieht der Katalog auf der Aufgabenebene meist nur Moderator:in, KI-Expert:in und Manager:in vor. Das Pythia-Team setzt für 1.3.1.1, 1.3.1.3, 1.3.2.2, 1.3.4.2 die Rollen der vertieften Variante ein (IT-Leiter:in, HCD-Expert:in, Fachexpert:in), weil sonst niemand die Sicht von IT, Nutzenden und Alltag vertritt. Die Agenten ersetzen die Menschen aus dem KMU nicht: Schritte, die sie brauchen, stehen im Fahrplan als «workshop».

## Dateien

- `pythia.py` AgentCore-Entrypoint, Pythia-Team als Standard, frühere Pipeline als Fallback
- `team/` Pythia-Team: `rollen.py` (Rollen, Auftrag, was sie nicht machen), `ausgaben.py` (typisierte Ergebnisse pro Aufgabe), `ablauf.py` (Ablauf nach Fahrplan)
- `prompts/team/` ein Prompt pro Aufgabe einer Rolle
- `tests/` Offline-Tests des Teams mit einem Fake-Modell: `python -m pytest tests -q`
- `schema.py` Pythia-Standard-Output (Vertrag aus dem AWS-Bauplan), plus `team` und `fahrplan`
- `tools_stub.py` lokale Stubs von `maturity_score`, `prioritize`, `roi_calc`, `kg_query` mit denselben Ein- und Ausgaben wie Hishors Lambdas
- `models.py` Modelle, Guardrail und Knowledge Base über Umgebungsvariablen (`.env.example`)
- `prompts/` ein Prompt pro Agent
- `test_local.py` Offline-Tests der Tools und ein Live-Lauf mit GAW (GA Weissenstein, Praxisleitfaden S. 356–358)

## Ausführen

```bash
source ~/.venvs/strands/bin/activate     # oder: pip install -r requirements.txt
# AWS CLI credentials aus dem Workshop-Dashboard exportieren
python test_local.py                     # offline, 3/3 ok
python test_local.py --live              # GAW gegen Bedrock, ca. 2 Minuten
python team_live.py                      # Pythia-Team mit GAW und Quick-Check R1: Beitrag jeder Rolle, Zeit, Tokens; ganzer Output in /tmp/pythia_team_lauf.json
python -m pytest tests -q               # Pythia-Team offline mit Fake-Modell
python pythia.py "Steckbrief ..."
```

`temperature` wird nicht gesetzt: Claude Sonnet 5 lehnt den Parameter ab.

## AgentCore Runtime

Name `pythia_agent`, Region us-east-1, Direct Code Deploy (`.bedrock_agentcore.yaml`).

```bash
agentcore deploy
agentcore invoke '{"prompt": "Steckbrief ...", "session_id": "test"}'
```

Payload: `prompt` (Pflicht), `session_id`, `quickcheck` (optional, Werte 1/3/5 pro Dimension). Ein Aufruf dauert rund 2 Minuten: Im Frontend `read_timeout` des boto3-Clients auf mindestens 300 s setzen und eine Ladeanzeige zeigen.

## Offen

- Knowledge Base (Jessey) und Gateway-Tools (Hishor) anbinden
- Memory, Guardrail
- Laufzeit senken (Ziel unter 60 s)
