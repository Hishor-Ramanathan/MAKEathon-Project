# Pythia agents (Tim)

KI-Adoptionsberaterin für KMU nach der KI-4-KMU-Methode der FHNW. Vier spezialisierte Agenten in fester Reihenfolge, orchestriert im Code (`pythia.py`):

| Schritt | Agent | Modell | Tools | Methodenschritte |
|---|---|---|---|---|
| 1 | Intake | Haiku 4.5 | Knowledge Base (optional) | 1.1.1–1.1.4, 1.2.1, 1.3.1.1 |
| 2 | Assessment | Haiku 4.5 | `maturity_score` | Output von 1.1.1 (Reifegrad = Pythia-Erweiterung) |
| 3 | Recommendation | Sonnet 5 | `prioritize`, `kg_query`, KB | 1.1.5, 1.1.6, 1.2.3, 1.3.2.3, 1.3.3.4 |
| 4 | Business Case | Haiku 4.5 | `roi_calc`, KB | 1.2.3, 1.3.5.1, 3.1 (ROI = Pythia-Erweiterung) |
| 5 | Zusammenfassung | Haiku 4.5 | – | – |

Warum Pipeline statt LLM-Orchestrator: Der erste Lauf mit «Agents as Tools» dauerte 263 s und 134'000 Tokens, der Business Case landete bei der falschen Option. Mit der Pipeline: 126 s, 58'000 Tokens, Zahlen und Entscheid konsistent (Testfall GAW, 24.10.).

## Dateien

- `pythia.py` Pipeline und AgentCore-Entrypoint
- `schema.py` Pythia-Standard-Output v2 (Vertrag aus dem AWS-Bauplan)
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
- Ontologie auf Katalog-IDs und BMM4AI, Export `ontology/pythia.json`
- Memory, Guardrail
- Laufzeit senken (Ziel unter 60 s)
