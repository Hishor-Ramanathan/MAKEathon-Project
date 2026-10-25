"""Typed outputs of every task of the Pythia-Team. Each task belongs to exactly one role."""
from typing import Literal

from pydantic import BaseModel, Field

from schema import Quelle


class RollenErgebnis(BaseModel):
    """Fields every task returns, so the team card can show what the role did."""
    ergebnis: str = Field(description="1 to 3 sentences: what you found for this case")
    einwaende: list[str] = Field(default_factory=list,
                                 description="Objections to the current recommendation; empty when you agree")
    offene_fragen: list[str] = Field(default_factory=list, description="At most 3, only what the SME must clarify")


# Moderator:in ---------------------------------------------------------------------------------------------
class Produkt(BaseModel):
    name: str
    bcg_quadrant: str = Field(description="Star, Question Mark, Cash Cow, Poor Dog or 'offen' (1.1.2)")


class Faehigkeit(BaseModel):
    name: str
    einschaetzung: Literal["sehr gut", "gut", "verbesserungsfähig", "offen"]


class Uebersprungen(BaseModel):
    schritt_id: str
    grund: str


class Firmenprofil(BaseModel):
    branche: str
    groesse: str
    produkte: list[Produkt] = Field(description="Portfolio-Matrix 1.1.2")
    pain_points: list[str]
    ziele_und_erwartungen: list[str] = Field(description="Situation und Erwartung 1.1.1")
    ai_vision: str = Field(description="BMM4AI 1.1.3: AI Vision in one sentence, or 'offen'")
    influencer: list[str] = Field(description="BMM4AI 1.1.3: internal and external influencers with their effect")
    faehigkeiten: list[Faehigkeit] = Field(description="Capability Map 1.1.4")
    ki_erfahrung: str


class Ausgangslage(RollenErgebnis):
    firmenprofil: Firmenprofil
    uebersprungen: list[Uebersprungen] = Field(
        default_factory=list, description="Steps of your own (1.1.2, 1.1.3, 1.1.4) that make no sense for this SME")


class Synthese(RollenErgebnis):
    ergebnis: str = Field(description="2 to 3 sentences for the management: where the SME stands, where to start, "
                                      "whether it pays off")
    begruendung: str = Field(description="2 to 4 sentences on maturity, prioritisation and business case")
    confidence: float = Field(ge=0, le=1)
    naechste_schritte: list[str] = Field(description="3 to 5 concrete steps, each with a method step ID")
    widersprueche: list[str] = Field(default_factory=list, description="Contradictions between roles, named")


# Fachexpert:in --------------------------------------------------------------------------------------------
class Belegt(BaseModel):
    aussage: str
    zitat: str = Field(description="Short verbatim quote from the SME's description")


class Problemverstaendnis(RollenErgebnis):
    wissensaufgaben: list[Belegt] = Field(description="1.2.1: knowledge- or data-intensive tasks, each with a quote")
    pain_points_belegt: list[Belegt] = Field(description="Pain points with a quote from the SME")
    problemstellung: str = Field(description="1.3.2.2: the core problem in one sentence")


class Praxischeck(RollenErgebnis):
    passt_zum_alltag: bool
    belege: list[Belegt] = Field(description="Quotes that support or contradict the chosen option")
    praxisrisiken: list[str]
    fragen_an_mitarbeitende: list[str] = Field(description="Questions to ask the people who do the work (1.3.5.1)")


# IT-Leiter:in ---------------------------------------------------------------------------------------------
class ITLandschaft(RollenErgebnis):
    systeme: list[str] = Field(description="1.3.1.1: systems in use, only those named by the SME")
    datenquellen: list[str]
    schnittstellen: list[str] = Field(description="Existing interfaces and gaps or data silos")
    datenschutz: list[str] = Field(description="Personal or sensitive data involved, rules named by the SME")
    technische_risiken: list[str]


class Systemkontext(RollenErgebnis):
    anbindung: list[str] = Field(description="1.3.4.2: which systems the option connects to and how")
    datenschutz_massnahmen: list[str] = Field(description="3.1: data protection (DSG, DSGVO) and security measures")
    betrieb: list[str] = Field(description="3.1: responsibility, monitoring and cost control in operation")
    integrierbar: Literal["ja", "mit Aufwand", "nein", "offen"]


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
    daten: int = Field(ge=1, le=5)
    ressourcen: int = Field(ge=1, le=5)
    aufwand: int = Field(ge=1, le=5, description="5 = little effort")
    risiko: int = Field(ge=1, le=5, description="5 = low risk")


class Option(BaseModel):
    name: str = Field(description="Exactly one clearly delimited use case")
    beschreibung: str
    kriterien: list[int] = Field(description="Numbers 1 to 8 of the criteria of 1.1.6 the option meets")
    machbarkeit: Machbarkeit
    schritt_id: str = Field(description="Method step where the option is anchored, e.g. '1.1.6'")
    umsetzungstyp: Literal["PoC", "Prototyp", "Pilot", "MVP", "Massnahme"]
    make_or_buy: Literal["Make", "Buy", "offen"] = Field(description="1.3.2.3 Bestehende Lösungen")
    begruendung: str


class Optionen(RollenErgebnis):
    optionen: list[Option] = Field(description="3 to 4 options; preparatory measures with umsetzungstyp 'Massnahme'")
    quellen: list[Quelle] = Field(default_factory=list)


# Manager:in -----------------------------------------------------------------------------------------------
class Auswirkung(BaseModel):
    name: str = Field(description="Exactly the option name given by the KI-Expert:in")
    auswirkung: int = Field(ge=1, le=5, description="Business value 1 to 5")
    begruendung: str


class Priorisierung(RollenErgebnis):
    auswirkungen: list[Auswirkung]
    ziele_kpis: list[str] = Field(description="1.2.2/1.2.3: 2 to 3 Balanced Scorecard goals, each with KPI and target")


class Entscheid(RollenErgebnis):
    annahmen: list[str] = Field(description="Every input of roi_calc, marked as assumption")
    ersparnis_jahr: float
    amortisation_monate: float | None
    roi_3j: float | None
    kpis: list[str]
    risiken: list[str]
    mitigation: list[str]
    entscheid: Literal["Go", "No-Go", "Iterate"]


# HCD-Expert:in --------------------------------------------------------------------------------------------
class MenschKI(RollenErgebnis):
    persona: str = Field(description="1.3.1.3: the main user as a role, 1 to 2 sentences, no personal names")
    aufgaben_mensch: list[str]
    aufgaben_ki: list[str]
    muster: str = Field(description="1.3.3.3: human-AI pattern in one sentence, "
                                    "e.g. 'KI schlägt vor, Mensch entscheidet'")
    akzeptanzrisiken: list[str]


# Softwareentwickler:in ------------------------------------------------------------------------------------
class Umsetzung(RollenErgebnis):
    umsetzungstyp: Literal["PoC", "Prototyp", "Pilot", "MVP"]
    zielprozess: list[str] = Field(description="2.1: the future process in 3 to 5 steps, human and AI")
    komponenten: list[str] = Field(description="2.2: software components and their role")
    vorgehen: list[str] = Field(description="2.3: build, evaluate and roll out in 3 to 5 steps")
    testhypothese: str = Field(description="First hypothesis to test with users")
