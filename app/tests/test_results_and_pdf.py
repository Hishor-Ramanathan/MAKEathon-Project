import json
import re
import zlib

import pytest

import style
from backend import MOCK_PATH
from demo_case import STECKBRIEF
from formatting import chf, months, roi_percent, source
from pdf_export import best_ai_option, communication_sheets_pdf, company_name
from results import business_case_card, maturity_radar, priority_matrix, roadmap_card


@pytest.fixture
def antwort() -> dict:
    return json.loads(MOCK_PATH.read_text(encoding="utf-8"))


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
        "Quick Win": style.QUADRANT_COLORS["Quick Win"], "Big Bet": style.QUADRANT_COLORS["Big Bet"]}
    assert len(figure.layout.annotations) == 4


def test_cards_escape_model_text(antwort):
    entry = {**antwort["roadmap"][0], "name": "<script>alert(1)</script>"}
    assert "<script>" not in roadmap_card(1, entry)
    card = business_case_card(antwort["business_case"])
    assert "29&#x27;440 CHF" in card and "429 %" in card and "Go" in card


def test_pdf_has_two_pages_and_survives_the_latin1_fallback(antwort):
    pdf_bytes = communication_sheets_pdf(antwort, STECKBRIEF)
    assert pdf_bytes.startswith(b"%PDF")
    assert len(re.findall(rb"/Type /Page(?!s)", pdf_bytes)) == 2


def test_each_pdf_page_names_its_own_template(antwort):
    streams = [zlib.decompress(stream) for stream in re.findall(
        rb"stream\r?\n(.*?)\r?\nendstream", communication_sheets_pdf(antwort, STECKBRIEF), re.S)]
    footers = [re.search(rb"Vorlage: Methodenkatalog S\. (\d+)", stream).group(1) for stream in streams]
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
    (style.COLORS["text"], style.COLORS["background"], 4.5),
    (style.COLORS["text_secondary"], style.COLORS["surface"], 4.5),
    (style.COLORS["background"], style.COLORS["primary"], 4.5),  # primary buttons
    (style.COLORS["text"], style.COLORS["accent"], 4.5),
    (style.COLORS["text"], style.COLORS["warning"], 4.5),
    # Filled pills and matrix numbers are bold and >= 19 px: WCAG large text, 3:1.
    (style.COLORS["background"], style.COLORS["success"], 3),
    (style.COLORS["background"], style.COLORS["info"], 3),
    (style.COLORS["background"], style.COLORS["error"], 3),
])
def test_text_colour_pairs_meet_wcag_aa(text, background, minimum):
    assert style.contrast_ratio(text, background) >= minimum


def test_pill_text_colour_follows_the_contrast_rule():
    assert style.text_color_on(style.COLORS["warning"]) == style.COLORS["text"]
    assert style.text_color_on(style.COLORS["accent"]) == style.COLORS["text"]
    assert style.text_color_on(style.COLORS["primary"]) == style.COLORS["background"]
