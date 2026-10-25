"""Methoden-Fragebogen (vertiefte Variante): data, question order, the map page and the questions in demo mode
(AppTest, no AWS). AppTest cannot click inside the map component, so tests open a station through the session."""
import json

import pytest
from streamlit.testing.v1 import AppTest

import answer_store
import fragebogen
from fragebogen import (
    QUESTION,
    SUMMARY,
    demo_answers,
    first_question_of,
    input_key,
    load_method_steps,
    questions_for,
    steckbrief,
)

APP = "../app.py"
TIMEOUT_S = 30


@pytest.fixture(scope="module")
def steps():
    return load_method_steps()


@pytest.fixture(scope="module")
def questions(steps):
    return questions_for(steps)


def test_catalogue_has_all_32_steps_in_fahrplan_order(steps):
    assert len(steps) == 32
    assert [steps[0].schritt_id, steps[-1].schritt_id] == ["1.1.1", "3.1"]
    assert steps[-1].group == "Run" and steps[0].group == "Unternehmensebene"
    titles = {step.schritt_id: step.titel_fahrplan for step in steps}
    assert titles["1.1.5"] == "Identifizierung von KI-Anwendungsoptionen"  # the Fahrplan name, not the onepager's


def test_a_repeated_input_is_asked_once_at_its_first_step(questions):
    keys = [question.key for question in questions]
    assert len(keys) == len(set(keys)) == 114
    strategy = next(question for question in questions
                    if question.key == input_key("Unternehmensstrategie, Vision und Mission"))
    assert strategy.step.schritt_id == "1.1.1"


def test_every_station_opens_one_of_its_own_inputs(steps, questions):
    for step in steps:
        assert questions[first_question_of(questions, step)].key in {input_key(text) for text in step.inputs}


def test_a_station_opens_its_own_question_before_one_asked_earlier(steps, questions):
    portfolio = next(step for step in steps if step.schritt_id == "1.1.2")  # also lists 1.1.1's «Strategie»
    assert questions[first_question_of(questions, portfolio)].text == "Business Model Canvas"


def test_broken_step_names_its_position(tmp_path):
    path = tmp_path / "inputs.json"
    path.write_text(json.dumps({"schritte": [{"id": "1.1.1", "titel": "x", "phase": "Design"}]}), encoding="utf-8")
    with pytest.raises(ValueError, match="step 1"):
        load_method_steps(path)


def test_demo_answers_only_match_known_inputs(questions):
    answers = demo_answers(questions)
    assert answers[input_key("Informationen zum aktuellen KI-Einsatz")] == "KI bisher nur im WLAN-Produkt (Plume)."
    assert len(answers) < len(questions)  # the demo leaves what GAW's Steckbrief does not say empty


def test_steckbrief_lists_only_answered_inputs_under_their_step(questions):
    answers = {questions[0].key: "Bergbahn, 40 Mitarbeitende", questions[-1].key: "CHF 20'000 pro Jahr"}
    text = steckbrief(questions, answers)
    assert "1.1.1 Situation und Erwartung\n- Unternehmensinformationen: Bergbahn, 40 Mitarbeitende" in text
    assert text.rstrip().endswith("CHF 20'000 pro Jahr")
    assert questions[1].text not in text


@pytest.fixture(autouse=True)
def local_store(monkeypatch, tmp_path):
    """Every test saves into its own folder, never into app/.fragebogen or DynamoDB."""
    monkeypatch.delenv(answer_store.TABLE_ENV, raising=False)
    monkeypatch.setattr(answer_store, "LOCAL_DIR", tmp_path)
    return tmp_path


@pytest.fixture
def survey(monkeypatch) -> AppTest:
    monkeypatch.setenv("PYTHIA_USE_MOCK", "1")
    app = AppTest.from_file(APP, default_timeout=TIMEOUT_S).run()
    return click(app, "Vertiefte Variante starten")


def click(app: AppTest, label: str) -> AppTest:
    next(button for button in app.button if button.label == label).click()
    return app.run()


def open_question(app: AppTest, index: int) -> AppTest:
    """What a click on a station does: show that question."""
    app.session_state.fragebogen_index = index
    app.session_state.fragebogen_view = QUESTION
    return app.run()


def test_in_depth_variant_opens_on_the_map(survey):
    assert not survey.exception
    assert survey.title[0].value == "Vertiefte Variante"
    assert not survey.text_area
    assert {fragebogen.DEMO_LABEL, "Übersicht und an Pythia übergeben"} <= {button.label for button in survey.button}


def test_a_question_may_stay_empty(survey):
    survey = open_question(survey, 0)
    assert survey.text_area[0].label == "Unternehmensinformationen"
    survey = click(survey, "Weiter")
    assert survey.text_area[0].label == "Unternehmensstrategie, Vision und Mission"
    assert survey.session_state.fragebogen_answers == {}


def test_answers_survive_going_back_and_to_the_map(survey):
    survey = open_question(survey, 0)
    survey.text_area[0].input("Bergbahn mit Hotel")
    survey = click(survey, "Weiter")
    survey = click(survey, "Zur Karte")
    assert not survey.text_area
    survey = open_question(survey, 0)
    assert survey.text_area[0].value == "Bergbahn mit Hotel"
    assert any("Bergbahn mit Hotel" in item.value for item in survey.markdown)  # the step's answer list


def test_demo_fills_the_gaw_answers(survey):
    survey = click(survey, fragebogen.DEMO_LABEL)
    answers = survey.session_state.fragebogen_answers
    assert answers[input_key("Informationen zum aktuellen KI-Einsatz")] == "KI bisher nur im WLAN-Produkt (Plume)."
    survey = open_question(survey, 0)
    assert survey.text_area[0].value.startswith("GA Weissenstein GmbH")


def test_summary_hands_the_answers_to_pythia(survey):
    survey = open_question(survey, 0)
    survey.text_area[0].input("Bergbahn mit Hotel")
    survey = click(survey, "Weiter")
    survey = click(survey, "Zur Karte")
    survey = click(survey, "Übersicht und an Pythia übergeben")
    assert survey.session_state.fragebogen_view == SUMMARY
    assert any(item.value.startswith("1 von") for item in survey.markdown)
    survey = click(survey, "An Pythia übergeben")
    assert not survey.exception
    assert "Unternehmensinformationen: Bergbahn mit Hotel" in survey.session_state.messages[0]["content"]


def test_progress_is_saved_and_a_reload_with_the_link_reopens_it(survey):
    survey = open_question(survey, 0)
    survey.text_area[0].input("Bergbahn mit Hotel")
    survey = click(survey, "Weiter")
    fall_id = survey.session_state.fragebogen_fall_id
    assert answer_store.load_progress(fall_id)["index"] == 1

    reloaded = AppTest.from_file(APP, default_timeout=TIMEOUT_S)
    reloaded.query_params["fall"] = fall_id
    reloaded.run()
    assert reloaded.title[0].value == "Vertiefte Variante"
    assert reloaded.text_area[0].label == "Unternehmensstrategie, Vision und Mission"
    reloaded = click(reloaded, "Zurück")
    assert reloaded.text_area[0].value == "Bergbahn mit Hotel"


def test_a_crafted_fall_id_never_reaches_the_store(local_store):
    assert answer_store.load_progress("../../etc/passwd") is None
    assert not answer_store.save_progress("../evil", {"answers": {}})
    assert list(local_store.iterdir()) == []


class FakeDynamo:
    def __init__(self):
        self.items = {}

    def put_item(self, TableName, Item):  # noqa: N803 - boto3's parameter names
        self.items[Item["fall_id"]["S"]] = Item

    def get_item(self, TableName, Key):  # noqa: N803
        item = self.items.get(Key["fall_id"]["S"])
        return {"Item": item} if item else {}


def test_dynamo_store_round_trips_the_progress_as_json():
    store = answer_store.DynamoAnswerStore("pythia-fragebogen", client=FakeDynamo())
    progress = {"answers": {"unternehmensinformationen": "Bergbahn, «Hotel»"}, "index": 3, "view": QUESTION}
    store.save("a" * 32, progress)
    assert store.load("a" * 32) == progress
    assert store.load("b" * 32) is None


def test_a_failing_store_keeps_the_survey_going(survey, monkeypatch):
    def broken(*_args):
        raise OSError("disk full")
    monkeypatch.setattr(answer_store.FileAnswerStore, "save", broken)
    survey = open_question(survey, 0)
    survey = click(survey, "Weiter")
    assert not survey.exception
    assert survey.text_area[0].label == "Unternehmensstrategie, Vision und Mission"
    assert survey.caption[0].value == fragebogen.UNSAVED_NOTE
