"""LiteLLM proxy client: JSON in fences is accepted, a wrong answer gets one repair round."""
import io
import json

import pytest

import llm_proxy
from team.ausgaben import Auswirkung


def _antwort(text):
    return io.BytesIO(json.dumps({"choices": [{"message": {"content": text}}], "usage": {"total_tokens": 7}}).encode())


def test_repair_round_then_valid_json(monkeypatch):
    antworten = iter(['{"name": "x"}', '```json\n{"name": "FAQ", "auswirkung": 4, "begruendung": "b"}\n```'])
    gesendet = []

    def urlopen(anfrage, timeout):
        gesendet.append(json.loads(anfrage.data))
        return _antwort(next(antworten))
    monkeypatch.setattr(llm_proxy.urllib.request, "urlopen", urlopen)
    llm = llm_proxy.LiteLLM(base_url="http://proxy", api_key="k")
    out, tokens = llm("sys", "task", Auswirkung, [], True, None)
    assert out.auswirkung == 4 and tokens == 14
    assert gesendet[0]["max_tokens"] == llm_proxy.DEFAULT_MAX_TOKENS
    assert "passt nicht zum Schema" in gesendet[1]["messages"][-1]["content"]


def test_team_uses_the_proxy_when_configured(monkeypatch):
    from team.ablauf import PythiaTeam
    monkeypatch.setenv("LITELLM_BASE_URL", "http://proxy")
    monkeypatch.setenv("LITELLM_API_KEY", "k")
    assert isinstance(PythiaTeam().llm, llm_proxy.LiteLLM)
    monkeypatch.delenv("LITELLM_API_KEY")
    assert not isinstance(PythiaTeam().llm, llm_proxy.LiteLLM)


def test_empty_answer_is_an_error(monkeypatch):
    monkeypatch.setattr(llm_proxy.urllib.request, "urlopen", lambda anfrage, timeout: _antwort(""))
    with pytest.raises(llm_proxy.LLMError, match="leere Antwort"):
        llm_proxy.LiteLLM(base_url="http://p", api_key="k")("s", "t", Auswirkung, [], True, None)
