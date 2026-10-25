"""Company accounts for the Methoden-Fragebogen: sign-up and sign-in with Amazon Cognito.

One account = one company. Its Cognito `sub` becomes the Fall ID, so the answers in app/answer_store.py belong
to the account and come back at the next sign-in. Sign-up is one step: the app confirms the new account itself
(AdminConfirmSignUp, the only signed call here) and signs it in, so there is no email code. The user pool and
its app client are created by app/deploy_aws.py, which passes PYTHIA_USER_POOL_ID and PYTHIA_USER_POOL_CLIENT_ID;
without them there is no login (local runs, tests) and the Fragebogen works with its ?fall= link as before.
"""
import logging
import os
from dataclasses import dataclass

import boto3
import streamlit as st
from botocore.exceptions import BotoCoreError, ClientError

from session import START, go_to

REGION = os.environ.get("AWS_REGION", "us-east-1")
POOL_ID_ENV, CLIENT_ID_ENV = "PYTHIA_USER_POOL_ID", "PYTHIA_USER_POOL_CLIENT_ID"
COMPANY_ATTRIBUTE = "custom:company"
SIGN_IN, SIGN_UP = "Anmelden", "Konto erstellen"
LOGIN_INTRO = ("Melden Sie Ihre Firma an, damit Pythia Ihre Angaben und Durchgänge speichert. Beim nächsten Login "
               "machen Sie dort weiter, wo Sie aufgehört haben, und sehen Ihre früheren Ergebnisse. "
               "Der Quick-Check geht auch ohne Login.")
GENERIC_ERROR = "Die Anmeldung ist gerade nicht möglich. Bitte versuchen Sie es in ein paar Minuten nochmals."
ERROR_MESSAGES = {
    "UsernameExistsException": "Für diese E-Mail gibt es schon ein Konto. Bitte melden Sie sich an.",
    "InvalidPasswordException": "Das Passwort braucht mindestens 8 Zeichen.",
    "InvalidParameterException": "Bitte prüfen Sie die E-Mail-Adresse.",
    "NotAuthorizedException": "E-Mail oder Passwort stimmt nicht.",
    "TooManyRequestsException": "Zu viele Versuche. Bitte versuchen Sie es in ein paar Minuten nochmals.",
}

log = logging.getLogger(__name__)


class AuthError(Exception):
    """A sign-up or sign-in problem already worded for the screen."""


@dataclass(frozen=True)
class Account:
    """The signed-in company; `fall_id` keys its Fragebogen progress."""
    email: str
    company: str
    fall_id: str

    @property
    def owner(self) -> dict[str, str]:
        """The attributes answer_store writes next to every item of this account."""
        return {"email": self.email, "company": self.company}


class CognitoAuth:
    """Sign-up and sign-in against the app client of the Cognito user pool."""

    def __init__(self, pool_id: str, client_id: str, client=None) -> None:
        self.pool_id = pool_id
        self.client_id = client_id
        self.client = client or boto3.client("cognito-idp", region_name=REGION)

    def sign_up(self, email: str, password: str, company: str) -> Account:
        """Creates and confirms the account, then signs it in."""
        if not company:
            raise AuthError("Bitte geben Sie den Namen Ihrer Firma an.")
        self._call("sign_up", ClientId=self.client_id, Username=email, Password=password,
                   UserAttributes=[{"Name": "email", "Value": email}, {"Name": COMPANY_ATTRIBUTE, "Value": company}])
        # ponytail: no email check, anyone can claim any address; add Cognito's email code when that matters
        self._call("admin_confirm_sign_up", UserPoolId=self.pool_id, Username=email)
        return self.sign_in(email, password)

    def sign_in(self, email: str, password: str) -> Account:
        """Password sign-in; GetUser then checks the access token at Cognito and returns the attributes."""
        result = self._call("initiate_auth", ClientId=self.client_id, AuthFlow="USER_PASSWORD_AUTH",
                            AuthParameters={"USERNAME": email, "PASSWORD": password})
        tokens = result.get("AuthenticationResult")
        if tokens is None:  # a challenge (MFA, new password) the pool does not set up
            log.error("Unexpected Cognito challenge %s", result.get("ChallengeName"))
            raise AuthError(GENERIC_ERROR)
        user = self._call("get_user", AccessToken=tokens["AccessToken"])
        attributes = {item["Name"]: item["Value"] for item in user["UserAttributes"]}
        return Account(email=attributes["email"], company=attributes.get(COMPANY_ATTRIBUTE, ""),
                       fall_id=attributes["sub"].replace("-", ""))  # a UUID without dashes = 32 hex, a valid Fall ID

    def _call(self, operation: str, **parameters) -> dict:
        try:
            return getattr(self.client, operation)(**parameters)
        except ClientError as error:
            code = error.response["Error"]["Code"]
            if code not in ERROR_MESSAGES:
                log.exception("Cognito %s failed", operation)
            raise AuthError(ERROR_MESSAGES.get(code, GENERIC_ERROR)) from error
        except BotoCoreError as error:  # no network, no credentials for the admin call
            log.exception("Cognito %s failed", operation)
            raise AuthError(GENERIC_ERROR) from error


def cognito_auth() -> CognitoAuth | None:
    """None without PYTHIA_USER_POOL_ID and PYTHIA_USER_POOL_CLIENT_ID: then the Fragebogen needs no login."""
    pool_id, client_id = os.environ.get(POOL_ID_ENV), os.environ.get(CLIENT_ID_ENV)
    return CognitoAuth(pool_id, client_id) if pool_id and client_id else None


def render_login_page(auth: CognitoAuth) -> None:
    """Sign-in or sign-up; either sets st.session_state.account."""
    st.title("Firma anmelden", anchor=False)
    st.caption(LOGIN_INTRO)
    mode = st.radio("Konto", (SIGN_IN, SIGN_UP), horizontal=True, label_visibility="collapsed")
    if st.session_state.get("login_error"):
        st.error(st.session_state.login_error)
    with st.form("login_form"):
        st.text_input("E-Mail", key="login_email", autocomplete="email")
        if mode == SIGN_UP:
            st.text_input("Firma", key="login_company", autocomplete="organization")
        st.text_input("Passwort", type="password", key="login_password",
                      autocomplete="new-password" if mode == SIGN_UP else "current-password")
        st.form_submit_button(mode, type="primary", on_click=_submit, args=(auth, mode))
    st.button("Zur Startseite", on_click=go_to, args=(START,))


def _submit(auth: CognitoAuth, mode: str) -> None:
    state = st.session_state
    email, password = state.get("login_email", "").strip(), state.get("login_password", "")
    try:
        if mode == SIGN_UP:
            state.account = auth.sign_up(email, password, state.get("login_company", "").strip())
        else:
            state.account = auth.sign_in(email, password)
        state.login_error = None
    except AuthError as error:
        state.login_error = str(error)
