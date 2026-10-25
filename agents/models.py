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


def model(fast: bool = False, max_tokens: int | None = None) -> BedrockModel:
    """Sonnet 5 by default, Haiku 4.5 for fast steps. No temperature: Sonnet 5 rejects it.
    No guardrail on the agents: it also checked the texts the agents write for each other and blocked
    them at random (company names as NAME, false topic hits). The user input is checked once in
    check_input instead."""
    model_id = (os.getenv("PYTHIA_FAST_MODEL_ID", "us.anthropic.claude-haiku-4-5-20251001-v1:0") if fast
                else os.getenv("PYTHIA_MODEL_ID", "us.anthropic.claude-sonnet-5"))
    max_tokens = max_tokens or int(os.getenv("PYTHIA_MAX_TOKENS", "8000"))
    return BedrockModel(model_id=model_id, region_name=REGION, max_tokens=max_tokens)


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
