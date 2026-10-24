import io
import json
import sys
from pathlib import Path

import pytest

import backend

AGENTS_DIR = Path(__file__).resolve().parents[2] / "agents"


class FakeRuntime:
    def __init__(self, answer: dict | None = None, error: Exception | None = None):
        self.answer = answer
        self.error = error
        self.calls = []

    def invoke_agent_runtime(self, **kwargs):
        self.calls.append(kwargs)
        if self.error:
            raise self.error
        return {"response": io.BytesIO(json.dumps(self.answer).encode())}


@pytest.fixture
def runtime(monkeypatch):
    def install(fake: FakeRuntime) -> FakeRuntime:
        monkeypatch.setattr(backend.boto3, "client", lambda *args, **kwargs: fake)
        return fake

    monkeypatch.delenv("PYTHIA_USE_MOCK", raising=False)
    monkeypatch.setenv("PYTHIA_RUNTIME_ARN", "arn:aws:bedrock-agentcore:us-east-1:000000000000:runtime/test")
    return install


def mock_answer() -> dict:
    return json.loads(backend.MOCK_PATH.read_text(encoding="utf-8"))


def test_mock_output_matches_the_pythia_standard_output():
    sys.path.insert(0, str(AGENTS_DIR))
    try:
        from schema import PythiaOutput
    finally:
        sys.path.remove(str(AGENTS_DIR))
    PythiaOutput.model_validate(mock_answer())


def test_mock_output_has_the_demo_figures():
    answer = mock_answer()
    assert {d: v["score"] for d, v in answer["reifegrad"].items()} == {
        "Strategie": 2, "Daten": 3, "Prozesse": 2, "Technologie": 3, "Skills": 2, "Governance": 1}
    assert answer["business_case"]["ersparnis_jahr"] == 29440
    assert answer["business_case"]["entscheid"] == "Go"
    assert [e["quadrant"] for e in answer["roadmap"]] == ["Quick Win", "Quick Win", "Big Bet"]


def test_use_mock_skips_aws(monkeypatch):
    monkeypatch.setenv("PYTHIA_USE_MOCK", "1")
    monkeypatch.setattr(backend.boto3, "client", lambda *a, **k: pytest.fail("AWS must not be called"))
    result = backend.call_pythia({"prompt": "x", "session_id": backend.new_session_id()})
    assert result.is_demo
    assert result.antwort["business_case"]["ersparnis_jahr"] == 29440


def test_runtime_answer_is_returned_with_payload_and_session(runtime):
    fake = runtime(FakeRuntime(answer=mock_answer()))
    payload = {"prompt": "Steckbrief", "session_id": backend.new_session_id()}
    result = backend.call_pythia(payload)
    assert not result.is_demo
    assert fake.calls[0]["runtimeSessionId"] == payload["session_id"]
    assert json.loads(fake.calls[0]["payload"]) == payload


@pytest.mark.parametrize("fake", [
    FakeRuntime(error=TimeoutError("read timeout")),
    FakeRuntime(answer={"error": "Feld 'prompt' fehlt oder ist leer."}),
    FakeRuntime(answer={"ergebnis": "only half an answer"}),
])
def test_failures_fall_back_to_the_demo_answer(runtime, fake):
    runtime(fake)
    result = backend.call_pythia({"prompt": "x", "session_id": backend.new_session_id()})
    assert result.is_demo
    assert result.demo_reason.startswith("Runtime nicht erreichbar")


def test_missing_runtime_arn_falls_back_to_the_demo_answer(monkeypatch):
    monkeypatch.delenv("PYTHIA_USE_MOCK", raising=False)
    monkeypatch.delenv("PYTHIA_RUNTIME_ARN", raising=False)
    assert backend.call_pythia({"prompt": "x", "session_id": backend.new_session_id()}).is_demo


def test_session_id_is_long_enough_for_agentcore():
    assert len(backend.new_session_id()) >= 33
