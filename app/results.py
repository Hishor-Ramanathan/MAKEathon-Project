"""Results panel built from the Pythia standard output (agents/schema.py::PythiaOutput)."""
from html import escape
from statistics import mean

import plotly.graph_objects as go
import streamlit as st

import blatt_view  # plain module import: blatt_view imports results for step 1.1.6
import pdf_export  # plain module import: pdf_export draws this module's charts
import style
from backend import PythiaResult
from fahrplan import render_fahrplan
from formatting import chf, company_name, months, roi_percent, source
from theme import tokens

SCALE = (1, 5)
QUADRANT_THRESHOLD = 3  # same split as tools/prioritize.py
# A dimension at 4 or more blocks nothing, as the runtime decides since PR #40 (agents/pythia.py).
BLOCKER_BELOW = 4
QUADRANT_RULES = {
    "Quick Win": "Auswirkung und Machbarkeit ab 3",
    "Big Bet": "Auswirkung ab 3, Machbarkeit unter 3",
    "Maybe": "Auswirkung unter 3, Machbarkeit ab 3",
    "Time Sink": "Auswirkung und Machbarkeit unter 3",
}
TABS = ("Reifegrad", "Roadmap", "Business Case", "Entscheid", "Fahrplan & Rollen", "Bericht")
# A run that stops at the Unternehmensebene has no business case: its summary takes the place of the decision.
TABS_UNTERNEHMENSEBENE = ("Reifegrad", "Roadmap", "Zusammenfassung", "Fahrplan & Rollen", "Bericht")
ROADMAP_STEP = "1.1.6"  # drawn from the roadmap, so it is in every report
RADAR_FILL_OPACITY = 0.45
# Corner of the matrix (x = Machbarkeit, y = Auswirkung) where each quadrant's label sits.
QUADRANT_LABEL_POSITIONS = {
    "Quick Win": (5, 5, "right", "top"),
    "Big Bet": (1, 5, "left", "top"),
    "Maybe": (5, 1, "right", "bottom"),
    "Time Sink": (1, 1, "left", "bottom"),
}


def render_results(result: PythiaResult | None, steckbrief: str) -> None:
    if result is None:
        st.markdown(style.eyebrow("Ergebnis") + '<p class="fhnw-small">Hier erscheinen Reifegrad, Roadmap, '
                    "Business Case und Entscheid, sobald Pythia geantwortet hat.</p>", unsafe_allow_html=True)
        return
    antwort = result.antwort
    if result.error:
        st.error(f"**KI-Analyse nicht erreichbar:** {result.error}. "
                 "Angezeigt wird die Beispielberatung GA Weissenstein.")
    elif result.is_demo:
        st.caption("Beispielmodus · Beratung der Beispielfirma GA Weissenstein")

    st.markdown(style.eyebrow("Ergebnis für"), unsafe_allow_html=True)
    st.header(company_name(steckbrief) or "Ihr Unternehmen", anchor=False)
    st.markdown(f'<p class="fhnw-lead">{escape(antwort.get("ergebnis", ""))}</p>', unsafe_allow_html=True)
    if "confidence" in antwort:
        st.caption(f"Sicherheit laut Pythia: {antwort['confidence'] * 100:.0f} % (geschätzt, sinkt bei fehlenden "
                   "Angaben)")
    st.markdown(key_figures(antwort), unsafe_allow_html=True)

    labels = TABS if antwort.get("business_case") else TABS_UNTERNEHMENSEBENE
    tabs = dict(zip(labels, st.tabs(list(labels))))
    with tabs["Reifegrad"]:
        st.plotly_chart(maturity_radar(antwort["reifegrad"]), config={"displayModeBar": False})
        st.markdown(maturity_table(antwort["reifegrad"]), unsafe_allow_html=True)
    with tabs["Roadmap"]:
        _render_roadmap(antwort.get("roadmap", []), antwort.get("quellen", []))
    if "Business Case" in tabs:
        with tabs["Business Case"]:
            st.markdown(business_case_section(antwort["business_case"]), unsafe_allow_html=True)
    with tabs.get("Entscheid", tabs.get("Zusammenfassung")):
        _render_decision(antwort)
    with tabs["Fahrplan & Rollen"]:
        render_fahrplan(antwort)
    with tabs["Bericht"]:
        _render_report(antwort)

    with st.expander("Quellen dieser Analyse"):
        quellen = antwort.get("quellen", [])
        st.markdown("\n".join(f"- {source(quelle)}" for quelle in quellen) or "Keine Quellen angegeben.")
    # a callable: the PDF (with its chart images, a few seconds) is built only when the button is clicked
    st.download_button("Ergebnis als PDF herunterladen",
                       data=lambda: pdf_export.communication_sheets_pdf(antwort, steckbrief),
                       file_name="pythia-ergebnis.pdf", mime="application/pdf", type="primary")


def key_figures(antwort: dict) -> str:
    """Tiles above the tabs; every number comes from a tool (maturity_score, roi_calc), not from the model."""
    reifegrad = antwort.get("reifegrad", {})
    business_case = antwort.get("business_case") or {}
    tiles = []
    if reifegrad:
        # Ties go to the later dimension, like tools/maturity_score.py picks its blocker.
        blocker = min(reversed(list(reifegrad)), key=lambda dimension: reifegrad[dimension]["score"])
        average = mean(value["score"] for value in reifegrad.values())
        weakest = reifegrad[blocker]["score"]
        note = (f"Blocker: {blocker} {weakest:.1f}" if weakest < BLOCKER_BELOW
                else f"kein Blocker (alle Dimensionen ab {BLOCKER_BELOW})")
        tiles.append(style.Tile("Reifegrad Ø", f"{average:.1f} von 5", "speedometer", note=note))
    if not business_case:  # Unternehmensebene: rank 1 instead of money, the amounts come from the Prozessebene
        roadmap = antwort.get("roadmap", [])
        if roadmap:
            tiles.append(style.Tile("Rang 1", roadmap[0]["name"], "target", is_key=True, is_text=True,
                                    note=roadmap[0]["quadrant"]))
        computed = (f'<p class="fhnw-computed">{style.icon("check")}Berechnet, nicht geschätzt: Reifegrad, Quadrant '
                    "und Rang rechnet Pythia mit festen Formeln, nicht das Sprachmodell.</p>")
        return style.kpi_tiles(tiles) + computed
    tiles += [
        style.Tile("Ersparnis pro Jahr", chf(business_case.get("ersparnis_jahr")), "grow-money", is_key=True),
        style.Tile("Amortisation", months(business_case.get("amortisation_monate")), "stopwatch"),
        style.Tile("ROI nach 3 Jahren", roi_percent(business_case.get("roi_3j")), "bar-chart-increase"),
    ]
    computed = (f'<p class="fhnw-computed">{style.icon("check")}Berechnet, nicht geschätzt: Reifegrad, '
                "Ersparnis, Amortisation und ROI rechnet Pythia mit festen Formeln, nicht das Sprachmodell.</p>")
    return style.kpi_tiles(tiles) + computed


def maturity_radar(reifegrad: dict) -> go.Figure:
    """Yellow is the main series as a filled area; the outline is dark, a yellow line on white would vanish."""
    dimensions = list(reifegrad)
    scores = [reifegrad[d]["score"] for d in dimensions]
    labels = [f"{d}<br>{reifegrad[d]['stufe']}" for d in dimensions]
    hover = [f"{d}: {reifegrad[d]['score']:.1f} ({reifegrad[d]['stufe']})<br>{reifegrad[d].get('begruendung', '')}"
             for d in dimensions]
    colors = tokens.COLORS
    red, green, blue = style.hex_to_rgb(colors["accent"])
    figure = go.Figure(go.Scatterpolar(
        r=[*scores, scores[0]], theta=[*labels, labels[0]],  # repeat the first point to close the shape
        fill="toself", fillcolor=f"rgba({red},{green},{blue},{RADAR_FILL_OPACITY})",
        line={"color": colors["text"], "width": 2}, marker={"size": 7, "color": colors["text"]},
        text=[*hover, hover[0]], hoverinfo="text", name="Reifegrad",
    ))
    figure.update_layout(
        showlegend=False, height=420,
        polar={"bgcolor": colors["background"],
               # 0 as origin, so a score of 1 stays visible instead of collapsing into the centre.
               "radialaxis": {"range": [0, SCALE[1]], "tickvals": list(range(SCALE[0], SCALE[1] + 1)),
                              "gridcolor": colors["line"], "linecolor": colors["line"]},
               "angularaxis": {"rotation": 90, "direction": "clockwise",  # first dimension at the top
                               "gridcolor": colors["line"], "linecolor": colors["line"]}},
    )
    # The two-line labels around the circle need more room than the theme's default margin, also at 390 px.
    return style.apply_plotly_theme(figure).update_layout(margin={"t": 70, "b": 70, "l": 85, "r": 85})


def maturity_table(reifegrad: dict) -> str:
    """Table «Mit Linien»: every score with its stage and reason, so the radar is traceable."""
    rows = "".join(
        f'<tr><th scope="row">{escape(dimension)}</th><td class="fhnw-num">{value["score"]:.1f}</td>'
        f'<td>{escape(value["stufe"])}</td><td>{escape(value.get("begruendung", ""))}</td></tr>'
        for dimension, value in reifegrad.items())
    return ('<div class="fhnw-table-wrap"><table class="fhnw-table"><thead><tr><th scope="col">Dimension</th>'
            '<th scope="col">Wert</th><th scope="col">Stufe</th><th scope="col">Begründung</th></tr></thead>'
            f"<tbody>{rows}</tbody></table></div>")


def priority_matrix(roadmap: list[dict]) -> go.Figure:
    """Auswirkung × Machbarkeit (step 1.1.6); markers carry the roadmap rank, the cards below the names."""
    colors = tokens.COLORS
    figure = go.Figure()
    for quadrant, swatch in tokens.QUADRANT_STYLES.items():
        entries = [(rank, e) for rank, e in enumerate(roadmap, 1) if e.get("quadrant") == quadrant]
        if not entries:
            continue
        figure.add_trace(go.Scatter(
            x=[e["machbarkeit"] for _, e in entries], y=[e["auswirkung"] for _, e in entries],
            mode="markers+text", text=[str(rank) for rank, _ in entries], textposition="middle center",
            textfont={"color": swatch.text, "size": 19, "weight": 700},
            marker={"size": 34, "color": swatch.fill, "symbol": "square",
                    "line": {"color": swatch.border or colors["text"], "width": 1.5}},
            hovertext=[f"{rank}. {e['name']}" for rank, e in entries], hoverinfo="text", name=quadrant,
        ))
    figure.update_layout(
        height=420, showlegend=False,
        xaxis={"title": "Machbarkeit", "range": [SCALE[0] - 0.3, SCALE[1] + 0.3], "dtick": 1,
               "gridcolor": colors["line"], "zeroline": False},
        yaxis={"title": "Auswirkung", "range": [SCALE[0] - 0.3, SCALE[1] + 0.3], "dtick": 1,
               "gridcolor": colors["line"], "zeroline": False},
        shapes=[_threshold_line("x"), _threshold_line("y")],
        annotations=[_quadrant_label(name, *position) for name, position in QUADRANT_LABEL_POSITIONS.items()],
    )
    return style.apply_plotly_theme(figure)


def roadmap_card(rank: int, entry: dict) -> str:
    quadrant = entry.get("quadrant", "")
    swatch = tokens.QUADRANT_STYLES.get(quadrant, tokens.UNKNOWN_STYLE)
    meta = f"Rang {rank} · KI-4-KMU-Schritt {entry.get('schritt_id', '–')} · {entry.get('umsetzungstyp', '')}"
    return (f'<article class="fhnw-card">{style.badge(quadrant, swatch.icon)}'
            f'<p class="fhnw-card__meta">{escape(meta)}</p>'
            f'<p class="fhnw-card__title">{escape(entry.get("name", ""))}</p></article>')


def recommendation_reasons(entry: dict, quellen: list[dict]) -> str:
    """«Warum diese Empfehlung?»: step, rule and sources; the schema has no source per recommendation."""
    step = str(entry.get("schritt_id", ""))
    quadrant = entry.get("quadrant", "")
    step_sources = [q for q in quellen if step and f"({step})" in str(q.get("seite", ""))]
    other_sources = [q for q in quellen if q not in step_sources]
    lines = [
        f"- **KI-4-KMU-Schritt {step or '–'}**, Umsetzungstyp {entry.get('umsetzungstyp', '–')}",
        f"- **Auswirkung {entry.get('auswirkung', 0):.1f} von 5, Machbarkeit {entry.get('machbarkeit', 0):.1f} "
        f"von 5:** {QUADRANT_RULES.get(quadrant, 'keine Regel')} ergibt **{quadrant}** "
        "(Regel des Tools prioritize, berechnet)",
    ]
    if step_sources:
        lines.append("- **Quelle zu diesem Schritt:** " + " · ".join(source(q) for q in step_sources))
    if other_sources:
        lines.append("- **Weitere Quellen der Analyse:** " + " · ".join(source(q) for q in other_sources))
    return "\n".join(lines)


def business_case_section(business_case: dict) -> str:
    return (_html_list("KPIs (Balanced Scorecard)", "bar-chart-increase", business_case.get("kpis", []))
            + _html_list("Risiken", "alert", business_case.get("risiken", []))
            + _html_list("Mitigation", "check", business_case.get("mitigation", []))
            or '<p class="fhnw-small">Noch kein Business Case.</p>')


def first_quick_win(roadmap: list[dict]) -> dict | None:
    return next((entry for entry in roadmap if entry.get("quadrant") == "Quick Win"), None)


def _render_roadmap(roadmap: list[dict], quellen: list[dict]) -> None:
    if not roadmap:
        st.markdown('<p class="fhnw-small">Noch keine Empfehlungen.</p>', unsafe_allow_html=True)
        return
    st.plotly_chart(priority_matrix(roadmap), config={"displayModeBar": False})
    for rank, entry in enumerate(roadmap, 1):
        st.markdown(roadmap_card(rank, entry), unsafe_allow_html=True)
        with st.expander("Warum diese Empfehlung?"):
            st.markdown(recommendation_reasons(entry, quellen))


def _render_decision(antwort: dict) -> None:
    business_case = antwort.get("business_case")
    if business_case:
        st.markdown(style.decision_pill(business_case.get("entscheid", "")), unsafe_allow_html=True)
    st.markdown(antwort.get("begruendung", ""))
    quick_win = first_quick_win(antwort.get("roadmap", []))
    if quick_win:
        st.markdown(f'<div class="fhnw-callout">{style.icon("round-arrow-right")}<div><strong>Der nächste Schritt ist '
                    f'der erste Quick Win:</strong> {escape(quick_win["name"])}</div></div>', unsafe_allow_html=True)
    next_steps = antwort.get("naechste_schritte", [])
    if next_steps:
        st.subheader("Nächste Schritte", anchor=False)
        st.markdown("\n".join(f"{i}. {step}" for i, step in enumerate(next_steps, 1)))
    open_questions = antwort.get("offene_fragen", [])
    if open_questions:
        st.subheader("Offene Fragen", anchor=False)
        st.markdown("\n".join(f"- {question}" for question in open_questions))


def _render_report(antwort: dict) -> None:
    """Every generated sheet plus the roadmap matrix, in Fahrplan order; workshop steps are left out."""
    blaetter = antwort.get("methodenblaetter", {})
    st.markdown('<p class="fhnw-small">Methodenblätter nach dem Fahrplan der KI-4-KMU-Methode (vereinfachte '
                "Variante). Workshop-Schritte sind nicht erstellt.</p>", unsafe_allow_html=True)
    if not blaetter:
        st.markdown('<p class="fhnw-small">Für diese Analyse hat Pythia keine Methodenblätter erstellt.</p>',
                    unsafe_allow_html=True)
    vorlagen = blatt_view.load_vorlagen()
    for schritt_id in blatt_view.report_order(vorlagen):
        if schritt_id in blaetter or schritt_id == ROADMAP_STEP:
            with st.expander(f"{schritt_id} {vorlagen[schritt_id]['titel']}"):
                blatt_view.render_blatt(schritt_id, antwort, key="bericht")


def _html_list(title: str, icon_name: str, items: list[str]) -> str:
    if not items:
        return ""
    return (f'<p class="fhnw-list-title">{style.icon(icon_name)}{escape(title)}</p><ul class="fhnw-list">'
            f"{''.join(f'<li>{escape(item)}</li>' for item in items)}</ul>")


def _threshold_line(axis: str) -> dict:
    line = {"type": "line", "line": {"color": tokens.COLORS["text_secondary"], "width": 1, "dash": "dash"},
            "layer": "below"}
    if axis == "x":
        return {**line, "x0": QUADRANT_THRESHOLD, "x1": QUADRANT_THRESHOLD, "y0": 0, "y1": 1, "yref": "paper"}
    return {**line, "y0": QUADRANT_THRESHOLD, "y1": QUADRANT_THRESHOLD, "x0": 0, "x1": 1, "xref": "paper"}


def _quadrant_label(name: str, x: float, y: float, x_anchor: str, y_anchor: str) -> dict:
    # Dark text plus a square in the quadrant's colour: yellow or grey text on white would miss AA.
    swatch = tokens.QUADRANT_STYLES[name]
    return {"x": x, "y": y, "xanchor": x_anchor, "yanchor": y_anchor, "showarrow": False,
            "text": f"<span style='color:{swatch.border or swatch.fill}'>■</span> <b>{name}</b>",
            "font": {"color": tokens.COLORS["text_secondary"], "size": 13}}
