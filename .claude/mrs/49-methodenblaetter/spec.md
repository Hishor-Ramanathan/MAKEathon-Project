# Methodenblätter: one result sheet per KI-4-KMU step, rendered from templates

Sheet task: M?? (ask the human) · Issue: #49 · Owner: Hishor · Deadline: merged 12:00, feature freeze 13:00

## Goal

Pythia's analysis becomes a report that follows the KI-4-KMU Fahrplan (Methodenkatalog S. 3): for every
step Pythia can do without a workshop, an agent fills a **Methodenblatt** (data only) and the app draws it
from a fixed **Vorlage** (template). Graphics like the Portfolio-Matrix (Star, Cash Cow, Question Mark,
Poor Dog) are computed and drawn by code, never by the model.

## Design rules

1. **Agents fill data, code draws.** Positions, quadrant names, colours: code. Text and scores: model.
2. **Five template types, not 32 graphics.** A step's template is configuration (`content/vorlagen.json`),
   not code. New step = one JSON entry.
3. **Context per agent group.** Four sheet agents run in parallel (one per level). Each sees only its own
   templates, the company profile and the results it needs (roadmap for task level). Keeps prompts small
   and latency at roughly one extra Haiku call (target: +25 s, measured in the PR).
4. **Never break the main result.** A failed sheet is dropped and logged; `methodenblaetter` defaults to `{}`
   so the old runtime and the existing mock still validate.
5. **Honest.** Workshop-only steps (Crazy 8, Punktabstimmung, Testblatt with users, Mockup) show
   «braucht Workshop mit: <Rollen>», never invented results. Demo values for GA Weissenstein are labelled
   «Annahme (Beispiel)».
6. **FHNW style.** Colours only from `app/theme/tokens.py`, icons only from existing `tokens.ICONS`,
   WCAG AA, no emojis.

## Template types (`agents/methodenblatt.py`, pydantic, no strands import → testable offline)

```python
class MatrixPunkt(BaseModel):
    name: str
    x: float = Field(ge=1, le=5)
    y: float = Field(ge=1, le=5)
    groesse: float | None = Field(default=None, ge=1, le=5, description="third value, e.g. KI-Potenzial")
    begruendung: str

class Matrix(BaseModel):
    typ: Literal["matrix"] = "matrix"
    punkte: list[MatrixPunkt]

class Feld(BaseModel):
    titel: str            # must be one of the template's felder
    eintraege: list[str]

class Raster(BaseModel):
    typ: Literal["raster"] = "raster"
    felder: list[Feld]

class Tabelle(BaseModel):
    typ: Literal["tabelle"] = "tabelle"
    zeilen: list[list[str]]  # one cell per template spalte

class Knoten(BaseModel):
    id: str
    label: str
    gruppe: str           # must be one of the template's gruppen

class Kante(BaseModel):
    von: str
    nach: str
    label: str = ""

class Graph(BaseModel):
    typ: Literal["graph"] = "graph"
    knoten: list[Knoten]
    kanten: list[Kante]

class Karte(BaseModel):
    titel: str
    text: str
    spalte: str = ""      # lane for storymap / storyboard (role or phase)

class Abfolge(BaseModel):
    typ: Literal["abfolge"] = "abfolge"
    karten: list[Karte]

Inhalt = Annotated[Matrix | Raster | Tabelle | Graph | Abfolge, Field(discriminator="typ")]

class Methodenblatt(BaseModel):
    schritt_id: str
    inhalt: Inhalt
    annahmen: list[str] = []      # what the model assumed because the SME did not say it
    quellen: list[Quelle] = []    # reuse agents/schema.py::Quelle

def load_vorlagen() -> dict[str, dict]:
    """content/vorlagen.json as bundled in agents/data/vorlagen.json."""

def validate_blatt(blatt: Methodenblatt, vorlage: dict) -> Methodenblatt:
    """Drops fields/columns/groups/edges the template does not know; raises if nothing is left."""

def matrix_quadrant(punkt: MatrixPunkt, vorlage: dict) -> str:
    """Quadrant name from x/y and vorlage['schwelle'] (default 3): code decides, not the model."""
```

`agents/schema.py::PythiaAntwort` gets
`methodenblaetter: dict[str, Methodenblatt] = Field(default_factory=dict)` (key = schritt_id).

## Template config (`content/vorlagen.json`, copied to `agents/data/vorlagen.json`, test keeps them equal)

One entry per step. Keys by type:

| key | for | meaning |
|---|---|---|
| `typ` | all | matrix, raster, tabelle, graph, abfolge, workshop |
| `titel`, `quelle` | all | from ontology/pythia.json, e.g. «Portfolio-Matrix», «Methodenkatalog S. 8» |
| `gruppe` | all but workshop | sheet agent: unternehmen, prozess, aufgabe, run |
| `anweisung` | all but workshop | one paragraph for the model: what to fill, from which input |
| `achsen` {x, y, groesse} | matrix | axis labels |
| `quadranten` {oben_rechts, oben_links, unten_rechts, unten_links} | matrix | names |
| `felder` | raster | fixed field titles in display order |
| `spalten` | tabelle | column titles |
| `gruppen` | graph | node groups (become clusters) |
| `spalten` | abfolge | lanes |

Steps and types (simplified variant; «workshop» = shown, not generated):

| Step | Template | Type | Group |
|---|---|---|---|
| 1.1.1 | Business Model Canvas (9 fields) | raster | unternehmen |
| 1.1.2 | Portfolio-Matrix: x Marktanteil, y Marktwachstum, size KI-Potenzial; Star / Question Mark / Cash Cow / Poor Dog | matrix | unternehmen |
| 1.1.3 | BMM4AI: Influencer → Assessment (O/T/S/W) → Goal → Objective → Strategie | graph | unternehmen |
| 1.1.4 | Capability Map: groups Kern-, Unterstützungs-, Managementfähigkeiten; node label carries Stärke/Schwäche | graph | unternehmen |
| 1.1.5 | KI-Anwendungsoptionen: Option, Capability, Nutzen, Potenzial | tabelle | unternehmen |
| 1.1.6 | existing roadmap matrix (`results.py::priority_matrix`), no new data | — | — |
| 1.2.1 | Wissensaufgaben: Prozess, Aufgabe, benötigtes Wissen, Rolle | tabelle | prozess |
| 1.2.2 | BSC KI-Potenziale: Finanzen, Kunden, Prozesse, Lernen & Entwicklung | raster | prozess |
| 1.2.3 | BSC Ziele & KPIs: Perspektive, Ziel, KPI, Zielwert | tabelle | prozess |
| 1.2.4 | Kommunikationsblatt KI-Strategie (fields as in `app/pdf_export.py::strategy_sections`) | raster | prozess |
| 1.3.1.1 | IT-Landschaft: groups Systeme, Datenquellen, Partner | graph | aufgabe |
| 1.3.1.3 | Persona: Rolle, Ziele, Aufgaben, Pain Points, Erwartungen an KI | raster | aufgabe |
| 1.3.2.1 | Prozess (Ist): lanes = roles | abfolge | aufgabe |
| 1.3.2.2 | Problem Statement: «[User] needs [Need], because [Reason]» | raster | aufgabe |
| 1.3.2.3 | Bestehende Lösungen (Make or Buy): Lösung, Anbieter-Typ, passt weil, Grenze | tabelle | aufgabe |
| 1.3.3.6 | Kommunikationsblatt KI-Ideen (fields as in `pdf_export.py::idea_sections`) | raster | aufgabe |
| 1.3.4.2 | Systemkontext (C4 Level 1): groups Person, KI-System, externe Systeme | graph | aufgabe |
| 1.3.4.3 | User Storymap: lanes = Mensch / KI | abfolge | aufgabe |
| 3.1 | Rahmenwerk operative Steuerung: Organisation, Technik, Recht | raster | run |
| 1.3.1.2, 1.3.1.4, 1.3.3.1–1.3.3.5, 1.3.4.1, 1.3.4.4, 1.3.5.1, 2.1–2.3 | — | workshop | — |

## Runtime (`agents/pythia.py`, `agents/prompts/methodenblatt.md`)

```python
class BlattGruppeOut(BaseModel):
    blaetter: list[Methodenblatt]

def sheet_task(gruppe: str, vorlagen: dict, profil: str, kontext: str) -> str:
    """Prompt body: only this group's templates (as JSON), profile, and the extra context."""

class Pipeline:
    def _methodenblaetter(self, profil: str, rec: RecommendationOut, bc: BusinessCaseOut) -> dict[str, Methodenblatt]:
        """Four groups in parallel (ThreadPoolExecutor, fast model). Each result goes through
        validate_blatt; a failing group is logged and skipped. Token counter guarded by a lock."""
```

Runs in parallel with `summary` (both need only profile, roadmap, business case), so the extra wall time
is one Haiku call. `invoke` without new payload keys behaves as today.

## App

- `app/methodenblatt.py`:
  ```python
  def render_blatt(schritt_id: str, antwort: dict) -> None:
      """Draws one sheet; workshop steps show the roles from ontology; missing sheet shows «nicht erstellt»."""
  def matrix_figure(blatt: dict, vorlage: dict) -> go.Figure
  def raster_html(blatt: dict, vorlage: dict) -> str
  def tabelle_html(blatt: dict, vorlage: dict) -> str
  def graph_dot(blatt: dict, vorlage: dict) -> str        # st.graphviz_chart
  def abfolge_html(blatt: dict, vorlage: dict) -> str
  ```
  Jessey's Fahrplan (M53) calls `render_blatt(schritt_id, antwort)` when a step is selected.
- `app/results.py`: new tab «Bericht» = all sheets in Fahrplan order (vorgaenger/nachfolger), each with
  step ID, title, source page, «erstellt von: <Pythia-Agent>», Annahmen.
- `app/pdf_export.py`: one page per raster/tabelle sheet; matrix/graph/abfolge as table form
  (ponytail: no chart images in the PDF, needs kaleido; add if the poster needs them).
- `app/mock_output.json`: `methodenblaetter` for GA Weissenstein, every value from the existing mock or
  the R1 test case; anything else listed in `annahmen`.
- `app/theme/tokens.py`: `PORTFOLIO_STYLES` (4 Swatch, icons flying-rocket, question-mark, grow-money, block),
  `GRAPH_GROUP_COLORS` from FHNW palettes.

## Acceptance criteria

- [ ] `content/vorlagen.json` has every step of ontology/pythia.json, each with a valid `typ`; test.
- [ ] `agents/data/vorlagen.json` equals `content/vorlagen.json`; test.
- [ ] `validate_blatt` drops unknown fields/groups/edges; `matrix_quadrant` correct at the threshold; tests offline.
- [ ] Old mock (no `methodenblaetter`) still validates against `PythiaOutput`; test.
- [ ] Demo mode: tab «Bericht» shows all generated sheets for GAW incl. the Portfolio-Matrix; AppTest.
- [ ] Every template colour from tokens and WCAG AA; test.
- [ ] PDF contains one page per raster/tabelle sheet; test.
- [ ] Live: one GAW run on Bedrock (`agents/test_local.py --live`), latency before/after in the PR.
- [ ] `python -m pytest tools eval app -q` and `ruff check tools eval app` green.

## Work split (parallel, one worktree each, one PR)

| Agent | Files | Depends on |
|---|---|---|
| A · contract | `agents/methodenblatt.py`, `agents/schema.py`, `content/vorlagen.json`, copy, tests | — (first, ~20 min) |
| B · runtime | `agents/pythia.py`, `agents/prompts/methodenblatt.md` | A |
| C · app | `app/methodenblatt.py`, `app/results.py`, `app/theme/tokens.py`, tests | A |
| D · demo + PDF | `app/mock_output.json`, `app/pdf_export.py`, tests | A |

Redeploy: Tim, after M44 (eval) — same rule as M54.

## Out of scope

Role agents, voice, chart images in the PDF, editing a sheet in the UI.
