"""Shared click path to the demo case GA Weissenstein: Quick-Check, demo button, «Auswertung starten»."""
from streamlit.testing.v1 import AppTest

from quickcheck import DEMO_LABEL


def load_gaw_demo(app: AppTest) -> AppTest:
    for label in ("Quick-Check starten", DEMO_LABEL, "Auswertung starten"):
        next(button for button in app.button if button.label == label).click()
        app.run()
    return app
