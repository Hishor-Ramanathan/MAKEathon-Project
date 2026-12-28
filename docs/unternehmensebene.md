# Pythia: nur Unternehmensebene (Branch `feat/unternehmensebene`)

Pythia bereitet ein KMU auf den ersten KI-4-KMU-Workshop vor. Laut Kapitel und Canvas (S. 6) beginnen KMU, die
vermuten, dass KI helfen könnte, auf der **Unternehmensebene**. Genau diese Ebene macht Pythia. Prozess- und
Aufgabenebene sind die Workshops danach, mit den Menschen aus dem Prozess. Pythia rechnet deshalb keinen
Business Case und gibt keinen Entscheid Go/No-Go: die Mengen dafür (Fälle pro Woche, Minuten pro Fall) kennt
erst die Prozessebene.

## Input

| Was | Pflicht | Beispiel |
|---|---|---|
| Steckbrief: Branche, Grösse, Produkte, Pain Points, wie heute gearbeitet wird | ja | Demo GA Weissenstein (`app/demo_case.py`) |
| Quick-Check: 6 Dimensionen, je 1, 3 oder 5 | nein | `{"Daten": [3], ...}` |

## Ablauf: 3 Agenten, 5 Aufgaben, 4 Stufen

| Stufe | Rolle | Canvas S. 30 | Katalog | Liefert |
|---|---|---|---|---|
| 1 | Moderator:in | 1.1 Situation und Erwartungen, 1.2 Portfolio, 1.3 Fähigkeiten | 1.1.1, 1.1.2, 1.1.4 | Ausgangslage, Portfolio (BCG Ist/Soll mit Leitfrage), Capability Map (mit Engpass) |
| 2 | KI-Expert:in | (Pythia-Erweiterung) | – | Reifegrad, gerechnet mit `maturity_score` |
| 2 | KI-Expert:in | 1.4 Priorisierung, Teil 1 | 1.1.5 | 3–4 Optionen, 8 Kriterien, Machbarkeit (Daten, Ressourcen, Aufwand, Risiko) |
| 3 | Manager:in | 1.4 Priorisierung, Teil 2 | 1.1.6 | Auswirkung 1–5, danach Quadrant und Rang mit `prioritize` |
| 4 | Moderator:in | – | – | Zusammenfassung und 3–5 Fragen für den Workshop der Prozessebene |

Jede Aufgabe bekommt nur die Artefakte, die in `ontology/datenfluss.json` unter `braucht` stehen.

**Rausgenommen:** BMM4AI (1.1.3) steht im Katalog, aber nicht im Canvas der Unternehmensebene. Die 7 Aufgaben
der Prozess- und Aufgabenebene sind ebenfalls draussen: Problem, Praxischeck, IT-Landschaft, Systemkontext,
Mensch-KI, Umsetzung, Entscheid.

## Regeln im Code (nicht im Prompt)

- **Zitatprüfung** (`agents/team/belege.py`): Ein Pain Point bleibt nur, wenn sein Zitat wörtlich in der
  Beschreibung steht. Gross-/Kleinschreibung, Anführungszeichen und Leerzeichen zählen nicht. Verworfene Pain
  Points stehen als Einwand der Moderator:in auf der Teamkarte.
- **Zahlen**: Reifegrad, Quadrant und Rang rechnen die Tools, nicht das Modell.
- **Massnahmen** wie eine KI-Richtlinie laufen begleitend mit und stehen nie auf Rang 1.

## Output (`PythiaOutput`)

| Feld | Inhalt | Prüft beim Lesen |
|---|---|---|
| `ergebnis` | 2–3 Sätze: Wo steht das KMU, mit welcher Anwendung lohnt sich der Einstieg | Werden Produkt und Fähigkeit genannt? |
| `reifegrad` | 6 Dimensionen mit Score, Stufe und Begründung | Passt der Blocker zur Beschreibung? |
| `roadmap` | Optionen mit Quadrant, Auswirkung, Machbarkeit; Rang 1 zuerst | Ist Rang 1 eine echte KI-Anwendung, keine Massnahme? |
| `naechste_schritte` | Fragen für den Workshop der Prozessebene, mit Schritt-ID | Kann man sie im Workshop stellen? |
| `team` | pro Rolle Ergebnis, Einwände, Details | Gibt es verworfene Zitate? |
| `fahrplan` | 32 Schritte: 1.1.x `bearbeitet`, alle anderen `workshop` mit Grund | – |
| `business_case` | immer `null` | – |

In der App wird aus dem Tab «Entscheid» der Tab «Zusammenfassung», und den Tab «Business Case» gibt es nicht mehr.
Statt Ersparnis zeigt die Kachel oben Rang 1.

## Tests

```
cd agents && python -m pytest tests -q     # 22
python -m pytest tools/tests -q            # 49
python -m pytest app/tests -q              # 275
```

Jede Suite einzeln laufen lassen, weil die zwei `tests.conftest` sonst kollidieren.
