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
- `methodenblatt.py` Vertrag und Prüfung der Methodenblätter, Vorlagen aus `data/vorlagen.json` (siehe unten)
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

## Methodenblätter (Bericht nach KI-4-KMU-Fahrplan)

Pro Methodenschritt ein Ergebnisblatt, z.B. Portfolio-Matrix (1.1.2) oder BMM4AI (1.1.3). Spec und alle Schritte:
`.claude/mrs/49-methodenblaetter/spec.md`.

**Regel: Agenten liefern Daten, Code zeichnet.** Der Agent schreibt Texte und Werte 1–5 in ein `Methodenblatt`.
Quadrant, Position, Farbe und Icon bestimmt der Code (`methodenblatt.py::matrix_quadrant`, `app/blatt_view.py`,
`app/theme/tokens.py`). Ein Modell erfindet nie eine Grafik oder einen Quadranten.

| Teil | Wo | Was |
|---|---|---|
| Vertrag | `methodenblatt.py` | `Methodenblatt` mit `inhalt` vom Typ `matrix`, `raster`, `tabelle`, `graph` oder `abfolge`; `annahmen`, `quellen` |
| Vorlagen | `content/vorlagen.json` (Kopie in `data/vorlagen.json`, ein Test hält beide gleich) | pro `schritt_id`: `typ`, `titel`, `quelle`, `gruppe`, `anweisung` und je nach Typ `achsen`/`quadranten`, `felder`, `spalten` oder `gruppen` |
| Laufzeit | `pythia.py::Pipeline._methodenblaetter` | vier Blatt-Agenten parallel, einer pro `GRUPPEN` (unternehmen, prozess, aufgabe, run), schnelles Modell, Prompt `prompts/methodenblatt.md` |
| Prüfung | `methodenblatt.py::accept_group` → `validate_blatt` | wirft weg, was die Vorlage nicht kennt (Felder, Spalten, Gruppen, Kanten); eine fehlende Gruppe bricht das Hauptergebnis nie |
| Ausgabe | `schema.py::PythiaOutput.methodenblaetter` | `dict[schritt_id, Methodenblatt]`, leer = altes Verhalten |
| Anzeige | `app/blatt_view.py::render_blatt(schritt_id, antwort)` | Tab «Bericht», Fahrplan (M53), PDF-Seiten in `app/pdf_export.py` |

**So setzt du es um:**

- *Schritt hinzufügen oder ändern:* nur JSON. Eintrag in `content/vorlagen.json`, dann nach `agents/data/vorlagen.json`
  kopieren. Neuer Typ ist nicht nötig, solange einer der fünf passt. `workshop` = Pythia füllt nichts, die App zeigt
  die Rollen aus der Ontologie.
- *Eigener Agent liefert ein Blatt* (z.B. ein Rollen-Agent aus #45): Ausgabe als `Methodenblatt` mit passender
  `schritt_id`, dann `accept_group(gruppe, blaetter, load_vorlagen())` und ins Feld `methodenblaetter` legen.
  Nur Felder und Gruppen der Vorlage verwenden, alles Angenommene in `annahmen` («Annahme (Beispiel)»).
- *Neue Darstellung:* nur in `app/blatt_view.py`; Farben und Icons nur aus `app/theme/tokens.py`
  (`PORTFOLIO_STYLES`, `GRAPH_GROUP_COLORS`, `ICONS` mit FHNW-Iconfont, z.B. `cow`, `dog`).
  Graphen zeichnet Graphviz mit Arial, weil es nur dafür Schriftmasse kennt; lange Labels bricht
  `NODE_LABEL_WIDTH` um.
- *Testen offline:* `python -m pytest app -q` (u.a. `test_methodenblatt_contract.py`, `test_blatt_view.py`),
  Demo ohne AWS: `PYTHIA_USE_MOCK=1`, «Beispiel GA Weissenstein laden», Tab «Bericht».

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
