"""Fahrplan metro map like the overview of the KI-4-KMU Methodenkatalog: a station per Methodenschritt, a hub where
a level or design-thinking phase begins, rows that snake down the page. A click on a station or hub reports its
Methodenschritt to Python through st.components.v2, without a page reload."""
from __future__ import annotations

import textwrap
from dataclasses import dataclass
from html import escape
from typing import TYPE_CHECKING

import streamlit as st

from theme import tokens

if TYPE_CHECKING:
    from fragebogen import MethodStep

PER_ROW = 6
SLOT_W, ROW_H = 170, 150
MARGIN_X, TOP, BOTTOM = 70, 120, 70
LINE_W, STATION_R = 14, 13
HUB_W, HUB_H = 150, 66
LABEL_CHARS, LABEL_LINES, LABEL_LEADING = 20, 4, 15
OPEN, ANSWERED, CURRENT = "offen", "beantwortet", "zuletzt bearbeitet"

# The SVG is built here from the catalogue file and escaped, so the component renders no user input as HTML.
MAP_JS = """
export default function (component) {
    const { data, setTriggerValue, parentElement } = component;
    let root = parentElement.querySelector(".metro-root");
    if (!root) {
        root = document.createElement("div");
        root.className = "metro-root";
        parentElement.appendChild(root);
    }
    root.innerHTML = data;
    root.querySelectorAll("[data-station]").forEach((node) => {
        const open = () => setTriggerValue("station", node.getAttribute("data-station"));
        node.addEventListener("click", open);
        node.addEventListener("keydown", (event) => {
            if (event.key === "Enter" || event.key === " ") {
                event.preventDefault();
                open();
            }
        });
    });
}
"""
MAP_CSS = f"""
.metro-root svg {{ display: block; width: 100%; height: auto; }}
.metro-node {{ cursor: pointer; }}
.metro-node:hover circle, .metro-node:hover rect {{ stroke-width: 7; }}
.metro-node:focus {{ outline: none; }}
.metro-node:focus-visible circle, .metro-node:focus-visible rect {{ stroke: {tokens.COLORS["text"]}; stroke-width: 7; }}
"""
_map_component = st.components.v2.component("fahrplan_metro_map", css=MAP_CSS, js=MAP_JS)


@dataclass(frozen=True)
class MapNode:
    """A station (one Methodenschritt) or a hub (start of a level or phase); a click opens `target`."""
    kind: str  # "station" or "hub"
    target: str
    label: tuple[str, ...]
    line: str  # key of tokens.METRO_LINES
    state: str = OPEN


def line_of(step: MethodStep) -> str:
    """Build and Run are lines of their own; in Design the level, on the Aufgabenebene the design-thinking phase."""
    if step.phase != "Design":
        return step.phase
    return step.design_thinking or step.ebene


def map_nodes(steps: list[MethodStep], answered: set[str], current: str | None) -> list[MapNode]:
    """Stations in Fahrplan order with a hub before each new level ("1.2 Design · Prozessebene") and each
    design-thinking phase ("1.3.1 Empathize Phase")."""
    nodes, level, phase = [], None, None
    for step in steps:
        parts = step.schritt_id.split(".")
        if (step.ebene or step.phase) != level:
            level = step.ebene or step.phase
            label = (f"{'.'.join(parts[:2])} Design", step.ebene) if step.ebene else (f"{parts[0]}. {step.phase}",)
            nodes.append(MapNode("hub", step.schritt_id, label, line_of(step)))
        if step.design_thinking and step.design_thinking != phase:
            phase = step.design_thinking
            nodes.append(MapNode("hub", step.schritt_id, (".".join(parts[:3]), f"{phase} Phase"), line_of(step)))
        state = CURRENT if step.schritt_id == current else ANSWERED if step.schritt_id in answered else OPEN
        title = textwrap.wrap(step.titel_fahrplan, LABEL_CHARS, break_long_words=False)[:LABEL_LINES - 1]
        nodes.append(MapNode("station", step.schritt_id, (step.schritt_id, *title), line_of(step), state))
    return nodes


def node_position(index: int) -> tuple[float, float]:
    """Rows of PER_ROW slots, left to right, then right to left, like the catalogue's overview."""
    row, column = divmod(index, PER_ROW)
    slot = column if row % 2 == 0 else PER_ROW - 1 - column
    return MARGIN_X + slot * SLOT_W + SLOT_W / 2, TOP + row * ROW_H


def map_svg(nodes: list[MapNode]) -> str:
    rows = (len(nodes) - 1) // PER_ROW + 1
    width, height = 2 * MARGIN_X + PER_ROW * SLOT_W, TOP + (rows - 1) * ROW_H + BOTTOM
    positions = [node_position(index) for index in range(len(nodes))]
    lines = "".join(_segment(positions[i], positions[i + 1], i, nodes[i + 1]) for i in range(len(nodes) - 1))
    shapes = "".join(_node(node, x, y) for node, (x, y) in zip(nodes, positions))
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" role="group" '
            f'aria-label="Fahrplan der KI-4-KMU-Methode" font-family=\'{tokens.FONT_STACK}\'>{lines}{shapes}</svg>')


def render_metro_map(nodes: list[MapNode], key: str) -> str | None:
    """Draws the map; returns the Methodenschritt of the station or hub clicked in this run, else None."""
    result = _map_component(data=map_svg(nodes), key=key, on_station_change=lambda: None)
    return result.station


def _segment(start: tuple[float, float], end: tuple[float, float], index: int, target: MapNode) -> str:
    """Straight within a row; a half circle on the right or left edge where the row turns."""
    (x1, y1), (x2, y2) = start, end
    if y1 == y2:
        path = f"M{x1},{y1} L{x2},{y2}"
    else:
        sweep = 1 if (index // PER_ROW) % 2 == 0 else 0
        path = f"M{x1},{y1} A{ROW_H / 2},{ROW_H / 2} 0 0 {sweep} {x2},{y2}"
    return (f'<path d="{path}" fill="none" stroke="{tokens.METRO_LINES[target.line]}" stroke-width="{LINE_W}" '
            'stroke-linecap="round"/>')


def _node(node: MapNode, x: float, y: float) -> str:
    color = tokens.METRO_LINES[node.line]
    text = tokens.COLORS["text"]
    name = escape(" ".join(node.label))
    if node.kind == "hub":
        lines = "".join(
            f'<text x="{x}" y="{y - (len(node.label) - 1) * 8 + i * 16 + 5}" text-anchor="middle" font-size="13" '
            f'font-weight="700" fill="{text}">{escape(part)}</text>' for i, part in enumerate(node.label))
        shape = (f'<rect x="{x - HUB_W / 2}" y="{y - HUB_H / 2}" width="{HUB_W}" height="{HUB_H}" rx="10" '
                 f'fill="{tokens.COLORS["background"]}" stroke="{color}" stroke-width="5"/>')
        aria = f"{name}, erste Station öffnen"
    else:
        fill = {OPEN: tokens.COLORS["background"], ANSWERED: color, CURRENT: tokens.METRO_CURRENT}[node.state]
        stroke = text if node.state == CURRENT else color
        top = y - STATION_R - 10 - (len(node.label) - 1) * LABEL_LEADING
        lines = "".join(
            f'<text x="{x}" y="{top + i * LABEL_LEADING}" text-anchor="middle" font-size="13" '
            f'font-weight="{700 if i == 0 else 500}" fill="{text}">{escape(part)}</text>'
            for i, part in enumerate(node.label))
        shape = (f'<circle cx="{x}" cy="{y}" r="{STATION_R}" fill="{fill}" stroke="{stroke}" stroke-width="5"/>')
        aria = f"{name}, {node.state}"
    return (f'<g class="metro-node" data-station="{escape(node.target)}" tabindex="0" role="button" '
            f'aria-label="{aria}"><title>{name}</title>{shape}{lines}</g>')
