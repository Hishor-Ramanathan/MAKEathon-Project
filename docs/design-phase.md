# Design-Phase-Berater (Branch `feat/design-phase-focus`)

## Was es macht

Pythia bereitet für ein KMU die **Design-Phase** der FHNW-Methode KI-4-KMU vor (Praxisleitfaden Teil 2,
S. 24–44). Die Design-Phase beantwortet zwei Fragen: **Wo nützt KI diesem KMU, und welche Lösung testen wir als
Prototyp?** Bauen (Build) und Betreiben (Run) gehören nicht dazu.

Das Ergebnis ist ein **Entwurf für den Workshop** mit dem KMU. Der Leitfaden sieht für jeden Schritt einen Workshop
mit den Menschen im Betrieb vor; Pythia ersetzt den nicht, es liefert die vorbereitete Vorlage und die offenen Fragen.

## Input und Output

**Input:** ein *Steckbrief* aus vier Fragen, je 1–3 Sätze in eigenen Worten. Pflicht sind *Betrieb* und *Wo es
hakt*: ohne ein konkretes Problem gibt es nichts zu entwerfen.

| Feld | Frage | Bäckerei-Beispiel |
|---|---|---|
| Betrieb | Wer seid ihr, was bietet ihr an, wie gross? | Bäckerei-Konditorei mit 4 Filialen und 35 Mitarbeitenden. |
| Ablauf | Welcher Ablauf braucht viel Zeit, Erfahrung oder Wissen? Wer macht was? | Jeden Abend schätzt die Filialleitung aus Erfahrung, wie viel Brot bestellt wird. Allergenregeln prüft die Produktionsleiterin von Hand. |
| Wo es hakt | Was läuft schlecht, kostet Geld oder nervt? | Oft bleibt viel übrig oder es ist am Nachmittag ausverkauft. |
| Daten und Systeme | Welche Daten, Listen, Programme gibt es? | Kassendaten der letzten 3 Jahre pro Artikel und Filiale im Kassensystem. |

Die Website kann *Betrieb* vorfüllen (Branche, Angebot, Grösse, Standorte). Die anderen drei Felder stehen fast nie
auf einer Website.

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

### Beispiel: was für die Bäckerei herauskam (Lauf `eval/laeufe/baeckerei_1.json`)

| # | Schritt | Output (gekürzt) |
|---|---|---|
| 1 | Unternehmen | Engpässe: Bestellmenge «aus Erfahrung, subjektiv»; Allergenprüfung «von Hand, Wissen bei der Produktionsleiterin». Kassendaten: Nutzung offen. |
| 2 | Prozess | 3 Wissensaufgaben mit Zitat: Bestellmenge festlegen (WIA, hybrid), Verkaufsdaten auswerten (DIA, datenbasiert), Allergenregeln prüfen (WIA, wissensbasiert) |
| 3 | Priorisierung | 1. Bestellprognose aus Verkaufsdaten: Quick Win, Wirkung 5 × Machbarkeit 3.5 · 2. Allergenprüfung: Quick Win, 3 × 3.2 · 3. Konditorei-Bedarf: Time Sink |
| 4 | Ziele | Z1 Kunden: Brot bis Ladenschluss, KPI Ausverkaufstage < 10 % · Z2 Prozesse: Abweichung Bestellung/Verkauf < 10 % · Z3 Finanzen: Abschreibungen < 5 % vom Umsatz · Z4 Potenzial: bereinigte Daten in 4 von 4 Filialen |
| 5 | Nutzer | Persona Filialleitung. Pain: «bleibt viel übrig». Gain: entscheidet selbst und behält ihr Urteil. |
| 6 | Problemstellung | «Die Filialleitungen brauchen eine verlässliche Bestellmenge pro Filiale, weil zu viel oder zu wenig Brot direkt Abschreibungen und verpasste Verkäufe verursacht.» |
| 7 | Lösung | 8 Ideen (Prognose-Vorschlag im Kassensystem, Ampel für Restmengen-Risiko, Automatische Bestellung ohne Prüfung …). Gewählt: Prognose-Vorschlag im Kassensystem, Low-Fidelity-Prototyp. Testplan: Filialleitung bestellt mit klickbarem Mockup und spricht dabei laut, Kriterium u. a. «in unter zwei Minuten». |

**Fazit, das Pythia daraus macht:** Mit der Bestellprognose starten. Einen Low-Fidelity-Prototyp «Prognose-Vorschlag
im Kassensystem» bauen und mit den Filialleitungen testen. Persona und Storyboard vorher in der Fokusgruppe prüfen.

### Wissensgraph: wie der Output zusammenhängt

Die sieben Schritte sind keine losen Listen, sie verweisen aufeinander. Die Seite zeigt diesen Graphen für jeden Lauf
(`agents/design/graph.py`). Jeder Pfeil ist eine Verknüpfung, die im Ergebnis steht. Für die Bäckerei:

```mermaid
flowchart LR
  z0["«aus Erfahrung, wie viel Brot für den nächsten Tag»"] -- belegt --> w0["Bestellmenge festlegen<br>WIA · hybrid"]
  z1["«Kassendaten der letzten 3 Jahre pro Artikel und Filiale»"] -- belegt --> w1["Verkaufsdaten auswerten<br>DIA · datenbasiert"]
  z2["«Allergen- und Deklarationsregeln müssen … geprüft werden»"] -- belegt --> w2["Allergenregeln prüfen<br>WIA · wissensbasiert"]
  w0 -- stützt --> o0["Bestellprognose<br>Quick Win 5 × 3.5"]
  w1 -- stützt --> o0
  w2 -- stützt --> o1["Allergenprüfung<br>Quick Win 3 × 3.2"]
  w1 -- stützt --> o2["Konditorei-Bedarf<br>Time Sink 2 × 2.7"]
  o0 -- Ziel --> Z1["Z1 Kunden: Brot bis Ladenschluss"]
  o0 -- Ziel --> Z2["Z2 Prozesse: Bestellung nach Daten"]
  o0 -- Ziel --> Z3["Z3 Finanzen: weniger Abschreibungen"]
  o0 -- Ziel --> Z4["Z4 Potenzial: Daten nutzbar"]
  Z4 -- wirkt auf --> Z2
  Z2 -- wirkt auf --> Z1
  Z2 -- wirkt auf --> Z3
  Z1 -- wirkt auf --> Z3
  o0 -- für --> P["Persona Filialleitung"]
  P -- Problem --> V["Point of View"]
  V -- Idee --> I["Prognose-Vorschlag im Kassensystem<br>Prototyp, Low-Fidelity"]
  style o0 fill:#fde900
  style I fill:#fde900
```

So liest man ihn: Jede Option muss von links einen Pfeil haben, also von einer belegten Aufgabe kommen. Eine Option
ohne Pfeil wäre aus der Luft gegriffen. Die Ziele bilden eine Kette nach der Balanced Scorecard: bessere Daten (Z4)
führen zu besseren Bestellungen (Z2). Die wiederum bringen mehr Verfügbarkeit (Z1) und weniger Abschreibungen (Z3).

**Warum dann kein Wissensgraph *im* Berater:** Der Graph entsteht *aus* dem Ergebnis, er wird nicht vorher gebraucht.
Pythia liest nur Steckbrief und vorherige Schritte. Der Graph zeigt euch, ob die Kette lückenlos ist.

## Bewerten: was heisst passt, teilweise, falsch

Ein Urteil gilt immer für **einen Schritt**. Die Messlatte sind die Prüffragen, die auf der Seite bei jedem Schritt
stehen («Prüft beim Lesen»). Ihr vergleicht mit dem Steckbrief und eurem gesunden Menschenverstand, Methodenwissen
braucht es dafür nicht.

| Urteil | Heisst | Beispiel Bäckerei, Schritt 3 (Priorisierung) |
|---|---|---|
| **passt** | Alle Prüffragen Ja. So würdet ihr es dem KMU zeigen. | Bestellprognose gewählt; sie löst «bleibt viel übrig», Kassendaten sind da. |
| **teilweise** | Die Richtung stimmt, aber etwas fehlt oder ist schief. | Richtige Option, aber Machbarkeit tief begründet, obwohl 3 Jahre Daten vorliegen. |
| **falsch** | Die Hauptfrage ist Nein, oder etwas ist erfunden. | Gewählt wird etwas, das im Steckbrief nicht vorkommt, z. B. ein Online-Shop. |

Bei *teilweise* und *falsch* gehört ins Feld «Warum?», was ihr erwartet hättet. Daraus werden neue Kriterien für den
Richter (`eval/testcases_design.csv`) und Korrekturen an den Prompts. Am wichtigsten ist Schritt 3: Ist die gewählte
Option falsch, sind die Schritte 4–7 auch wenig wert.

## Zum Vergleich: die alte Version

`docs/beispiel-alte-version-ga-weissenstein.pdf` ist der Bericht, den die alte Version (Branch `main`, 7 Agenten,
ganzer Fahrplan) für die Beispielfirma GA Weissenstein erzeugt: Zusammenfassung, Reifegrad, KI-Ideen, Business Case und
Ergebnisblätter je Methodenschritt. Die neue Version geht nur durch die Design-Phase, dafür jeden Schritt des
Leitfadens einzeln und mit Belegen.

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
| `agents/design/graph.py` | Wissensgraph eines Laufs (Graphviz DOT) |
| `agents/design/llm.py` | LiteLLM-Aufruf mit festem JSON-Format und einer Korrekturrunde |
| `app/design_seite.py` | Bewertungsseite |
| `eval/design_eval.py`, `eval/testcases_design.csv` | Evaluation mit Richter-Modell |
