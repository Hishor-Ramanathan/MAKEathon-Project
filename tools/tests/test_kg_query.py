import json
from pathlib import Path

import pytest

from tools.common import ToolInputError
from tools.kg_query import MethodGraph, _compute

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


def test_prefers_fahrplan_title_and_searches_it():
    node = {**NODES[0], "titel": "Priorisierung strategischer KI-Ziele",
            "titel_fahrplan": "Identifizierung von KI-Anwendungsoptionen"}
    graph = MethodGraph([node])
    assert graph.step("1.1.5")["schritt"] == "1.1.5 Identifizierung von KI-Anwendungsoptionen"
    assert len(graph.search("anwendungsoptionen")["treffer"]) == 1


def test_unknown_step_lists_known_ones():
    with pytest.raises(ToolInputError, match="1.1.5, 1.1.6"):
        MethodGraph(NODES).step("9.9")


def test_missing_ontology_file_says_so(tmp_path: Path):
    with pytest.raises(ToolInputError, match="Ontologie fehlt"):
        MethodGraph.from_file(tmp_path / "pythia.json")


def test_loads_tims_export_format():
    graph = MethodGraph.from_file(Path(__file__).parent / "fixtures" / "pythia.json")
    assert graph.step("1.1.6")["leitfragen"] == []
    assert graph.step("1.1.5")["quelle"] == "Methodenkatalog S. 11"


@pytest.mark.parametrize("content", ["{nicht json", json.dumps(NODES), json.dumps({"knoten": [{"titel": "ohne id"}]})])
def test_invalid_ontology_is_rejected(tmp_path: Path, content: str):
    path = tmp_path / "pythia.json"
    path.write_text(content, encoding="utf-8")
    with pytest.raises(ToolInputError, match="Ontologie ungültig"):
        MethodGraph.from_file(path)


def test_blank_search_term_is_rejected():
    with pytest.raises(ToolInputError):
        _compute({"begriff": "  "})
