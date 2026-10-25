"""Durchgänge of a signed-in company in the left column (AppTest in demo mode, Cognito faked, store in tmp_path)."""
import json

import pytest
from streamlit.testing.v1 import AppTest

import answer_store
from auth import Account
from backend import MOCK_PATH
from durchgaenge import index_key, list_runs, run_entry
from tests.demo_flow import load_gaw_demo

APP = "../app.py"
TIMEOUT_S = 30
ACCOUNT = Account("info@gaw.ch", "GA Weissenstein", "b" * 32)


class FakeAuth:
    def sign_in(self, email, password):
        return ACCOUNT


@pytest.fixture(autouse=True)
def local_store(monkeypatch, tmp_path):
    monkeypatch.delenv(answer_store.TABLE_ENV, raising=False)
    monkeypatch.setattr(answer_store, "LOCAL_DIR", tmp_path)
    monkeypatch.setenv("PYTHIA_USE_MOCK", "1")
    return tmp_path


@pytest.fixture
def login_on(monkeypatch):
    for target in ("auth.cognito_auth", "fragebogen.cognito_auth", "durchgaenge.cognito_auth"):
        monkeypatch.setattr(target, lambda: FakeAuth())


def signed_in_app() -> AppTest:
    app = AppTest.from_file(APP, default_timeout=TIMEOUT_S)
    app.session_state.account = ACCOUNT
    return app.run()


def back_to_start(app: AppTest) -> AppTest:
    app.session_state.page = "start"
    return app.run()


def sidebar_labels(app: AppTest) -> list[str]:
    return [button.label for button in app.sidebar.button]


def test_entry_shows_the_average_reifegrad_and_the_decision():
    antwort = json.loads(MOCK_PATH.read_text(encoding="utf-8"))
    entry = run_entry("c" * 32, "Quick-Check", antwort, demo=True, zeitpunkt="2026-10-25T13:05:00+00:00")
    assert (entry.reifegrad, entry.entscheid) == ("2,2 von 5", "Go")
    assert entry.when == "25.10.2026, 14:05"  # Swiss winter time
    assert entry.summary == "Reifegrad 2,2 von 5 · Go · Demo"


def test_every_check_of_a_signed_in_company_becomes_a_durchgang(login_on):
    app = load_gaw_demo(signed_in_app())
    assert not app.exception
    runs = list_runs(ACCOUNT)
    assert [run.art for run in runs] == ["Quick-Check"]
    assert "Abmelden" in sidebar_labels(app) and "Geöffnet" in sidebar_labels(app)

    app.chat_input[0].set_value("Was kostet der Pilot?").run()  # a follow-up updates the same run
    assert len(list_runs(ACCOUNT)) == 1
    assert len(answer_store.load_progress(runs[0].id)["messages"]) == 4

    app = load_gaw_demo(back_to_start(app))  # months later: the same check again
    assert len(list_runs(ACCOUNT)) == 2
    assert sidebar_labels(app).count("Öffnen") == 1


def test_an_earlier_durchgang_opens_with_its_chat(login_on):
    app = load_gaw_demo(signed_in_app())
    app.chat_input[0].set_value("Was kostet der Pilot?").run()
    first = list_runs(ACCOUNT)[0]
    first_answers = dict(app.session_state.answers)
    app = load_gaw_demo(back_to_start(app))
    assert len(app.session_state.messages) == 2
    app.session_state.answers = {}  # another check in between

    next(button for button in app.sidebar.button if button.label == "Öffnen").click()
    app.run()
    assert app.session_state.current_run_id == first.id
    assert [message["role"] for message in app.session_state.messages] == ["user", "assistant", "user", "assistant"]
    assert app.session_state.answers == first_answers  # a follow-up sends that run's Quick-Check


def test_the_vertiefte_variante_is_its_own_kind_of_durchgang(login_on):
    app = signed_in_app()
    next(button for button in app.button if button.label == "Vertiefte Variante starten").click()
    app.run()
    next(button for button in app.button if button.label == "Demo: GA Weissenstein ausfüllen").click()
    app.run()
    next(button for button in app.button if button.label == "Übersicht und an Pythia übergeben").click()
    app.run()
    next(button for button in app.button if button.label == "An Pythia übergeben").click()
    app.run()
    assert [run.art for run in list_runs(ACCOUNT)] == ["Vertiefte Variante"]


def test_signing_in_from_the_quick_check_returns_to_it(login_on):
    app = AppTest.from_file(APP, default_timeout=TIMEOUT_S).run()
    next(button for button in app.button if button.label == "Quick-Check starten").click()
    app.run()
    assert sidebar_labels(app) == ["Anmelden"]
    next(button for button in app.sidebar.button if button.label == "Anmelden").click()
    app.run()
    assert app.title[0].value == "Firma anmelden"
    app.text_input(key="login_email").input(ACCOUNT.email)
    app.text_input(key="login_password").input("Geheim123")
    next(button for button in app.button if button.label == "Anmelden").click()
    app.run()
    assert app.title[0].value == "Quick-Check"
    assert "Abmelden" in sidebar_labels(app)


def test_without_login_nothing_is_saved_and_there_is_no_column(local_store):
    app = load_gaw_demo(AppTest.from_file(APP, default_timeout=TIMEOUT_S).run())
    assert not app.exception
    assert not app.sidebar.button
    assert list(local_store.iterdir()) == []


def test_a_failed_live_call_is_no_durchgang(login_on, monkeypatch):
    monkeypatch.setenv("PYTHIA_USE_MOCK", "0")
    monkeypatch.setenv("PYTHIA_RUNTIME_ARN", "")
    app = AppTest.from_file(APP, default_timeout=TIMEOUT_S)
    app.session_state.account = ACCOUNT
    app.run()
    app.toggle[0].set_value(True).run()
    app = load_gaw_demo(app)
    assert app.session_state.result.error
    assert list_runs(ACCOUNT) == []
    assert answer_store.load_progress(index_key(ACCOUNT)) is None


def test_signing_out_clears_the_open_result(login_on):
    app = load_gaw_demo(signed_in_app())
    agent_session = app.session_state.session_id
    next(button for button in app.sidebar.button if button.label == "Abmelden").click()
    app.run()
    assert app.session_state.account is None
    assert app.session_state.page == "start"
    assert app.session_state.messages == [] and app.session_state.result is None
    assert app.session_state.answers == {} and app.session_state.fragebogen_answers == {}
    assert app.session_state.session_id != agent_session  # the next company gets its own agent session
