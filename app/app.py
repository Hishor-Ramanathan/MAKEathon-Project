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

DEMO_NOTICE = ("**Demo-Modus (Mock):** Pythia ruft die Runtime nicht auf und zeigt die Beispielantwort "
               "GA Weissenstein. Für eine echte Analyse «Live-Runtime» einschalten.")
SWITCH_HELP = ("Ein: echte Analyse über die Runtime pythia_agent, rund 2 Minuten. "
               "Aus: Demo-Modus mit der Beispielantwort GA Weissenstein, ohne AWS.")


def main() -> None:
    st.set_page_config(page_title="Pythia – KI-Adoptions-Copilot für KMU", layout="wide")
    style.inject_css()
    init_session()
    render_app_header()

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


def render_app_header() -> None:
    """Title and the mode switch; demo mode is announced on every page, so nobody takes the mock for a run."""
    title_column, switch_column = st.columns([3, 1], vertical_alignment="center")
    with title_column:
        style.header()
    switch_column.toggle("Live-Runtime", key="live_runtime", help=SWITCH_HELP)
    if not st.session_state.live_runtime:
        st.info(DEMO_NOTICE)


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
