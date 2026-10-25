"""Results panel built from the Pythia standard output (agents/schema.py::PythiaOutput)."""
from html import escape

import plotly.graph_objects as go
import streamlit as st

import style
from backend import PythiaResult
from formatting import chf, months, roi_percent, source
from pdf_export import communication_sheets_pdf

SCALE = (1, 5)
QUADRANT_THRESHOLD = 3  # same split as tools/prioritize.py
# Corner of the matrix (x = Machbarkeit, y = Auswirkung) where each quadrant's label sits.
QUADRANT_LABEL_POSITIONS = {
    "Quick Win": (5, 5, "right", "top"),
    "Big Bet": (1, 5, "left", "top"),
    "Maybe": (5, 1, "right", "bottom"),
    "Time Sink": (1, 1, "left", "bottom"),
}


def render_results(result: PythiaResult | None, steckbrief: str) -> None:
    if result is None:
        st.info("Hier erscheinen Reifegrad, Roadmap und Business Case, sobald Pythia geantwortet hat.")
        return
    antwort = result.antwort
    if result.error:
        st.error(f"**Live-Runtime nicht erreichbar:** {result.error}. "
                 "Angezeigt wird die Beispielantwort GA Weissenstein.")
    elif result.is_demo:
        st.caption("Demo-Modus · Beispielantwort GA Weissenstein")

    st.subheader("Ergebnis")
    st.markdown(antwort.get("ergebnis", ""))
    st.markdown(antwort.get("begruendung", ""))
    if "confidence" in antwort:
        st.caption(f"Confidence: {antwort['confidence'] * 100:.0f} %")

    maturity_tab, roadmap_tab, business_tab, sources_tab = st.tabs(
        ["Reifegrad", "Roadmap", "Business Case", "Quellen"])
    with maturity_tab:
        st.plotly_chart(maturity_radar(antwort["reifegrad"]), config={"displayModeBar": False})
    with roadmap_tab:
        roadmap = antwort.get("roadmap", [])
        st.plotly_chart(priority_matrix(roadmap), config={"displayModeBar": False})
        for rank, entry in enumerate(roadmap, 1):
            st.markdown(roadmap_card(rank, entry), unsafe_allow_html=True)
    with business_tab:
        st.markdown(business_case_card(antwort.get("business_case", {})), unsafe_allow_html=True)
    with sources_tab:
        quellen = antwort.get("quellen", [])
        st.markdown("\n".join(f"- {source(quelle)}" for quelle in quellen) or "Keine Quellen angegeben.")

    next_steps = antwort.get("naechste_schritte", [])
    if next_steps:
        st.subheader("Nächste Schritte")
        st.markdown("\n".join(f"{i}. {step}" for i, step in enumerate(next_steps, 1)))

    st.download_button("Kommunikationsblätter als PDF", data=communication_sheets_pdf(antwort, steckbrief),
                       file_name="pythia-kommunikationsblaetter.pdf", mime="application/pdf", type="primary",
                       icon=":material/download:")


def maturity_radar(reifegrad: dict) -> go.Figure:
    dimensions = list(reifegrad)
    scores = [reifegrad[d]["score"] for d in dimensions]
    labels = [f"{d}<br>{reifegrad[d]['stufe']}" for d in dimensions]
    hover = [f"{d}: {reifegrad[d]['score']:.1f} ({reifegrad[d]['stufe']})<br>{reifegrad[d].get('begruendung', '')}"
             for d in dimensions]
    red, green, blue = style.hex_to_rgb(style.COLORS["primary"])
    figure = go.Figure(go.Scatterpolar(
        r=[*scores, scores[0]], theta=[*labels, labels[0]],  # repeat the first point to close the shape
        fill="toself", fillcolor=f"rgba({red},{green},{blue},0.2)",
        line={"color": style.COLORS["primary"], "width": 3}, marker={"size": 7},
        text=[*hover, hover[0]], hoverinfo="text", name="Reifegrad",
    ))
    figure.update_layout(
        showlegend=False, height=420,
        polar={"bgcolor": style.COLORS["background"],
               # 0 as origin, so a score of 1 stays visible instead of collapsing into the centre.
               "radialaxis": {"range": [0, SCALE[1]], "tickvals": list(range(SCALE[0], SCALE[1] + 1)),
                              "gridcolor": style.COLORS["line"], "linecolor": style.COLORS["line"]},
               "angularaxis": {"rotation": 90, "direction": "clockwise",  # first dimension at the top
                               "gridcolor": style.COLORS["line"], "linecolor": style.COLORS["line"]}},
    )
    # The two-line label of the top dimension needs more room than the theme's default margin.
    return style.apply_plotly_theme(figure).update_layout(margin_t=70)


def priority_matrix(roadmap: list[dict]) -> go.Figure:
    """Auswirkung × Machbarkeit (step 1.1.6); markers carry the roadmap rank, the cards below the names."""
    figure = go.Figure()
    for quadrant, color in style.QUADRANT_COLORS.items():
        entries = [(rank, e) for rank, e in enumerate(roadmap, 1) if e.get("quadrant") == quadrant]
        if not entries:
            continue
        figure.add_trace(go.Scatter(
            x=[e["machbarkeit"] for _, e in entries], y=[e["auswirkung"] for _, e in entries],
            mode="markers+text", text=[str(rank) for rank, _ in entries], textposition="middle center",
            # Bold 19 px counts as large text, so white on green or blue meets the 3:1 it needs.
            textfont={"color": style.text_color_on(color), "size": 19, "weight": 700},
            marker={"size": 34, "color": color, "line": {"color": style.COLORS["text_secondary"], "width": 1.5}},
            hovertext=[f"{rank}. {e['name']}" for rank, e in entries], hoverinfo="text", name=quadrant,
        ))
    figure.update_layout(
        height=420, showlegend=False,
        xaxis={"title": "Machbarkeit", "range": [SCALE[0] - 0.3, SCALE[1] + 0.3], "dtick": 1,
               "gridcolor": style.COLORS["line"], "zeroline": False},
        yaxis={"title": "Auswirkung", "range": [SCALE[0] - 0.3, SCALE[1] + 0.3], "dtick": 1,
               "gridcolor": style.COLORS["line"], "zeroline": False},
        shapes=[_threshold_line("x"), _threshold_line("y")],
        annotations=[_quadrant_label(name, *position) for name, position in QUADRANT_LABEL_POSITIONS.items()],
    )
    return style.apply_plotly_theme(figure)


def roadmap_card(rank: int, entry: dict) -> str:
    quadrant = entry.get("quadrant", "")
    meta = f"{rank} · Schritt {entry.get('schritt_id', '–')} · {entry.get('umsetzungstyp', '')}"
    return (f'<div class="pythia-card"><div class="pythia-card__meta">{escape(meta)}</div>'
            f'<div class="pythia-card__title">{escape(entry.get("name", ""))}</div>'
            f'{style.badge(quadrant, style.QUADRANT_COLORS.get(quadrant, style.COLORS["disabled"]))}</div>')


def business_case_card(business_case: dict) -> str:
    decision = business_case.get("entscheid", "")
    figures = [("Ersparnis pro Jahr", chf(business_case.get("ersparnis_jahr"))),
               ("Amortisation", months(business_case.get("amortisation_monate"))),
               ("ROI nach 3 Jahren", roi_percent(business_case.get("roi_3j")))]
    figures_html = "".join(f'<div><div class="pythia-figure__label">{label}</div>'
                           f'<div class="pythia-figure__value">{escape(value)}</div></div>' for label, value in figures)
    return (f'<div class="pythia-card"><div class="pythia-card__meta">Entscheid</div>'
            f'{style.pill(decision, style.DECISION_COLORS.get(decision, style.COLORS["disabled"]))}'
            f'<div class="pythia-figures">{figures_html}</div>'
            f'{_html_list("KPIs", business_case.get("kpis", []))}'
            f'{_html_list("Risiken", business_case.get("risiken", []))}'
            f'{_html_list("Mitigation", business_case.get("mitigation", []))}</div>')


def _html_list(title: str, items: list[str]) -> str:
    if not items:
        return ""
    return f"<h4>{title}</h4><ul>{''.join(f'<li>{escape(item)}</li>' for item in items)}</ul>"


def _threshold_line(axis: str) -> dict:
    line = {"type": "line", "line": {"color": style.COLORS["text_secondary"], "width": 1, "dash": "dash"},
            "layer": "below"}
    if axis == "x":
        return {**line, "x0": QUADRANT_THRESHOLD, "x1": QUADRANT_THRESHOLD, "y0": 0, "y1": 1, "yref": "paper"}
    return {**line, "y0": QUADRANT_THRESHOLD, "y1": QUADRANT_THRESHOLD, "x0": 0, "x1": 1, "xref": "paper"}


def _quadrant_label(name: str, x: float, y: float, x_anchor: str, y_anchor: str) -> dict:
    # Dark text plus a coloured square: grey and green text on white would miss the AA contrast.
    color = style.QUADRANT_COLORS[name]
    return {"x": x, "y": y, "xanchor": x_anchor, "yanchor": y_anchor, "showarrow": False,
            "text": f"<span style='color:{color}'>■</span> <b>{name}</b>",
            "font": {"color": style.COLORS["text_secondary"], "size": 13}}
