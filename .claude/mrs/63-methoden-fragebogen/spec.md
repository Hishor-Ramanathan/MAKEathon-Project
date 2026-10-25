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
- **Progress reuses `style.step_segments`** twice (Fahrplan groups, steps of the current group): no new
  colours or CSS. Rejected: a drawn metro map (visual polish after the freeze).

## Follow-ups (asked by Jessey on 25.10.)

1. Click a step on the roadmap to jump back and edit its answers.
2. Save the answers in a database so progress survives a reload.
