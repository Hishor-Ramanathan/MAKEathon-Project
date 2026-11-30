"""Page «So funktioniert Pythia» against the real ontology/pythia.json, so the shown counts cannot drift."""
import json
import re

import pytest
from streamlit.testing.v1 import AppTest

import fahrplan
from wissensgraph import (
    READING_EXAMPLE_STEP,
    SECTIONS,
    _section,
    agent_filter,
    data_flow_explorer,
    limits_list,
    reading_example,
    responsibility,
    schema_classes,
    schema_relations,
    section_nav,
    step_explorer,
)

APP = "../app.py"


@pytest.fixture(scope="module")
def ontology():
    raw = json.loads(fahrplan.STEPS_PATH.read_text(encoding="utf-8"))
    return raw, fahrplan.load_steps(), fahrplan.load_roles(), fahrplan.load_data_flow()


def test_class_diagram_counts_what_the_ontology_holds(ontology):
    raw, steps, roles, flow = ontology
    counts = {box.name: box.count for box in schema_classes(steps, roles, flow)}
    assert counts == {"Phase": 3, "Ebene": 3, "Schritt": len(raw["knoten"]), "Rolle": 7,
                      "Aufgabe": len(raw["aufgaben"]), "Artefakt": len(raw["artefakte"])}
    assert (counts["Schritt"], counts["Aufgabe"], counts["Artefakt"]) == (32, 5, 13)


def test_class_diagram_counts_the_links_of_each_relation(ontology):
    raw, steps, _, flow = ontology
    links = {relation.name: relation.count for relation in schema_relations(steps, flow)}
    assert links["bearbeitetVon"] == sum(1 for node in raw["knoten"] if node.get("pythia_rolle"))
    assert links["braucht"] == sum(len(task["braucht"]) for task in raw["aufgaben"])
    assert links["nachfolger"] == len(raw["knoten"]) - 1
    assert links["vonRolle"] == len(raw["aufgaben"])


def test_every_step_is_a_card_with_its_agent(ontology):
    raw, steps, _, flow = ontology
    markup = step_explorer(steps, flow)
    cards = re.findall(r'data-step="([^"]+)" data-agent="([^"]*)"', markup)
    assert dict(cards) == {node["schritt_id"]: node.get("pythia_rolle") or "" for node in raw["knoten"]}
    assert markup.count('data-step-detail="') == len(raw["knoten"])
    assert markup.count(" hidden>") == len(raw["knoten"]) - 1  # only the reading example is open
    assert f'data-step-detail="{READING_EXAMPLE_STEP}">' in markup


def test_workshop_steps_are_muted(ontology):
    _, steps, _, flow = ontology
    markup = step_explorer(steps, flow)
    workshop = sum(1 for step in steps if not step.pythia_rolle)
    assert markup.count("fhnw-explorer__card is-muted") == workshop == markup.count('data-agent=""')


def test_agent_filter_has_a_chip_per_role_and_one_for_the_workshop(ontology):
    _, steps, roles, _ = ontology
    chips = re.findall(r'data-filter="([^"]*)"', agent_filter(steps, roles))
    assert chips == [*roles, ""] and len(roles) == 7


def test_data_flow_links_each_task_to_its_suppliers_and_consumers(ontology):
    raw, _, _, flow = ontology
    _, steps, _, _ = ontology
    markup = data_flow_explorer(flow, steps)
    tasks = re.findall(r'data-task="([^"]+)" data-suppliers="([^"]*)" data-consumers="([^"]*)"', markup)
    assert len(tasks) == len(raw["aufgaben"]) == 5
    links = {name: (set(suppliers.split()), set(consumers.split())) for name, suppliers, consumers in tasks}
    assert links["moderator_ausgangslage"][0] == set()
    assert "ki_expertin_optionen" in links["moderator_ausgangslage"][1]
    assert "moderator_ausgangslage" in links["ki_expertin_optionen"][0]
    assert f"Stufe {max(task['stufe'] for task in raw['aufgaben'])}" in markup


def test_reading_example_follows_the_relations_of_1_1_6(ontology):
    _, steps, _, flow = ontology
    assert "Schritt 1.1.6" in reading_example(steps, flow)
    assert "Zuständig im Pythia-Team: Manager:in" in reading_example(steps, flow)


def test_limits_count_the_steps_without_agent(ontology):
    _, steps, _, _ = ontology
    assert f"{sum(1 for step in steps if not step.pythia_rolle)} Schritte ohne Agent" in limits_list(steps)


def test_start_page_explains_the_level_and_how_pythia_works(monkeypatch):
    monkeypatch.setenv("PYTHIA_USE_MOCK", "1")
    app = AppTest.from_file(APP, default_timeout=30).run()
    assert not app.exception
    assert not app.tabs  # one navbar, no second row of tabs
    assert [b.label for b in app.button if b.key and b.key.startswith("nav_")] == [
        "Startseite", "Unternehmensebene", "So funktioniert Pythia", "Quick-Check", "Vertiefte Variante",
        "Ergebnis"]
    app.button(key="nav_unternehmensebene").click().run()
    assert app.header[0].value == "Die Unternehmensebene"
    level = " ".join(markdown.value for markdown in app.markdown)
    for part in ("Situation und Erwartungen", "Portfolio", "Fähigkeiten", "Priorisierung"):
        assert part in level
    assert "18 Schritte" in level and "4 Schritte" in level  # Aufgaben- and Prozessebene, from the ontology
    app.button(key="nav_methode").click().run()
    assert app.header[0].value == "Die Methode als Wissensgraph"


def test_tab_explains_missing_data(monkeypatch, tmp_path):
    old = tmp_path / "pythia.json"
    old.write_text(json.dumps({"knoten": [{"schritt_id": "1.1.1"}]}))
    monkeypatch.setenv("PYTHIA_USE_MOCK", "1")
    monkeypatch.setattr(fahrplan, "STEPS_PATH", old)
    app = AppTest.from_file(APP, default_timeout=30).run()
    assert not app.exception
    app.button(key="nav_methode").click().run()
    assert fahrplan.MISSING_DATA_NOTE in [info.value for info in app.info]


def test_section_nav_links_to_every_section_anchor():
    nav = section_nav()
    for anchor, _ in SECTIONS:
        assert f'href="#{anchor}"' in nav
        assert f'id="{anchor}"' in _section(anchor, "Titel")


def test_task_card_says_what_the_agent_is_in_charge_of(ontology):
    _, steps, _, flow = ontology
    titles = {step.schritt_id: step.titel for step in steps}
    options = flow.tasks["ki_expertin_optionen"]
    assert titles["1.1.5"] in responsibility(options, titles)
    assert responsibility(flow.tasks["ki_expertin_reifegrad"], titles) == "Reifegrad"
