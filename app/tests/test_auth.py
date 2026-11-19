"""Company accounts: Cognito calls (botocore Stubber, no AWS) and the login gate of the Fragebogen (AppTest)."""
import boto3
import pytest
from botocore.stub import Stubber
from streamlit.testing.v1 import AppTest

import answer_store
import auth
from auth import Account, AuthError, CognitoAuth
from fragebogen import CORE, QUESTION

APP = "../app.py"
TIMEOUT_S = 30
CLIENT_ID = "abc123client"
POOL_ID = "us-east-1_pool"
SUB = "0f8fad5b-d9cb-469f-a165-70867728950e"
EMAIL = "info@weissenstein.ch"


@pytest.fixture
def cognito():
    client = boto3.client("cognito-idp", region_name="us-east-1", aws_access_key_id="x", aws_secret_access_key="x")
    with Stubber(client) as stubber:
        yield client, stubber
        stubber.assert_no_pending_responses()


def expect_sign_in(stubber):
    stubber.add_response("initiate_auth", {"AuthenticationResult": {"AccessToken": "token"}}, {
        "ClientId": CLIENT_ID, "AuthFlow": "USER_PASSWORD_AUTH",
        "AuthParameters": {"USERNAME": EMAIL, "PASSWORD": "Geheim123"}})
    stubber.add_response("get_user", {"Username": SUB, "UserAttributes": [
        {"Name": "sub", "Value": SUB}, {"Name": "email", "Value": EMAIL},
        {"Name": "custom:company", "Value": "GA Weissenstein"}]}, {"AccessToken": "token"})


def test_sign_up_confirms_the_account_and_signs_it_in(cognito):
    client, stubber = cognito
    stubber.add_response("sign_up", {"UserConfirmed": False, "UserSub": SUB}, {
        "ClientId": CLIENT_ID, "Username": EMAIL, "Password": "Geheim123",
        "UserAttributes": [{"Name": "email", "Value": EMAIL}, {"Name": "custom:company", "Value": "GA Weissenstein"}]})
    stubber.add_response("admin_confirm_sign_up", {}, {"UserPoolId": POOL_ID, "Username": EMAIL})
    expect_sign_in(stubber)
    account = CognitoAuth(POOL_ID, CLIENT_ID, client).sign_up(EMAIL, "Geheim123", "GA Weissenstein")
    assert account.company == "GA Weissenstein"


def test_sign_up_without_company_never_reaches_cognito(cognito):
    client, _ = cognito
    with pytest.raises(AuthError, match="Firma"):
        CognitoAuth(POOL_ID, CLIENT_ID, client).sign_up(EMAIL, "Geheim123", "")


def test_sign_in_returns_the_account_with_its_sub_as_fall_id(cognito):
    client, stubber = cognito
    expect_sign_in(stubber)
    account = CognitoAuth(POOL_ID, CLIENT_ID, client).sign_in(EMAIL, "Geheim123")
    assert account == Account(EMAIL, "GA Weissenstein", SUB.replace("-", ""))
    assert answer_store.is_fall_id(account.fall_id)


def test_a_wrong_password_is_worded_for_the_screen(cognito):
    client, stubber = cognito
    stubber.add_client_error("initiate_auth", "NotAuthorizedException")
    with pytest.raises(AuthError, match="Passwort stimmt nicht"):
        CognitoAuth(POOL_ID, CLIENT_ID, client).sign_in(EMAIL, "falsch")


def test_an_unknown_cognito_error_gets_the_generic_message(cognito):
    client, stubber = cognito
    stubber.add_client_error("initiate_auth", "InternalErrorException")
    with pytest.raises(AuthError, match="nicht möglich"):
        CognitoAuth(POOL_ID, CLIENT_ID, client).sign_in(EMAIL, "Geheim123")


class FakeAuth:
    """Signs in GA Weissenstein with any password."""

    def sign_in(self, email, password):
        return Account(email, "GA Weissenstein", SUB.replace("-", ""))


@pytest.fixture
def login_on(monkeypatch, tmp_path):
    monkeypatch.setenv("PYTHIA_USE_MOCK", "1")
    monkeypatch.delenv(answer_store.TABLE_ENV, raising=False)
    monkeypatch.setattr(answer_store, "LOCAL_DIR", tmp_path)
    monkeypatch.setattr(auth, "cognito_auth", lambda: FakeAuth())
    monkeypatch.setattr("fragebogen.cognito_auth", lambda: FakeAuth())


def start_survey(**query) -> AppTest:
    app = AppTest.from_file(APP, default_timeout=TIMEOUT_S)
    app.query_params.update(query)
    app.run()
    next(button for button in app.button if button.label == "Vertiefte Variante starten").click()
    return app.run()


def sign_in(app: AppTest) -> AppTest:
    app.text_input(key="login_email").input(EMAIL)
    app.text_input(key="login_password").input("Geheim123")
    next(button for button in app.button if button.label == "Anmelden").click()
    return app.run()


def test_the_survey_asks_for_a_login_first_and_saves_under_the_account(login_on):
    app = start_survey()
    assert not app.exception
    assert not app.text_area  # no question before the login
    app = sign_in(app)
    assert app.session_state.fragebogen_view == CORE
    app.session_state.fragebogen_view = QUESTION  # what a click on station 1.1.1 does
    app.run()
    app.text_area[0].input("Bergbahn mit Hotel")
    next(button for button in app.button if button.label == "Weiter").click()
    app.run()
    assert answer_store.load_progress(SUB.replace("-", ""))["answers"]

    again = sign_in(start_survey())  # next session, same company: back on the question it left
    assert again.text_area[0].label == "Wohin will Ihr Unternehmen in den nächsten Jahren?"

    again.text_area[0].input("Wachstum im Winter")  # typed, then signed out without «Weiter»
    next(button for button in again.sidebar.button if button.label == "Abmelden").click()
    again.run()
    assert again.session_state.fragebogen_view == CORE
    assert again.session_state.fragebogen_answers == {}
    assert "Wachstum im Winter" in answer_store.load_progress(SUB.replace("-", ""))["answers"].values()


def test_with_login_on_a_fall_link_opens_nothing(login_on):
    fall_id = "a" * 32
    answer_store.save_progress(fall_id, {"answers": {"unternehmensinformationen": "fremd"}, "index": 5})
    app = start_survey(fall=fall_id)
    assert not app.text_area
    app = sign_in(app)
    assert app.session_state.fragebogen_answers == {}
