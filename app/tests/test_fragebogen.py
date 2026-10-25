"""Methoden-Fragebogen: data loading, question order and the wizard in demo mode (AppTest, no AWS)."""
import json

import pytest
from streamlit.testing.v1 import AppTest

from fahrplan import IN_DEPTH, SIMPLIFIED
from fragebogen import in_depth_only_ids, input_key, load_method_steps, questions_for, steckbrief

APP = "../app.py"
TIMEOUT_S = 30


@pytest.fixture(scope="module")
def steps():
    return load_method_steps()


def test_catalogue_has_all_32_steps_in_fahrplan_order(steps):
    assert len(steps) == 32
    assert [steps[0].schritt_id, steps[-1].schritt_id] == ["1.1.1", "3.1"]
    assert steps[-1].group == "Run" and steps[0].group == "Unternehmensebene"


def test_simplified_variant_leaves_out_the_in_depth_steps(steps):
    in_depth_only = in_depth_only_ids(steps)
    assert {"1.3.1.4", "1.3.4.3", "1.3.4.4"} <= in_depth_only
    simplified = {question.step.schritt_id for question in questions_for(steps, SIMPLIFIED, in_depth_only)}
    in_depth = {question.step.schritt_id for question in questions_for(steps, IN_DEPTH, in_depth_only)}
    assert not simplified & in_depth_only
    assert in_depth_only <= in_depth


def test_a_repeated_input_is_asked_once_at_its_first_step(steps):
    questions = questions_for(steps, IN_DEPTH, set())
    keys = [question.key for question in questions]
    assert len(keys) == len(set(keys)) == 114
    strategy = next(question for question in questions if question.key == input_key("Unternehmensstrategie, "
                                                                                     "Vision und Mission"))
    assert strategy.step.schritt_id == "1.1.1"


def test_broken_step_names_its_position(tmp_path):
    path = tmp_path / "inputs.json"
    path.write_text(json.dumps({"schritte": [{"id": "1.1.1", "titel": "x", "phase": "Design"}]}), encoding="utf-8")
    with pytest.raises(ValueError, match="step 1"):
        load_method_steps(path)


def test_steckbrief_lists_only_answered_inputs_under_their_step(steps):
    questions = questions_for(steps, SIMPLIFIED, set())
    answers = {questions[0].key: "Bergbahn, 40 Mitarbeitende", questions[-1].key: "CHF 20'000 pro Jahr"}
    text = steckbrief(questions, answers, SIMPLIFIED)
    assert "1.1.1 Situation und Erwartung\n- Unternehmensinformationen: Bergbahn, 40 Mitarbeitende" in text
    assert text.rstrip().endswith("CHF 20'000 pro Jahr")
    assert questions[1].text not in text


@pytest.fixture
def survey(monkeypatch) -> AppTest:
    monkeypatch.setenv("PYTHIA_USE_MOCK", "1")
    app = AppTest.from_file(APP, default_timeout=TIMEOUT_S).run()
    return click(app, "Methoden-Fragebogen starten")


def click(app: AppTest, label: str) -> AppTest:
    next(button for button in app.button if button.label == label).click()
    return app.run()


def test_survey_asks_one_question_and_lets_it_stay_empty(survey):
    assert not survey.exception
    assert survey.title[0].value == "Methoden-Fragebogen"
    assert len(survey.text_area) == 1
    assert survey.text_area[0].label == "Unternehmensinformationen"
    survey = click(survey, "Weiter")
    assert survey.text_area[0].label == "Unternehmensstrategie, Vision und Mission"
    assert survey.session_state.fragebogen_answers == {}


def test_answers_survive_going_back(survey):
    survey.text_area[0].input("Bergbahn mit Hotel")
    survey = click(survey, "Weiter")
    survey = click(survey, "Zurück")
    assert survey.text_area[0].value == "Bergbahn mit Hotel"


def test_summary_hands_the_answers_to_pythia(survey):
    survey.text_area[0].input("Bergbahn mit Hotel")
    survey = click(survey, "Weiter")
    survey.session_state.fragebogen_index = 10_000  # jump to the summary
    survey = survey.run()
    assert any(item.value.startswith("1 von") for item in survey.markdown)
    survey = click(survey, "An Pythia übergeben")
    assert not survey.exception
    first_message = survey.session_state.messages[0]["content"]
    assert "Unternehmensinformationen: Bergbahn mit Hotel" in first_message


def test_roadmap_jumps_back_to_a_step_and_shows_its_answers(survey):
    survey.text_area[0].input("Bergbahn mit Hotel")
    survey = click(survey, "Weiter")
    survey.button_group[1].set_value("1.1.2").run()  # second picker: steps of the shown group
    assert survey.subheader[0].value == "1.1.2 Portfolio-Matrix"
    survey.button_group[1].set_value("1.1.1").run()
    assert survey.text_area[0].value == "Bergbahn mit Hotel"
    assert any("Bergbahn mit Hotel" in item.value for item in survey.markdown)


def test_roadmap_jumps_to_a_group_and_keeps_the_typed_answer(survey):
    survey.text_area[0].input("Bergbahn mit Hotel")
    survey.button_group[0].set_value("Build").run()
    assert survey.subheader[0].value == "2.1 Zielprozessmodellierung"
    assert survey.session_state.fragebogen_answers  # the answer typed before the jump is saved
