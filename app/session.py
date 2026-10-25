"""Session state of one user: page shown, Quick-Check answers, chat and the latest Pythia answer."""
import streamlit as st

from backend import mock_by_default, new_session_id

START, QUICKCHECK, CONVERSATION = "start", "quickcheck", "conversation"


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
    }
    for key, value in defaults.items():
        st.session_state.setdefault(key, value)


def go_to(page: str) -> None:
    st.session_state.page = page
