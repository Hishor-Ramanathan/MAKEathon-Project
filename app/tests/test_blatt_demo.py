"""GA Weissenstein demo Methodenblätter in app/mock_output.json and their pages in the PDF."""
import json
import re
import sys
import zlib
from pathlib import Path

import pytest

import pdf_export
from backend import MOCK_PATH
from demo_case import STECKBRIEF
from pdf_export import COMPUTED_STEPS, communication_sheets_pdf

REPO = Path(__file__).resolve().parents[2]
AGENTS_DIR = REPO / "agents"
NOT_GENERATED = {"workshop", "roadmap"}
PAGES_BEFORE_SHEETS = 3

sys.path.insert(0, str(AGENTS_DIR))
try:
    from methodenblatt import Methodenblatt, load_vorlagen, validate_blatt
    from schema import PythiaOutput
finally:
    sys.path.remove(str(AGENTS_DIR))


@pytest.fixture(scope="module")
def vorlagen() -> dict[str, dict]:
    return load_vorlagen()


@pytest.fixture
def antwort() -> dict:
    return json.loads(MOCK_PATH.read_text(encoding="utf-8"))


def test_every_demo_sheet_fits_its_vorlage_unchanged(antwort, vorlagen):
    for schritt_id, raw in antwort["methodenblaetter"].items():
        blatt = Methodenblatt.model_validate(raw)
        assert blatt.schritt_id == schritt_id
        assert validate_blatt(blatt, vorlagen[schritt_id]) == blatt, schritt_id


def test_every_generated_vorlage_has_a_demo_sheet(antwort, vorlagen):
    """The demo is a run of the Unternehmensebene: its sheets, BMM4AI (1.1.3) left out as in the canvas."""
    generated = {schritt_id for schritt_id, vorlage in vorlagen.items()
                 if vorlage["typ"] not in NOT_GENERATED and vorlage.get("gruppe") == "unternehmen"}
    assert set(antwort["methodenblaetter"]) == generated - {"1.1.3"}


def test_demo_answer_still_validates(antwort):
    assert len(PythiaOutput.model_validate(antwort).methodenblaetter) == len(antwort["methodenblaetter"])


def test_pdf_has_a_page_per_sheet_with_its_title(antwort, vorlagen, monkeypatch, tmp_path):
    monkeypatch.setattr(pdf_export, "FONT_DIR", tmp_path)  # Helvetica: Latin-1 text stays readable in the streams
    pdf_bytes = communication_sheets_pdf(antwort, STECKBRIEF)
    sheets = set(antwort["methodenblaetter"]) - COMPUTED_STEPS
    assert len(re.findall(rb"/Type /Page(?!s)", pdf_bytes)) >= PAGES_BEFORE_SHEETS + len(sheets)
    text = _page_text(pdf_bytes)
    for schritt_id in sheets:
        assert f"({schritt_id})".encode() in text, schritt_id  # footer «Vorlage: Methodenkatalog S. 7 (1.1.1)»


def _page_text(pdf_bytes: bytes) -> bytes:
    """Streams cut by their /Length: a lazy «stream … endstream» regex can stop inside deflated bytes."""
    text = b""
    for match in re.finditer(rb"/Length (\d+)[^>]*>>\s*stream\r?\n", pdf_bytes):
        try:
            text += zlib.decompress(pdf_bytes[match.end():match.end() + int(match.group(1))])
        except zlib.error:
            continue  # embedded fonts and the logo
    return text.replace(b"\\", b"")  # fpdf2 escapes brackets in text strings
