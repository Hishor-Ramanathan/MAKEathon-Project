"""Tab «Unternehmensebene» on the start page: the four parts of the workshop canvas (Kapitel und Canvas S. 30), what
each asks, what Pythia does there, and what follows in the workshop. Counts of the later levels come from the
ontology, so the tab never disagrees with the Fahrplan."""
from collections import Counter
from html import escape

import streamlit as st

import fahrplan
import style

SOURCE = "FHNW KI-4-KMU, Kapitel und Canvas: S. 6 (Einstieg), S. 7 (Ziel), S. 10 (Priorisierung), S. 30 (Canvas)"
LEAD = ("Die Unternehmensebene ist der Einstieg der Methode für KMU, die vermuten, dass KI helfen könnte (S. 6). "
        "Ihr Ziel: erkennen, für welche Anwendungen sich Investitionen in KI lohnen (S. 7). Pythia bereitet genau "
        "diese Ebene vor, bevor der Workshop mit Ihrem Team beginnt.")
# (canvas part, title, question it answers, what Pythia does, catalogue steps)
PARTS = (
    ("1.1", "Situation und Erwartungen",
     "Was verändert sich in Markt und Unternehmen, wo drückt der Schuh, und was haben Sie mit KI schon gemacht?",
     "Die Moderator:in erfasst Branche, Grösse, Herausforderungen, Ziele und KI-Erfahrung. Jede Herausforderung "
     "braucht ein wörtliches Zitat aus Ihrer Beschreibung, sonst verwirft sie der Code.", "1.1.1"),
    ("1.2", "Portfolio",
     "Welche Produkte sind Star, Cash Cow, Question Mark oder Poor Dog, und wohin sollen sie sich entwickeln?",
     "Für jedes Produkt den Quadranten heute und das Ziel, dazu die passende Leitfrage, z. B. «Wie bedroht ist die "
     "Cash Cow?». Steht es nicht in Ihren Angaben, bleibt der Quadrant «offen».", "1.1.2"),
    ("1.3", "Fähigkeiten",
     "Was muss Ihr Unternehmen für diese Produkte können, und wo ist es heute schwach?",
     "Eine Capability Map: jede Fähigkeit mit Einschätzung und, wo sie verbesserungsfähig ist, dem Engpass, "
     "oft Menschen: Wissen bei Einzelnen, lange Einarbeitung.", "1.1.4"),
    ("1.4", "Priorisierung",
     "Welche KI-Anwendung lohnt sich zuerst?",
     "Die KI-Expert:in leitet 3 bis 4 Optionen ab und prüft die 8 Kriterien des Canvas und die Machbarkeit (Daten, "
     "Ressourcen, Aufwand, Risiko). Die Manager:in bewertet die Auswirkung auf Ihr Geschäft. Quadrant und Rang "
     "rechnet ein Tool, nicht das Sprachmodell (S. 10).", "1.1.5, 1.1.6"),
)
EXTRA = ("Pythia-Erweiterung: der KI-Reifegrad in sechs Dimensionen, aus dem Quick-Check gerechnet. Er steht nicht im "
         "Canvas, zeigt aber, was vor grösseren Projekten fehlt.")
NOT_INCLUDED = ("Nicht dabei: BMM4AI (1.1.3) steht im Methodenkatalog, aber nicht im Canvas der Unternehmensebene. "
                "Kein Business Case und kein Entscheid Go/No-Go: die Mengen dafür kennt erst die Prozessebene.")
LATER = {
    "Prozessebene": "Die Menschen aus dem Prozess der gewählten Anwendung zeichnen ihn auf, bestimmen die "
                    "Wissensaufgaben und setzen Ziele und KPIs mit echten Mengen.",
    "Aufgabenebene": "Wer macht was, Mensch oder KI? Ideen, Prototyp und Test, danach Business Case und Entscheid.",
}


def render_unternehmensebene() -> None:
    st.markdown(style.eyebrow("Die Methode"), unsafe_allow_html=True)
    st.header("Die Unternehmensebene", anchor=False)
    st.markdown(f'<p class="fhnw-lead">{escape(LEAD)}</p>', unsafe_allow_html=True)
    st.markdown(style.eyebrow("Vier Teile, ein Canvas") + parts_markup()
                + f'<p class="fhnw-card__text">{escape(EXTRA)}</p>'
                + f'<p class="fhnw-small">{escape(NOT_INCLUDED)}</p>', unsafe_allow_html=True)
    st.markdown(style.eyebrow("Danach im Workshop mit Ihrem Team") + later_markup(_later_counts()),
                unsafe_allow_html=True)
    st.caption(f"Quelle: {SOURCE}")


def parts_markup() -> str:
    cards = "".join(
        f'<article class="fhnw-card"><p class="fhnw-card__meta">{escape(part)} · Katalog {escape(steps)}</p>'
        f'<p class="fhnw-card__title">{escape(title)}</p>'
        f'<p class="fhnw-card__text"><strong>Frage:</strong> {escape(question)}</p>'
        f'<p class="fhnw-card__text"><strong>Pythia:</strong> {escape(pythia)}</p></article>'
        for part, title, question, pythia, steps in PARTS)
    return f'<div class="fhnw-grid">{cards}</div>'


def later_markup(counts: dict[str, int]) -> str:
    cards = "".join(
        f'<article class="fhnw-card"><p class="fhnw-card__meta">{counts.get(level, 0)} Schritte</p>'
        f'<p class="fhnw-card__title">{escape(level)}</p><p class="fhnw-card__text">{escape(text)}</p></article>'
        for level, text in LATER.items())
    return f'<div class="fhnw-grid">{cards}</div>'


def _later_counts() -> dict[str, int]:
    try:
        return Counter(step.ebene for step in fahrplan.load_steps())
    except (OSError, KeyError, ValueError, fahrplan.MethodDataMissing):
        return {}
