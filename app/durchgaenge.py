"""Durchgänge: every run of the Quick-Check or the Vertiefte Variante of a signed-in company, kept so a check
repeated months later still shows the old results. Shown in the left column; stored with answer_store in the
Fragebogen table: one index item per account (the list) and one item per run (chat and full result), so
GetItem and PutItem stay enough."""
import hashlib
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from statistics import mean
from zoneinfo import ZoneInfo

import streamlit as st

from answer_store import load_progress, new_fall_id, save_progress
from auth import Account, cognito_auth
from backend import PythiaResult
from fragebogen import save_shown_answer
from session import CONVERSATION, LOGIN, go_to, sign_out

LOCAL_TIME = ZoneInfo("Europe/Zurich")
EMPTY_NOTE = "Noch keine Durchgänge. Ihr erster Check erscheint hier, sobald Pythia geantwortet hat."
SIGN_IN_NOTE = "Melden Sie Ihre Firma an, damit Pythia Ihre Durchgänge speichert und Sie später darauf zugreifen."
UNSAVED_NOTE = "Dieser Durchgang konnte nicht gespeichert werden. Das Ergebnis bleibt in diesem Fenster."


@dataclass(frozen=True)
class Durchgang:
    """One run in the list of an account; its chat and full result live in the run's own item."""
    id: str
    art: str  # session.QUICKCHECK_RUN or session.IN_DEPTH_RUN
    zeitpunkt: str  # ISO 8601 in UTC, when Pythia first answered
    reifegrad: str  # "2,2 von 5", empty without a Reifegrad
    entscheid: str  # Go, Iterate, No-Go or empty
    demo: bool

    @property
    def when(self) -> str:
        """"25.10.2026, 14:05" in Swiss local time."""
        return datetime.fromisoformat(self.zeitpunkt).astimezone(LOCAL_TIME).strftime("%d.%m.%Y, %H:%M")

    @property
    def summary(self) -> str:
        parts = [f"Reifegrad {self.reifegrad}" if self.reifegrad else "", self.entscheid, "Demo" if self.demo else ""]
        return " · ".join(part for part in parts if part)


def index_key(account: Account) -> str:
    """32 hex characters like a Fall ID, derived from the account, so the list needs no lookup of its own."""
    return hashlib.sha256(f"durchgaenge:{account.fall_id}".encode()).hexdigest()[:32]


def list_runs(account: Account) -> list[Durchgang]:
    """Newest first; an unreadable store shows no runs instead of failing the page."""
    index = load_progress(index_key(account)) or {}
    runs = [Durchgang(**item) for item in index.get("durchgaenge", [])]
    return sorted(runs, key=lambda run: run.zeitpunkt, reverse=True)


def run_entry(run_id: str, art: str, antwort: dict, demo: bool, zeitpunkt: str) -> Durchgang:
    """The list entry for a result: the average Reifegrad as the tile «Reifegrad Ø» shows it, and the decision."""
    reifegrad = antwort.get("reifegrad") or {}
    average = f"{mean(value['score'] for value in reifegrad.values()):.1f}".replace(".", ",") if reifegrad else ""
    return Durchgang(run_id, art, zeitpunkt, f"{average} von 5" if average else "",
                     str((antwort.get("business_case") or {}).get("entscheid", "")), demo)


def save_result(account: Account, messages: list[dict], result: PythiaResult) -> bool:
    """Saves Pythia's answer as the current run: a new run gets a list entry, a follow-up updates its run.
    A failed live call (the demo answer as fallback) is no run. False when the store failed."""
    if result.error:
        return True
    state = st.session_state
    runs = {run.id: run for run in list_runs(account)}
    if state.current_run_id not in runs:
        state.current_run_id = new_fall_id()
        runs[state.current_run_id] = run_entry(state.current_run_id, state.run_art, result.antwort, result.is_demo,
                                               datetime.now(UTC).isoformat(timespec="seconds"))
    else:
        old = runs[state.current_run_id]
        runs[old.id] = run_entry(old.id, old.art, result.antwort, result.is_demo, old.zeitpunkt)
    run = runs[state.current_run_id]
    saved_run = save_progress(run.id, {"art": run.art, "messages": messages, "answers": state.answers,
                                       "antwort": result.antwort, "demo": result.is_demo}, account.owner)
    saved_index = save_progress(index_key(account), {"durchgaenge": [asdict(item) for item in runs.values()]},
                                account.owner)
    return saved_run and saved_index


def render_sidebar() -> None:
    """The left column on Quick-Check, Vertiefte Variante and conversation; nothing without Cognito (local)."""
    account = st.session_state.account
    if account is None and cognito_auth() is None:
        return
    with st.sidebar:
        st.subheader("Ihre Durchgänge", anchor=False)
        if account is None:
            st.caption(SIGN_IN_NOTE)
            st.button("Anmelden", type="primary", on_click=_sign_in, width="stretch")
            return
        st.caption(f"Angemeldet: {account.company} · {account.email}")
        st.button("Abmelden", on_click=_sign_out, width="stretch")
        if not st.session_state.run_saved:
            st.warning(UNSAVED_NOTE)
        runs = list_runs(account)
        if not runs:
            st.caption(EMPTY_NOTE)
        for run in runs:
            with st.container(border=True):
                st.markdown(f"**{run.art}**  \n{run.when}")
                if run.summary:
                    st.caption(run.summary)
                is_open = run.id == st.session_state.current_run_id and st.session_state.page == CONVERSATION
                st.button("Geöffnet" if is_open else "Öffnen", key=f"durchgang_{run.id}", disabled=is_open,
                          on_click=_open, args=(run.id,), width="stretch")


def _open(run_id: str) -> None:
    """Shows an earlier run in the conversation with its Quick-Check answers, so a follow-up question goes to
    Pythia as in that run and updates it."""
    item = load_progress(run_id)
    if item is None:
        st.session_state.run_saved = False
        return
    st.session_state.messages = list(item.get("messages", []))
    st.session_state.answers = {str(key): int(value) for key, value in item.get("answers", {}).items()}
    st.session_state.result = PythiaResult(item.get("antwort", {}), is_demo=bool(item.get("demo")))
    st.session_state.current_run_id = run_id
    st.session_state.run_art = item.get("art", "")
    st.session_state.pending_prompt = None
    go_to(CONVERSATION)


def _sign_out() -> None:
    save_shown_answer()
    sign_out()


def _sign_in() -> None:
    st.session_state.login_return = st.session_state.page
    go_to(LOGIN)
