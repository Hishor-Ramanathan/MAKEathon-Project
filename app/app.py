"""Pythia – KI-Adoptions-Copilot für KMU. Start: cd app && streamlit run app.py"""
import logging
from pathlib import Path

import streamlit as st
from dotenv import load_dotenv

import style
from conversation import render_conversation_page
from demo_case import STECKBRIEF
from quickcheck import load_questions, render_quickcheck_page
from session import CONVERSATION, QUICKCHECK, go_to, init_session

load_dotenv(Path(__file__).resolve().parent / ".env")
logging.basicConfig(level=logging.INFO)


def main() -> None:
    st.set_page_config(page_title="Pythia – KI-Adoptions-Copilot für KMU", layout="wide")
    style.inject_css()
    style.header()
    init_session()

    try:
        questions = load_questions()
    except (OSError, ValueError) as error:
        st.error(f"Die Quick-Check-Fragen konnten nicht geladen werden: {error}")
        return

    page = st.session_state.page
    if page == QUICKCHECK:
        render_quickcheck_page(questions)
    elif page == CONVERSATION:
        render_conversation_page(questions)
    else:
        render_start_page()


def render_start_page() -> None:
    st.title("Wo steht Ihr KMU mit KI?")
    st.markdown(
        "Pythia schätzt in wenigen Minuten den KI-Reifegrad Ihres Unternehmens in sechs Dimensionen ein: "
        "Strategie, Daten, Prozesse, Technologie, Skills und Governance. Danach empfiehlt Pythia konkrete "
        "nächste Schritte mit Business Case, Kennzahlen und Risiken, gestützt auf die KI-4-KMU-Methode der FHNW."
    )
    st.markdown("**So geht's:** 12 kurze Fragen im Quick-Check, dann beschreiben Sie Ihr Unternehmen im Chat.")
    start_column, demo_column, _ = st.columns([1, 1, 2])
    start_column.button("Check starten", type="primary", on_click=go_to, args=(QUICKCHECK,), width="stretch")
    demo_column.button("Beispiel GA Weissenstein laden", on_click=_load_demo_case, width="stretch")


def _load_demo_case() -> None:
    """Puts the demo Steckbrief into the chat; the conversation page sends it right away."""
    st.session_state.messages = []
    st.session_state.result = None
    st.session_state.pending_prompt = STECKBRIEF
    go_to(CONVERSATION)


main()
