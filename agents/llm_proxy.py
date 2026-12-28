"""Structured LLM calls through the LiteLLM proxy (OpenAI-compatible /v1/chat/completions).

Stdlib + pydantic only: the proxy speaks the OpenAI API, so neither `openai` nor `litellm` is needed
(taken from agents/design/llm.py on feat/design-phase-focus).
Config from the environment (app/.env): LITELLM_BASE_URL, LITELLM_API_KEY, PYTHIA_LITELLM_MODEL_ID.
"""
import json
import os
import time
import urllib.error
import urllib.request

from pydantic import BaseModel, ValidationError

DEFAULT_MODEL = "azure_ai/claude-haiku-5-5"  # cheapest chat model on the proxy with JSON schema (30.11.2026)
# Haiku 5.5 thinks before it answers (500 reasoning tokens in the smoke test); below ~1500 no text comes back.
DEFAULT_MAX_TOKENS = 12000
RETRY_STATUS = {429, 500, 502, 503, 504}


class LLMError(RuntimeError):
    pass


def konfiguriert() -> bool:
    return bool(os.getenv("LITELLM_BASE_URL") and os.getenv("LITELLM_API_KEY"))


class LiteLLM:
    """Fits the LLM signature of team/ablauf.py: (system, task, out, tools, fast, max_tokens) -> (output, tokens).

    Tools are not passed on: the team's numbers come from tools called in code anyway; only the KI-Expert:in's
    optional checks (kg_query, kb_search) are lost. One model for fast and slow tasks."""

    def __init__(self, model: str | None = None, base_url: str | None = None, api_key: str | None = None,
                 timeout_s: float = 180):
        self.modell = model or os.getenv("PYTHIA_LITELLM_MODEL_ID", DEFAULT_MODEL)
        self.base_url = (base_url or os.environ["LITELLM_BASE_URL"]).rstrip("/")
        self._api_key = api_key or os.environ["LITELLM_API_KEY"]
        self.timeout_s = timeout_s

    def __call__(self, system: str, task: str, out: type[BaseModel], tools: list, fast: bool,
                 max_tokens: int | None) -> tuple[BaseModel, int]:
        return self.strukturiert(system, task, out, max(max_tokens or 0, DEFAULT_MAX_TOKENS))

    def strukturiert(self, system: str, aufgabe: str, schema: type[BaseModel],
                     max_tokens: int = DEFAULT_MAX_TOKENS) -> tuple[BaseModel, int]:
        """Asks for JSON that matches `schema`; one repair round when the answer does not validate."""
        messages = [{"role": "system", "content": system}, {"role": "user", "content": aufgabe}]
        tokens = 0
        for _ in range(2):
            roh, verbraucht = self._chat(messages, schema, max_tokens)
            tokens += verbraucht
            try:
                return schema.model_validate_json(_json_teil(roh)), tokens
            except (ValidationError, ValueError) as fehler:
                messages += [{"role": "assistant", "content": roh},
                             {"role": "user", "content": f"Das JSON passt nicht zum Schema: {str(fehler)[:1500]}. "
                                                         "Antworte nur mit korrigiertem JSON."}]
        raise LLMError(f"{schema.__name__}: kein gültiges JSON nach Korrekturrunde")

    def _chat(self, messages: list[dict], schema: type[BaseModel], max_tokens: int) -> tuple[str, int]:
        body = {"model": self.modell, "max_tokens": max_tokens, "messages": messages,
                "response_format": {"type": "json_schema",
                                    "json_schema": {"name": schema.__name__,
                                                    "schema": _ohne_discriminator(schema.model_json_schema())}}}
        anfrage = urllib.request.Request(
            f"{self.base_url}/v1/chat/completions", data=json.dumps(body).encode(),
            headers={"Authorization": f"Bearer {self._api_key}", "Content-Type": "application/json"})
        for versuch in range(4):
            try:
                with urllib.request.urlopen(anfrage, timeout=self.timeout_s) as r:
                    daten = json.load(r)
                break
            except urllib.error.HTTPError as fehler:
                if fehler.code not in RETRY_STATUS or versuch == 3:
                    raise LLMError(f"LiteLLM HTTP {fehler.code}: {fehler.read()[:300]!r}") from fehler
                time.sleep(2 ** (versuch + 1))
        text = daten["choices"][0]["message"].get("content")
        if not text:
            raise LLMError("leere Antwort (max_tokens vom Denken aufgebraucht?)")
        return text, int(daten.get("usage", {}).get("total_tokens", 0))


def _ohne_discriminator(knoten):
    """Claude on Azure rejects 'discriminator' (and oneOf) in the output schema; pydantic still validates the
    answer against the full model, so the union is only described more loosely to the model."""
    if isinstance(knoten, list):
        return [_ohne_discriminator(x) for x in knoten]
    if not isinstance(knoten, dict):
        return knoten
    return {("anyOf" if k == "oneOf" else k): _ohne_discriminator(v) for k, v in knoten.items() if k != "discriminator"}


def _json_teil(text: str) -> str:
    """Some models wrap JSON in ```json fences; take the outermost object."""
    start, ende = text.find("{"), text.rfind("}")
    if start < 0 or ende < start:
        raise ValueError("kein JSON-Objekt in der Antwort")
    return text[start:ende + 1]
