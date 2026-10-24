import json

import pytest

from conversation import assistant_reply, conversation_payload, conversation_prompt, steckbrief
from quickcheck import dimensions_in_order, load_questions, quickcheck_payload


def test_content_file_has_two_questions_for_each_of_six_dimensions():
    questions = load_questions()
    dimensions = dimensions_in_order(questions)
    assert dimensions == ["Strategie", "Daten", "Prozesse", "Technologie", "Skills", "Governance"]
    assert all(sum(q.dimension == d for q in questions) == 2 for d in dimensions)
    assert all({option.wert for option in q.antworten} == {1, 3, 5} for q in questions)


def test_quickcheck_payload_groups_values_per_dimension_like_maturity_score():
    questions = load_questions()
    answers = {question.id: 3 for question in questions}
    payload = quickcheck_payload(questions, answers)
    assert payload == {d: [3, 3] for d in dimensions_in_order(questions)}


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
