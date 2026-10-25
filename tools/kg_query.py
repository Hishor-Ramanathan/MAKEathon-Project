"""Look up a KI-4-KMU method step in Tim's ontology export, so every recommendation can cite its step."""
import json
from functools import cache
from pathlib import Path

from tools.common import ToolInputError, lambda_handler_for

# Same relative layout in the repo and in the Lambda zip: tools/ and ontology/ side by side.
ONTOLOGY_PATH = Path(__file__).resolve().parents[1] / "ontology" / "pythia.json"


class MethodGraph:
    """The method steps ("knoten") of ontology/pythia.json.

    Each step is {schritt_id, titel, leitfragen, quelle, vorgaenger, nachfolger, ...}.
    """

    def __init__(self, nodes: list[dict]):
        self._steps = {node["schritt_id"]: node for node in nodes}

    @classmethod
    def from_file(cls, path: Path) -> "MethodGraph":
        if not path.exists():
            raise ToolInputError("Ontologie fehlt (ontology/pythia.json, Export von Tim, Schritt T7)")
        try:
            nodes = json.loads(path.read_text(encoding="utf-8"))["knoten"]
        except (json.JSONDecodeError, TypeError, KeyError) as error:
            raise ToolInputError(f"Ontologie ungültig: kein JSON-Objekt mit 'knoten' ({error!r})") from error
        if not isinstance(nodes, list) or not all(isinstance(node, dict) and node.get("schritt_id") for node in nodes):
            raise ToolInputError("Ontologie ungültig: 'knoten' muss eine Liste von Schritten mit schritt_id sein")
        return cls(nodes)

    def step(self, schritt_id: str) -> dict:
        node = self._steps.get(schritt_id)
        if node is None:
            raise ToolInputError(f"Schritt {schritt_id} unbekannt. Bekannt: {', '.join(self._steps)}")
        return _answer(node)

    def search(self, begriff: str) -> dict:
        """Steps whose title or guiding questions mention the term, case-insensitive."""
        needle = begriff.casefold()
        hits = [node for node in self._steps.values() if needle in _searchable_text(node)]
        return {"treffer": [_answer(node) for node in hits]}


def _searchable_text(node: dict) -> str:
    titles = [node.get("titel", ""), node.get("titel_fahrplan", "")]
    return " ".join([*titles, *(node.get("leitfragen") or [])]).casefold()


def _answer(node: dict) -> dict:
    return {
        # Fahrplan title first: for 1.1.5/1.1.6 the onepager title names strategic goals, not application options
        "schritt": f"{node['schritt_id']} {node.get('titel_fahrplan') or node.get('titel', '')}".strip(),
        "leitfragen": node.get("leitfragen") or [],
        "vorgaenger": node.get("vorgaenger"),
        "nachfolger": node.get("nachfolger"),
        "quelle": node.get("quelle"),
    }


@cache
def _graph() -> MethodGraph:
    # Loaded once per Lambda cold start.
    return MethodGraph.from_file(ONTOLOGY_PATH)


def _compute(payload: dict) -> dict:
    schritt_id = str(payload.get("schritt_id") or "").strip()
    begriff = str(payload.get("begriff") or "").strip()
    if schritt_id:
        return _graph().step(schritt_id)
    if begriff:
        return _graph().search(begriff)
    raise ToolInputError("Gib schritt_id (z. B. '1.1.6') oder begriff (z. B. 'Priorisierung') an")


handler = lambda_handler_for(_compute)
