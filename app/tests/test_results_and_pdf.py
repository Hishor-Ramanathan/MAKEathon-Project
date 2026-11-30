import json
import re
import zlib
from pathlib import Path

import pytest

import pdf_export
import style
from backend import MOCK_PATH
from demo_case import STECKBRIEF
from formatting import chf, company_name, months, roi_percent, source
from pdf_export import best_ai_option, communication_sheets_pdf
from results import (
    business_case_section,
    first_quick_win,
    key_figures,
    maturity_radar,
    priority_matrix,
    recommendation_reasons,
    roadmap_card,
)
from theme import tokens

MIT_BUSINESS_CASE = Path(__file__).resolve().parent / "fixtures" / "antwort_mit_business_case.json"


@pytest.fixture
def antwort() -> dict:
    """A full run with business case (pipeline «klassisch»), without its Methodenblätter; their PDF pages are
    tested in test_blatt_demo.py. The demo of the Unternehmensebene is tested at the end of this file."""
    answer = json.loads(MIT_BUSINESS_CASE.read_text(encoding="utf-8"))
    answer.pop("methodenblaetter")
    return answer


@pytest.fixture
def without_inter(monkeypatch, tmp_path):
    """Helvetica fallback: Latin-1 only, and its text stays readable in the PDF streams."""
    monkeypatch.setattr(pdf_export, "FONT_DIR", tmp_path)


def test_swiss_formats():
    assert chf(29440) == "29'440 CHF"
    assert months(6.8) == "6.8 Monate"
    assert months(None) == "keine Amortisation"
    assert roi_percent(4.288) == "429 %"
    assert roi_percent(None) == "–"
    assert source({"dokument": "Praxisleitfaden", "seite": "356–358"}) == "Praxisleitfaden, S. 356–358"


def test_radar_closes_the_shape_over_six_dimensions(antwort):
    trace = maturity_radar(antwort["reifegrad"]).data[0]
    assert len(trace.r) == 7 and trace.r[0] == trace.r[-1]
    assert "Governance<br>Einsteiger" in trace.theta


def test_matrix_colours_markers_by_quadrant(antwort):
    figure = priority_matrix(antwort["roadmap"])
    assert {trace.name: trace.marker.color for trace in figure.data} == {
        "Quick Win": tokens.QUADRANT_STYLES["Quick Win"].fill, "Big Bet": tokens.QUADRANT_STYLES["Big Bet"].fill}
    assert len(figure.layout.annotations) == 4


def test_cards_escape_model_text(antwort):
    entry = {**antwort["roadmap"][0], "name": "<script>alert(1)</script>"}
    assert "<script>" not in roadmap_card(1, entry)
    section = business_case_section({**antwort["business_case"], "risiken": ["<b>laut</b>"]})
    assert "&lt;b&gt;laut&lt;/b&gt;" in section and "<b>laut</b>" not in section


def test_key_figures_come_from_the_tools_and_highlight_the_saving(antwort):
    tiles = key_figures(antwort)
    assert "2.2 von 5" in tiles and "Blocker: Governance 1.0" in tiles
    assert "29&#x27;440 CHF" in tiles and "6.8 Monate" in tiles and "429 %" in tiles
    assert tiles.count("fhnw-tile--key") == 1
    assert "Berechnet, nicht geschätzt" in tiles


def test_no_blocker_once_every_dimension_reaches_4(antwort):
    """Tim's case: every quick-check answer at 5 must not show «Blocker: Governance 5.0»."""
    for dimension in antwort["reifegrad"].values():
        dimension["score"] = 5.0
    tiles = key_figures(antwort)
    assert "Blocker:" not in tiles and "kein Blocker (alle Dimensionen ab 4)" in tiles
    antwort["reifegrad"]["Governance"]["score"] = 3.5
    assert "Blocker: Governance 3.5" in key_figures(antwort)


def test_reasons_name_step_rule_and_the_matching_source(antwort):
    reasons = recommendation_reasons(antwort["roadmap"][0], antwort["quellen"])
    assert "KI-4-KMU-Schritt 1.1.6" in reasons
    assert "Auswirkung und Machbarkeit ab 3 ergibt **Quick Win**" in reasons
    assert "Quelle zu diesem Schritt:** Methodenkatalog, S. 12 (1.1.6)" in reasons


def test_first_quick_win_is_the_next_step(antwort):
    assert first_quick_win(antwort["roadmap"])["schritt_id"] == "1.1.6"
    assert first_quick_win([]) is None


def test_pdf_has_summary_charts_and_two_sheets_in_inter(antwort):
    pdf_bytes = communication_sheets_pdf(antwort, STECKBRIEF)
    assert pdf_bytes.startswith(b"%PDF")
    assert len(re.findall(rb"/Type /Page(?!s)", pdf_bytes)) == 4
    assert len(re.findall(rb"/Subtype /Image", pdf_bytes)) == 1  # radar and matrix: the same stub PNG, stored once
    assert re.search(rb"/BaseFont /[A-Z]{6}\+Inter", pdf_bytes)


def test_pdf_names_a_chart_it_could_not_export(antwort, monkeypatch, without_inter):
    monkeypatch.setattr(pdf_export, "figure_png", lambda figure: None)  # no Chrome on this machine
    raw_streams = re.findall(rb"stream\r?\n(.*?)\r?\nendstream", communication_sheets_pdf(antwort, STECKBRIEF), re.S)
    assert any(b"Grafik nicht verf" in _inflate(stream) for stream in raw_streams)


def test_pdf_survives_the_latin1_fallback(antwort, without_inter):
    assert len(re.findall(rb"/Type /Page(?!s)", communication_sheets_pdf(antwort, STECKBRIEF))) == 4


def test_each_pdf_sheet_names_its_own_template(antwort, without_inter):
    raw_streams = re.findall(rb"stream\r?\n(.*?)\r?\nendstream", communication_sheets_pdf(antwort, STECKBRIEF), re.S)
    footers = [match.group(1) for stream in map(_inflate, raw_streams)
               if (match := re.search(rb"Vorlage: Methodenkatalog S\. (\d+)", stream))]
    assert footers == [b"17", b"33"]


def test_pdf_works_without_steckbrief_and_with_missing_numbers(antwort):
    antwort["business_case"].update(amortisation_monate=None, roi_3j=None)
    assert communication_sheets_pdf(antwort, "").startswith(b"%PDF")


def test_best_ai_option_skips_accompanying_measures(antwort):
    roadmap = [antwort["roadmap"][1], antwort["roadmap"][0]]
    assert best_ai_option(roadmap)["schritt_id"] == "1.1.6"


def test_company_name_is_the_first_sentence():
    assert company_name(STECKBRIEF) == "GA Weissenstein GmbH, Solothurn"


@pytest.mark.parametrize("text, background, minimum", [
    (tokens.COLORS["text"], tokens.COLORS["background"], 4.5),
    (tokens.COLORS["text_secondary"], tokens.COLORS["surface"], 4.5),
    (tokens.COLORS["text"], tokens.COLORS["accent"], 4.5),  # primary button
    (tokens.COLORS["text"], tokens.COLORS["accent_hover"], 4.5),
    (tokens.COLORS["text"], tokens.COLORS["line"], 4.5),  # secondary hover
    (tokens.COLORS["text"], tokens.COLORS["badge"], 4.5),
    (tokens.COLORS["muted"], tokens.COLORS["background"], 4.5),  # eyebrow, link hover
    (tokens.COLORS["text"], tokens.COLORS["info_bg"], 4.5),  # alerts carry dark text
    (tokens.COLORS["text"], tokens.COLORS["danger_bg"], 4.5),
    (tokens.COLORS["background"], tokens.COLORS["inverse"], 4.5),  # footer
])
def test_text_colour_pairs_meet_wcag_aa(text, background, minimum):
    assert style.contrast_ratio(text, background) >= minimum


@pytest.mark.parametrize("swatch", [*tokens.QUADRANT_STYLES.values(), *tokens.DECISION_STYLES.values()])
def test_labels_on_colour_meet_large_text_contrast(swatch):
    """Matrix numbers and decision pills are bold and at least 19 px: WCAG large text, 3:1."""
    assert style.contrast_ratio(swatch.text, swatch.fill) >= 3
    assert swatch.icon in tokens.ICONS


def _inflate(stream: bytes) -> bytes:
    """Page content is deflated; the embedded logo and fonts may not be, and do not matter here."""
    try:
        return zlib.decompress(stream)
    except zlib.error:
        return b""


@pytest.fixture
def demo() -> dict:
    return json.loads(MOCK_PATH.read_text(encoding="utf-8"))


def test_unternehmensebene_without_business_case_shows_rank_1(demo):
    tiles = key_figures(demo)
    assert "Rang 1" in tiles and demo["roadmap"][0]["name"] in tiles and "Ersparnis" not in tiles


def test_unternehmensebene_pdf_follows_the_canvas(demo):
    pages = pdf_export.unternehmensebene_pages(demo)
    assert [title for title, _, _ in pages] == ["Zusammenfassung", "1.1 Situation und Erwartungen", "1.2 Portfolio",
                                                "1.3 Fähigkeiten", "1.4 Priorisierung", "KI-Reifegrad"]
    summary = dict(pages[0][2])
    assert summary["Empfehlung: Rang 1"].startswith(demo["roadmap"][0]["name"])
    assert "Prozessebene" in summary["Was dieses Dokument nicht enthält"]
    situation = dict(pages[1][2])
    belege = situation["Herausforderungen, belegt mit Ihren eigenen Worten"]
    assert "«anspruchsvolle Kundschaft im Kundenservice»" in belege
    assert "Einstiegsgespräch" in situation["Ziele und Erwartungen"]  # the demo names no goals: said, not invented
    assert "Pythia rät hier nicht" in dict(pages[2][2])["Hinweis"]
    prio = dict(pages[4][2])
    assert "Machbarkeit: Daten" in prio[f"1. {demo['roadmap'][0]['name']}"]


def test_unternehmensebene_pdf_is_the_canvas_pages_then_the_sheets(demo):
    pdf = communication_sheets_pdf(demo, STECKBRIEF)
    assert pdf.startswith(b"%PDF")
    pages = len(re.findall(rb"/Type /Page\b", pdf))
    assert pages >= 6 + len(demo["methodenblaetter"])  # long parts and charts may wrap to a further page
