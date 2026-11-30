"""Markup in the FHNW design system: CSS injection, tools header and footer, small HTML building blocks.

Holds no colour values: they come from theme/tokens.py, the rules from theme/fhnw.css.
"""
from dataclasses import dataclass
from html import escape
from pathlib import Path

import plotly.graph_objects as go
import streamlit as st

from theme import tokens

CSS_PATH = Path(__file__).resolve().parent / "theme" / "fhnw.css"
LOGO_URL = f"{tokens.STATIC_URL}/img/fhnw-logo.svg"


@dataclass(frozen=True)
class Tile:
    """One key figure; is_key puts the number on yellow (never yellow text, prompt 2.8)."""
    label: str
    value: str
    icon: str
    note: str = ""
    is_key: bool = False
    is_text: bool = False  # a name, not a number: wraps in a smaller size instead of running out of the tile


def inject_css() -> None:
    css = "\n".join([tokens.css_custom_properties(), tokens.icon_rules(), CSS_PATH.read_text(encoding="utf-8")])
    st.markdown(f"<style>{css}</style>", unsafe_allow_html=True)


def header() -> None:
    """Tools header (story navigation-tools-header--mit-projekttitel); the mode switch is placed by app.py."""
    st.markdown(
        '<header class="fhnw-tools-header">'
        '<a class="fhnw-tools-header__brand" href="https://www.fhnw.ch" target="_blank" rel="noopener">'
        f'<img src="{LOGO_URL}" alt="FHNW – Fachhochschule Nordwestschweiz" width="173" height="40"></a>'
        '<span class="fhnw-tools-header__title">Pythia</span>'
        '<span class="fhnw-tools-header__subtitle">KI-Berater für KMU</span></header>',
        unsafe_allow_html=True,
    )


def footer() -> None:
    """Tools footer (story components-footer--tools-footer)."""
    separator = '<span class="fhnw-tools-footer__sep" aria-hidden="true">|</span>'
    st.markdown(
        '<footer class="fhnw-tools-footer">'
        '<a href="https://www.fhnw.ch" target="_blank" rel="noopener">www.fhnw.ch</a>'
        f"{separator}<span>MAKEathon HS26 · Team Pythia</span></footer>",
        unsafe_allow_html=True,
    )


def icon(name: str, label: str | None = None) -> str:
    """FHNW icon font glyph; decorative (aria-hidden) unless it carries a label."""
    if name not in tokens.ICONS:
        raise KeyError(f"icon {name!r} is missing in theme/tokens.py::ICONS")
    accessibility = f'role="img" aria-label="{escape(label)}"' if label else 'aria-hidden="true"'
    return f'<span class="icn icn-{name}" {accessibility}></span>'


def eyebrow(text: str) -> str:
    return f'<p class="fhnw-eyebrow" role="heading" aria-level="2">{escape(text)}</p>'


def badge(label: str, icon_name: str | None = None) -> str:
    return f'<span class="fhnw-badge">{icon(icon_name) if icon_name else ""}{escape(label)}</span>'


def decision_pill(decision: str) -> str:
    """Go / Iterate / No-Go in its signal colour, always with icon and text."""
    swatch = tokens.DECISION_STYLES.get(decision, tokens.UNKNOWN_STYLE)
    return (f'<span class="fhnw-decision" style="background:{swatch.fill};color:{swatch.text}">'
            f"{icon(swatch.icon)}{escape(decision or 'offen')}</span>")


def step_segments(labels: list[str], current: int) -> str:
    """Segmented progress: done steps dark, the current one yellow, the rest grey."""
    items = []
    for position, label in enumerate(labels):
        state = "is-done" if position < current else ("is-current" if position == current else "")
        aria = ' aria-current="step"' if position == current else ""
        items.append(f'<li class="fhnw-steps__item {state}"{aria}><span class="fhnw-steps__bar"></span>'
                     f'<span class="fhnw-steps__label">{escape(label)}</span></li>')
    return f'<ol class="fhnw-steps">{"".join(items)}</ol>'


def spinner(label: str) -> str:
    """FHNW spinner (story komponenten-spinner--default): three bouncing squares and a label."""
    return (f'<div class="fhnw-spinner" role="status"><span class="fhnw-spinner__squares" aria-hidden="true">'
            f'<span></span><span></span><span></span></span><span class="fhnw-spinner__label">{escape(label)}</span>'
            "</div>")


def avatar(style: tokens.RoleStyle, label: str) -> str:
    """Square 40 x 40 SVG like static/img/avatar-pythia.svg: initials in Inter Black on one token colour."""
    font_size = 16 if len(style.kuerzel) < 3 else 13
    return (f'<svg class="fhnw-avatar" xmlns="http://www.w3.org/2000/svg" width="40" height="40" viewBox="0 0 40 40" '
            f'role="img" aria-label="{escape(label)}"><rect width="40" height="40" fill="{style.fill}"/>'
            f'<text x="20" y="25.5" text-anchor="middle" font-family="Inter, sans-serif" font-size="{font_size}" '
            f'font-weight="900" fill="{style.text}">{escape(style.kuerzel)}</text></svg>')


ROLE_ICONS = {  # pictograms from the role description slide of the method (static/img/roles)
    "Moderator:in": "role-moderatorin.png",
    "Fachexpert:in": "role-fachexpertin.png",
    "IT-Leiter:in": "role-it-leiterin.png",
    "KI-Expert:in": "role-ki-expertin.png",
    "Manager:in": "role-managerin.png",
    "HCD-Expert:in": "role-hcd-expertin.png",
    "Softwareentwickler:in": "role-softwareentwicklerin.png",
}
ROLE_ICON_DIR = Path(__file__).resolve().parent / "static" / "img" / "roles"


def _role_icon_uri(file_name: str) -> str | None:
    return f"{tokens.STATIC_URL}/img/roles/{file_name}" if (ROLE_ICON_DIR / file_name).is_file() else None


def role_avatar(role: str, size: int = 40) -> str:
    """The role's pictogram from the method slide; initials on the role colour if there is none."""
    uri = _role_icon_uri(ROLE_ICONS[role]) if role in ROLE_ICONS else None
    if uri:
        return (f'<img class="fhnw-avatar" src="{uri}" width="{size}" height="{size}" alt="{escape(role)}" '
                f'style="width:{size}px;height:{size}px">')
    return avatar(tokens.ROLE_STYLES.get(role, tokens.UNKNOWN_ROLE_STYLE), role)


def pythia_avatar() -> str:
    return avatar(tokens.PYTHIA_STYLE, "Pythia")


def kpi_tiles(tiles: list[Tile]) -> str:
    cells = []
    for tile in tiles:
        note = f'<div class="fhnw-tile__note">{escape(tile.note)}</div>' if tile.note else ""
        modifiers = (" fhnw-tile--key" if tile.is_key else "") + (" fhnw-tile--text" if tile.is_text else "")
        cells.append(f'<div class="fhnw-tile{modifiers}">'
                     f'<div class="fhnw-tile__label">{icon(tile.icon)}{escape(tile.label)}</div>'
                     f'<div class="fhnw-tile__value"><span>{escape(tile.value)}</span></div>{note}</div>')
    return f'<div class="fhnw-tiles">{"".join(cells)}</div>'


def apply_plotly_theme(figure: go.Figure) -> go.Figure:
    """Inter, white paper, grid gray-200, axis text gray-700 (prompt 2.7)."""
    colors = tokens.COLORS
    figure.update_layout(
        font={"family": tokens.FONT_STACK, "color": colors["text_secondary"], "size": 13},
        paper_bgcolor=colors["background"],
        plot_bgcolor=colors["background"],
        hoverlabel={"font": {"family": tokens.FONT_STACK}, "bgcolor": colors["background"],
                    "bordercolor": colors["text"]},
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
