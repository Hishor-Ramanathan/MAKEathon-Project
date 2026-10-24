import json

from tools.maturity_score import handler, maturity_score, stage_of

CONTRACT_EXAMPLE = {
    "Strategie": [1, 3], "Daten": [1, 1], "Prozesse": [3, 3],
    "Technologie": [3, 1], "Skills": [1, 1], "Governance": [1, 1],
}


def test_score_is_mean_per_dimension():
    assert maturity_score(CONTRACT_EXAMPLE)["dimensionen"]["Strategie"] == {"score": 2.0, "stufe": "Entdecker"}


def test_overall_is_mean_of_dimensions():
    # (2 + 1 + 3 + 2 + 1 + 1) / 6 = 1.67; the contract example's 1.8 was a typo.
    assert maturity_score(CONTRACT_EXAMPLE)["gesamt"] == 1.7


def test_blocker_tie_goes_to_later_dimension():
    assert maturity_score(CONTRACT_EXAMPLE)["blocker"] == "Governance"


def test_stage_boundaries():
    assert [stage_of(s) for s in (1.9, 2.0, 3.0, 4.0)] == ["Einsteiger", "Entdecker", "Anwender", "Experte"]


def test_scores_round_half_up():
    answers = {**CONTRACT_EXAMPLE, "Daten": [1, 1, 1, 3, 3, 3, 3, 3]}  # 18 / 8 = 2.25; banker's rounding gives 2.2
    assert maturity_score(answers)["dimensionen"]["Daten"]["score"] == 2.3


def test_missing_dimension_is_rejected():
    without_governance = {k: v for k, v in CONTRACT_EXAMPLE.items() if k != "Governance"}
    assert "Governance" in handler({"antworten": without_governance}, None)["error"]


def test_answer_outside_1_3_5_is_rejected():
    assert "1, 3 oder 5" in handler({"antworten": {**CONTRACT_EXAMPLE, "Daten": [2]}}, None)["error"]


def test_payload_in_json_body_is_accepted():
    event = {"body": json.dumps({"antworten": CONTRACT_EXAMPLE})}
    assert handler(event, None)["gesamt"] == 1.7
