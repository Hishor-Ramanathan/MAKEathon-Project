# #75 Durchgänge of a signed-in company

A signed-in company keeps every run of the Quick-Check and the Vertiefte Variante and reopens it from a left
column, so a check repeated months later does not lose the old results.

## Shape (`app/durchgaenge.py`)

```python
@dataclass(frozen=True)
class Durchgang:
    """One run in the list of an account; its chat and full result live in the run's own item."""
    id: str; art: str; zeitpunkt: str; reifegrad: str; entscheid: str; demo: bool
    when -> "25.10.2026, 14:05" (Europe/Zurich); summary -> "Reifegrad 2,2 von 5 · Go · Demo"

def index_key(account) -> str: """32 hex derived from the account: the key of its list."""
def list_runs(account) -> list[Durchgang]: """Newest first."""
def run_entry(run_id, art, antwort, demo, zeitpunkt) -> Durchgang: """Reifegrad Ø and Entscheid of a result."""
def save_result(account, messages, result) -> bool: """New run or update of the open one; no run for a failed call."""
def render_sidebar() -> None: """Left column on Quick-Check, Vertiefte Variante and conversation."""
```

`session.start_run(art)` marks where a run begins (Quick-Check «Auswertung starten», Fragebogen «An Pythia
übergeben»); `conversation.py` calls `save_result` after each answer when an account is signed in.

## Decisions

- **Same table, two kinds of items.** One index item per account (key derived from the Cognito `sub`) and one
  item per run (chat, full result, up to ~80 KB), all through `answer_store.py`. Rejected: a new table with a
  sort key (new IAM rights and deploy step before the pitch); runs inside the progress item (the Fragebogen
  overwrites that item on every move, and 400 KB would fill after a few team results).
- **A run is a Pythia answer, not a filled form.** Saved when the first answer arrives, updated by follow-ups,
  so the list shows results. Rejected: saving half-filled Fragebogen states (the Fragebogen already keeps its
  progress per account).
- **Failed live calls are not saved** (the demo fallback is no result of this company); demo-mode results are,
  marked «Demo».
- **Account line and «Abmelden» move to the left column** for all three pages; Hishor's line on the Fragebogen
  page would repeat it. Signing out also clears the open result and chat.
- **Quick-Check stays without login**; the column offers «Anmelden» and returns to the page it came from.
