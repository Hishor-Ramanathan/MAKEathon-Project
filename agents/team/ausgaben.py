"""Typed outputs of every task of the Pythia-Team. Each task belongs to exactly one role.

Scope of this branch: the Unternehmensebene of the workshop canvas (Kapitel und Canvas S. 30): 1.1 Situation und
Erwartungen, 1.2 Portfolioanalyse, 1.3 Fähigkeiten, 1.4 Priorisierung von KI-Anwendungsoptionen.
"""
from typing import Literal

from pydantic import BaseModel, Field

from schema import Quelle


class RollenErgebnis(BaseModel):
    """Fields every task returns, so the team card can show what the role did."""
    ergebnis: str = Field(description="1 to 3 sentences: what you found for this case")
    einwaende: list[str] = Field(default_factory=list,
                                 description="Objections to the current recommendation; empty when you agree")
    offene_fragen: list[str] = Field(default_factory=list, description="At most 3, only what the SME must clarify")


class Belegt(BaseModel):
    aussage: str
    zitat: str = Field(description="Verbatim, contiguous piece of the SME's description, 3 to 12 words, never reworded")


# Moderator:in ---------------------------------------------------------------------------------------------
BCG = Literal["Star", "Question Mark", "Cash Cow", "Poor Dog", "offen"]


class Produkt(BaseModel):
    name: str
    bcg_quadrant: BCG = Field(description="1.2 Portfolioanalyse: quadrant today, 'offen' if not derivable")
    soll_quadrant: BCG = Field(description="Quadrant the SME aims for, 'offen' if not named")
    ki_frage: str = Field(description="The canvas question that fits, e.g. 'Kann KI aus dem Question Mark einen Star "
                                      "machen?' or 'Wie bedroht ist die Cash Cow?'")


class Faehigkeit(BaseModel):
    name: str = Field(description="What the company does (not how), e.g. 'Anfragen beantworten'")
    einschaetzung: Literal["sehr gut", "gut", "verbesserungsfähig", "offen"]
    engpass: str = Field(default="", description="Why verbesserungsfähig, e.g. knowledge with one person; else empty")


class Uebersprungen(BaseModel):
    schritt_id: str
    grund: str


class Firmenprofil(BaseModel):
    branche: str
    groesse: str
    produkte: list[Produkt] = Field(description="Portfolio-Matrix 1.1.2")
    pain_points: list[str]
    pain_points_belegt: list[Belegt] = Field(description="The pain points again, each with its quote; the code drops "
                                                         "every quote that is not in the description")
    ziele_und_erwartungen: list[str] = Field(description="Situation und Erwartung 1.1.1")
    faehigkeiten: list[Faehigkeit] = Field(description="Capability Map 1.1.4")
    ki_erfahrung: str


class Ausgangslage(RollenErgebnis):
    firmenprofil: Firmenprofil
    uebersprungen: list[Uebersprungen] = Field(
        default_factory=list, description="Steps of your own (1.1.2, 1.1.4) that make no sense for this SME")


class Synthese(RollenErgebnis):
    ergebnis: str = Field(description="2 to 3 sentences for the management: where the SME stands and with which AI "
                                      "application it pays to start")
    begruendung: str = Field(description="2 to 4 sentences on portfolio, capabilities and prioritisation")
    confidence: float = Field(ge=0, le=1)
    naechste_schritte: list[str] = Field(description="3 to 5 questions or tasks for the next workshop (Prozessebene), "
                                                     "each with a method step ID")
    widersprueche: list[str] = Field(default_factory=list, description="Contradictions between roles, named")


# KI-Expert:in ---------------------------------------------------------------------------------------------
class DimensionsWert(BaseModel):
    werte: list[int] = Field(description="One or more answers per dimension, each 1, 3 or 5")
    begruendung: str = Field(description="One sentence why")


class Reifegradeinschaetzung(RollenErgebnis):
    """The LLM only rates; scores, stages and blocker are computed in code (maturity_score)."""
    Strategie: DimensionsWert
    Daten: DimensionsWert
    Prozesse: DimensionsWert
    Technologie: DimensionsWert
    Skills: DimensionsWert
    Governance: DimensionsWert


class Machbarkeit(BaseModel):
    """The four feasibility criteria of the canvas (S. 30); the prioritize tools read exactly these."""
    daten: int = Field(ge=1, le=5, description="Verfügbarkeit der Daten")
    ressourcen: int = Field(ge=1, le=5, description="Verfügbarkeit von Ressourcen und Kompetenzen")
    aufwand: int = Field(ge=1, le=5, description="Aufwand/Investition; 5 = little effort")
    risiko: int = Field(ge=1, le=5, description="Risiken; 5 = low risk")


class Option(BaseModel):
    name: str = Field(description="Exactly one clearly delimited use case")
    beschreibung: str
    faehigkeit: str = Field(description="The capability of the Capability Map the option supports, exactly its name")
    kriterien: list[int] = Field(description="Numbers 1 to 8 of the canvas criteria (1.4) the option meets")
    machbarkeit: Machbarkeit
    machbarkeit_begruendung: str = Field(description="One sentence per weak criterion, from the description")
    schritt_id: str = Field(description="Method step where the option is anchored, e.g. '1.1.5'")
    umsetzungstyp: Literal["PoC", "Prototyp", "Pilot", "MVP", "Massnahme"]
    begruendung: str


class Optionen(RollenErgebnis):
    optionen: list[Option] = Field(description="3 to 4 options; preparatory measures with umsetzungstyp 'Massnahme'")
    quellen: list[Quelle] = Field(default_factory=list)


# Manager:in -----------------------------------------------------------------------------------------------
class Auswirkung(BaseModel):
    name: str = Field(description="Exactly the option name given by the KI-Expert:in")
    auswirkung: int = Field(ge=1, le=5, description="Effect on business success 1 to 5")
    begruendung: str = Field(description="Which product (BCG) and which weak capability make it high or low")


class Priorisierung(RollenErgebnis):
    auswirkungen: list[Auswirkung]
