# Pythia Agent Harness (M10)

Stand 17.10.2026, Tim. Baustein M3 «Agent» aus dem Sheet-Tab «Grundgerüst».

## Was es ist

Ein Agent mit austauschbarem Systemprompt, einem festen Werkzeug (`roi_rechner`) und dem Pythia-Standard-Output als festem Antwortformat. Am Event wird nur die Prompt-Datei getauscht.

| Datei | Inhalt |
|---|---|
| `prompts/kmu_advisor.md` | Systemprompt Plan A (C5), Vorlage aus dem Tab «Übung 17.10.» |
| `prompts/eniwa.md` | Systemprompt Plan B (C3) für den Swap-Test |
| `pythia_output.py` | Standard-Output als Schema: ergebnis, begruendung, quellen, confidence, betroffen, naechste_schritte, kosten |
| `harness.py` | Agent, Tool `roi_rechner` (gleiche Formel wie der ROI-Rechner im Sheet), Offline-Prüfung |

Abweichung zur Prompt-Vorlage im Sheet: Der Satz «Antworte ausschliesslich als JSON mit den Feldern» (Rest des Satzes) fehlt, weil das Schema über `structured_output` erzwungen wird. Die Kosten (Tokens, Latenz) misst der Harness selbst, sie kommen nicht vom Modell.

## Ausführen (Stand 24.10.2026)

Modell: Claude Sonnet 5 über Bedrock (`us.anthropic.claude-sonnet-5`), Region us-east-1, Workshop-Account Team 5. Voraussetzung: AWS CLI credentials aus dem Workshop-Dashboard im Terminal exportiert.

```bash
source ~/.venvs/strands/bin/activate        # oder: pip install -r requirements.txt
python harness.py --check                    # ohne Modell, 6/6 ok
python harness.py --prompt kmu_advisor "Steckbrief ..."   # lokal gegen Bedrock, getestet 24.10.
```

Anderes Modell: `STRANDS_MODEL_ID=...`. `temperature` wird nur gesetzt, wenn `STRANDS_TEMPERATURE` gesetzt ist, weil Sonnet 5 den Parameter ablehnt.

## AgentCore Runtime

Deployt am 24.10. als `pythia_agent` (Direct Code Deploy, Einstieg `app.py`, Konfiguration `.bedrock_agentcore.yaml`).

```bash
agentcore deploy                             # nach jeder Änderung neu deployen
agentcore invoke '{"prompt": "Steckbrief ...", "prompt_name": "kmu_advisor"}'
```

Payload: `prompt` (Pflicht), `prompt_name` (`kmu_advisor` oder `eniwa`, Standard `kmu_advisor`). Antwort: Pythia-Standard-Output.

## Bezug zu AgentCore

Der Strands-Agent läuft in der AgentCore Runtime, das Modell kommt über Bedrock. `roi_rechner` wandert später als Lambda hinter das AgentCore Gateway (Hishor). Knowledge Base mit den KI-4-KMU-Unterlagen (Jessey) kommt als zusätzliches Tool dazu. Memory ist beim Deployment deaktiviert.

## Offen

- `quellen` bleibt leer, bis die Knowledge Base angebunden ist.
- Latenz ca. 30 bis 50 s pro Anfrage, Tokens ca. 8000 bis 14000.
