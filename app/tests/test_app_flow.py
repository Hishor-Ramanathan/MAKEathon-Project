"""Click through the app in demo mode with Streamlit's AppTest (no browser, no AWS)."""
import pytest
from streamlit.testing.v1 import AppTest

APP = "../app.py"  # relative to this file, as AppTest.from_file expects
TIMEOUT_S = 30


@pytest.fixture
def app(monkeypatch) -> AppTest:
    monkeypatch.setenv("PYTHIA_USE_MOCK", "1")
    return AppTest.from_file(APP, default_timeout=TIMEOUT_S).run()


def click(app: AppTest, label: str) -> AppTest:
    next(button for button in app.button if button.label == label).click()
    return app.run()


def test_start_page_offers_check_and_demo(app):
    assert not app.exception
    assert app.title[0].value == "Wo steht Ihr KMU mit KI?"
    assert {"Check starten", "Beispiel GA Weissenstein laden"} <= {button.label for button in app.button}


def test_quickcheck_walks_through_six_dimensions_to_the_conversation(app):
    click(app, "Check starten")
    for step in range(1, 7):
        assert f"Dimension {step} von 6" in app.get("progress")[0].proto.text
        for radio in app.radio:
            radio.set_value(radio.options[1])
        app.run()
        click(app, "Auswertung starten" if step == 6 else "Weiter")
    assert not app.exception
    assert app.title[0].value == "Ihre KI-Beratung"
    assert app.session_state.answers and all(value == 3 for value in app.session_state.answers.values())


def test_next_is_disabled_until_the_dimension_is_answered(app):
    click(app, "Check starten")
    assert next(button for button in app.button if button.label == "Weiter").disabled


def test_demo_case_fills_chat_and_results(app):
    click(app, "Beispiel GA Weissenstein laden")
    assert not app.exception
    assert app.session_state.messages[0]["content"].startswith("GA Weissenstein GmbH")
    assert app.session_state.result.is_demo
    assert any("Demo-Modus" in caption.value for caption in app.caption)
    assert any(subheader.value == "Nächste Schritte" for subheader in app.subheader)


def test_chat_message_is_answered(app):
    click(app, "Beispiel GA Weissenstein laden")
    app.chat_input[0].set_value("Was kostet der Pilot?").run()
    assert not app.exception
    assert [m["role"] for m in app.session_state.messages] == ["user", "assistant", "user", "assistant"]
