"""Place AI options on impact × feasibility (step 1.1.6) and in the value–effort matrix (1.3.3.4)."""
from dataclasses import dataclass

from tools.common import ToolInputError, lambda_handler_for, require_number, round_half_up

FEASIBILITY_FACTORS = ("daten", "ressourcen", "aufwand", "risiko")
CRITERIA_NUMBERS = range(1, 9)
QUADRANT_THRESHOLD = 3


@dataclass(frozen=True)
class RatedOption:
    name: str
    impact: float
    feasibility: float  # unrounded mean: the quadrant must not flip because 2.96 displays as 3.0
    criteria_met: int

    @property
    def sort_key(self) -> tuple[float, int]:
        return self.impact * self.feasibility, self.criteria_met

    @property
    def quadrant(self) -> str:
        is_high_impact = self.impact >= QUADRANT_THRESHOLD
        is_feasible = self.feasibility >= QUADRANT_THRESHOLD
        if is_high_impact:
            return "Quick Win" if is_feasible else "Big Bet"
        return "Maybe" if is_feasible else "Time Sink"

    def answer(self, rank: int) -> dict:
        return {
            "name": self.name,
            "auswirkung": self.impact,
            "machbarkeit": round_half_up(self.feasibility, 1),
            "quadrant": self.quadrant,
            "rang": rank,
        }


def prioritize(optionen: list) -> dict:
    """Rank options by impact × feasibility; on a tie, the option meeting more 1.1.6 criteria comes first."""
    if not isinstance(optionen, list) or not optionen:
        raise ToolInputError("optionen muss eine nicht leere Liste sein")
    rated = sorted((_rate(position, option) for position, option in enumerate(optionen, 1)),
                   key=lambda option: option.sort_key, reverse=True)
    return {"optionen": [option.answer(rank) for rank, option in enumerate(rated, 1)]}


def _rate(position: int, option: dict) -> RatedOption:
    if not isinstance(option, dict) or not option.get("name"):
        raise ToolInputError(f"Option {position}: name fehlt")
    name = option["name"]
    return RatedOption(
        name=name,
        impact=require_number(f"{name}: auswirkung", option.get("auswirkung"), 1, 5),
        feasibility=_feasibility(name, option.get("machbarkeit")),
        criteria_met=len(_criteria(name, option.get("kriterien", []))),
    )


def _feasibility(name: str, factors: object) -> float:
    if not isinstance(factors, dict):
        raise ToolInputError(f"{name}: machbarkeit muss {{daten, ressourcen, aufwand, risiko}} je 1–5 sein")
    values = [require_number(f"{name}: machbarkeit.{f}", factors.get(f), 1, 5) for f in FEASIBILITY_FACTORS]
    return sum(values) / len(values)


def _criteria(name: str, criteria: object) -> set:
    if not isinstance(criteria, list) or any(isinstance(c, bool) or c not in CRITERIA_NUMBERS for c in criteria):
        raise ToolInputError(f"{name}: kriterien muss eine Liste der Nummern 1–8 aus Schritt 1.1.6 sein")
    return set(criteria)


handler = lambda_handler_for(lambda payload: prioritize(payload.get("optionen")))
