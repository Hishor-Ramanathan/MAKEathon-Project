"""Click through the app in demo mode with Streamlit's AppTest (no browser, no AWS)."""
import pytest
from streamlit.testing.v1 import AppTest

from demo_case import QUICKCHECK_ANSWERS
from quickcheck import EVALUATION_REQUEST, load_questions, quickcheck_payload
from tests.demo_flow import load_gaw_demo

APP = "../app.py"  # relative to this file, as AppTest.from_file expects
TIMEOUT_S = 30


@pytest.fixture
def app(monkeypatch) -> AppTest:
    monkeypatch.setenv("PYTHIA_USE_MOCK", "1")
    return AppTest.from_file(APP, default_timeout=TIMEOUT_S).run()


@pytest.fixture
def live_app_without_runtime(monkeypatch) -> AppTest:
    """Live mode switched on, but no ARN: the call fails before AWS (an empty value beats app/.env)."""
    monkeypatch.setenv("PYTHIA_USE_MOCK", "0")
    monkeypatch.setenv("PYTHIA_RUNTIME_ARN", "")
    app = AppTest.from_file(APP, default_timeout=TIMEOUT_S).run()
    app.toggle[0].set_value(True)
    return app.run()


def click(app: AppTest, label: str) -> AppTest:
    next(button for button in app.button if button.label == label).click()
    return app.run()


def test_start_page_offers_check_and_demo(app):
    assert not app.exception
    assert app.title[0].value == "Ihr KI-Berater für KMU"
    assert [button.label for button in app.button] == ["Startseite", "Unternehmensebene", "So funktioniert Pythia",
                                                       "Quick-Check", "Vertiefte Variante", "Ergebnis",
                                                       "Quick-Check starten",
                                                       "Vertiefte Variante starten", "Demo-Ergebnis ansehen"]
    assert next(button for button in app.button if button.label == "Ergebnis").disabled  # nothing to show yet
    start_button = next(button for button in app.button if button.label == "Quick-Check starten")
    assert start_button.proto.type == "primary"


def test_demo_mode_is_announced_until_the_switch_goes_live(app):
    assert app.toggle[0].label == "Echte KI-Analyse"
    assert not app.toggle[0].value
    assert app.info[0].value.startswith("**Beispielmodus:**")
    app.toggle[0].set_value(True).run()
    assert not app.info


def test_quickcheck_asks_six_questions_on_one_page_and_goes_to_the_conversation(app):
    click(app, "Quick-Check starten")
    assert len(app.radio) == 6
    assert next(button for button in app.button if button.label == "Auswertung starten").disabled
    for radio in app.radio:
        radio.set_value(radio.options[1])
    app.run()
    assert any("6 von 6 Fragen beantwortet" in markdown.value for markdown in app.markdown)
    click(app, "Auswertung starten")
    assert not app.exception
    assert app.title[0].value == "Ihre KI-Beratung"
    assert app.session_state.answers and all(value == 3 for value in app.session_state.answers.values())
    # the evaluation starts without typing: the answers are the first message, Pythia's result is there
    first = app.session_state.messages[0]["content"]
    assert first.startswith(EVALUATION_REQUEST) and "\nGovernance\n" in first
    assert [message["role"] for message in app.session_state.messages] == ["user", "assistant"]
    assert app.session_state.result and app.chat_input  # the chat stays for follow-up questions


def test_navigation_leads_between_pages_and_keeps_the_answers(app):
    click(app, "Quick-Check starten")
    app.radio[0].set_value(app.radio[0].options[1]).run()
    click(app, "Startseite")
    assert not app.exception
    assert app.title[0].value == "Ihr KI-Berater für KMU"
    assert len(app.session_state.answers) == 1
    click(app, "Quick-Check")
    assert app.title[0].value == "Quick-Check"
    click(app, "Zurück")
    assert app.title[0].value == "Ihr KI-Berater für KMU"


def test_demo_result_button_shows_the_finished_consultation_at_once(app):
    click(app, "Demo-Ergebnis ansehen")
    assert not app.exception
    assert app.title[0].value == "Ihre KI-Beratung"
    assert app.session_state.result.is_demo
    assert [message["role"] for message in app.session_state.messages] == ["user", "assistant"]
    assert app.header[0].value == "GA Weissenstein GmbH, Solothurn"
    click(app, "Startseite")
    assert not next(button for button in app.button if button.label == "Ergebnis").disabled


def test_demo_case_fills_chat_and_results(app):
    load_gaw_demo(app)
    assert not app.exception
    assert app.session_state.messages[0]["content"].startswith("GA Weissenstein GmbH")
    assert quickcheck_payload(load_questions(), app.session_state.answers) == QUICKCHECK_ANSWERS
    assert app.session_state.result.is_demo
    assert any("Beispielmodus" in caption.value for caption in app.caption)
    assert any(subheader.value == "Nächste Schritte" for subheader in app.subheader)
    assert [tab.label for tab in app.tabs] == ["Reifegrad", "Roadmap", "Zusammenfassung", "Fahrplan & Rollen",
                                             "Bericht"]
    assert app.header[0].value == "GA Weissenstein GmbH, Solothurn"
    assert sum(expander.label == "Warum diese Empfehlung?" for expander in app.expander) == 3


def test_chat_message_is_answered(app):
    load_gaw_demo(app)
    app.chat_input[0].set_value("Was kostet der Pilot?").run()
    assert not app.exception
    assert [m["role"] for m in app.session_state.messages] == ["user", "assistant", "user", "assistant"]


def test_failed_live_call_shows_the_cause_and_still_a_result(live_app_without_runtime):
    app = load_gaw_demo(live_app_without_runtime)
    assert not app.exception
    assert "PYTHIA_RUNTIME_ARN ist nicht gesetzt" in app.error[0].value
    assert app.session_state.messages[-1]["content"].startswith("Die KI-Analyse hat nicht geantwortet")
    assert any(subheader.value == "Nächste Schritte" for subheader in app.subheader)
