"""Pythia standard output v2 (contract in AWS-Bauplan, tab of the team sheet, 24.10.2026).

The model fills everything except `kosten`, which the runtime measures itself.
Reifegrad and ROI are Pythia extensions: the KI-4-KMU method contains neither.
"""
from typing import Literal

from pydantic import BaseModel, Field

from methodenblatt import Methodenblatt, Quelle  # Quelle is defined there to avoid a circular import


class Dimension(BaseModel):
    score: float = Field(ge=1, le=5, description="Value returned by the maturity_score tool")
    stufe: str = Field(description="Stage name returned by the maturity_score tool")
    begruendung: str = Field(description="One or two sentences why")


class Reifegrad(BaseModel):
    Strategie: Dimension
    Daten: Dimension
    Prozesse: Dimension
    Technologie: Dimension
    Skills: Dimension
    Governance: Dimension


class RoadmapEintrag(BaseModel):
    name: str
    quadrant: Literal["Quick Win", "Big Bet", "Maybe", "Time Sink"]
    schritt_id: str = Field(description="KI-4-KMU step ID, e.g. '1.1.6'")
    umsetzungstyp: str = Field(description="PoC, Prototyp, Pilot, MVP or Massnahme")
    auswirkung: float = Field(ge=1, le=5)
    machbarkeit: float = Field(ge=1, le=5)


class BusinessCase(BaseModel):
    ersparnis_jahr: float = Field(description="From roi_calc, CHF per year")
    amortisation_monate: float | None = Field(description="From roi_calc")
    roi_3j: float | None = Field(description="From roi_calc, factor (4.29 = 429 %)")
    kpis: list[str] = Field(description="Balanced Scorecard goals with target value")
    risiken: list[str]
    mitigation: list[str]
    entscheid: Literal["Go", "No-Go", "Iterate"]


class PythiaAntwort(BaseModel):
    """Answer of the orchestrator, without costs."""
    ergebnis: str = Field(description="Core statement in 2 to 3 sentences")
    begruendung: str = Field(description="Why, in 2 to 4 sentences")
    quellen: list[Quelle] = Field(default_factory=list)
    confidence: float = Field(ge=0, le=1, description="Lower it when information is missing")
    reifegrad: Reifegrad
    roadmap: list[RoadmapEintrag]
    business_case: BusinessCase
    naechste_schritte: list[str]
    offene_fragen: list[str] = Field(default_factory=list, description="What Pythia still needs from the SME")
    methodenblaetter: dict[str, Methodenblatt] = Field(
        default_factory=dict, description="Result sheets by schritt_id; empty when none was made")


class Kosten(BaseModel):
    tokens: int
    latenz_s: float


class PythiaOutput(PythiaAntwort):
    kosten: Kosten
