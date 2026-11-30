"""Session state of one user: page shown, Quick-Check answers, chat and the latest Pythia answer."""
import streamlit as st

from backend import mock_by_default, new_session_id

START, QUICKCHECK, CONVERSATION, FRAGEBOGEN, LOGIN = "start", "quickcheck", "conversation", "fragebogen", "login"
LEVEL, METHOD = "unternehmensebene", "methode"  # explainer pages in the navbar
QUICKCHECK_RUN, IN_DEPTH_RUN = "Quick-Check", "Vertiefte Variante"  # the two kinds of Durchgang
KEPT_ON_SIGN_OUT = ("live_runtime", "fragebogen_fall_checked")  # device settings, not company data


def init_session() -> None:
    for key, value in _defaults().items():
        st.session_state.setdefault(key, value)


def _defaults() -> dict:
    return {
        "page": START,
        "session_id": new_session_id(),
        "live_runtime": not mock_by_default(),  # the header switch; False = demo mode (mock)
        "answers": {},  # question id -> 1, 3 or 5
        "messages": [],  # [{"role": "user" | "assistant", "content": str}]
        "pending_prompt": None,  # a message to send without typing, e.g. the demo Steckbrief
        "dictation_draft": None,  # transcribed dictation waiting for the user's check (issue #50)
        "result": None,  # backend.PythiaResult of the latest call
        "fragebogen_view": "kern",  # fragebogen.CORE, QUESTION or SUMMARY
        "fragebogen_index": 0,  # position of the shown (or last shown) question in the Methoden-Fragebogen
        "fragebogen_answers": {},  # fragebogen.InputQuestion.key -> text; skipped inputs are absent
        "fragebogen_missing": None,  # key of the Pflicht question just left empty with «Weiter»
        "fragebogen_fall_id": None,  # answer_store key, also in the URL as ?fall=
        "fragebogen_fall_checked": False,  # the ?fall= link was looked up once in this session
        "fragebogen_saved": True,  # False after a failed save; the page says the answers live in the session only
        "account": None,  # auth.Account of the signed-in company; the Fragebogen needs it when login is on
        "login_return": START,  # page to go back to after signing in from the left column
        "current_run_id": None,  # durchgaenge.Durchgang.id of the run shown in the conversation; None = a new run
        "run_art": QUICKCHECK_RUN,  # kind of the current run, set where it starts
        "run_saved": True,  # False after a failed save of a run; the left column says so
    }


def go_to(page: str) -> None:
    st.session_state.page = page


def start_run(art: str) -> None:
    """A new Durchgang begins: Pythia's next answer is saved as a new entry, not over the open one."""
    st.session_state.current_run_id = None
    st.session_state.run_art = art


def sign_out() -> None:
    """Back to a fresh session: drops the account and everything it entered or saw (answers, chat, result, agent
    session), so the next company on this device sees none of it."""
    for key in _defaults():
        if key not in KEPT_ON_SIGN_OUT:
            del st.session_state[key]
    init_session()
