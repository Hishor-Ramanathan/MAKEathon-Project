from pathlib import Path

import pytest

from tools.common import ToolInputError
from tools.kg_query import MethodGraph

# Test fixture only; the real content comes from Tim's ontology export.
NODES = [
    {"schritt_id": "1.1.5", "titel": "Anwendungsoptionen", "leitfragen": ["Wo hilft KI?"],
     "quelle": "Methodenkatalog S. 11", "vorgaenger": "1.1.4", "nachfolger": "1.1.6"},
    {"schritt_id": "1.1.6", "titel": "Auswirkung und Machbarkeit", "leitfragen": ["Wie gut machbar ist es?"],
     "quelle": "Methodenkatalog S. 12", "vorgaenger": "1.1.5", "nachfolger": "1.2.1"},
]


def test_step_lookup():
    assert MethodGraph(NODES).step("1.1.6") == {
        "schritt": "1.1.6 Auswirkung und Machbarkeit", "leitfragen": ["Wie gut machbar ist es?"],
        "vorgaenger": "1.1.5", "nachfolger": "1.2.1", "quelle": "Methodenkatalog S. 12",
    }


def test_search_is_case_insensitive_over_title_and_questions():
    hits = MethodGraph(NODES).search("MACHBAR")["treffer"]
    assert [hit["schritt"] for hit in hits] == ["1.1.6 Auswirkung und Machbarkeit"]


def test_unknown_step_lists_known_ones():
    with pytest.raises(ToolInputError, match="1.1.5, 1.1.6"):
        MethodGraph(NODES).step("9.9")


def test_missing_ontology_file_says_so(tmp_path: Path):
    with pytest.raises(ToolInputError, match="Ontologie fehlt"):
        MethodGraph.from_file(tmp_path / "pythia.json")
