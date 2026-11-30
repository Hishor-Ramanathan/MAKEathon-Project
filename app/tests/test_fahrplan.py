"""Tab «Fahrplan & Rollen» (M53) against a 3-step excerpt of ontology/pythia.json from #42 (fixtures/)."""
import json
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

import fahrplan
from backend import MOCK_PATH
from fahrplan import (
    COVERED,
    IN_DEPTH,
    IN_DEPTH_ONLY,
    RECOMMENDED,
    SIMPLIFIED,
    MethodDataMissing,
    Step,
    in_fahrplan_order,
    load_data_flow,
    load_roles,
    load_steps,
    recommended_ids,
    step_markup,
    step_status,
    team_contribution,
    workshop_roles,
)
from tests.demo_flow import load_gaw_demo

FIXTURES = Path(__file__).resolve().parent / "fixtures"
STEPS_FIXTURE = FIXTURES / "pythia_roles.json"
ROLES_FIXTURE = FIXTURES / "rollen.json"
ONTOLOGY_STEPS = fahrplan.STEPS_PATH  # the real file with the data flow of #57
INPUTS_OF_1_1_5 = {"Ausgangslage": "1.1.1", "Portfolio": "1.1.2", "CapabilityMap": "1.1.4"}  # plus the Steckbrief
UNTERNEHMENSEBENE = {"1.1.1": "Situation und Erwartung", "1.1.2": "Portfolio-Matrix",
                     "1.1.3": "Business Motivation Model for AI (BMM4AI)", "1.1.4": "Capability Map",
                     "1.1.5": "Priorisierung strategischer KI-Ziele", "1.1.6": "Bewertung strategischer KI-Ziele"}
APP = "../app.py"
TIMEOUT_S = 30


@pytest.fixture
def steps() -> dict[str, Step]:
    return {step.schritt_id: step for step in load_steps(STEPS_FIXTURE)}


@pytest.fixture
def antwort() -> dict:
    return json.loads(MOCK_PATH.read_text(encoding="utf-8"))


def chain_step(step_id: str, before: str, after: str) -> Step:
    return Step(step_id, step_id, "", "Design", "", "", "", (), "", (), (), "", before, after)


def test_steps_follow_the_fahrplan_and_keep_unchained_steps_in_file_order():
    assert [step.schritt_id for step in load_steps(STEPS_FIXTURE)] == ["1.1.2", "1.3.1.1", "1.3.1.4"]
    shuffled = [chain_step("B", "A", "C"), chain_step("C", "B", ""), chain_step("A", "", "B")]
    assert [step.schritt_id for step in in_fahrplan_order(shuffled)] == ["A", "B", "C"]


def test_data_without_role_fields_is_reported(tmp_path):
    old = tmp_path / "pythia.json"
    old.write_text(json.dumps({"knoten": [{"schritt_id": "1.1.1", "titel": "Situation und Erwartung"}]}))
    with pytest.raises(MethodDataMissing, match="pythia_rolle"):
        load_steps(old)


def test_status_says_why_a_step_is_grey(steps):
    assert step_status(steps["1.3.1.1"], set(), SIMPLIFIED) == [COVERED]
    assert step_status(steps["1.3.1.4"], set(), SIMPLIFIED) == [IN_DEPTH_ONLY]
    assert step_status(steps["1.3.1.4"], {"1.3.1.4"}, IN_DEPTH) == [RECOMMENDED]


def test_recommended_steps_come_from_roadmap_and_sources(antwort):
    assert recommended_ids(antwort) == {"1.1.6", "3.1", "1.3.1.4"}


def test_roles_depend_on_the_variant(steps):
    assert steps["1.3.1.1"].roles(SIMPLIFIED) == ("Moderator:in", "KI-Expert:in", "Manager:in")
    assert steps["1.3.1.1"].roles(IN_DEPTH) == ("Moderator:in", "KI-Expert:in", "Fachexpert:in", "IT-Leiter:in")
    assert not steps["1.3.1.4"].in_variant(SIMPLIFIED)


def test_workshop_roles_join_the_steps_of_a_phase_in_catalogue_order(steps):
    assert workshop_roles(list(steps.values())) == {
        "Empathize": ["Moderator:in", "KI-Expert:in", "HCD-Expert:in", "Fachexpert:in", "IT-Leiter:in"]}


def test_a_role_agent_contributes_only_with_the_team_field():
    assert team_contribution({}, "IT-Leiter:in") == ""
    antwort = {"team": [{"rolle": "IT-Leiter:in", "ergebnis": "ERP mit Schnittstelle zum Ticketing"}]}
    assert team_contribution(antwort, "IT-Leiter:in") == "ERP mit Schnittstelle zum Ticketing"
    assert team_contribution(antwort, "Manager:in") == ""


def test_every_catalogue_role_has_an_avatar_style():
    from theme import tokens

    roles = load_roles(ROLES_FIXTURE)
    assert set(roles) == set(tokens.ROLE_STYLES)
    assert all(tokens.ROLE_STYLES[name].kuerzel == role.kuerzel for name, role in roles.items())


# --- Click through the tab in demo mode ------------------------------------------------------------------------


@pytest.fixture
def result_app(monkeypatch) -> AppTest:
    monkeypatch.setenv("PYTHIA_USE_MOCK", "1")
    monkeypatch.setattr(fahrplan, "STEPS_PATH", STEPS_FIXTURE)
    monkeypatch.setattr(fahrplan, "ROLES_PATH", ROLES_FIXTURE)
    app = AppTest.from_file(APP, default_timeout=TIMEOUT_S).run()
    return load_gaw_demo(app)


@pytest.fixture
def ontology_app(monkeypatch) -> AppTest:
    """The demo result with the real ontology (all 32 steps), not the small role fixture."""
    monkeypatch.setenv("PYTHIA_USE_MOCK", "1")
    return load_gaw_demo(AppTest.from_file(APP, default_timeout=TIMEOUT_S).run())


def page_text(app: AppTest) -> str:
    return "\n".join(markdown.value for markdown in app.markdown)


def test_tab_is_there_and_starts_simplified(result_app):
    assert not result_app.exception
    assert "Fahrplan & Rollen" in [tab.label for tab in result_app.tabs]
    assert result_app.radio(key="fahrplan_variant").value == SIMPLIFIED
    text = page_text(result_app)
    assert "schnell, pragmatisch und hypothesengetrieben" in text
    assert "Rollen laut KI-4-KMU-Methodenkatalog (Entwurf 08.05.2026)" in text
    assert "Wen braucht Ihr KMU in den Workshops?" not in text


def test_switch_shows_the_roles_of_1_1_6_and_the_workshop_roles(ontology_app):
    assert list(ontology_app.selectbox(key="fahrplan_step").options) == [
        f"{sid} · {title}" for sid, title in UNTERNEHMENSEBENE.items()]
    ontology_app.selectbox(key="fahrplan_step").set_value("1.1.6").run()
    text = page_text(ontology_app)
    assert "Rollen in der vereinfachten Variante (4)" in text
    assert "zuständig im Pythia-Team: <strong>Manager:in</strong>" in text

    ontology_app.radio(key="fahrplan_variant").set_value(IN_DEPTH).run()
    text = page_text(ontology_app)
    assert "Rollen in der vertieften Variante (4)" in text
    assert "Wen braucht Ihr KMU in den Workshops?" in text


def test_only_the_unternehmensebene_is_listed_the_rest_as_one_line_per_level(ontology_app):
    text = page_text(ontology_app)
    assert '<span class="fhnw-fahrplan__id">1.1.6</span>' in text
    assert '<span class="fhnw-fahrplan__id">1.3.1.4</span>' not in text
    assert "Danach im Workshop mit Ihrem Team" in text
    for level, n in (("Design · Prozessebene", 4), ("Design · Aufgabenebene", 18), ("Build", 3), ("Run", 1)):
        assert f'{level}</span><span class="fhnw-fahrplan__id">{n} Schritte</span>' in text


def test_tab_explains_missing_role_data(monkeypatch, tmp_path):
    old = tmp_path / "pythia.json"
    old.write_text(json.dumps({"knoten": [{"schritt_id": "1.1.1"}]}))
    monkeypatch.setenv("PYTHIA_USE_MOCK", "1")
    monkeypatch.setattr(fahrplan, "STEPS_PATH", old)
    app = AppTest.from_file(APP, default_timeout=TIMEOUT_S).run()
    load_gaw_demo(app)
    assert not app.exception
    assert any(info.value == fahrplan.MISSING_DATA_NOTE for info in app.info)


# --- Data flow of the Pythia-Team (#59) -------------------------------------------------------------------------


def detail(step_id: str, path: Path = ONTOLOGY_STEPS) -> str:
    steps = {step.schritt_id: step for step in load_steps(path)}
    return step_markup(steps[step_id], set(), SIMPLIFIED, {}, load_data_flow(path))


def test_a_workshop_step_has_no_agent_task():
    text = detail("1.3.1.2")
    assert "selbst in einem Workshop" in text
    assert "Agent-Aufgabe" not in text


def test_data_without_the_data_flow_hides_the_section():
    assert not load_data_flow(STEPS_FIXTURE).tasks
    text = detail("1.3.1.1", STEPS_FIXTURE)
    assert "zuständig im Pythia-Team: <strong>IT-Leiter:in</strong>" in text
    assert "Agent-Aufgabe" not in text and "bekommt" not in text


def test_selecting_1_1_5_shows_its_task_inputs_and_output(monkeypatch):
    monkeypatch.setenv("PYTHIA_USE_MOCK", "1")
    app = AppTest.from_file(APP, default_timeout=TIMEOUT_S).run()
    load_gaw_demo(app)
    app.selectbox(key="fahrplan_step").set_value("1.1.5").run()
    assert not app.exception
    text = page_text(app)
    assert "<strong>ki_expertin_optionen</strong> · Stufe 2 von 4" in text
    received, delivered = text.split('<p class="fhnw-fahrplan__flow-label">bekommt</p>')[1].split(
        '<p class="fhnw-fahrplan__flow-label">liefert</p>')
    assert received.count("<li>") == len(INPUTS_OF_1_1_5) + 1 and "<strong>Steckbrief</strong>" in received
    assert all(f"<strong>{name}</strong> aus Schritt {source}" in received for name, source in INPUTS_OF_1_1_5.items())
    assert delivered.split("</ul>")[0].count("<li>") == 2 and "<strong>Anwendungsoptionen</strong>" in delivered
