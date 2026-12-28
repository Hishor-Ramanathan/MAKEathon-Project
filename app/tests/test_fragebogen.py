"""Methoden-Fragebogen (vertiefte Variante): data, question order, the map page and the questions in demo mode
(AppTest, no AWS). AppTest cannot click inside the map component, so tests open a station through the session."""
import json
from types import SimpleNamespace

import pytest
from streamlit.testing.v1 import AppTest

import answer_store
import fragebogen
import voice
from fragebogen import (
    QUESTION,
    SUMMARY,
    demo_answers,
    first_question_of,
    input_key,
    load_method_steps,
    missing_required,
    question_sentences,
    questions_for,
    required_keys,
    steckbrief,
)

APP = "../app.py"
TIMEOUT_S = 30


@pytest.fixture(scope="module")
def steps():
    return load_method_steps()


@pytest.fixture(scope="module")
def questions(steps):
    return questions_for(steps, required_keys(steps))


OPTIONAL = 4  # 1.1.1 «Desk Research über das Unternehmen», the first question that may stay empty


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


def test_every_input_reads_as_a_short_question(steps):
    sentences = question_sentences(steps)
    assert len(sentences) == 114
    assert all(sentence.endswith("?") and len(sentence) <= 80 for sentence in sentences.values())
    assert sentences[input_key("Unternehmensinformationen")] == "Wer ist Ihr Unternehmen: Branche, Sitz, Grösse?"


def test_a_missing_question_sentence_fails_loading(steps, tmp_path):
    path = tmp_path / "fragen.json"
    path.write_text(json.dumps({"fragen": {"Unternehmensinformationen": "Wer sind Sie?"}}), encoding="utf-8")
    with pytest.raises(ValueError, match="no question for"):
        question_sentences(steps, path)


def test_pythia_gets_the_catalogue_names_not_the_sentences(steps):
    questions = questions_for(steps, sentences=question_sentences(steps))
    text = steckbrief(questions, {questions[0].key: "GA Weissenstein"})
    assert "- Unternehmensinformationen: GA Weissenstein" in text
    assert "Wer ist Ihr Unternehmen" not in text


def test_only_what_every_company_has_is_required(questions):
    required = [question.text for question in questions if question.pflicht]
    assert required == ["Unternehmensinformationen", "Informationen zum aktuellen KI-Einsatz",
                        "Bestehende Herausforderungen und Ziele", "Übersicht bestehender Produkte und Services",
                        "Übersicht bestehender Prozesse", "Bestehende Systemlandschaft"]
    assert not questions[OPTIONAL].pflicht


def test_the_demo_answers_every_required_question(questions):
    assert missing_required(questions, demo_answers(questions)) == []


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
def core(monkeypatch) -> AppTest:
    monkeypatch.setenv("PYTHIA_USE_MOCK", "1")
    app = AppTest.from_file(APP, default_timeout=TIMEOUT_S).run()
    return click(app, "Vertiefte Variante starten")


@pytest.fixture
def survey(core) -> AppTest:
    return core


def click(app: AppTest, label: str) -> AppTest:
    next(button for button in app.button if button.label == label).click()
    return app.run()


def open_question(app: AppTest, index: int) -> AppTest:
    """What a click on a station does: show that question."""
    app.session_state.fragebogen_index = index
    app.session_state.fragebogen_view = QUESTION
    return app.run()


def test_in_depth_variant_opens_on_the_core_questions_of_the_unternehmensebene(core):
    assert not core.exception
    assert core.title[0].value == "Vertiefte Variante"
    assert len(core.text_area) == 10  # the 3 Kernfragen of the Aufgabenebene wait for the workshop
    assert sum(area.label.endswith("(Pflicht)") for area in core.text_area) == 5
    assert next(button for button in core.button if button.label == "An Pythia übergeben").disabled


def test_core_questions_are_saved_and_the_demo_hands_over_at_once(core):
    core.text_area[0].input("Bergbahn mit Hotel")
    core = core.run()
    assert answer_store.load_progress(core.session_state.fragebogen_fall_id)["answers"]
    core = click(core, fragebogen.DEMO_LABEL)
    assert core.text_area[0].value.startswith("GA Weissenstein GmbH")
    core = click(core, "An Pythia übergeben")
    assert not core.exception
    assert "Unternehmensinformationen: GA Weissenstein GmbH" in core.session_state.messages[0]["content"]


def test_the_map_and_the_core_questions_share_one_page(survey):
    assert {fragebogen.DEMO_LABEL, "Alle Angaben ansehen", "An Pythia übergeben"} <= {b.label for b in survey.button}
    survey = open_question(survey, 1)
    assert len(survey.text_area) == 1
    survey = click(survey, "Zur Karte")
    assert len(survey.text_area) == 10


def test_an_optional_question_may_stay_empty(survey):
    survey = open_question(survey, OPTIONAL)
    assert survey.text_area[0].label == "Was sagen Website, Presse oder Branchenberichte über Sie?"
    survey = click(survey, "Weiter")
    assert survey.text_area[0].label == "Wie digital arbeiten Sie heute im Alltag?"
    assert survey.session_state.fragebogen_answers == {}


def test_a_required_question_cannot_stay_empty(survey):
    survey = open_question(survey, 0)
    assert survey.text_area[0].label == "Wer ist Ihr Unternehmen: Branche, Sitz, Grösse? (Pflicht)"
    assert next(button for button in survey.button if button.label == "Überspringen").disabled
    survey = click(survey, "Weiter")
    assert survey.text_area[0].label == "Wer ist Ihr Unternehmen: Branche, Sitz, Grösse? (Pflicht)"
    assert survey.error[0].value == fragebogen.REQUIRED_ERROR
    survey.text_area[0].input("Bergbahn mit Hotel")
    survey = click(survey, "Weiter")
    assert survey.text_area[0].label == "Wohin will Ihr Unternehmen in den nächsten Jahren?"
    assert not survey.error


def test_reset_asks_first_then_empties_every_answer(survey):
    survey = click(survey, fragebogen.DEMO_LABEL)
    survey = click(survey, fragebogen.RESET_LABEL)
    assert survey.session_state.fragebogen_answers  # only the dialog opened, nothing is deleted yet
    assert "Ja, alles löschen" in [button.label for button in survey.button]
    survey = click(survey, "Ja, alles löschen")
    assert survey.session_state.fragebogen_answers == {}
    assert answer_store.load_progress(survey.session_state.fragebogen_fall_id)["answers"] == {}


def test_answers_survive_going_back_and_to_the_map(survey):
    survey = open_question(survey, 0)
    survey.text_area[0].input("Bergbahn mit Hotel")
    survey = click(survey, "Weiter")
    survey = click(survey, "Zur Karte")
    assert survey.text_area[0].value == "Bergbahn mit Hotel"  # the same answer in its Kernfrage field
    survey = open_question(survey, 0)
    assert survey.text_area[0].value == "Bergbahn mit Hotel"
    assert any("Bergbahn mit Hotel" in item.value for item in survey.markdown)  # the step's answer list


def test_demo_fills_the_gaw_answers(survey):
    survey = click(survey, fragebogen.DEMO_LABEL)
    answers = survey.session_state.fragebogen_answers
    assert answers[input_key("Informationen zum aktuellen KI-Einsatz")] == "KI bisher nur im WLAN-Produkt (Plume)."
    survey = open_question(survey, 0)
    assert survey.text_area[0].value.startswith("GA Weissenstein GmbH")


def test_summary_waits_for_the_required_answers_then_hands_over(survey):
    survey = open_question(survey, 0)
    survey.text_area[0].input("Bergbahn mit Hotel")
    survey = click(survey, "Weiter")
    survey = click(survey, "Zur Karte")
    survey = click(survey, "Alle Angaben ansehen")
    assert survey.session_state.fragebogen_view == SUMMARY
    assert any(item.value.startswith("1 von") for item in survey.markdown)
    assert next(button for button in survey.button if button.label == "An Pythia übergeben").disabled
    assert survey.warning[0].value.startswith("Bevor Pythia übernimmt, fehlen noch 4 Pflichtfragen")

    survey = click(survey, "Zur Karte")
    survey = click(survey, fragebogen.DEMO_LABEL)
    survey = click(survey, "Alle Angaben ansehen")
    survey = click(survey, "An Pythia übergeben")
    assert not survey.exception
    assert "Unternehmensinformationen: GA Weissenstein GmbH" in survey.session_state.messages[0]["content"]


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
    assert reloaded.text_area[0].label == "Wohin will Ihr Unternehmen in den nächsten Jahren?"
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
    store.save("a" * 32, progress, {})
    assert store.load("a" * 32) == progress
    assert store.load("b" * 32) is None


def test_dynamo_item_names_the_company_that_owns_the_fall():
    dynamo = FakeDynamo()
    answer_store.DynamoAnswerStore("pythia-fragebogen", client=dynamo).save(
        "a" * 32, {"answers": {}}, {"email": "info@hslu.ch", "company": "HSLU"})
    item = dynamo.items["a" * 32]
    assert (item["email"], item["company"]) == ({"S": "info@hslu.ch"}, {"S": "HSLU"})


def test_a_failing_store_keeps_the_survey_going(survey, monkeypatch):
    def broken(*_args):
        raise OSError("disk full")
    monkeypatch.setattr(answer_store.FileAnswerStore, "save", broken)
    survey = open_question(survey, OPTIONAL)
    survey = click(survey, "Weiter")
    assert not survey.exception
    assert survey.text_area[0].label == "Wie digital arbeiten Sie heute im Alltag?"
    assert survey.caption[0].value == fragebogen.UNSAVED_NOTE


def test_every_core_question_has_a_microphone_with_an_own_whisper(monkeypatch):
    monkeypatch.setattr(voice, "STT_URL", "http://127.0.0.1:2022")
    monkeypatch.setenv("PYTHIA_USE_MOCK", "1")
    core = click(AppTest.from_file(APP, default_timeout=TIMEOUT_S).run(), "Vertiefte Variante starten")
    assert not core.exception
    assert len(core.get("audio_input")) == len(core.text_area) == 10


class _State(dict):
    __getattr__ = dict.__getitem__


def test_dictation_is_added_to_what_is_typed(monkeypatch, questions):
    question = questions[0]
    state = _State({fragebogen._widget_key(question): "Bergbahn", "fragebogen_answers": {},
                    f"diktat_{question.key}": SimpleNamespace(getvalue=lambda: b"wav")})
    monkeypatch.setattr(fragebogen.st, "session_state", state)
    monkeypatch.setattr(fragebogen, "transcribe", lambda wav: "mit Hotel")
    monkeypatch.setattr(fragebogen, "_persist", lambda: None)
    fragebogen._dictate_into(question)
    assert state[fragebogen._widget_key(question)] == state["fragebogen_answers"][question.key] == "Bergbahn mit Hotel"
