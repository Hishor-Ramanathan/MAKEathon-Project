"""Model and tool configuration from environment variables (.env.example)."""
import os
from pathlib import Path

from strands.models.bedrock import BedrockModel

REGION = os.getenv("AWS_REGION", os.getenv("AWS_DEFAULT_REGION", "us-east-1"))
PROMPTS = Path(__file__).parent / "prompts"


def prompt(name: str) -> str:
    return (PROMPTS / f"{name}.md").read_text(encoding="utf-8").strip()


def model(fast: bool = False, max_tokens: int | None = None) -> BedrockModel:
    """Sonnet 5 by default, Haiku 4.5 for fast steps. No temperature: Sonnet 5 rejects it."""
    model_id = (os.getenv("PYTHIA_FAST_MODEL_ID", "us.anthropic.claude-haiku-4-5-20251001-v1:0") if fast
                else os.getenv("PYTHIA_MODEL_ID", "us.anthropic.claude-sonnet-5"))
    extra = {}
    if os.getenv("PYTHIA_GUARDRAIL_ID"):
        extra = {"guardrail_id": os.environ["PYTHIA_GUARDRAIL_ID"],
                 "guardrail_version": os.getenv("PYTHIA_GUARDRAIL_VERSION", "DRAFT")}
    max_tokens = max_tokens or int(os.getenv("PYTHIA_MAX_TOKENS", "8000"))
    return BedrockModel(model_id=model_id, region_name=REGION, max_tokens=max_tokens, **extra)


def knowledge_tools() -> list:
    """Bedrock Knowledge Base retrieve tool, once Jessey's KNOWLEDGE_BASE_ID is set."""
    if not os.getenv("KNOWLEDGE_BASE_ID"):
        return []
    from strands_tools import retrieve
    return [retrieve]
