"""Draws one Methodenblatt (agents/methodenblatt.py::Methodenblatt, as a plain dict) from its Vorlage.

The model filled text and scores; quadrant names, field order, colours and layout come from here and
content/vorlagen.json (spec rule 1: agents fill data, code draws). The app cannot import agents/,
so the one rule it shares with it, matrix_quadrant, is mirrored and kept equal by a test.
"""
import json
import textwrap
from functools import cache
from html import escape
from pathlib import Path

import plotly.graph_objects as go
import streamlit as st

import results  # plain module import: results imports this module for the tab «Bericht»
import style
from theme import tokens

REPO = Path(__file__).resolve().parent.parent
VORLAGEN_PATH = REPO / "content" / "vorlagen.json"
ONTOLOGY_PATH = REPO / "ontology" / "pythia.json"
DEFAULT_SCHWELLE = 3  # same default as agents/methodenblatt.py::DEFAULT_SCHWELLE
SCALE = (1, 5)
OPEN_FIELD = "Noch offen"
NO_LANE = "Ohne Rolle"
MISSING_SHEET = "Für diesen Schritt hat Pythia kein Methodenblatt erstellt."
NODE_LABEL_WIDTH = 28  # characters per line in a graph box, keeps four boxes side by side readable
# Corner of the matrix where each quadrant key's label sits: (x, y, xanchor, yanchor).
QUADRANT_CORNERS = {
    "oben_rechts": (SCALE[1], SCALE[1], "right", "top"),
    "oben_links": (SCALE[0], SCALE[1], "left", "top"),
    "unten_rechts": (SCALE[1], SCALE[0], "right", "bottom"),
    "unten_links": (SCALE[0], SCALE[0], "left", "bottom"),
}
MARKER_SIZE = {"base": 22, "per_point": 5}  # groesse 1..5 -> 27..47 px; no groesse -> base + 3 points
CREATED_BY = {"unternehmen": "Unternehmensebene", "prozess": "Prozessebene", "aufgabe": "Aufgabenebene",
              "run": "Betrieb"}


@cache
def load_vorlagen() -> dict[str, dict]:
    """Vorlagen by schritt_id, in Fahrplan order. A missing file raises: it is a packaging bug."""
    return json.loads(VORLAGEN_PATH.read_text(encoding="utf-8"))


@cache
def _ontology_nodes() -> dict[str, dict]:
    nodes = json.loads(ONTOLOGY_PATH.read_text(encoding="utf-8"))["knoten"]
    return {node["schritt_id"]: node for node in nodes}


def report_order(vorlagen: dict[str, dict]) -> list[str]:
    """Schritt IDs in Fahrplan order: vorlagen.json is already in the ontology's vorgaenger/nachfolger chain
    (app/tests/test_blatt_view.py keeps it so)."""
    return list(vorlagen)


def matrix_quadrant(punkt: dict, vorlage: dict) -> str:
    """Mirrors agents/methodenblatt.py::matrix_quadrant: x and y >= schwelle (default 3) is oben/rechts."""
    schwelle = vorlage.get("schwelle", DEFAULT_SCHWELLE)
    hoehe = "oben" if punkt["y"] >= schwelle else "unten"
    seite = "rechts" if punkt["x"] >= schwelle else "links"
    return vorlage["quadranten"][f"{hoehe}_{seite}"]


def matrix_figure(blatt: dict, vorlage: dict) -> go.Figure:
    """Like results.priority_matrix: markers carry the point's number, the list below names it."""
    colors = tokens.COLORS
    achsen = vorlage["achsen"]
    schwelle = vorlage.get("schwelle", DEFAULT_SCHWELLE)
    punkte = list(enumerate(blatt["inhalt"]["punkte"], 1))
    figure = go.Figure()
    for quadrant, swatch in tokens.PORTFOLIO_STYLES.items():
        entries = [(number, p) for number, p in punkte if matrix_quadrant(p, vorlage) == quadrant]
        if not entries:
            continue
        figure.add_trace(go.Scatter(
            x=[p["x"] for _, p in entries], y=[p["y"] for _, p in entries],
            mode="markers+text", text=[str(number) for number, _ in entries], textposition="middle center",
            textfont={"color": swatch.text, "size": 15, "weight": 700},
            marker={"size": [_marker_size(p) for _, p in entries], "color": swatch.fill, "symbol": "circle",
                    "line": {"color": swatch.border or colors["text"], "width": 1.5}},
            hovertext=[f"{number}. {escape(p['name'])}<br>{escape(p.get('begruendung', ''))}"
                       for number, p in entries],
            hoverinfo="text", name=quadrant,
        ))
    axis_range = [SCALE[0] - 0.3, SCALE[1] + 0.3]
    groesse = f" · Grösse: {achsen['groesse']}" if achsen.get("groesse") else ""
    figure.update_layout(
        height=420, showlegend=False,
        xaxis={"title": achsen["x"] + groesse, "range": axis_range, "dtick": 1, "gridcolor": colors["line"],
               "zeroline": False},
        yaxis={"title": achsen["y"], "range": axis_range, "dtick": 1, "gridcolor": colors["line"],
               "zeroline": False},
        shapes=[_threshold_line("x", schwelle), _threshold_line("y", schwelle)],
        annotations=[_quadrant_label(vorlage["quadranten"][key], *corner)
                     for key, corner in QUADRANT_CORNERS.items()],
    )
    # Axis titles need more room than the theme's 40 px margin, or the x title is cut off at the bottom.
    return style.apply_plotly_theme(figure).update_layout(margin={"b": 70, "l": 70})


def matrix_list_html(blatt: dict, vorlage: dict) -> str:
    """The points with their computed quadrant as badge (icon and text, never colour alone)."""
    cards = []
    for number, punkt in enumerate(blatt["inhalt"]["punkte"], 1):
        quadrant = matrix_quadrant(punkt, vorlage)
        swatch = tokens.PORTFOLIO_STYLES.get(quadrant, tokens.UNKNOWN_STYLE)
        cards.append(f'<article class="fhnw-card">{style.badge(quadrant, swatch.icon)}'
                     f'<p class="fhnw-card__title">{number}. {escape(punkt["name"])}</p>'
                     f'<p class="fhnw-card__text">{escape(punkt.get("begruendung", ""))}</p></article>')
    return "".join(cards)


def raster_html(blatt: dict, vorlage: dict) -> str:
    """One card per Vorlage field, in the Vorlage's order; a field the model left out shows «Noch offen»."""
    eintraege = {feld["titel"]: feld["eintraege"] for feld in blatt["inhalt"]["felder"]}
    cards = []
    for titel in vorlage["felder"]:
        items = eintraege.get(titel) or []
        body = (f'<ul class="fhnw-list">{"".join(f"<li>{escape(item)}</li>" for item in items)}</ul>' if items
                else f'<p class="fhnw-card__text">{OPEN_FIELD}</p>')
        cards.append(f'<article class="fhnw-card"><p class="fhnw-card__title">{escape(titel)}</p>{body}</article>')
    return f'<div class="fhnw-grid">{"".join(cards)}</div>'


def tabelle_html(blatt: dict, vorlage: dict) -> str:
    """Table «Mit Linien» with the Vorlage's columns; the first cell of a row is its header."""
    head = "".join(f'<th scope="col">{escape(spalte)}</th>' for spalte in vorlage["spalten"])
    rows = []
    for zeile in blatt["inhalt"]["zeilen"]:
        first, *rest = zeile or [""]
        cells = "".join(f"<td>{escape(cell)}</td>" for cell in rest)
        rows.append(f'<tr><th scope="row">{escape(first)}</th>{cells}</tr>')
    return (f'<div class="fhnw-table-wrap"><table class="fhnw-table"><thead><tr>{head}</tr></thead>'
            f'<tbody>{"".join(rows)}</tbody></table></div>')


def abfolge_html(blatt: dict, vorlage: dict) -> str:
    """Cards grouped by lane (Vorlage spalten order, else first appearance); numbers keep the process order."""
    lanes: dict[str, list[str]] = {spalte: [] for spalte in vorlage.get("spalten", [])}
    for number, karte in enumerate(blatt["inhalt"]["karten"], 1):
        lanes.setdefault(karte.get("spalte") or NO_LANE, []).append(
            f'<article class="fhnw-card"><p class="fhnw-card__meta">Schritt {number}</p>'
            f'<p class="fhnw-card__title">{escape(karte["titel"])}</p>'
            f'<p class="fhnw-card__text">{escape(karte.get("text", ""))}</p></article>')
    empty = f'<p class="fhnw-small">{OPEN_FIELD}</p>'
    columns = [f'<section><p class="fhnw-list-title">{escape(lane)}</p>{"".join(cards) or empty}</section>'
               for lane, cards in lanes.items()]
    return f'<div class="fhnw-grid">{"".join(columns)}</div>'


def graph_dot(blatt: dict, vorlage: dict) -> str:
    """Graphviz DOT, one cluster per Vorlage group; nodes outside the groups and edges to them are left out
    (validate_blatt already dropped them on the agent side)."""
    inhalt = blatt["inhalt"]
    # Arial, not Inter: in the browser Graphviz sizes boxes from built-in metrics, which exist for Arial only;
    # for Inter it guesses narrower and the text runs out of its box.
    font = "Arial"
    text, secondary = tokens.COLORS["text"], tokens.COLORS["text_secondary"]
    lines = ["digraph {",
             f'graph [rankdir="TB", fontname="{font}", fontsize=12, color="{secondary}", fontcolor="{text}"];',
             f'node [shape="box", style="filled", fontname="{font}", fontsize=11, color="{text}"];',
             f'edge [fontname="{font}", fontsize=10, color="{secondary}", fontcolor="{secondary}"];']
    drawn = set()
    for index, gruppe in enumerate(vorlage["gruppen"]):
        fill, label_color = tokens.GRAPH_GROUP_COLORS[index % len(tokens.GRAPH_GROUP_COLORS)]
        lines.append(f'subgraph cluster_{index} {{ label="{_dot(gruppe)}";')
        for knoten in (k for k in inhalt["knoten"] if k["gruppe"] == gruppe):
            lines.append(f'"{_dot(knoten["id"])}" [label="{_dot(textwrap.fill(knoten["label"], NODE_LABEL_WIDTH))}", '
                         f'fillcolor="{fill}", '
                         f'fontcolor="{label_color}"];')
            drawn.add(knoten["id"])
        lines.append("}")
    for kante in inhalt["kanten"]:
        if kante["von"] in drawn and kante["nach"] in drawn:
            lines.append(f'"{_dot(kante["von"])}" -> "{_dot(kante["nach"])}" [label="{_dot(kante.get("label", ""))}"];')
    lines.append("}")
    return "\n".join(lines)


def render_blatt(schritt_id: str, antwort: dict, key: str = "blatt") -> None:
    """Draws one step's sheet; the hook the Fahrplan (M53) calls when a step is selected.

    key prefixes the chart keys: a page that draws the same step twice (tab «Bericht» and the Fahrplan)
    needs a different key per place, or Streamlit raises StreamlitDuplicateElementId."""
    chart_key = f"{key}-{schritt_id}"
    vorlage = load_vorlagen().get(schritt_id, {"typ": "", "titel": "", "quelle": ""})
    created_by = CREATED_BY.get(vorlage.get("gruppe", ""))
    meta = " · ".join(filter(None, [f"KI-4-KMU-Schritt {schritt_id}", vorlage["quelle"],
                                    created_by and f"erstellt von: Pythia-Agent {created_by}"]))
    st.markdown(f'<p class="fhnw-card__meta">{escape(meta)}</p>', unsafe_allow_html=True)
    st.subheader(vorlage["titel"] or schritt_id, anchor=False)

    typ = vorlage["typ"]
    if typ == "roadmap":
        roadmap = antwort.get("roadmap", [])
        if roadmap:
            st.plotly_chart(results.priority_matrix(roadmap), config={"displayModeBar": False}, key=chart_key)
        else:
            st.markdown('<p class="fhnw-small">Noch keine Empfehlungen.</p>', unsafe_allow_html=True)
        return
    if typ == "workshop":
        st.markdown(_workshop_html(schritt_id), unsafe_allow_html=True)
        return
    blatt = antwort.get("methodenblaetter", {}).get(schritt_id)
    if not blatt or blatt.get("inhalt", {}).get("typ") != typ:
        st.markdown(f'<p class="fhnw-small">{MISSING_SHEET}</p>', unsafe_allow_html=True)
        return
    match typ:
        case "matrix":
            st.plotly_chart(matrix_figure(blatt, vorlage), config={"displayModeBar": False}, key=chart_key)
            st.markdown(matrix_list_html(blatt, vorlage), unsafe_allow_html=True)
        case "graph":
            st.graphviz_chart(graph_dot(blatt, vorlage), width="stretch")
        case "raster":
            st.markdown(raster_html(blatt, vorlage), unsafe_allow_html=True)
        case "tabelle":
            st.markdown(tabelle_html(blatt, vorlage), unsafe_allow_html=True)
        case "abfolge":
            st.markdown(abfolge_html(blatt, vorlage), unsafe_allow_html=True)
    st.markdown(annahmen_html(blatt.get("annahmen", [])), unsafe_allow_html=True)


def annahmen_html(annahmen: list[str]) -> str:
    if not annahmen:
        return ""
    return (f'<p class="fhnw-list-title">{style.icon("warning-sign")}Annahmen (nicht vom KMU bestätigt)</p>'
            f'<ul class="fhnw-list">{"".join(f"<li>{escape(a)}</li>" for a in annahmen)}</ul>')


def _workshop_html(schritt_id: str) -> str:
    """Spec rule 5: a workshop step shows who has to meet, never an invented result."""
    rollen = _ontology_nodes().get(schritt_id, {}).get("rollen_vertieft") or []
    mit = f" mit: {escape(', '.join(rollen))}" if rollen else ""
    return (f'<div class="fhnw-callout">{style.icon("info")}<div><strong>Dieser Schritt braucht einen '
            f"Workshop{mit}.</strong> Pythia erstellt dafür kein Ergebnis.</div></div>")


def _marker_size(punkt: dict) -> float:
    groesse = punkt.get("groesse") or 3
    return MARKER_SIZE["base"] + MARKER_SIZE["per_point"] * groesse


def _dot(text: str) -> str:
    """DOT string escaping: backslash and quote, newlines as \\n."""
    return str(text).replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n")


def _threshold_line(axis: str, schwelle: float) -> dict:
    line = {"type": "line", "line": {"color": tokens.COLORS["text_secondary"], "width": 1, "dash": "dash"},
            "layer": "below"}
    if axis == "x":
        return {**line, "x0": schwelle, "x1": schwelle, "y0": 0, "y1": 1, "yref": "paper"}
    return {**line, "y0": schwelle, "y1": schwelle, "x0": 0, "x1": 1, "xref": "paper"}


def _quadrant_label(name: str, x: float, y: float, x_anchor: str, y_anchor: str) -> dict:
    # Dark text plus a square in the quadrant's colour: yellow text on white would miss AA. The FHNW icon
    # (cow, dog, ...) names the quadrant without colour; the page loads both icon fonts (tokens.icon_rules).
    swatch = tokens.PORTFOLIO_STYLES.get(name, tokens.UNKNOWN_STYLE)
    glyph = tokens.ICONS[swatch.icon]
    icon = f"<span style='font-family:fhnw-{glyph.font}'>{chr(int(glyph.codepoint, 16))}</span>"
    return {"x": x, "y": y, "xanchor": x_anchor, "yanchor": y_anchor, "showarrow": False,
            "text": f"<span style='color:{swatch.border or swatch.fill}'>■</span> {icon} <b>{escape(name)}</b>",
            "font": {"color": tokens.COLORS["text_secondary"], "size": 13}}
