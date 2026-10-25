"""Page «So funktioniert Pythia» against the real ontology/pythia.json, so the shown counts cannot drift."""
import json

import pytest
from streamlit.testing.v1 import AppTest

import fahrplan
from wissensgraph import data_flow_stages, limits_list, reading_example, structure_tiles

APP = "../app.py"


@pytest.fixture(scope="module")
def ontology():
    raw = json.loads(fahrplan.STEPS_PATH.read_text(encoding="utf-8"))
    return raw, fahrplan.load_steps(), fahrplan.load_roles(), fahrplan.load_data_flow()


def test_tiles_count_what_the_ontology_holds(ontology):
    raw, steps, roles, flow = ontology
    tiles = structure_tiles(steps, roles, flow)
    workshop = sum(1 for node in raw["knoten"] if not node.get("pythia_rolle"))
    for value in (len(raw["knoten"]), len(raw["aufgaben"]), len(raw["artefakte"])):
        assert f"<span>{value}</span>" in tiles
    assert f"{len(raw['knoten']) - workshop} mit Agent, {workshop} im Workshop" in tiles


def test_every_task_appears_once_in_its_stufe(ontology):
    raw, _, _, flow = ontology
    stages = data_flow_stages(flow)
    for task in raw["aufgaben"]:
        assert stages.count(f">{task['name']}<br>") == 1
    assert f"Stufe {max(task['stufe'] for task in raw['aufgaben'])}" in stages


def test_reading_example_follows_the_relations_of_1_1_6(ontology):
    _, steps, _, flow = ontology
    assert "Schritt 1.1.6" in reading_example(steps, flow)
    assert "Zuständig im Pythia-Team: KI-Expert:in" in reading_example(steps, flow)


def test_limits_count_the_steps_without_agent(ontology):
    _, steps, _, _ = ontology
    assert f"{sum(1 for step in steps if not step.pythia_rolle)} Schritte ohne Agent" in limits_list(steps)


def test_start_page_explains_pythia_in_its_second_tab(monkeypatch):
    monkeypatch.setenv("PYTHIA_USE_MOCK", "1")
    app = AppTest.from_file(APP, default_timeout=30).run()
    assert not app.exception
    assert [tab.label for tab in app.tabs] == ["Beratung", "So funktioniert Pythia"]
    assert app.tabs[1].header[0].value == "Die Methode als Wissensgraph"
