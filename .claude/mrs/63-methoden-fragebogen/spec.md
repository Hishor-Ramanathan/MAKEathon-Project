# #63 Methoden-Fragebogen

The SME answers the inputs of the KI-4-KMU Methodenkatalog (field «Input» of each onepager) one at a
time, in Fahrplan order, and hands the answers to Pythia as the first chat message.

## Data

`content/methodenkatalog_inputs.json`: 32 Methodenschritte, 125 inputs (114 distinct). One question
per distinct input, asked at the first step that needs it; a repeat in a later step shares the answer.

Simplified variant leaves out the steps that are in-depth only: `nur_vertieft` in the inputs file plus
the steps whose simplified role list is empty in `ontology/pythia.json` (same rule as tab «Fahrplan &
Rollen», `fahrplan.py::Step.in_variant`). Result: 1.3.1.4, 1.3.4.3, 1.3.4.4.

## Shape (`app/fragebogen.py`)

```python
@dataclass(frozen=True)
class MethodStep:
    """One Methodenschritt of the catalogue with the inputs its onepager lists."""
    schritt_id: str; titel: str; phase: str; ebene: str; design_thinking: str
    vorbedingung: str; inputs: tuple[str, ...]; nur_vertieft: bool
    @property
    def group(self) -> str: """Fahrplan group: the level in Design, else the phase (Build, Run)."""

@dataclass(frozen=True)
class InputQuestion:
    """One distinct input; `key` is shared by every step that lists the same input."""
    key: str; text: str; step: MethodStep

def load_method_steps(path: Path = INPUTS_PATH) -> list[MethodStep]: """Raises ValueError naming the broken step."""
def in_depth_only_ids(steps: list[MethodStep]) -> set[str]: """nur_vertieft plus the Fahrplan's in-depth-only steps."""
def questions_for(steps, variant, in_depth_only) -> list[InputQuestion]: """Flatten, drop repeats and steps outside the variant."""
def steckbrief(questions, answers, variant) -> str: """Answered inputs grouped by step, as prompt text for Pythia."""
def render_fragebogen_page() -> None: """Wizard page, or the summary once every question was shown."""
```

Session (`app/session.py`): page `FRAGEBOGEN`; `fragebogen_index` (position; `len(questions)` =
summary), `fragebogen_answers` (key -> text), `fragebogen_variant`.

## Decisions

- **Empty = skipped.** «Weiter» is never disabled; an empty or whitespace answer is removed, so the
  summary and the Steckbrief list only what the SME knows. Rejected: required fields (the brief says the
  SME may not know everything; blocking would end the survey).
- **Answers travel as prompt text.** The runtime contract (`docs/schnittstellen.md`) has no field for
  them and `agents/` is not ours; the conversation already sends the first message as Steckbrief.
  Rejected: a new payload field (needs a runtime change before the freeze).
- **Roadmap as two rows of pills** (Fahrplan groups, steps of the shown group), clickable (follow-up 1);
  one CSS rule in `fhnw.css` keeps the selected pill dark text on yellow. Rejected: a drawn metro map
  (visual polish after the freeze).

## Follow-ups (asked by Jessey on 25.10., done in the same PR)

1. **Jump back.** Pills for the Fahrplan groups and the steps of the shown group (`st.pills`) save the
   shown answer and jump to the first question there; an expander lists the step's answers with
   «Bearbeiten». Rejected: `st.button` per step (15 columns on Aufgabenebene, unusable on mobile).
2. **Progress in a database** (`app/answer_store.py`). Item `{fall_id, updated_at, progress}` in DynamoDB
   `pythia-fragebogen` (on-demand, created by `app/deploy_aws.py`, instance role gets GetItem/PutItem on
   this table only); locally a JSON file per Fall in `app/.fragebogen/` (git- and docker-ignored). The
   Fall ID is a random 32-hex token in the URL (`?fall=`), validated before any store call; no personal
   data in the URL. Saved after every move and variant switch. A failing store logs and keeps the
   answers in the session; the page says so. The table name is an `ENV` in `app/Dockerfile`, not in the
   boot script, so the deploy still reboots the instance instead of replacing it.
   Rejected: the table `pythia-sessions` of #36 (not created yet, owned by the runtime, keyed by
   session_id which changes on every reload).

## Redesign after Jessey's review (25.10., 13:00)

- **Start page: two entries.** «Quick-Check starten» (12 maturity questions) and «Vertiefte Variante
  starten» (this Fragebogen, all 32 steps). The variant switch and the GAW start button are gone.
- **Metro map as overview** (`app/metro_map.py`), shaped like the catalogue's Fahrplan overview: snake rows,
  a hub per level and design-thinking phase, a station per step. Lines in FHNW colours
  (`tokens.METRO_LINES`), yellow only for the station last worked on; answered stations are filled.
  A click on a station or hub opens its first own question (`fragebogen.py::first_question_of`).
  The click comes back through `st.components.v2` (Streamlit 1.66), so no page reload and no lost state.
  Rejected: SVG links with `?schritt=` (full reload, live switch resets) and the pills of follow-up 1
  (did not show the Fahrplan).
- **Demo button in both modes.** Quick-Check: the R1 answers of GAW, then the last dimension, so
  «Auswertung starten» still yields the Sollwert 2,2. Vertiefte Variante: `content/fragebogen_demo_gaw.json`,
  only facts from the GAW Steckbrief (`demo_case.py`, `eval/testcases.csv` R1); every other input stays
  empty. Rejected: invented answers for all 114 inputs.
- The simplified-variant branch on the right of the catalogue's overview is left out: the Quick-Check is
  the short path now.

## Pflichtfragen and reset (25.10., Jessey's review of PR #74)

- **Pflicht only for what every company has** (`content/fragebogen_pflicht.json`, one reason per input):
  Unternehmensinformationen, Informationen zum aktuellen KI-Einsatz («bisher keiner» counts),
  Bestehende Herausforderungen und Ziele, Übersicht bestehender Produkte und Services, Übersicht
  bestehender Prozesse, Bestehende Systemlandschaft. Rejected as Pflicht: strategy/vision (many SMEs have
  none written down), market data, budget, and every input that is the output of an earlier method step.
- A Pflicht question shows «(Pflicht)», «Überspringen» is disabled, «Weiter» with an empty field keeps the
  question and shows a hint. «Zurück» and «Zur Karte» stay open, so the map remains free to navigate; the
  summary lists the missing Pflicht answers and «An Pythia übergeben» waits for them. Rejected: a disabled
  «Weiter» (a text area only commits on blur, so the button would stay grey while the user types).
- **«Von vorne beginnen»** on the map opens an `st.dialog` («Alle Angaben löschen?») with «Abbrechen» and
  «Ja, alles löschen»; only the confirmation empties the answers, in the session and in the store.
  The FHNW button rules in `fhnw.css` also name `[role="dialog"]`, because the dialog renders outside `.stApp`.

## Question sentences (#78)

- Every input reads as a short question with «Sie», at most 80 characters (`content/fragebogen_fragen.json`,
  key = catalogue input name). The label shows the question, the help names the catalogue input; summary and
  step lists show «Frage → Antwort». Loading fails when an input has no sentence or a sentence no input.
- The Steckbrief for Pythia keeps the catalogue names: the agents and the ontology speak the catalogue's
  terms. Rejected: renaming the inputs in `methodenkatalog_inputs.json` (that file mirrors the catalogue).
