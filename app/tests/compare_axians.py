"""Screenshots of Pythia and the «Axians AI Maturity Check» in the same sizes, for the PR (prompt 2.10 and 4).

Run from the repo root with the app running in demo mode (`cd app && streamlit run app.py`):

    python app/tests/compare_axians.py --label after
    python app/tests/compare_axians.py --label before --only pythia

Needs `pip install playwright` and `playwright install chromium`. Images land in
app/tests/screenshots/<label>/ and stay out of git. At Axians the script stops on the contact form
and types nothing into it.
"""
import argparse
import re
from pathlib import Path

from playwright.sync_api import Page, sync_playwright

PYTHIA_URL = "http://localhost:8501"
AXIANS_URL = "https://axians-ai-maturity-check.lovable.app"
VIEWPORTS = {"desktop": {"width": 1440, "height": 900}, "mobile": {"width": 390, "height": 844}}
SCREENSHOT_DIR = Path(__file__).resolve().parent / "screenshots"
STREAMLIT_IDLE_MS = 1500  # Streamlit has no "done" event; reruns settle well within this
MAX_AXIANS_PAGES = 12


def capture_pythia(page: Page, out: Path) -> None:
    page.goto(PYTHIA_URL)
    page.locator("h1").first.wait_for()
    page.wait_for_timeout(STREAMLIT_IDLE_MS)
    screenshot_whole_app(page, out / "pythia-1-start.png")

    page.get_by_role("button", name=re.compile("Check starten")).click()
    page.get_by_text(re.compile("von 6 Fragen beantwortet")).first.wait_for()
    page.wait_for_timeout(STREAMLIT_IDLE_MS)
    screenshot_whole_app(page, out / "pythia-2-first-question.png")

    page.goto(PYTHIA_URL)  # a fresh session, then the demo case: Quick-Check, demo answers, result
    page.get_by_role("button", name=re.compile("Check starten")).click()
    page.get_by_role("button", name=re.compile("Demo: GA Weissenstein")).click()
    page.get_by_role("button", name=re.compile("Auswertung starten")).click()
    page.get_by_role("tab", name=re.compile("Reifegrad")).first.wait_for(timeout=30_000)
    page.wait_for_timeout(STREAMLIT_IDLE_MS)
    screenshot_whole_app(page, out / "pythia-4-result.png")


def screenshot_whole_app(page: Page, path: Path) -> None:
    """Streamlit scrolls inside stMain, so full_page alone stops at the viewport; the viewport grows instead."""
    viewport = page.viewport_size
    height = page.evaluate("document.querySelector('[data-testid=\"stMain\"]').scrollHeight")
    page.set_viewport_size({"width": viewport["width"], "height": max(height, viewport["height"])})
    page.wait_for_timeout(STREAMLIT_IDLE_MS)
    page.screenshot(path=path, full_page=True)
    page.set_viewport_size(viewport)


def capture_axians(page: Page, out: Path) -> None:
    page.goto(AXIANS_URL)
    page.get_by_role("button", name=re.compile("KI-Reifegrad testen")).wait_for()
    page.screenshot(path=out / "axians-1-start.png", full_page=True)

    page.get_by_role("button", name=re.compile("KI-Reifegrad testen")).click()
    page.get_by_role("radiogroup").first.wait_for()
    page.screenshot(path=out / "axians-2-first-question.png", full_page=True)

    for _ in range(MAX_AXIANS_PAGES):
        if page.locator("input[type=email]").count():
            break
        for group in page.get_by_role("radiogroup").all():
            group.get_by_role("radio").first.click()
        page.get_by_role("button", name=re.compile("Weiter|Nächste|Ergebnis|Auswerten|Abschliessen", re.I)).last.click()
        page.wait_for_timeout(500)
    page.screenshot(path=out / "axians-3-contact-form.png", full_page=True)  # stop here: nothing is typed


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--label", default="after", help="sub-folder, e.g. before or after")
    parser.add_argument("--only", choices=["pythia", "axians"], help="capture one app only")
    args = parser.parse_args()

    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        for name, viewport in VIEWPORTS.items():
            out = SCREENSHOT_DIR / args.label / name
            out.mkdir(parents=True, exist_ok=True)
            for app, capture in (("pythia", capture_pythia), ("axians", capture_axians)):
                if args.only in (None, app):
                    page = browser.new_page(viewport=viewport)
                    capture(page, out)
                    page.close()
            print(f"{name}: {out}")
        browser.close()


if __name__ == "__main__":
    main()
