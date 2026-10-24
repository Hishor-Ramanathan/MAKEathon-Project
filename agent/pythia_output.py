"""Pythia standard output (sheet tab "Grundgerüst", part B).

Every challenge answers in this shape. The model fills everything except `kosten`,
which the harness measures itself (tokens and latency) so the numbers are real.
"""
from pydantic import BaseModel, Field


class Quelle(BaseModel):
    titel: str = Field(description="Title of the document or page")
    fundstelle: str = Field(description="URL, chapter or text passage; never invented")


class Confidence(BaseModel):
    wert: float = Field(ge=0, le=1, description="0 to 1")
    grund: str = Field(description="Why it is not higher, e.g. missing data")


class Schritt(BaseModel):
    aktion: str
    prioritaet: str = Field(description="hoch, mittel or tief")
    frist: str = Field(description="Deadline or 'offen'")


class PythiaAntwort(BaseModel):
    """Answer of the model, without costs."""
    ergebnis: str = Field(description="Core statement: recommendation, decision or finding")
    begruendung: str = Field(description="Why, in 2 to 4 sentences")
    quellen: list[Quelle] = Field(default_factory=list)
    confidence: Confidence
    betroffen: str = Field(description="Area, person or process that has to act")
    naechste_schritte: list[Schritt]


class Kosten(BaseModel):
    tokens: int
    latenz_s: float


class PythiaOutput(PythiaAntwort):
    """Full standard output as shown in the UI."""
    kosten: Kosten
