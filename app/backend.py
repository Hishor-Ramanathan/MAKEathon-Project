"""Calls the Pythia AgentCore Runtime; falls back to the demo answer so the UI never stays empty."""
import json
import logging
import os
import sys
import uuid
from dataclasses import dataclass
from pathlib import Path

import boto3
from botocore.config import Config
from botocore.exceptions import NoCredentialsError, ReadTimeoutError

REGION = os.environ.get("AWS_REGION", "us-east-1")
MOCK_PATH = Path(__file__).resolve().parent / "mock_output.json"
AGENTS_DIR = Path(__file__).resolve().parents[1] / "agents"
# Without these the results panel has nothing to draw; anything else in the output is optional.
REQUIRED_FIELDS = ("ergebnis", "reifegrad", "roadmap")
# With the guardrail one run takes about 110 s (review 24.10.); 300 s leaves room for a slow run.
DEFAULT_TIMEOUT_S = 300

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class PythiaResult:
    antwort: dict  # Pythia standard output, see agents/schema.py::PythiaOutput
    is_demo: bool
    error: str = ""  # why the live call failed, worded for the screen; empty when it worked or demo was chosen


class RuntimeFailure(Exception):
    """A runtime problem already worded for the screen."""


def new_session_id() -> str:
    """One per user; AgentCore wants a runtimeSessionId of at least 33 characters (39 here)."""
    return f"pythia-{uuid.uuid4().hex}"


def mock_by_default() -> bool:
    """Start value of the header switch: PYTHIA_USE_MOCK=1, or no runtime ARN and no local model, means demo mode."""
    return os.environ.get("PYTHIA_USE_MOCK") == "1" or not (os.environ.get("PYTHIA_RUNTIME_ARN") or _local_model())


def _local_model() -> bool:
    """A model this process can call itself: the LiteLLM proxy (preferred) or Gemini."""
    return bool((os.environ.get("LITELLM_BASE_URL") and os.environ.get("LITELLM_API_KEY"))
                or os.environ.get("GOOGLE_API_KEY"))


def timeout_s() -> int:
    return int(os.environ.get("PYTHIA_TIMEOUT_S", DEFAULT_TIMEOUT_S))


def call_pythia(payload: dict, use_mock: bool, on_event=None) -> PythiaResult:
    """Ask the runtime unless use_mock; on any failure answer with app/mock_output.json and name the cause.
    With on_event the runtime streams which agent works on what (one dict per event, see agents/pythia.py::_stream)."""
    if use_mock:
        return demo_result()
    try:
        return PythiaResult(antwort=_invoke_runtime(payload, on_event), is_demo=False)
    except Exception as error:  # noqa: BLE001 - logged with traceback, the demo answer keeps the UI usable
        logger.warning("Pythia runtime failed, showing the demo answer", exc_info=True)
        return demo_result(error=_describe(error))


def demo_result(error: str = "") -> PythiaResult:
    return PythiaResult(antwort=json.loads(MOCK_PATH.read_text(encoding="utf-8")), is_demo=True, error=error)


def _invoke_runtime(payload: dict, on_event=None) -> dict:
    runtime_arn = os.environ.get("PYTHIA_RUNTIME_ARN")
    if not runtime_arn and _local_model():
        return _check(_invoke_local(payload, on_event))
    if not runtime_arn:
        raise RuntimeFailure("PYTHIA_RUNTIME_ARN ist nicht gesetzt")
    # A retry would double the 2-minute wait; one attempt, then the demo answer.
    client = boto3.client("bedrock-agentcore", region_name=REGION, config=Config(
        read_timeout=timeout_s(), connect_timeout=10, retries={"total_max_attempts": 1}))
    if on_event:
        payload = {**payload, "stream": True}
    response = client.invoke_agent_runtime(
        agentRuntimeArn=runtime_arn,
        runtimeSessionId=payload["session_id"],
        payload=json.dumps(payload).encode(),
    )
    if "text/event-stream" in response.get("contentType", ""):
        antwort = _read_stream(response["response"], on_event)
    else:
        antwort = json.loads(response["response"].read())
    return _check(antwort)


def _invoke_local(payload: dict, on_event=None) -> dict:
    """Runs agents/pythia.py in this process (LiteLLM proxy or Gemini), with the same events as the runtime."""
    if str(AGENTS_DIR) not in sys.path:
        sys.path.insert(0, str(AGENTS_DIR))  # the agents import each other flat (from models import ...)
    import pythia
    antwort = pythia.invoke({**payload, "stream": True})
    return antwort if isinstance(antwort, dict) else _read_events(antwort, on_event)


def _check(antwort: dict) -> dict:
    if "error" in antwort:
        raise RuntimeFailure(f"Die Runtime meldet: {antwort['error']}")
    missing = [field for field in REQUIRED_FIELDS if field not in antwort]
    if missing:
        raise RuntimeFailure(f"Die Antwort ist unvollständig, es fehlt {', '.join(missing)}")
    return antwort


def _read_stream(body, on_event) -> dict:
    """Reads the server-sent events; agent events go to on_event, the last event carries the answer."""
    return _read_events(_sse_events(body), on_event)


def _sse_events(body):
    # chunk_size=1: botocore buffers 1024 bytes by default, an event (~200 bytes) would wait for the next ones
    for raw in body.iter_lines(chunk_size=1):
        line = raw.decode("utf-8").strip() if isinstance(raw, bytes) else str(raw).strip()
        if not line.startswith("data:"):
            continue
        event = json.loads(line[5:].strip())
        yield json.loads(event) if isinstance(event, str) else event  # the SDK may wrap the dict as a JSON string


def _read_events(events, on_event) -> dict:
    for event in events:
        if event.get("typ") == "ergebnis":
            return event["antwort"]
        if event.get("typ") == "fehler" or "error" in event:
            return {"error": event.get("error", "unbekannter Fehler")}
        if on_event and event.get("typ") == "rolle":
            try:
                on_event(event)
            except Exception:  # noqa: BLE001 - the live view must not break the call
                logger.debug("live event failed", exc_info=True)
    raise RuntimeFailure("Der Stream der Runtime endete ohne Ergebnis")


def _describe(error: Exception) -> str:
    if isinstance(error, RuntimeFailure):
        return str(error)
    if isinstance(error, ReadTimeoutError):
        return f"Keine Antwort nach {timeout_s()} s"
    if isinstance(error, NoCredentialsError):
        return "Keine AWS-Credentials in dieser Shell"
    return f"{type(error).__name__}: {error}"
