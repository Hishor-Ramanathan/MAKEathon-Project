"""Data flow of the Pythia-Team in the ontology: each task gets only the artefacts it needs."""
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture(scope="module")
def ontologie() -> dict:
    return json.loads((ROOT / "ontology" / "pythia.json").read_text(encoding="utf-8"))


def test_every_needed_artefact_comes_from_an_earlier_stage_or_is_an_input(ontologie):
    eingaben = {a["name"] for a in ontologie["artefakte"] if not a["schritt"]}
    stufe_von = {name: t["stufe"] for t in ontologie["aufgaben"] for name in t["liefert"]}
    for t in ontologie["aufgaben"]:
        for name in t["braucht"]:
            assert name in eingaben or stufe_von[name] < t["stufe"], (t["name"], name)


def test_stages_follow_the_fahrplan_of_the_team(ontologie):
    stufe = {t["name"]: t["stufe"] for t in ontologie["aufgaben"]}
    assert stufe["moderator_ausgangslage"] == 1
    assert stufe["fachexpertin_problem"] == stufe["it_leiterin_landschaft"] == stufe["ki_expertin_reifegrad"] == 2
    assert stufe["ki_expertin_optionen"] < stufe["managerin_prioritaet"] < stufe["managerin_entscheid"]
    assert stufe["moderator_synthese"] == max(stufe.values())


def test_every_step_with_a_pythia_role_names_its_task(ontologie):
    rolle_von = {t["name"]: t["rolle"] for t in ontologie["aufgaben"]}
    for k in ontologie["knoten"]:
        if k["pythia_rolle"]:
            assert rolle_von[k["pythia_aufgabe"]] == k["pythia_rolle"], k["schritt_id"]
        else:
            assert k["pythia_aufgabe"] == "", k["schritt_id"]


def test_optionen_get_the_profile_problem_and_it_but_not_the_business_case(ontologie):
    optionen = next(t for t in ontologie["aufgaben"] if t["name"] == "ki_expertin_optionen")
    assert {"CapabilityMap", "Problemstellung", "ITLandschaft", "Reifegrad"} <= set(optionen["braucht"])
    assert "BusinessCase" not in optionen["braucht"]


def test_a_step_lists_only_what_its_own_task_delivers(ontologie):
    liefert = {t["name"]: set(t["liefert"]) for t in ontologie["aufgaben"]}
    for knoten in ontologie["knoten"]:
        assert set(knoten["liefert"]) <= liefert.get(knoten["pythia_aufgabe"], set()), knoten["schritt_id"]
    schritte = {k["schritt_id"]: k["liefert"] for k in ontologie["knoten"]}
    assert "Reifegrad" not in schritte["1.1.1"] and "Praxischeck" not in schritte["1.3.5.1"]
