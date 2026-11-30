"""Roles per method step (issue #42, sheet task M52): the data the frontend tab and the Pythia-Team read."""
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
ROLLEN = ["Moderator:in", "KI-Expert:in", "HCD-Expert:in", "Fachexpert:in", "IT-Leiter:in", "Manager:in",
          "Softwareentwickler:in"]


def _load(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def knoten() -> list[dict]:
    return _load(ROOT / "ontology" / "pythia.json")["knoten"]


def test_every_step_has_both_role_lists_with_known_names(knoten):
    assert len(knoten) == 32
    for k in knoten:
        for feld in ("rollen_vereinfacht", "rollen_vertieft"):
            assert set(k[feld]) <= set(ROLLEN), (k["schritt_id"], feld)
        assert k["rollen_vertieft"], k["schritt_id"]


def test_steps_outside_the_simplified_variant_have_no_simplified_roles(knoten):
    for k in knoten:
        if not k["vereinfacht"]:
            assert k["rollen_vereinfacht"] == [], k["schritt_id"]


def test_pythia_role_is_a_catalogue_role_of_that_step(knoten):
    belegt = [k for k in knoten if k["pythia_rolle"]]
    # feat/unternehmensebene: only the three roles of the Unternehmensebene act before the workshop
    assert {k["pythia_rolle"] for k in belegt} == {"Moderator:in", "KI-Expert:in", "Manager:in"}
    assert {k["schritt_id"] for k in belegt} == {"1.1.1", "1.1.2", "1.1.4", "1.1.5", "1.1.6"}
    for k in belegt:
        assert k["pythia_rolle"] in k["rollen_vereinfacht"] + k["rollen_vertieft"], k["schritt_id"]


def test_examples_from_the_catalogue(knoten):
    by_id = {k["schritt_id"]: k for k in knoten}
    assert by_id["1.3.1.1"]["rollen_vereinfacht"] == ["Moderator:in", "KI-Expert:in", "Manager:in"]
    assert by_id["1.3.1.1"]["rollen_vertieft"] == ["Moderator:in", "KI-Expert:in", "Fachexpert:in", "IT-Leiter:in"]
    assert by_id["1.3.1.4"]["rollen_vereinfacht"] == []
    assert by_id["1.3.4.4"]["design_thinking"] == "Prototype"


def test_role_file_and_agent_copies_match():
    rollen = _load(ROOT / "ontology" / "rollen.json")
    assert [r["name"] for r in rollen] == ROLLEN
    assert all(r["kuerzel"] and r["kurz"] and r["verantwortlichkeiten"] for r in rollen)
    assert _load(ROOT / "agents" / "data" / "rollen.json") == rollen
    assert _load(ROOT / "agents" / "data" / "pythia.json") == _load(ROOT / "ontology" / "pythia.json")
