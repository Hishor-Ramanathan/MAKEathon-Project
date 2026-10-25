"""Pythia – KI-Adoptions-Copilot für KMU. Start: cd app && streamlit run app.py"""
import logging
from html import escape
from pathlib import Path

import streamlit as st
from dotenv import load_dotenv

import style
from conversation import render_conversation_page
from demo_case import QUICKCHECK_ANSWERS, STECKBRIEF
from fragebogen import render_fragebogen_page, restore_fall
from quickcheck import (
    Question,
    answers_from_payload,
    dimensions_in_order,
    load_questions,
    render_quickcheck_page,
)
from session import CONVERSATION, FRAGEBOGEN, QUICKCHECK, go_to, init_session

APP_DIR = Path(__file__).resolve().parent
load_dotenv(APP_DIR / ".env")
logging.basicConfig(level=logging.INFO)

PAGE_ICON = APP_DIR / "static" / "img" / "avatar-pythia.svg"
DEMO_NOTICE = ("**Demo-Modus (Mock):** Pythia ruft die Runtime nicht auf und zeigt die Beispielantwort "
               "GA Weissenstein. Für eine echte Analyse «Live-Runtime» einschalten.")
SWITCH_HELP = ("Ein: echte Analyse über die Runtime pythia_agent, rund 4 Minuten. "
               "Aus: Demo-Modus mit der Beispielantwort GA Weissenstein, ohne AWS.")
LEAD = ("Pythia zeigt, wo Ihr KMU bei KI steht und welcher Schritt sich als Nächstes lohnt: mit Reifegrad, "
        "Roadmap, Business Case und Quellen aus der KI-4-KMU-Methode der FHNW.")
BENEFITS = ("Ohne Login", "Ergebnis ohne Datenformular", "12 Fragen in 6 Dimensionen")
HOW_IT_WORKS = (
    ("clipboard-checklist", "Quick-Check",
     "12 kurze Fragen zu Strategie, Daten, Prozessen, Technologie, Skills und Governance."),
    ("building-simple", "Gespräch",
     "Sie beschreiben Ihren Betrieb im Chat. Pythia fragt nach, wo Angaben fehlen."),
    ("route", "Ergebnis",
     "Reifegrad, Roadmap mit Quick Wins zuerst, Business Case und Entscheid, als PDF zum Mitnehmen."),
)


def main() -> None:
    st.set_page_config(page_title="Pythia – KI-Adoptions-Copilot für KMU", page_icon=str(PAGE_ICON), layout="wide")
    style.inject_css()
    init_session()
    restore_fall()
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
    elif page == FRAGEBOGEN:
        render_fragebogen_page()
    else:
        render_start_page(questions)
    style.footer()


def render_app_header() -> None:
    """Tools header with the mode switch; demo mode is announced on every page, so nobody takes the mock for a run."""
    style.header()
    with st.container(key="tools"):
        st.toggle("Live-Runtime", key="live_runtime", help=SWITCH_HELP)
    if not st.session_state.live_runtime:
        st.info(DEMO_NOTICE)


def render_start_page(questions: list[Question]) -> None:
    st.markdown(style.eyebrow("KI-Adoption für KMU"), unsafe_allow_html=True)
    st.title("Ihr Navi für die KI-Einführung", anchor=False)
    badges = "".join(style.badge(benefit, "check") for benefit in BENEFITS)
    st.markdown(f'<p class="fhnw-lead">{escape(LEAD)}</p><div class="fhnw-badges">{badges}</div>',
                unsafe_allow_html=True)
    render_entry_paths(questions)
    st.caption("Quick-Check ohne Login, kein Formular vor dem Ergebnis. Für den Methoden-Fragebogen melden Sie "
               "Ihre Firma an, damit Ihre Angaben gespeichert bleiben.")
    st.markdown(style.eyebrow("So geht's") + _steps_grid() + style.eyebrow("Sechs Dimensionen")
                + _dimensions_grid(questions), unsafe_allow_html=True)


def render_entry_paths(questions: list[Question]) -> None:
    """The ways into a consultation; voice input or a document upload would join here later (prompt 3.2)."""
    start_column, survey_column, demo_column, _ = st.columns([1.1, 1.4, 1.4, 0.6])
    start_column.button("Quick-Check starten", type="primary", on_click=go_to, args=(QUICKCHECK,), width="stretch")
    survey_column.button("Methoden-Fragebogen starten", on_click=go_to, args=(FRAGEBOGEN,), width="stretch")
    demo_column.button("Beispiel GA Weissenstein laden", on_click=_load_demo_case, args=(questions,), width="stretch")


def _steps_grid() -> str:
    cards = "".join(
        f'<article class="fhnw-card">{style.icon(icon_name)}<p class="fhnw-card__meta">Schritt {number}</p>'
        f'<p class="fhnw-card__title">{escape(title)}</p><p class="fhnw-card__text">{escape(text)}</p></article>'
        for number, (icon_name, title, text) in enumerate(HOW_IT_WORKS, 1))
    return f'<div class="fhnw-steps-grid">{cards}</div>'


def _dimensions_grid(questions: list[Question]) -> str:
    """Each dimension with its first Quick-Check question, so the start page shows what is asked."""
    first_question = {}
    for question in questions:
        first_question.setdefault(question.dimension, question.frage)
    cards = "".join(
        f'<article class="fhnw-card"><p class="fhnw-card__title">{escape(dimension)}</p>'
        f'<p class="fhnw-card__text">Zum Beispiel: «{escape(first_question[dimension])}»</p></article>'
        for dimension in dimensions_in_order(questions))
    return f'<div class="fhnw-grid">{cards}</div>'


def _load_demo_case(questions: list[Question]) -> None:
    """Fills the Quick-Check with GAW's answers and puts the Steckbrief into the chat; the conversation page
    sends both right away."""
    st.session_state.answers = answers_from_payload(questions, QUICKCHECK_ANSWERS)
    st.session_state.messages = []
    st.session_state.result = None
    st.session_state.pending_prompt = STECKBRIEF
    go_to(CONVERSATION)


main()
