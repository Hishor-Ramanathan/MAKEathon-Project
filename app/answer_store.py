"""Saves the progress of the Methoden-Fragebogen per Fall, so a reload or a closed tab loses nothing.

On AWS the progress goes to DynamoDB (table from PYTHIA_FRAGEBOGEN_TABLE, set in app/Dockerfile and created by
app/deploy_aws.py); locally, without that variable, to a JSON file per Fall in app/.fragebogen/. The Fall ID
travels in the URL (?fall=…), so the same link reopens the Fall. A failing store never stops the survey:
the error is logged and the answers stay in the session.
"""
import json
import logging
import os
import re
import secrets
from datetime import UTC, datetime
from pathlib import Path

import boto3

REGION = os.environ.get("AWS_REGION", "us-east-1")
TABLE_ENV = "PYTHIA_FRAGEBOGEN_TABLE"
LOCAL_DIR = Path(__file__).resolve().parent / ".fragebogen"
FALL_ID = re.compile(r"[0-9a-f]{32}")  # also keeps a crafted ?fall= out of the file path

log = logging.getLogger(__name__)


def new_fall_id() -> str:
    return secrets.token_hex(16)


def is_fall_id(value: str | None) -> bool:
    return bool(value and FALL_ID.fullmatch(value))


class DynamoAnswerStore:
    """Item {fall_id, updated_at, progress, email?, company?}; progress is a JSON string, so DynamoDB needs no type
    mapping. email and company name the account that owns the Fall (app/auth.py), so the table shows whose
    answers a row holds."""

    def __init__(self, table_name: str, client=None) -> None:
        self.table_name = table_name
        self.client = client or boto3.client("dynamodb", region_name=REGION)

    def load(self, fall_id: str) -> dict | None:
        item = self.client.get_item(TableName=self.table_name, Key={"fall_id": {"S": fall_id}}).get("Item")
        return json.loads(item["progress"]["S"]) if item else None

    def save(self, fall_id: str, progress: dict, owner: dict[str, str]) -> None:
        self.client.put_item(TableName=self.table_name, Item={
            "fall_id": {"S": fall_id},
            "updated_at": {"S": datetime.now(UTC).isoformat(timespec="seconds")},
            "progress": {"S": json.dumps(progress, ensure_ascii=False)},
            **{name: {"S": value} for name, value in owner.items() if value},
        })


class FileAnswerStore:
    """One JSON file per Fall; for local runs and tests, where no DynamoDB table exists."""

    def __init__(self, directory: Path | None = None) -> None:
        self.directory = directory or LOCAL_DIR

    def load(self, fall_id: str) -> dict | None:
        path = self._path(fall_id)
        return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None

    def save(self, fall_id: str, progress: dict, owner: dict[str, str]) -> None:
        """`owner` is not written: local runs have no login."""
        self.directory.mkdir(parents=True, exist_ok=True)
        self._path(fall_id).write_text(json.dumps(progress, ensure_ascii=False), encoding="utf-8")

    def _path(self, fall_id: str) -> Path:
        return self.directory / f"{fall_id}.json"


def answer_store() -> DynamoAnswerStore | FileAnswerStore:
    table_name = os.environ.get(TABLE_ENV)
    return DynamoAnswerStore(table_name) if table_name else FileAnswerStore()


def load_progress(fall_id: str) -> dict | None:
    """None for an unknown Fall or when the store fails."""
    if not is_fall_id(fall_id):
        return None
    try:
        return answer_store().load(fall_id)
    except Exception:  # noqa: BLE001 - any store error: keep going without the saved progress
        log.exception("Fragebogen progress of %s could not be loaded", fall_id)
        return None


def save_progress(fall_id: str, progress: dict, owner: dict[str, str] | None = None) -> bool:
    """False when the store fails; the caller tells the user that only the session holds the answers.
    `owner` = {"email", "company"} of the signed-in account, empty without login."""
    if not is_fall_id(fall_id):
        return False
    try:
        answer_store().save(fall_id, progress, owner or {})
        return True
    except Exception:  # noqa: BLE001 - any store error must not stop the survey
        log.exception("Fragebogen progress of %s could not be saved", fall_id)
        return False
