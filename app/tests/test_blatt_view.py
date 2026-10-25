"""Methodenblätter drawn from their Vorlagen (app/blatt_view.py) and the tab «Bericht»."""
import importlib.util
import json
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

import blatt_view
import style
from theme import tokens

REPO = Path(__file__).resolve().parents[2]
TIMEOUT_S = 30


def _agents_methodenblatt():
    """agents/methodenblatt.py under its own name: as `methodenblatt` it would clash on sys.path."""
    spec = importlib.util.spec_from_file_location("agents_methodenblatt", REPO / "agents" / "methodenblatt.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _blatt(schritt_id: str, inhalt: dict, annahmen: list[str] | None = None) -> dict:
    return {"schritt_id": schritt_id, "inhalt": inhalt, "annahmen": annahmen or [], "quellen": []}


@pytest.fixture
def vorlagen() -> dict[str, dict]:
    return blatt_view.load_vorlagen()


@pytest.fixture
def antwort() -> dict:
    """One sheet of each typ, shaped like agents/methodenblatt.py::Methodenblatt.model_dump()."""
    return {
        "roadmap": [{"name": "Offertassistent", "auswirkung": 4, "machbarkeit": 4, "quadrant": "Quick Win"}],
        "methodenblaetter": {
            "1.1.1": _blatt("1.1.1", {"typ": "raster", "felder": [
                {"titel": "Kundensegmente", "eintraege": ["<b>Gemeinden</b>"]},
                {"titel": "Schlüsselpartner", "eintraege": ["Lieferanten"]},
            ]}, annahmen=["Kanäle aus der Branche abgeleitet"]),
            "1.1.2": _blatt("1.1.2", {"typ": "matrix", "punkte": [
                {"name": "Gartenpflege", "x": 3, "y": 3, "groesse": 4, "begruendung": "Kernmarkt"},
                {"name": "Baumpflege", "x": 2, "y": 4, "groesse": None, "begruendung": "wächst"},
                {"name": "Winterdienst", "x": 4, "y": 2, "groesse": 2, "begruendung": "stabil"},
                {"name": "Teichbau", "x": 1, "y": 1, "groesse": 1, "begruendung": "Nische"},
            ]}),
            "1.1.3": _blatt("1.1.3", {"typ": "graph", "knoten": [
                {"id": "i1", "label": 'Fachkräfte "knapp"', "gruppe": "Influencer"},
                {"id": "a1", "label": "W: Offerten dauern", "gruppe": "Assessment"},
                {"id": "g1", "label": "Schneller offerieren", "gruppe": "Goal"},
            ], "kanten": [{"von": "i1", "nach": "a1", "label": ""}, {"von": "a1", "nach": "g1", "label": "führt zu"}]}),
            "1.1.5": _blatt("1.1.5", {"typ": "tabelle", "zeilen": [
                ["Offertassistent", "Offerieren", "<script>x</script>", "hoch"]]}),
            "1.3.4.3": _blatt("1.3.4.3", {"typ": "abfolge", "karten": [
                {"titel": "Anfrage lesen", "text": "Mail kommt rein", "spalte": "KI"},
                {"titel": "Offerte prüfen", "text": "Entscheid", "spalte": "Mensch"},
            ]}),
        },
    }


@pytest.mark.parametrize(("x", "y", "expected"), [
    (3, 3, "Star"), (2.9, 3, "Question Mark"), (3, 2.9, "Cash Cow"), (2.9, 2.9, "Poor Dog"), (5, 1, "Cash Cow"),
])
def test_matrix_quadrant_splits_at_the_threshold_like_the_agent(vorlagen, x, y, expected):
    vorlage = vorlagen["1.1.2"]
    agents = _agents_methodenblatt()
    punkt = {"name": "P", "x": x, "y": y, "groesse": None, "begruendung": ""}
    assert blatt_view.matrix_quadrant(punkt, vorlage) == expected
    assert agents.matrix_quadrant(agents.MatrixPunkt(**punkt), vorlage) == expected


def test_matrix_figure_labels_all_four_quadrants(antwort, vorlagen):
    figure = blatt_view.matrix_figure(antwort["methodenblaetter"]["1.1.2"], vorlagen["1.1.2"])
    labels = " ".join(annotation.text for annotation in figure.layout.annotations)
    assert all(name in labels for name in tokens.PORTFOLIO_STYLES)
    assert sorted(trace.name for trace in figure.data) == sorted(tokens.PORTFOLIO_STYLES)


def test_matrix_list_names_the_computed_quadrant(antwort, vorlagen):
    html = blatt_view.matrix_list_html(antwort["methodenblaetter"]["1.1.2"], vorlagen["1.1.2"])
    assert "Star" in html and "1. Gartenpflege" in html and "Poor Dog" in html


def test_raster_keeps_the_template_order_and_escapes(antwort, vorlagen):
    html = blatt_view.raster_html(antwort["methodenblaetter"]["1.1.1"], vorlagen["1.1.1"])
    positions = [html.index(f">{feld}<") for feld in vorlagen["1.1.1"]["felder"]]
    assert positions == sorted(positions)
    assert "<b>Gemeinden</b>" not in html and "&lt;b&gt;Gemeinden&lt;/b&gt;" in html
    assert html.count(blatt_view.OPEN_FIELD) == len(vorlagen["1.1.1"]["felder"]) - 2


def test_tabelle_has_the_template_columns_and_escapes(antwort, vorlagen):
    html = blatt_view.tabelle_html(antwort["methodenblaetter"]["1.1.5"], vorlagen["1.1.5"])
    assert all(f">{spalte}<" in html for spalte in vorlagen["1.1.5"]["spalten"])
    assert "<script>" not in html


def test_abfolge_groups_by_lane_in_template_order(antwort, vorlagen):
    html = blatt_view.abfolge_html(antwort["methodenblaetter"]["1.3.4.3"], vorlagen["1.3.4.3"])
    assert html.index(">Mensch<") < html.index(">KI<")  # Vorlage order, not card order
    assert "Schritt 1" in html and "Schritt 2" in html


def test_graph_dot_has_one_cluster_per_group_and_keeps_every_valid_node(antwort, vorlagen):
    vorlage = vorlagen["1.1.3"]
    blatt = antwort["methodenblaetter"]["1.1.3"]
    dot = blatt_view.graph_dot(blatt, vorlage)
    assert all(f"subgraph cluster_{i} " in dot for i in range(len(vorlage["gruppen"])))
    assert f"cluster_{len(vorlage['gruppen'])}" not in dot
    assert all(f'"{k["id"]}" [label=' in dot for k in blatt["inhalt"]["knoten"])
    assert dot.count(" -> ") == len(blatt["inhalt"]["kanten"])
    assert 'Fachkräfte \\"knapp\\"' in dot and 'fontname="Arial"' in dot


def test_graph_dot_leaves_out_nodes_outside_the_groups(vorlagen):
    blatt = _blatt("1.1.3", {"typ": "graph", "knoten": [{"id": "x", "label": "X", "gruppe": "Unbekannt"},
                                                       {"id": "g", "label": "G", "gruppe": "Goal"}],
                             "kanten": [{"von": "x", "nach": "g", "label": ""}]})
    dot = blatt_view.graph_dot(blatt, vorlagen["1.1.3"])
    assert '"x"' not in dot and " -> " not in dot


@pytest.mark.parametrize(("fill", "text"), [
    *((swatch.fill, swatch.text) for swatch in tokens.PORTFOLIO_STYLES.values()),
    *tokens.GRAPH_GROUP_COLORS,
])
def test_sheet_colours_pass_wcag_aa(fill, text):
    assert style.contrast_ratio(text, fill) >= 4.5


def test_sheet_colours_use_fhnw_icons_and_yellow_only_for_star():
    assert {swatch.icon for swatch in tokens.PORTFOLIO_STYLES.values()} <= set(tokens.ICONS)
    yellow = set(tokens.YELLOW.values())
    assert [name for name, swatch in tokens.PORTFOLIO_STYLES.items() if swatch.fill in yellow] == ["Star"]
    assert not {color for pair in tokens.GRAPH_GROUP_COLORS for color in pair} & yellow


def test_report_order_follows_the_ontology_chain(vorlagen):
    knoten = {k["schritt_id"]: k for k in json.loads((REPO / "ontology" / "pythia.json").read_text("utf-8"))["knoten"]}
    chain, current = [], next(sid for sid, k in knoten.items() if k["vorgaenger"] is None)
    while current:
        chain.append(current)
        current = knoten[current]["nachfolger"]
    assert blatt_view.report_order(vorlagen) == chain


def _render_steps(antwort: dict, schritte: list[str]) -> None:
    import blatt_view

    for schritt_id in schritte:
        blatt_view.render_blatt(schritt_id, antwort)


def test_render_blatt_draws_every_typ_workshop_and_missing(antwort):
    schritte = ["1.1.1", "1.1.2", "1.1.3", "1.1.5", "1.1.6", "1.3.4.3", "1.3.3.2", "1.2.1"]
    app = AppTest.from_function(_render_steps, kwargs={"antwort": antwort, "schritte": schritte},
                                default_timeout=TIMEOUT_S).run()
    assert not app.exception
    markdown = " ".join(element.value for element in app.markdown)
    assert "Dieser Schritt braucht einen Workshop" in markdown
    assert blatt_view.MISSING_SHEET in markdown
    assert "Annahmen (nicht vom KMU bestätigt)" in markdown
    assert len(app.get("plotly_chart")) == 2 and len(app.get("graphviz_chart")) == 1


def test_results_view_has_the_tab_bericht(monkeypatch):
    monkeypatch.setenv("PYTHIA_USE_MOCK", "1")
    app = AppTest.from_file("../app.py", default_timeout=TIMEOUT_S).run()
    next(button for button in app.button if button.label == "Beispiel GA Weissenstein laden").click()
    app.run()
    assert not app.exception
    assert "Bericht" in [tab.label for tab in app.tabs]
    assert any(expander.label == "1.1.6 Bewertung strategischer KI-Ziele" for expander in app.expander)


def test_long_graph_labels_wrap_so_they_fit_their_box():
    vorlage = {"gruppen": ["Influencer"]}
    label = "Viele gleiche Anfragen per Telefon, Mail und im Shop"
    blatt = {"inhalt": {"knoten": [{"id": "i1", "gruppe": "Influencer", "label": label}], "kanten": []}}
    assert r'label="Viele gleiche Anfragen per\nTelefon, Mail und im Shop"' in blatt_view.graph_dot(blatt, vorlage)


def test_portfolio_uses_the_fhnw_cow_and_dog_icons():
    assert (tokens.PORTFOLIO_STYLES["Cash Cow"].icon, tokens.PORTFOLIO_STYLES["Poor Dog"].icon) == ("cow", "dog")
