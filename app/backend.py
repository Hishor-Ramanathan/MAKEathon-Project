"""Calls the Pythia AgentCore Runtime; falls back to the demo answer so the UI never stays empty."""
import json
import logging
import os
import uuid
from dataclasses import dataclass
from pathlib import Path

import boto3
from botocore.config import Config

REGION = os.environ.get("AWS_REGION", "us-east-1")
MOCK_PATH = Path(__file__).resolve().parent / "mock_output.json"
# Without these the results panel has nothing to draw; anything else in the output is optional.
REQUIRED_FIELDS = ("ergebnis", "reifegrad", "roadmap", "business_case")

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class PythiaResult:
    antwort: dict  # Pythia standard output, see agents/schema.py::PythiaOutput
    is_demo: bool
    demo_reason: str = ""


def new_session_id() -> str:
    """One per user; AgentCore wants a runtimeSessionId of at least 33 characters (39 here)."""
    return f"pythia-{uuid.uuid4().hex}"


def call_pythia(payload: dict) -> PythiaResult:
    """Ask the runtime; on PYTHIA_USE_MOCK=1 or any failure answer with app/mock_output.json."""
    if os.environ.get("PYTHIA_USE_MOCK") == "1":
        return demo_result("PYTHIA_USE_MOCK=1")
    try:
        return PythiaResult(antwort=_invoke_runtime(payload), is_demo=False)
    except Exception as error:  # noqa: BLE001 - logged with traceback, the demo answer keeps the UI usable
        logger.warning("Pythia runtime failed, showing the demo answer", exc_info=True)
        return demo_result(f"Runtime nicht erreichbar ({type(error).__name__})")


def demo_result(reason: str) -> PythiaResult:
    return PythiaResult(antwort=json.loads(MOCK_PATH.read_text(encoding="utf-8")), is_demo=True, demo_reason=reason)


def _invoke_runtime(payload: dict) -> dict:
    runtime_arn = os.environ.get("PYTHIA_RUNTIME_ARN")
    if not runtime_arn:
        raise RuntimeError("PYTHIA_RUNTIME_ARN is not set")
    timeout_s = int(os.environ.get("PYTHIA_TIMEOUT_S", "180"))
    # A retry would double the 1–2 minute wait; one attempt, then the demo answer.
    client = boto3.client("bedrock-agentcore", region_name=REGION, config=Config(
        read_timeout=timeout_s, connect_timeout=10, retries={"total_max_attempts": 1}))
    response = client.invoke_agent_runtime(
        agentRuntimeArn=runtime_arn,
        runtimeSessionId=payload["session_id"],
        payload=json.dumps(payload).encode(),
    )
    antwort = json.loads(response["response"].read())
    if "error" in antwort:
        raise RuntimeError(antwort["error"])
    missing = [field for field in REQUIRED_FIELDS if field not in antwort]
    if missing:
        raise ValueError(f"runtime answer lacks {', '.join(missing)}")
    return antwort
