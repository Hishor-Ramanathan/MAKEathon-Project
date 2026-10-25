"""Session state of one user: page shown, Quick-Check answers, chat and the latest Pythia answer."""
import streamlit as st

from backend import mock_by_default, new_session_id

START, QUICKCHECK, CONVERSATION, FRAGEBOGEN = "start", "quickcheck", "conversation", "fragebogen"


def init_session() -> None:
    defaults = {
        "page": START,
        "session_id": new_session_id(),
        "live_runtime": not mock_by_default(),  # the header switch; False = demo mode (mock)
        "quickcheck_step": 0,
        "answers": {},  # question id -> 1, 3 or 5
        "messages": [],  # [{"role": "user" | "assistant", "content": str}]
        "pending_prompt": None,  # a message to send without typing, e.g. the demo Steckbrief
        "dictation_draft": None,  # transcribed dictation waiting for the user's check (issue #50)
        "result": None,  # backend.PythiaResult of the latest call
        "fragebogen_view": "karte",  # fragebogen.MAP, QUESTION or SUMMARY
        "fragebogen_index": 0,  # position of the shown (or last shown) question in the Methoden-Fragebogen
        "fragebogen_answers": {},  # fragebogen.InputQuestion.key -> text; skipped inputs are absent
        "fragebogen_missing": None,  # key of the Pflicht question just left empty with «Weiter»
        "fragebogen_fall_id": None,  # answer_store key, also in the URL as ?fall=
        "fragebogen_fall_checked": False,  # the ?fall= link was looked up once in this session
        "fragebogen_saved": True,  # False after a failed save; the page says the answers live in the session only
        "account": None,  # auth.Account of the signed-in company; the Fragebogen needs it when login is on
    }
    for key, value in defaults.items():
        st.session_state.setdefault(key, value)


def go_to(page: str) -> None:
    st.session_state.page = page
