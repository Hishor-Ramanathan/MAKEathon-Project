"""FHNW design tokens and the app's CSS (https://web.fhnw.ch/designsystem-webdienste/).

Every colour and font size of the app lives here; the other modules import the tokens.
The design system's sizes are for websites (body 22 px, H1 about 100 px) and are scaled
down for the app. The theme part (colours, font, heading sizes) is mirrored in
.streamlit/config.toml, which Streamlit reads before any CSS runs.
"""
from html import escape

import plotly.graph_objects as go
import streamlit as st

COLORS = {
    "primary": "#991915",  # FHNW red: buttons, primary actions
    "accent": "#FDE52E",  # FHNW yellow: highlights, H1 rule
    "text": "#141414",
    "text_secondary": "#343434",
    "background": "#FFFFFF",
    "surface": "#F2F2F2",
    "line": "#E1E1E1",
    "disabled": "#999999",
    "success": "#3D8720",
    "info": "#217CE6",
    "warning": "#F7942A",
    "error": "#E62C20",
}
QUADRANT_COLORS = {
    "Quick Win": COLORS["success"],
    "Big Bet": COLORS["info"],
    "Maybe": COLORS["disabled"],
    "Time Sink": COLORS["error"],
}
DECISION_COLORS = {"Go": COLORS["success"], "Iterate": COLORS["warning"], "No-Go": COLORS["error"]}
# WCAG 2.1 AA: white only on red, blue or green; yellow, orange and grey take dark text.
WHITE_TEXT_BACKGROUNDS = {COLORS["primary"], COLORS["success"], COLORS["info"], COLORS["error"]}

FONT_STACK = "Inter, 'Helvetica Neue', Arial, sans-serif"
FONT_IMPORT_URL = "https://fonts.googleapis.com/css2?family=Inter:wght@400;700;900&display=swap"
FONT_SIZE_PX = {"h1": 40, "h2": 28, "h3": 22, "body": 16, "small": 14, "pill": 20}
H1_RULE_PX = {"width": 80, "height": 4}

CSS = f"""
<style>
@import url('{FONT_IMPORT_URL}');

[data-testid="stMainBlockContainer"] {{ padding-top: 2rem; }}

.stApp, .stApp p, .stApp li, .stApp label, .stApp input, .stApp textarea, .stApp button {{
    font-family: {FONT_STACK};
}}
.stApp h1, .stApp h2, .stApp h3, .stApp h4 {{
    font-family: {FONT_STACK};
    color: {COLORS["text"]};
}}
.stApp h1 {{ font-size: {FONT_SIZE_PX["h1"]}px; font-weight: 900; letter-spacing: -0.01em; }}
.stApp h2, .stApp h3, .stApp h4 {{ font-weight: 700; }}
.stApp h1::after {{
    content: "";
    display: block;
    width: {H1_RULE_PX["width"]}px;
    height: {H1_RULE_PX["height"]}px;
    margin-top: 0.75rem;
    background: {COLORS["accent"]};
}}

.pythia-header {{
    display: flex;
    align-items: baseline;
    gap: 0.75rem;
    padding-bottom: 0.75rem;
    margin-bottom: 1rem;
    border-bottom: 1px solid {COLORS["line"]};
}}
.pythia-header__name {{ font-size: {FONT_SIZE_PX["h3"]}px; font-weight: 900; color: {COLORS["text"]}; }}
.pythia-header__subtitle {{ font-size: {FONT_SIZE_PX["small"]}px; color: {COLORS["text_secondary"]}; }}

.pythia-card {{
    background: {COLORS["surface"]};
    border: 1px solid {COLORS["line"]};
    border-radius: 4px;
    padding: 1rem 1.25rem;
    margin-bottom: 0.75rem;
    color: {COLORS["text"]};
}}
.pythia-card__meta {{ font-size: {FONT_SIZE_PX["small"]}px; color: {COLORS["text_secondary"]}; }}
.pythia-card__title {{ font-weight: 700; margin: 0.25rem 0 0.5rem; }}
.pythia-card h4 {{ font-size: {FONT_SIZE_PX["body"]}px; margin: 0.75rem 0 0.25rem; padding: 0; }}
.pythia-card ul {{ margin: 0; padding-left: 1.25rem; }}

.pythia-figures {{ display: flex; flex-wrap: wrap; gap: 1.5rem; margin: 0.5rem 0; }}
.pythia-figure__label {{ font-size: {FONT_SIZE_PX["small"]}px; color: {COLORS["text_secondary"]}; }}
.pythia-figure__value {{ font-size: {FONT_SIZE_PX["h3"]}px; font-weight: 700; }}

/* Small badges carry colour as a dot only: white or dark text on blue and green misses 4.5:1. */
.pythia-badge {{
    display: inline-flex;
    align-items: center;
    gap: 0.4rem;
    padding: 0.1rem 0.6rem;
    border: 1px solid {COLORS["line"]};
    border-radius: 999px;
    background: {COLORS["background"]};
    font-size: {FONT_SIZE_PX["small"]}px;
    font-weight: 700;
    color: {COLORS["text"]};
}}
.pythia-badge__dot {{ width: 0.6rem; height: 0.6rem; border-radius: 50%; }}

/* Filled pills use bold 20 px, which WCAG counts as large text (3:1 is enough). */
.pythia-pill {{
    display: inline-block;
    padding: 0.2rem 0.9rem;
    border-radius: 4px;
    font-size: {FONT_SIZE_PX["pill"]}px;
    font-weight: 700;
}}
</style>
"""


def inject_css() -> None:
    st.markdown(CSS, unsafe_allow_html=True)


def header() -> None:
    """App header without logo: only «Pythia» and the subtitle."""
    st.markdown(
        '<div class="pythia-header"><span class="pythia-header__name">Pythia</span>'
        '<span class="pythia-header__subtitle">KI-Adoptions-Copilot für KMU</span></div>',
        unsafe_allow_html=True,
    )


def text_color_on(background: str) -> str:
    return COLORS["background"] if background in WHITE_TEXT_BACKGROUNDS else COLORS["text"]


def badge(label: str, color: str) -> str:
    return (f'<span class="pythia-badge"><span class="pythia-badge__dot" style="background:{color}"></span>'
            f"{escape(label)}</span>")


def pill(label: str, color: str) -> str:
    return (f'<span class="pythia-pill" style="background:{color};color:{text_color_on(color)}">'
            f"{escape(label)}</span>")


def apply_plotly_theme(figure: go.Figure) -> go.Figure:
    figure.update_layout(
        font={"family": FONT_STACK, "color": COLORS["text"], "size": FONT_SIZE_PX["small"]},
        paper_bgcolor=COLORS["background"],
        plot_bgcolor=COLORS["background"],
        margin={"l": 40, "r": 40, "t": 30, "b": 40},
    )
    return figure


def hex_to_rgb(color: str) -> tuple[int, int, int]:
    value = color.lstrip("#")
    return int(value[0:2], 16), int(value[2:4], 16), int(value[4:6], 16)


def contrast_ratio(foreground: str, background: str) -> float:
    """WCAG 2.1 contrast ratio, https://www.w3.org/TR/WCAG21/#dfn-contrast-ratio."""
    lighter, darker = sorted((_relative_luminance(foreground), _relative_luminance(background)), reverse=True)
    return (lighter + 0.05) / (darker + 0.05)


def _relative_luminance(color: str) -> float:
    def channel(value: int) -> float:
        srgb = value / 255
        return srgb / 12.92 if srgb <= 0.04045 else ((srgb + 0.055) / 1.055) ** 2.4

    red, green, blue = (channel(value) for value in hex_to_rgb(color))
    return 0.2126 * red + 0.7152 * green + 0.0722 * blue
