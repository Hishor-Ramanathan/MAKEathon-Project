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


class TeamBeitrag(BaseModel):
    """What one agent of the Pythia-Team did for this case (one entry per role, in the order of the Fahrplan)."""
    rolle: str = Field(description="Catalogue role, e.g. 'IT-Leiter:in' (Methodenkatalog S. 4)")
    kuerzel: str = Field(description="Short label for the avatar, e.g. 'IT'")
    auftrag: str = Field(description="The role's fixed task in the Pythia-Team, one sentence")
    schritt_ids: list[str] = Field(description="Method steps this role handles (pythia_rolle in the ontology)")
    ergebnis: str = Field(description="What the role found for this case, 1 to 3 sentences")
    punkte: list[str] = Field(default_factory=list, description="Key statements of the role")
    einwaende: list[str] = Field(default_factory=list, description="Objections to the recommendation; empty = agrees")
    offene_fragen: list[str] = Field(default_factory=list)
    details: dict = Field(default_factory=dict, description="Typed task outputs of the role, by task name")
    modell: str
    latenz_s: float
    tokens: int


class FahrplanSchritt(BaseModel):
    schritt_id: str
    titel: str
    rolle: str = Field(description="Agent of the Pythia-Team that handled the step; empty for workshop steps")
    status: Literal["bearbeitet", "uebersprungen", "workshop"] = Field(
        description="bearbeitet = done by the team; uebersprungen = skipped by the Moderator:in (grund); "
                    "workshop = only in the in-depth variant with people from the SME")
    grund: str = ""


class Fahrplan(BaseModel):
    variante: Literal["vereinfacht"] = "vereinfacht"
    schritte: list[FahrplanSchritt]


class PythiaAntwort(BaseModel):
    """Answer of the orchestrator, without costs."""
    ergebnis: str = Field(description="Core statement in 2 to 3 sentences")
    begruendung: str = Field(description="Why, in 2 to 4 sentences")
    quellen: list[Quelle] = Field(default_factory=list)
    confidence: float = Field(ge=0, le=1, description="Lower it when information is missing")
    reifegrad: Reifegrad
    roadmap: list[RoadmapEintrag]
    business_case: BusinessCase | None = Field(
        default=None, description="Pythia extension of the Aufgabenebene; None when the run stops at the Unternehmensebene")
    naechste_schritte: list[str]
    offene_fragen: list[str] = Field(default_factory=list, description="What Pythia still needs from the SME")
    team: list[TeamBeitrag] = Field(default_factory=list, description="Pythia-Team: one entry per role")
    fahrplan: Fahrplan | None = Field(default=None, description="Status of every method step for this case")
    methodenblaetter: dict[str, Methodenblatt] = Field(
        default_factory=dict, description="Result sheets by schritt_id; empty when none was made")


class Kosten(BaseModel):
    tokens: int
    latenz_s: float


class PythiaOutput(PythiaAntwort):
    kosten: Kosten
