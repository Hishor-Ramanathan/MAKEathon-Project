# Design-Phase-Berater (Branch `feat/design-phase-focus`)

## Was es macht

Pythia bereitet für ein KMU die **Design-Phase** der FHNW-Methode KI-4-KMU vor (Praxisleitfaden Teil 2,
S. 24–44). Die Design-Phase beantwortet zwei Fragen: **Wo nützt KI diesem KMU, und welche Lösung testen wir als
Prototyp?** Bauen (Build) und Betreiben (Run) gehören nicht dazu.

Das Ergebnis ist ein **Entwurf für den Workshop** mit dem KMU. Der Leitfaden sieht für jeden Schritt einen Workshop
mit den Menschen im Betrieb vor; Pythia ersetzt den nicht, es liefert die vorbereitete Vorlage und die offenen Fragen.

## Input und Output

**Input:** ein *Steckbrief* in eigenen Worten, 5–15 Sätze. Wer ist das KMU, was bietet es an, wie arbeitet es heute,
wo hakt es (Pain Points), welche Daten und Systeme gibt es. Die Website kann einen Entwurf liefern (Branche, Angebot,
Grösse, Standorte); Pain Points stehen fast nie auf einer Website und müssen ergänzt werden.

**Output:** sieben Schritte, je nach Leitfaden-Seite:

| # | Schritt | Leitfaden | Was herauskommt |
|---|---|---|---|
| 1 | Unternehmen | S. 29–31 | Lage und Erwartungen, Produkte in der BCG-Matrix (Ist → Soll), Capability Map, offene Fragen |
| 2 | Prozess | S. 32, 39 | Wissensaufgaben (WIA/DIA), datenbasiert/wissensbasiert/hybrid, je mit wörtlichem Zitat |
| 3 | Priorisierung | S. 31–32 | 3–4 Anwendungsoptionen, Wirkung × Machbarkeit (6 Kriterien), Quadrant und Rang |
| 4 | Ziele | S. 33–34 | Markt- und Optimierungspotenzial, Ziele nach Balanced Scorecard mit KPI und Zielwert |
| 5 | Nutzer | S. 36–38 | Persona, Storyboard in 3 Szenen, Annahmen für die Fokusgruppe |
| 6 | Problemstellung | S. 38–40 | 6 W-Fragen, Point of View, «Wie können wir …» |
| 7 | Lösung | S. 40–43 | Crazy 8, 2×2-Auswahl, Art des Prototyps (PoC/Prototyp/Pilot/MVP), Soll-Szenario, Testplan |

Zwei Abbrüche sind gewollt:
- **Kein klares Problem** (z. B. «Wir wollen auch etwas mit KI») → Stopp nach Schritt 1, Status
  `nur_unternehmensebene`, Fragen für den Einstiegs-Workshop. So steht es im Leitfaden.
- **Keine Wissensaufgabe mit Beleg** → Stopp nach Schritt 2, Status `keine_wissensaufgaben`.

## Was das Modell macht, was der Code macht

Das Sprachmodell (Haiku 5.5 über LiteLLM) formuliert und schätzt ein. Der Code entscheidet alles, was eine Regel ist:

- **Zitate prüfen:** Jede Wissensaufgabe braucht ein Zitat, das wörtlich im Steckbrief steht. Fehlt es, bekommt das
  Modell eine Korrekturrunde; was dann noch nicht stimmt, wird verworfen und gemeldet. Das verhindert erfundene
  Probleme.
- **Rang rechnen:** Quadrant (Quick Win, Big Bet, Maybe, Time Sink) und Reihenfolge aus Wirkung und Machbarkeit.
- **Regeln prüfen** (`agents/design/pruefung.py`): 3–4 Optionen, jedes Ziel mit KPI, genau 8 Ideen, gewählte Idee
  aus der Liste, Testplan vollständig, keine Produkt- oder Anbieternamen.

**Warum kein Wissensgraph und keine sieben Agenten:** Die Schritte laufen in fester Reihenfolge und brauchen nur den
Steckbrief und die vorherigen Schritte. Ein Wissensgraph würde nichts liefern, was der Leitfaden-Text im Prompt nicht
schon hat. Die Rollen (Moderator:in, Fachexpert:in …) sind darum Beschriftungen der Schritte, keine eigenen Agenten.
Die Rolle Softwareentwickler:in fällt weg: sie gehört zur Build-Phase.

## Wie wir prüfen, ob der Output Sinn macht

Drei Stufen, jede fängt anderes:

1. **Regeln im Code**, bei jedem Lauf. Fangen Form und Ehrlichkeit (erfundene Zitate, fehlende KPI, Toolnamen).
   Sagen nichts darüber, ob der Inhalt klug ist.
2. **Richter-Modell** (`eval/design_eval.py`): ein anderes Modell (gpt-6-luna, andere Modellfamilie als der Berater)
   prüft pro Testfall 3–4 fachliche Kriterien mit Ja/Nein und Begründung. Testfälle in `eval/testcases_design.csv`:
   ACME, GA Weissenstein, CCT Elektro (Referenzen aus den FHNW-Unterlagen), ein unklarer Fall, eine Bäckerei.
3. **Euer Urteil** auf der Bewertungsseite: pro Schritt *passt / teilweise / falsch* und ein Satz warum. Das ist die
   eigentliche Messlatte; Stufe 2 ist nur so gut, wie sie mit euch übereinstimmt.

**Stand 30.11.2026** (3 Läufe je Fall): Status 15/15 richtig, 0–1 Regelfehler je Fall, Richter 49 von 57 Kriterien.
Was noch daneben liegt: CCT erkennt die Nachkalkulation nicht immer als datenintensive Aufgabe; bei GA Weissenstein
wählt Pythia manchmal die Rapporterfassung statt den Kundenservice; bei der Bäckerei gewinnt manchmal die
Allergenprüfung vor der Bestellprognose. Ob das falsch oder vertretbar ist, sollt ihr auf der Bewertungsseite sagen.

## Starten

Voraussetzung: in `app/.env` stehen `LITELLM_BASE_URL` und `LITELLM_API_KEY` (git-ignoriert).

```bash
# Bewertungsseite: Steckbrief oder Website eingeben, Ergebnis ansehen, bewerten
cd app && streamlit run design_seite.py

# Ein Lauf auf der Kommandozeile
cd agents && python -m design "Steckbrief …" --out lauf.json

# Evaluation: alle Fälle, 3 Läufe je Fall (rund 10 Minuten, wenige Rappen)
python eval/design_eval.py
python eval/design_eval.py --nur-richten     # gespeicherte Läufe neu richten, ohne neue Berater-Aufrufe

# Tests ohne Netz
python -m pytest agents/tests/test_design.py agents/tests/test_design_website.py
```

Bewertungen landen in `eval/bewertungen.csv` (Zeit, Lauf, Kürzel, Schritt, Urteil, Kommentar), jeder Lauf in
`eval/laeufe/`. Gespeicherte Läufe kann man auf der Seite auswählen und bewerten, ohne das Modell neu aufzurufen.

## Dateien

| Datei | Inhalt |
|---|---|
| `agents/design/adviser.py` | Ablauf der 7 Schritte, Abbrüche, Rang, Fazit |
| `agents/design/schritte.py` | Ausgabeformat je Schritt (Pydantic), mit Leitfaden-Seiten |
| `agents/design/prompts/` | Grundregeln (`basis.md`) und ein Prompt je Schritt |
| `agents/design/pruefung.py` | Regeln im Code |
| `agents/design/website.py` | Steckbrief-Entwurf aus der Website, mit Schutz gegen interne Adressen |
| `agents/design/llm.py` | LiteLLM-Aufruf mit festem JSON-Format und einer Korrekturrunde |
| `app/design_seite.py` | Bewertungsseite |
| `eval/design_eval.py`, `eval/testcases_design.csv` | Evaluation mit Richter-Modell |
