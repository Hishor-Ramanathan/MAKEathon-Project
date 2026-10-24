"""AI maturity per dimension from the Quick-Check answers (Pythia extension, output of step 1.1.1)."""
from tools.common import ToolInputError, lambda_handler_for, round_half_up

DIMENSIONS = ("Strategie", "Daten", "Prozesse", "Technologie", "Skills", "Governance")
ANSWER_VALUES = (1, 3, 5)


def maturity_score(antworten: dict) -> dict:
    """Mean per dimension with its stage, the overall mean, and the weakest dimension as blocker."""
    scores = {dimension: _dimension_score(dimension, antworten) for dimension in DIMENSIONS}
    return {
        "dimensionen": {d: {"score": score, "stufe": stage_of(score)} for d, score in scores.items()},
        "gesamt": round_half_up(sum(scores.values()) / len(scores), 1),
        # Ties go to the later dimension: Governance last means "no rules yet" wins a tie,
        # which is the blocker the contract example names.
        "blocker": min(reversed(DIMENSIONS), key=scores.__getitem__),
    }


def stage_of(score: float) -> str:
    if score < 2.0:
        return "Einsteiger"
    if score < 3.0:
        return "Entdecker"
    if score < 4.0:
        return "Anwender"
    return "Experte"


def _dimension_score(dimension: str, antworten: dict) -> float:
    answers = antworten.get(dimension)
    if not isinstance(answers, list) or not answers:
        raise ToolInputError(f"Dimension {dimension} fehlt oder hat keine Antworten (Liste mit 1, 3 oder 5)")
    if any(answer not in ANSWER_VALUES or isinstance(answer, bool) for answer in answers):
        raise ToolInputError(f"Dimension {dimension}: nur die Werte 1, 3 oder 5 sind erlaubt, erhalten: {answers}")
    return round_half_up(sum(answers) / len(answers), 1)


def _compute(payload: dict) -> dict:
    antworten = payload.get("antworten")
    if not isinstance(antworten, dict):
        raise ToolInputError("Feld antworten fehlt: {Dimension: [1|3|5, ...]} für alle 6 Dimensionen")
    return maturity_score(antworten)


handler = lambda_handler_for(_compute)
