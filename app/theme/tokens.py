"""FHNW Designsystem Webdienste v1.71.0 tokens (https://web.fhnw.ch/designsystem-webdienste/fhnw.css).

The only place with colour values. fhnw.css reads them as CSS custom properties, charts and the PDF
import them, and .streamlit/config.toml repeats the few that Streamlit needs before any CSS runs
(app/tests/test_theme.py keeps the copies equal). Values read from fhnw.css on 25.10.2026.
"""
from dataclasses import dataclass

GRAY = {0: "#FFFFFF", 100: "#F2F2F2", 200: "#E1E1E1", 300: "#BCBCBC", 400: "#999999",
        500: "#767676", 600: "#535353", 700: "#343434", 800: "#141414", 900: "#000000"}
# Accent only: never as text or thin line on white (1.28:1).
YELLOW = {0: "#FFFEF5", 100: "#FFFBDB", 200: "#FFF5A3", 300: "#FFF16E", 400: "#FFEC38",
          500: "#FDE52E", 600: "#DEC800", 700: "#C1B000", 800: "#716800", 900: "#4D4700"}
# Signal colours: 100 for backgrounds, 400/500 for accents; never Bootstrap's #dc3545 & co.
RED = {100: "#FFE5E6", 200: "#F7A0A9", 300: "#EE6969", 400: "#E62C20", 500: "#991915"}
BLUE = {100: "#E0F0FC", 200: "#A2DBFE", 300: "#60A2ED", 400: "#217CE6", 500: "#0E5399"}
GREEN = {100: "#EBF9E8", 200: "#BBE4B3", 300: "#8CDA7D", 400: "#5CCB48", 500: "#3D8720"}
ORANGE = {100: "#FCF2E3", 200: "#F9D1A5", 300: "#F4AB5B", 400: "#F7942A", 500: "#A3833C"}
PALETTES = {"gray": GRAY, "yellow": YELLOW, "red": RED, "blue": BLUE, "green": GREEN, "orange": ORANGE}

COLORS = {
    "text": GRAY[800],  # headings and body, «Brand Black»
    "text_secondary": GRAY[700],
    "muted": GRAY[600],  # eyebrows, link hover
    "background": GRAY[0],
    "surface": GRAY[100],  # secondary button, option rows
    "line": GRAY[200],  # rules, secondary button hover
    "disabled": GRAY[400],
    "inverse": GRAY[900],  # tools footer
    "accent": YELLOW[500],  # primary button, H1 rule, current step
    "accent_hover": YELLOW[300],  # primary button hover
    "accent_soft": YELLOW[200],  # icon-only button hover
    "badge": YELLOW[400],  # badges, switch on
    "info": BLUE[400],
    "info_bg": BLUE[100],
    "success": GREEN[500],
    "success_bg": GREEN[100],
    "warning": ORANGE[400],
    "warning_bg": ORANGE[100],
    "danger": RED[400],
    "danger_bg": RED[100],
}
FOCUS_SHADOW = "rgba(215, 195, 39, 0.5)"  # .btn-primary --bs-btn-focus-shadow-rgb

FONT_STACK = ('"Inter", -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", '
              "Arial, sans-serif")
STATIC_URL = "app/static"  # Streamlit's static serving, server.enableStaticServing


@dataclass(frozen=True)
class Swatch:
    """Fill and text colour of a coloured label; the icon makes sure colour never stands alone."""
    fill: str
    text: str
    icon: str
    border: str = ""


# Quadrants are categories, not status: yellow and greys (prompt 2.7).
QUADRANT_STYLES = {
    "Quick Win": Swatch(YELLOW[500], GRAY[800], "target"),
    "Big Bet": Swatch(GRAY[800], GRAY[0], "flying-rocket"),
    "Maybe": Swatch(GRAY[300], GRAY[800], "question-mark"),
    "Time Sink": Swatch(GRAY[100], GRAY[800], "block", border=GRAY[500]),
}
# Decision traffic light: Go green, Iterate orange, No-Go red (prompt 2.2).
DECISION_STYLES = {
    "Go": Swatch(GREEN[500], GRAY[0], "check"),
    "Iterate": Swatch(ORANGE[400], GRAY[800], "refresh-circle"),
    "No-Go": Swatch(RED[500], GRAY[0], "block"),
}
UNKNOWN_STYLE = Swatch(GRAY[200], GRAY[800], "question-mark")
# Portfolio-Matrix (step 1.1.2): categories like the roadmap quadrants, yellow only for Star.
PORTFOLIO_STYLES = {
    "Star": Swatch(YELLOW[500], GRAY[800], "flying-rocket"),
    "Question Mark": Swatch(GRAY[300], GRAY[800], "question-mark"),
    "Cash Cow": Swatch(GRAY[800], GRAY[0], "cow"),
    "Poor Dog": Swatch(GRAY[100], GRAY[800], "dog", border=GRAY[500]),
}
# (fill, text) per node group of a graph sheet, in the Vorlage's gruppen order; the cluster label names
# the group, so colour never stands alone. Soft tints, no yellow: that is the accent.
GRAPH_GROUP_COLORS = (
    (BLUE[100], GRAY[800]),
    (GREEN[100], GRAY[800]),
    (ORANGE[100], GRAY[800]),
    (GRAY[200], GRAY[800]),
    (BLUE[200], GRAY[800]),
)


@dataclass(frozen=True)
class RoleStyle:
    """Avatar of a role: initials on a square in one FHNW palette colour; yellow stays Pythia's."""
    kuerzel: str
    fill: str
    text: str


# The 7 roles of the KI-4-KMU catalogue (p. 4); every text colour meets WCAG AA 4.5:1 (app/tests/test_theme.py).
ROLE_STYLES = {
    "Moderator:in": RoleStyle("MO", GRAY[800], GRAY[0]),
    "KI-Expert:in": RoleStyle("KI", BLUE[500], GRAY[0]),
    "HCD-Expert:in": RoleStyle("HCD", GREEN[300], GRAY[800]),
    "Fachexpert:in": RoleStyle("FE", ORANGE[300], GRAY[800]),
    "IT-Leiter:in": RoleStyle("IT", GRAY[600], GRAY[0]),
    "Manager:in": RoleStyle("MA", RED[500], GRAY[0]),
    "Softwareentwickler:in": RoleStyle("SE", BLUE[200], GRAY[800]),
}
# Lines of the Fahrplan metro map (Methoden-Fragebogen), one per level or design-thinking phase as in the
# catalogue's overview, in FHNW colours; yellow stays the current station, so no line is yellow.
METRO_LINES = {
    "Unternehmensebene": BLUE[500],
    "Prozessebene": ORANGE[500],
    "Empathize": GREEN[500],
    "Define": GREEN[400],
    "Ideate": GREEN[300],
    "Prototype": BLUE[300],
    "Test": BLUE[400],
    "Build": ORANGE[400],
    "Run": RED[400],
}
METRO_CURRENT = YELLOW[500]
PYTHIA_STYLE = RoleStyle("P", YELLOW[500], GRAY[800])
UNKNOWN_ROLE_STYLE = RoleStyle("?", GRAY[200], GRAY[800])


@dataclass(frozen=True)
class Icon:
    font: str  # "essentials" or "additional", the two FHNW icon fonts
    codepoint: str


# Only the icons the app uses; codepoints from the .icn-<name>::before rules in fhnw.css.
ICONS = {
    "alert": Icon("essentials", "e901"),
    "bar-chart-increase": Icon("additional", "e96d"),
    "block": Icon("essentials", "e906"),
    "building-simple": Icon("essentials", "e907"),
    "check": Icon("essentials", "e909"),
    "chevron-right": Icon("essentials", "e90c"),
    "clipboard-checklist": Icon("additional", "ea21"),
    "cow": Icon("additional", "ea6f"),
    "dog": Icon("additional", "eacf"),
    "flying-rocket": Icon("additional", "eb3d"),
    "grow-money": Icon("additional", "eb90"),
    "info": Icon("additional", "ebe6"),
    "question-mark": Icon("essentials", "e912"),
    "refresh-circle": Icon("additional", "edad"),
    "round-arrow-right": Icon("additional", "edd3"),
    "route": Icon("additional", "ede0"),
    "speedometer": Icon("additional", "ee7d"),
    "stopwatch": Icon("additional", "ee9a"),
    "target": Icon("additional", "eec6"),
    "textbook": Icon("additional", "eee0"),
    "warning-sign": Icon("additional", "ef88"),
}


def css_custom_properties() -> str:
    """:root { --fhnw-gray-800: #141414; …; --fhnw-text: #141414; … } for fhnw.css."""
    palette = [f"--fhnw-{name}-{step}: {value};" for name, steps in PALETTES.items() for step, value in steps.items()]
    roles = [f"--fhnw-{role.replace('_', '-')}: {value};" for role, value in COLORS.items()]
    extras = [f"--fhnw-focus-shadow: {FOCUS_SHADOW};", f"--fhnw-font-stack: {FONT_STACK};"]
    return ":root { " + " ".join([*palette, *roles, *extras]) + " }"


def icon_rules() -> str:
    """@font-face for both FHNW icon fonts and one .icn-<name>::before rule per icon in ICONS."""
    faces = [f'@font-face {{ font-family: "fhnw-{font}"; src: url("{STATIC_URL}/fonts/fhnw-{font}.woff") '
             'format("woff"); font-weight: normal; font-style: normal; font-display: block; }'
             for font in ("essentials", "additional")]
    glyphs = [f'.icn-{name}::before {{ font-family: "fhnw-{icon.font}"; content: "\\{icon.codepoint}"; }}'
              for name, icon in ICONS.items()]
    return "\n".join([*faces, *glyphs])
