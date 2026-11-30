import csv
import json
from pathlib import Path

import pytest

from conversation import (
    CHAT_STATUS_LABEL,
    TEAM_HEADING,
    assistant_reply,
    chat_status_markup,
    conversation_payload,
    conversation_prompt,
    progress_text,
    steckbrief,
    team_markup,
    waiting_markup,
)
from demo_case import QUICKCHECK_ANSWERS
from quickcheck import answers_from_payload, dimensions_in_order, load_questions, quickcheck_payload


def test_content_file_has_one_question_for_each_of_six_dimensions():
    questions = load_questions()
    dimensions = dimensions_in_order(questions)
    assert dimensions == ["Strategie", "Daten", "Prozesse", "Technologie", "Skills", "Governance"]
    assert len(questions) == len(dimensions)
    assert all({option.wert for option in q.antworten} == {1, 3, 5} for q in questions)


def test_quickcheck_payload_groups_values_per_dimension_like_maturity_score():
    questions = load_questions()
    answers = {question.id: 3 for question in questions}
    payload = quickcheck_payload(questions, answers)
    assert payload == {d: [3] for d in dimensions_in_order(questions)}


def test_quickcheck_payload_is_none_until_every_question_is_answered():
    questions = load_questions()
    assert quickcheck_payload(questions, {questions[0].id: 1}) is None


def test_broken_question_is_named(tmp_path):
    path = tmp_path / "quickcheck.json"
    path.write_text(json.dumps([{"id": "S1", "dimension": "Strategie"}]), encoding="utf-8")
    with pytest.raises(ValueError, match="question 1"):
        load_questions(path)


def test_first_message_is_sent_as_is():
    assert conversation_prompt([{"role": "user", "content": "Steckbrief"}]) == "Steckbrief"


def test_follow_up_carries_the_whole_conversation():
    messages = [{"role": "user", "content": "Steckbrief"}, {"role": "assistant", "content": "Ergebnis"},
                {"role": "user", "content": "Und das Budget?"}]
    prompt = conversation_prompt(messages)
    assert "KMU: Steckbrief" in prompt and "Pythia: Ergebnis" in prompt and prompt.endswith("KMU: Und das Budget?")
    assert steckbrief(messages) == "Steckbrief"


def test_payload_contains_quickcheck_only_when_complete():
    messages = [{"role": "user", "content": "Steckbrief"}]
    assert "quickcheck" not in conversation_payload(messages, "s" * 40, None)
    assert conversation_payload(messages, "s" * 40, {"Strategie": [1, 3]})["quickcheck"] == {"Strategie": [1, 3]}


def test_assistant_reply_lists_open_questions():
    reply = assistant_reply({"ergebnis": "Kern", "offene_fragen": ["Budget?"]})
    assert reply.startswith("Kern") and "- Budget?" in reply


@pytest.mark.parametrize(("elapsed_s", "text"), [
    (0, "Schritt 1 von 4 · Intake · 0 s"),
    (31, "Schritt 2 von 4 · Reifegrad · 31 s"),
    (60, "Schritt 3 von 4 · Empfehlung · 60 s"),
    (100, "Schritt 4 von 4 · Business Case · 100 s"),
])
def test_progress_walks_the_four_pipeline_steps(elapsed_s, text):
    assert progress_text(elapsed_s) == text


def test_waiting_view_shows_spinner_and_marks_the_current_step():
    markup = waiting_markup(60)
    assert 'class="fhnw-spinner"' in markup
    assert markup.count("fhnw-steps__item is-done") == 2
    current = markup.split('aria-current="step"')[1]
    assert current.split("</li>")[0].endswith('<span class="fhnw-steps__label">Empfehlung</span>')


LIVE_STAND = {"laeuft": {"KI-Expert:in": "findet KI-Optionen"}, "fertig": ["Moderator:in"]}


def test_live_view_in_the_result_column_is_larger_and_has_a_heading():
    """Issue: the live view under the chat was too small; in the result column it gets room."""
    wide = waiting_markup(30, LIVE_STAND, wide=True)
    narrow = waiting_markup(30, LIVE_STAND)
    assert TEAM_HEADING in wide and TEAM_HEADING not in narrow
    assert "width:120px" in team_markup(LIVE_STAND, wide=True)
    assert "width:84px" in team_markup(LIVE_STAND)
    assert "Gerade am Arbeiten: KI-Expert:in findet KI-Optionen" in wide


def test_chat_column_only_points_to_the_live_view():
    markup = chat_status_markup(12)
    assert 'class="fhnw-spinner"' in markup and CHAT_STATUS_LABEL in markup and "12 s" in markup


def test_answers_from_payload_is_the_inverse_of_the_payload():
    questions = load_questions()
    answers = answers_from_payload(questions, QUICKCHECK_ANSWERS)
    assert len(answers) == len(questions)
    assert quickcheck_payload(questions, answers) == QUICKCHECK_ANSWERS


def test_answers_from_payload_names_a_dimension_with_the_wrong_count():
    with pytest.raises(ValueError, match="Governance: 2 values for 1 questions"):
        answers_from_payload(load_questions(), {**QUICKCHECK_ANSWERS, "Governance": [1, 1]})


def test_demo_answers_are_those_of_eval_case_r1():
    """Each demo answer is one of R1's two answers in that dimension (the Quick-Check kept one question each)."""
    path = Path(__file__).resolve().parents[2] / "eval" / "testcases.csv"
    rows = csv.DictReader(path.read_text(encoding="utf-8-sig").splitlines())
    r1 = next(row for row in rows if row["id"] == "R1")
    r1_answers = json.loads(r1["quickcheck_annahme"])
    assert all(value in r1_answers[dimension] for dimension, (value,) in QUICKCHECK_ANSWERS.items())


def test_live_view_shows_only_the_roles_of_the_team():
    markup = team_markup(LIVE_STAND)
    assert all(f">{rolle}<" in markup for rolle in ("Moderator:in", "KI-Expert:in", "Manager:in"))
    assert ">IT-Leiter:in<" not in markup and ">Fachexpert:in<" not in markup
