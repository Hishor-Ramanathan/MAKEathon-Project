"""Model and tool configuration from environment variables (.env.example)."""
import os
from pathlib import Path

from strands.models.bedrock import BedrockModel

REGION = os.getenv("AWS_REGION", os.getenv("AWS_DEFAULT_REGION", "us-east-1"))
PROMPTS = Path(__file__).parent / "prompts"
INPUT_FRAME = ("Anfrage eines Schweizer KMU an einen KI-Berater "
               "(Beschreibung des Unternehmens oder Frage zur KI-Einführung):\n\n")


def prompt(name: str) -> str:
    return (PROMPTS / f"{name}.md").read_text(encoding="utf-8").strip()


def model(fast: bool = False, max_tokens: int | None = None):
    """Gemini when GOOGLE_API_KEY is set (local runs without AWS), otherwise Bedrock: Sonnet 5 by default,
    Haiku 4.5 for fast steps. No temperature: Sonnet 5 rejects it.
    No guardrail on the agents: it also checked the texts the agents write for each other and blocked
    them at random (company names as NAME, false topic hits). The user input is checked once in
    check_input instead."""
    max_tokens = max_tokens or int(os.getenv("PYTHIA_MAX_TOKENS", "8000"))
    if os.getenv("GOOGLE_API_KEY"):
        return _gemini(fast, max_tokens)
    model_id = (os.getenv("PYTHIA_FAST_MODEL_ID", "us.anthropic.claude-haiku-4-5-20251001-v1:0") if fast
                else os.getenv("PYTHIA_MODEL_ID", "us.anthropic.claude-sonnet-5"))
    return BedrockModel(model_id=model_id, region_name=REGION, max_tokens=max_tokens)


def _gemini(fast: bool, max_tokens: int):
    """Stable models per ai.google.dev (18.11.2026); imported here so the AWS runtime needs no google-genai."""
    _inline_schema_refs_for_gemini()
    model_id = (os.getenv("PYTHIA_GEMINI_FAST_MODEL_ID", "gemini-3.5-flash-lite") if fast
                else os.getenv("PYTHIA_GEMINI_MODEL_ID", "gemini-3.8-flash"))
    return _retrying_gemini_class()(client_args={"api_key": os.environ["GOOGLE_API_KEY"]}, model_id=model_id,
                                    params={"max_output_tokens": max_tokens})


def _retrying_gemini_class():
    """Strands (1.62–1.65) retries Gemini only on ClientError 429; «503 high demand» comes as ServerError and
    ended the whole run. Raised as ModelThrottledException, Strands' default ModelRetryStrategy retries it with
    backoff (4 s, 8 s, … up to 6 attempts)."""
    from google.genai import errors
    from strands.models.gemini import GeminiModel
    from strands.types.exceptions import ModelThrottledException

    class RetryingGeminiModel(GeminiModel):
        async def stream(self, *args, **kwargs):
            try:
                async for event in super().stream(*args, **kwargs):
                    yield event
            except errors.ServerError as error:
                raise ModelThrottledException(str(error)) from error

    return RetryingGeminiModel


def _inline_refs(node, defs: dict):
    """Replaces every $ref by its definition; oneOf becomes anyOf and the discriminator goes (Gemini knows neither)."""
    if isinstance(node, list):
        return [_inline_refs(n, defs) for n in node]
    if not isinstance(node, dict):
        return node
    if "$ref" in node:
        return _inline_refs(defs[node["$ref"].split("/")[-1]], defs)
    return {("anyOf" if k == "oneOf" else k): _inline_refs(v, defs)
            for k, v in node.items() if k not in ("$defs", "discriminator")}


def _inline_schema_refs_for_gemini() -> None:
    """Strands (1.62–1.65) flattens structured-output schemas but leaves $refs inside oneOf and drops $defs, so
    Gemini rejects Methodenblatt.inhalt ('reference to undefined schema'). Inline the refs before Strands flattens.
    ponytail: patches a private Strands function; drop it once Strands resolves refs inside oneOf itself."""
    from strands.tools.structured_output import structured_output_utils as sou
    if getattr(sou._flatten_schema, "pythia_inlined", False):
        return
    original = sou._flatten_schema

    def flatten(schema: dict) -> dict:
        return original(_inline_refs(schema, schema.get("$defs", {})))

    flatten.pythia_inlined = True
    sou._flatten_schema = flatten


def check_input(text: str) -> str | None:
    """Jack's guardrail on the user input only (ApplyGuardrail, source INPUT). Returns the guardrail's
    message when it blocks, None when the input may pass or no guardrail is configured."""
    guardrail_id = os.getenv("PYTHIA_GUARDRAIL_ID")
    if not guardrail_id:
        return None
    import boto3
    # Without context, short follow-ups («Was können wir noch verbessern?», «Wie geht es weiter?») count
    # as off-topic. The frame keeps them in the consulting setting; tax advice and off-topic questions
    # such as sports are still blocked (tested 25.10. against guardrail version 1).
    framed = INPUT_FRAME + text
    response = boto3.client("bedrock-runtime", region_name=REGION).apply_guardrail(
        guardrailIdentifier=guardrail_id, guardrailVersion=os.getenv("PYTHIA_GUARDRAIL_VERSION", "DRAFT"),
        source="INPUT", content=[{"text": {"text": framed}}])
    if response.get("action") != "GUARDRAIL_INTERVENED":
        return None
    texte = [o.get("text", "") for o in response.get("outputs", [])]
    return " ".join(t for t in texte if t) or "Die Anfrage wurde von der Guardrail blockiert."


def knowledge_tools() -> list:
    """Search in Jessey's Bedrock Knowledge Base (T5), once KNOWLEDGE_BASE_ID is set."""
    if not os.getenv("KNOWLEDGE_BASE_ID"):
        return []
    from kb import kb_search
    return [kb_search]
