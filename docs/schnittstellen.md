# Schnittstellen (Pythia)

The JSON contracts every part builds against (sheet tab «AWS-Bauplan», 24.10.2026).
Change a contract here first, then in code. The language model never calculates:
scores, quadrants and ROI always come from a tool.

| Baustein | Owner | Code | Used by |
|---|---|---|---|
| `maturity_score` | Hishor | `tools/maturity_score.py` | Tim, Jessey |
| `prioritize` | Hishor | `tools/prioritize.py` | Tim, Jessey |
| `roi_calc` | Hishor | `tools/roi_calc.py` | Tim, Jessey |
| `kg_query` | Hishor + Tim | `tools/kg_query.py` + `ontology/pythia.json` | Tim |
| Knowledge Base | Jessey | Bedrock KB `pythia-kb` | Tim, Mikail |
| Pythia runtime | Tim | `agents/` | Jessey (UI), Hishor (eval) |

## Tools (Lambda behind the AgentCore Gateway)

All four:
- accept the payload directly (gateway) or as a JSON string in `body` (console test event);
- answer `{"error": "<what to fix>"}` on bad input, never a stack trace;
- answer `{"error": "interner Fehler: <ExceptionType>"}` on any other failure (traceback goes to the log);
- have their gateway tool schema in `tools/schemas/<name>.json`.

### `maturity_score`: Reifegrad (Pythia extension, output of 1.1.1)

```json
// in: Quick-Check values, each 1, 3 or 5; all 6 dimensions required
{"antworten": {"Strategie": [1, 3], "Daten": [1, 1], "Prozesse": [3, 3],
               "Technologie": [3, 1], "Skills": [1, 1], "Governance": [1, 1]}}
// out
{"dimensionen": {"Strategie": {"score": 2.0, "stufe": "Entdecker"}, "...": {}},
 "gesamt": 1.7, "blocker": "Governance"}
```

- `score` = mean per dimension, 1 decimal, rounded half up.
- `stufe`: below 2.0 Einsteiger, below 3.0 Entdecker, below 4.0 Anwender, otherwise Experte.
- `gesamt` = mean of the six dimension scores. The sheet example said 1.8; the numbers give 1.7.
- `blocker` = dimension with the lowest score; on a tie the later one in the order above wins.

### `prioritize`: Auswirkung × Machbarkeit (1.1.6), Wert–Aufwand-Matrix (1.3.3.4)

```json
// in
{"optionen": [{"name": "Auftragseingang", "kriterien": [4, 5, 6, 8], "auswirkung": 4,
               "machbarkeit": {"daten": 4, "ressourcen": 3, "aufwand": 4, "risiko": 4}}]}
// out
{"optionen": [{"name": "Auftragseingang", "auswirkung": 4, "machbarkeit": 3.8,
               "quadrant": "Quick Win", "rang": 1}]}
```

- `kriterien`: numbers 1–8 of the criteria from step 1.1.6 the option meets. `auswirkung` and each `machbarkeit` factor: 1–5, 5 = good.
- `machbarkeit` = mean of the four factors.
- Quadrant: Auswirkung ≥ 3 and Machbarkeit ≥ 3 → Quick Win; Auswirkung ≥ 3, Machbarkeit < 3 → Big Bet; Auswirkung < 3, Machbarkeit ≥ 3 → Maybe; otherwise Time Sink. Uses the unrounded mean.
- `rang` by Auswirkung × Machbarkeit; on a tie, more criteria met comes first.

### `roi_calc`: Business case (Pythia extension, refines 1.3.3.4)

```json
// in (wochen optional, default 46)
{"stunden_pro_woche": 20, "zeitersparnis": 0.4, "stundensatz": 80, "wochen": 46,
 "einmalkosten": 15000, "laufende_kosten": 3000}
// out
{"ersparnis_jahr": 29440, "netto_jahr": 26440, "amortisation_monate": 6.8, "roi_3j": 4.288}
```

- `ersparnis_jahr` = Stunden × Zeitersparnis × Satz × Wochen; `netto_jahr` = ersparnis − laufende Kosten (both whole CHF).
- `amortisation_monate` = einmalkosten / (netto_jahr / 12), 1 decimal; `null` when netto_jahr ≤ 0.
- `roi_3j` = (3 × netto_jahr − einmalkosten) / einmalkosten, 3 decimals like the sheet's ROI calculator (4.288 = 428.8 %); `null` without einmalkosten.

### `kg_query`: method step lookup

```json
// in: exactly one of the two
{"schritt_id": "1.1.6"}            {"begriff": "Priorisierung"}
// out for schritt_id
{"schritt": "1.1.6 <titel>", "leitfragen": ["..."], "vorgaenger": "1.1.5",
 "nachfolger": "1.2.1", "quelle": "Methodenkatalog S. 12"}
// out for begriff: every step whose title or guiding questions contain the term
{"treffer": [{"schritt": "...", "leitfragen": [], "vorgaenger": "...", "nachfolger": "...", "quelle": "..."}]}
```

Reads `ontology/pythia.json` (Tim, step T7), a JSON **object** whose `knoten` are the method steps:

```json
{"quelle": "KI-4-KMU-Methodenkatalog ...", "kriterien_1_1_6": ["..."],
 "knoten": [{"schritt_id": "1.1.6", "titel": "...", "phase": "Design", "ebene": "...",
             "leitfragen": ["..."], "quelle": "Methodenkatalog S. 12",
             "vorgaenger": "1.1.5", "nachfolger": "1.2.1"}]}
```

Until that file exists, every call answers `{"error": "Ontologie fehlt ..."}`; a file without `knoten`
or a step without `schritt_id` answers `{"error": "Ontologie ungültig: ..."}`.

## Knowledge Base (Jessey)

Search text in, e.g. «Kriterien Priorisierung 1.1.6», passages with document and page out.
Every statement about the method needs a source.

## Pythia runtime (Tim)

```json
// in
{"prompt": "...", "session_id": "...", "quickcheck": {"...": "optional"}}
```

Out: the **Pythia-Standard-Output**, always valid JSON (pydantic model in `agents/schema.py`):

| Field | Shape |
|---|---|
| `ergebnis`, `begruendung` | string |
| `quellen` | `[{dokument, seite}]` |
| `confidence` | 0–1 |
| `reifegrad` | `{Dimension: {score, stufe, begruendung}}`, from `maturity_score` |
| `roadmap` | `[{name, quadrant, schritt_id, umsetzungstyp, auswirkung, machbarkeit}]`, from `prioritize` |
| `business_case` | `{ersparnis_jahr, amortisation_monate, roi_3j, kpis, risiken, mitigation, entscheid}`, numbers from `roi_calc`, `entscheid` ∈ Go / No-Go / Iterate |
| `naechste_schritte` | `[string]` |
| `kosten` | `{tokens, latenz_s}`, measured by the runtime |

Every roadmap entry carries a `schritt_id`.
