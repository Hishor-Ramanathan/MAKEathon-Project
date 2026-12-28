import io
import json
import sys
from pathlib import Path

import pytest
from botocore.exceptions import NoCredentialsError, ReadTimeoutError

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
    # live run of the demo case (Unternehmensebene, LiteLLM, 01.12.2026): its Quick-Check is demo_case's
    assert {d: v["score"] for d, v in answer["reifegrad"].items()} == {
        "Strategie": 3, "Daten": 3, "Prozesse": 1, "Technologie": 3, "Skills": 1, "Governance": 1}
    assert answer["business_case"] is None
    assert [e["quadrant"] for e in answer["roadmap"]] == ["Quick Win", "Quick Win", "Maybe"]
    assert [t["rolle"] for t in answer["team"]] == ["Moderator:in", "KI-Expert:in", "Manager:in"]


def test_use_mock_skips_aws(monkeypatch):
    monkeypatch.setattr(backend.boto3, "client", lambda *a, **k: pytest.fail("AWS must not be called"))
    result = backend.call_pythia({"prompt": "x", "session_id": backend.new_session_id()}, use_mock=True)
    assert result.is_demo
    assert not result.error
    assert result.antwort["roadmap"] and result.antwort["business_case"] is None


def test_runtime_answer_is_returned_with_payload_and_session(runtime):
    fake = runtime(FakeRuntime(answer=mock_answer()))
    payload = {"prompt": "Steckbrief", "session_id": backend.new_session_id()}
    result = backend.call_pythia(payload, use_mock=False)
    assert not result.is_demo
    assert not result.error
    assert fake.calls[0]["runtimeSessionId"] == payload["session_id"]
    assert json.loads(fake.calls[0]["payload"]) == payload


@pytest.mark.parametrize(("fake", "error"), [
    (FakeRuntime(error=ReadTimeoutError(endpoint_url="https://runtime")), "Keine Antwort nach 300 s"),
    (FakeRuntime(error=NoCredentialsError()), "Keine AWS-Credentials in dieser Shell"),
    (FakeRuntime(answer={"error": "Feld 'prompt' fehlt oder ist leer."}),
     "Die Runtime meldet: Feld 'prompt' fehlt oder ist leer."),
    (FakeRuntime(answer={"ergebnis": "only half an answer"}),
     "Die Antwort ist unvollständig, es fehlt reifegrad, roadmap"),
    (FakeRuntime(error=TimeoutError("read timeout")), "TimeoutError: read timeout"),
])
def test_failures_fall_back_to_the_demo_answer_and_name_the_cause(runtime, monkeypatch, fake, error):
    monkeypatch.delenv("PYTHIA_TIMEOUT_S", raising=False)
    runtime(fake)
    result = backend.call_pythia({"prompt": "x", "session_id": backend.new_session_id()}, use_mock=False)
    assert result.is_demo
    assert result.error == error


def test_missing_runtime_arn_falls_back_to_the_demo_answer(monkeypatch):
    monkeypatch.delenv("PYTHIA_RUNTIME_ARN", raising=False)
    result = backend.call_pythia({"prompt": "x", "session_id": backend.new_session_id()}, use_mock=False)
    assert result.is_demo
    assert result.error == "PYTHIA_RUNTIME_ARN ist nicht gesetzt"


def test_timeout_is_300_s_unless_set(monkeypatch):
    monkeypatch.delenv("PYTHIA_TIMEOUT_S", raising=False)
    assert backend.timeout_s() == 300
    monkeypatch.setenv("PYTHIA_TIMEOUT_S", "5")
    assert backend.timeout_s() == 5


@pytest.mark.parametrize(("use_mock", "arn", "expected"), [
    ("1", "arn:aws:bedrock-agentcore:us-east-1:000000000000:runtime/test", True),
    ("0", "arn:aws:bedrock-agentcore:us-east-1:000000000000:runtime/test", False),
    ("0", "", True),  # without an ARN live mode cannot work, so the switch starts on demo
])
def test_switch_starts_on_demo_with_use_mock_or_without_arn(monkeypatch, use_mock, arn, expected):
    monkeypatch.setenv("PYTHIA_USE_MOCK", use_mock)
    monkeypatch.setenv("PYTHIA_RUNTIME_ARN", arn)
    assert backend.mock_by_default() is expected


def test_session_id_is_long_enough_for_agentcore():
    assert len(backend.new_session_id()) >= 33


def test_google_key_without_arn_runs_the_agents_locally_and_streams_their_events(monkeypatch):
    seen = []

    def fake_invoke(payload):
        assert payload["stream"] is True
        yield {"typ": "start"}
        yield {"typ": "rolle", "rolle": "Analyst"}
        yield {"typ": "ergebnis", "antwort": mock_answer()}

    monkeypatch.delenv("PYTHIA_RUNTIME_ARN", raising=False)
    monkeypatch.delenv("PYTHIA_USE_MOCK", raising=False)
    monkeypatch.setenv("GOOGLE_API_KEY", "test-key")
    monkeypatch.setitem(sys.modules, "pythia", type(sys)("pythia"))
    sys.modules["pythia"].invoke = fake_invoke

    assert backend.mock_by_default() is False
    result = backend.call_pythia({"prompt": "x", "session_id": "s"}, use_mock=False, on_event=seen.append)

    assert result.is_demo is False and result.error == ""
    assert seen == [{"typ": "rolle", "rolle": "Analyst"}]
