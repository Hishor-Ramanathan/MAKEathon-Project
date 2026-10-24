"""The gateway rejects tool schemas that use JSON-schema keywords beyond these, so catch that before deploying."""
import json
from pathlib import Path

import pytest

SCHEMA_DIR = Path(__file__).resolve().parents[1] / "schemas"
GATEWAY_KEYWORDS = {"type", "description", "properties", "required", "items"}


def keywords_used(schema: dict) -> set:
    used = set(schema)
    for child in schema.get("properties", {}).values():
        used |= keywords_used(child)
    if "items" in schema:
        used |= keywords_used(schema["items"])
    return used


@pytest.mark.parametrize("path", sorted(SCHEMA_DIR.glob("*.json")), ids=lambda p: p.stem)
def test_schema_uses_only_gateway_keywords(path: Path):
    tool = json.loads(path.read_text(encoding="utf-8"))
    assert tool["name"] == path.stem
    assert keywords_used(tool["inputSchema"]) <= GATEWAY_KEYWORDS
