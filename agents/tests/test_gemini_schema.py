import json

from models import _inline_refs
from team.ablauf import BlattGruppe


def test_inlined_methodenblatt_schema_has_no_refs_and_no_oneof():
    schema = BlattGruppe.model_json_schema()
    text = json.dumps(_inline_refs(schema, schema["$defs"]))
    assert "$ref" not in text and "oneOf" not in text and "discriminator" not in text
    assert '"typ"' in text  # the five sheet types are still there, now inline
