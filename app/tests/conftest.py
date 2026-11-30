import pytest


@pytest.fixture(autouse=True)
def no_model_keys(monkeypatch):
    """app.py loads app/.env; empty keys stay empty (load_dotenv does not override), so no test starts a paid
    Gemini or LiteLLM run. Tests that need a key set it themselves."""
    for name in ("GOOGLE_API_KEY", "LITELLM_BASE_URL", "LITELLM_API_KEY"):
        monkeypatch.setenv(name, "")


def _tiny_png() -> bytes:
    from io import BytesIO

    from PIL import Image  # comes with fpdf2
    buffer = BytesIO()
    Image.new("RGB", (2, 2), "white").save(buffer, "PNG")
    return buffer.getvalue()


@pytest.fixture(autouse=True)
def charts_without_chrome(monkeypatch):
    """Tests check that charts land in the PDF without starting Chrome: every chart is the same tiny PNG."""
    import pdf_export
    png = _tiny_png()
    monkeypatch.setattr(pdf_export, "figure_png", lambda figure: png)
