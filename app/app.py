"""Pythia – KI-Berater für KMU. Start: cd app && streamlit run app.py"""
import logging
from html import escape
from pathlib import Path

import streamlit as st
from dotenv import load_dotenv

import style
from auth import cognito_auth, render_login_page
from conversation import render_conversation_page, show_demo_result
from durchgaenge import render_sidebar
from fragebogen import CORE, render_fragebogen_page, restore_fall
from quickcheck import Question, load_questions, render_quickcheck_page
from session import CONVERSATION, FRAGEBOGEN, LOGIN, QUICKCHECK, START, go_to, init_session
from unternehmensebene import render_unternehmensebene
from wissensgraph import render_wissensgraph

APP_DIR = Path(__file__).resolve().parent
load_dotenv(APP_DIR / ".env")
logging.basicConfig(level=logging.INFO)

PAGE_ICON = APP_DIR / "static" / "img" / "avatar-pythia.svg"
LIVE_SWITCH = "Echte KI-Analyse"
DEMO_NOTICE = ("**Beispielmodus:** Sie sehen die fertige Beratung der Beispielfirma GA Weissenstein GmbH. "
               f"Für eine Analyse Ihres eigenen Unternehmens oben «{LIVE_SWITCH}» einschalten.")
SWITCH_HELP = ("Ein: Pythia analysiert Ihre Angaben, das dauert rund 2 Minuten. "
               "Aus: Beispielmodus mit der fertigen Beratung von GA Weissenstein.")
# The same three buttons on every page; «Ergebnis» opens once there is a consultation to show.
NAV = ((START, "Startseite"), (QUICKCHECK, "Quick-Check"), (CONVERSATION, "Ergebnis"))
DEMO_RESULT_LABEL = "Demo-Ergebnis ansehen"
START_TABS = ("Beratung", "Unternehmensebene", "So funktioniert Pythia")
LEAD = ("Pythia arbeitet wie ein Beratungsteam, bevor der Workshop beginnt: Drei KI-Agenten in den Rollen der "
        "FHNW-Methode KI-4-KMU gehen mit Ihnen die Unternehmensebene durch, von Portfolio und Fähigkeiten bis zu den "
        "KI-Anwendungen, in die sich eine Investition lohnt, und den Fragen für den nächsten Workshop.")
BENEFITS = ("Methode KI-4-KMU der FHNW", "3 KI-Agenten im Team", "Zahlen gerechnet, nicht geschätzt")
# One line under each start button, so the two ways in can be told apart before the click.
ENTRY_HINTS = (
    "Schneller Einstieg: 6 Fragen zum Anklicken, ohne Login. Pythia wertet direkt danach aus.",
    "Ausführlicher: 10 Kernfragen in eigenen Worten, auf Wunsch alle Schritte der Unternehmensebene. "
    "Mit Firmenkonto, "
    "damit Ihre Angaben und früheren Durchgänge gespeichert bleiben.",
    "Sofort: die fertige Beratung der Beispielfirma GA Weissenstein, ohne Wartezeit und ohne KI-Aufruf.",
)
HOW_IT_WORKS = (
    ("clipboard-checklist", "Sie beschreiben Ihren Betrieb",
     "Quick-Check oder vertiefte Variante, dann im Chat: wie Sie heute arbeiten und wo der Schuh drückt."),
    ("route", "Das Pythia-Team arbeitet",
     "Drei Agenten bearbeiten die Unternehmensebene des Fahrplans, jede Rolle ihre eigenen Schritte. "
     "Das dauert rund 2 Minuten."),
    ("check", "Sie gehen vorbereitet in den Workshop",
     "Mit Reifegrad, priorisierten KI-Anwendungen und den Fragen für die Prozessebene. Rückfragen im Chat."),
)
DELIVERABLES = (
    ("speedometer", "KI-Reifegrad",
     "Ihre Stufe in sechs Dimensionen, von Strategie bis Governance, und der Blocker, der Sie heute bremst."),
    ("target", "Priorisierte KI-Anwendungen",
     "Aus Portfolio und Fähigkeiten abgeleitet, bewertet nach Auswirkung und Machbarkeit. Quick Wins zuerst."),
    ("route", "Fragen für den nächsten Workshop",
     "Was die Menschen aus dem Prozess klären müssen, bevor sich Ersparnis und ROI ehrlich rechnen lassen."),
    ("textbook", "Bericht nach Fahrplan",
     "Ergebnisblätter zur Unternehmensebene und eine Zusammenfassung als PDF für die Geschäftsleitung."),
)
# The Pythia-Team's job per role on the Unternehmensebene (agents/team/rollen.py).
TEAM_TASKS = {
    "Moderator:in": "Erfasst Situation, Portfolio und Fähigkeiten, belegt jeden Pain Point mit Ihren eigenen Worten "
                    "und fasst für die Geschäftsleitung zusammen.",
    "KI-Expert:in": "Bestimmt den Reifegrad, leitet KI-Anwendungen ab und prüft ihre Machbarkeit.",
    "Manager:in": "Bewertet die Auswirkung jeder Anwendung auf Ihr Geschäft; Rang und Quadrant rechnet ein Tool.",
}
TRUST = (
    ("check", "Gerechnet, nicht geraten",
     "Reifegrad, Quadrant und Rang kommen aus festen Formeln, nicht vom Sprachmodell."),
    ("textbook", "Mit Quelle",
     "Empfehlungen stützen sich auf Methodenkatalog und Praxisleitfaden KI-4-KMU der FHNW und nennen die Seite."),
    ("building-simple", "Ihr Team bleibt dabei",
     "Die Agenten ersetzen Ihre Leute nicht. Schritte, die einen Workshop brauchen, zeigt Pythia mit den Rollen."),
)


def main() -> None:
    st.set_page_config(page_title="Pythia – KI-Berater für KMU", page_icon=str(PAGE_ICON), layout="wide")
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
    if page == LOGIN and (st.session_state.account or cognito_auth() is None):  # signed in, back to the check
        page = st.session_state.login_return
        go_to(page)
    if page != LOGIN:
        render_nav(page)
    if page in (QUICKCHECK, CONVERSATION, FRAGEBOGEN):
        render_sidebar()
    if page == LOGIN:
        render_login_page(cognito_auth())
    elif page == QUICKCHECK:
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
        st.toggle(LIVE_SWITCH, key="live_runtime", help=SWITCH_HELP)
    if not st.session_state.live_runtime:
        st.info(DEMO_NOTICE)


def render_nav(page: str) -> None:
    """Start, Quick-Check and Ergebnis from every page; the page shown is the disabled one."""
    has_result = bool(st.session_state.result or st.session_state.messages)
    for column, (target, label) in zip(st.columns(len(NAV)), NAV):
        column.button(label, key=f"nav_{target}", on_click=go_to, args=(target,), width="stretch",
                      disabled=target == page or (target == CONVERSATION and not has_result))


def render_start_page(questions: list[Question]) -> None:
    """Three tabs: the consultation for the KMU, the Unternehmensebene it prepares, and how Pythia works for
    anyone who asks (jury, IT)."""
    consultation_tab, level_tab, method_tab = st.tabs(list(START_TABS))
    with consultation_tab:
        _render_consultation()
    with level_tab:
        render_unternehmensebene()
    with method_tab:
        render_wissensgraph()


def _render_consultation() -> None:
    st.markdown(style.eyebrow("KI-Adoption für KMU"), unsafe_allow_html=True)
    st.title("Ihr KI-Berater für KMU", anchor=False)
    badges = "".join(style.badge(benefit, "check") for benefit in BENEFITS)
    st.markdown(f'<p class="fhnw-lead">{escape(LEAD)}</p><div class="fhnw-badges">{badges}</div>',
                unsafe_allow_html=True)
    render_entry_paths()
    st.markdown(style.eyebrow("So geht's") + _card_grid(HOW_IT_WORKS, numbered=True)
                + style.eyebrow("Was Sie bekommen") + _card_grid(DELIVERABLES)
                + style.eyebrow("Das Pythia-Team") + _team_grid()
                + style.eyebrow("Nachvollziehbar statt Blackbox") + _card_grid(TRUST), unsafe_allow_html=True)


def render_entry_paths() -> None:
    """The ways into a consultation; voice input or a document upload would join here later (prompt 3.2)."""
    start_column, in_depth_column, demo_column = st.columns(3)
    start_column.button("Quick-Check starten", type="primary", on_click=go_to, args=(QUICKCHECK,), width="stretch")
    in_depth_column.button("Vertiefte Variante starten", on_click=_start_in_depth, width="stretch")
    demo_column.button(DEMO_RESULT_LABEL, on_click=show_demo_result, width="stretch")
    for column, hint in zip((start_column, in_depth_column, demo_column), ENTRY_HINTS):
        column.caption(hint)


def _card_grid(cards: tuple[tuple[str, str, str], ...], numbered: bool = False) -> str:
    """(icon, title, text) cards; numbered adds «Schritt n» above the title."""
    items = "".join(
        f'<article class="fhnw-card">{style.icon(icon_name)}'
        + (f'<p class="fhnw-card__meta">Schritt {number}</p>' if numbered else "")
        + f'<p class="fhnw-card__title">{escape(title)}</p><p class="fhnw-card__text">{escape(text)}</p></article>'
        for number, (icon_name, title, text) in enumerate(cards, 1))
    return f'<div class="fhnw-grid">{items}</div>'


def _team_grid() -> str:
    """One figure per role of the Pythia-Team, the same the waiting view and the Fahrplan show."""
    roles = "".join(f'<div class="fhnw-role">{style.role_avatar(role)}<div><p class="fhnw-role__name">{escape(role)}'
                    f'</p><p class="fhnw-role__text">{escape(task)}</p></div></div>'
                    for role, task in TEAM_TASKS.items())
    return f'<div class="fhnw-roles">{roles}</div>'


def _start_in_depth() -> None:
    """The Methoden-Fragebogen opens on its Kernfragen."""
    st.session_state.fragebogen_view = CORE
    go_to(FRAGEBOGEN)


main()
