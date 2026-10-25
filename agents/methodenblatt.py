"""Methodenblatt: the data of one KI-4-KMU result sheet; the app draws it from its Vorlage.

The model fills text and scores, code decides everything that can be computed (quadrant names,
which fields exist). Vorlagen are configuration in content/vorlagen.json, bundled as
agents/data/vorlagen.json. No strands import, so it stays testable offline.

Quelle lives here, not in schema.py: schema.py imports Methodenblatt, so defining Quelle there
would make the two modules import each other. schema.py re-exports it.
"""
import json
from pathlib import Path
from typing import Annotated, Literal

from pydantic import BaseModel, Field

VORLAGEN = Path(__file__).parent / "data" / "vorlagen.json"
DEFAULT_SCHWELLE = 3


class Quelle(BaseModel):
    dokument: str = Field(description="Document name, e.g. 'Methodenkatalog' or 'Praxisleitfaden'")
    seite: str = Field(description="Page or step ID; never invented")


class MatrixPunkt(BaseModel):
    name: str
    x: float = Field(ge=1, le=5)
    y: float = Field(ge=1, le=5)
    groesse: float | None = Field(default=None, ge=1, le=5, description="Third value, e.g. KI-Potenzial")
    begruendung: str


class Matrix(BaseModel):
    typ: Literal["matrix"] = "matrix"
    punkte: list[MatrixPunkt]


class Feld(BaseModel):
    titel: str = Field(description="Exactly one of the Vorlage's felder")
    eintraege: list[str]


class Raster(BaseModel):
    typ: Literal["raster"] = "raster"
    felder: list[Feld]


class Tabelle(BaseModel):
    typ: Literal["tabelle"] = "tabelle"
    zeilen: list[list[str]] = Field(description="One cell per spalte of the Vorlage, in its order")


class Knoten(BaseModel):
    id: str
    label: str
    gruppe: str = Field(description="Exactly one of the Vorlage's gruppen")


class Kante(BaseModel):
    von: str = Field(description="Knoten id")
    nach: str = Field(description="Knoten id")
    label: str = ""


class Graph(BaseModel):
    typ: Literal["graph"] = "graph"
    knoten: list[Knoten]
    kanten: list[Kante]


class Karte(BaseModel):
    titel: str
    text: str
    spalte: str = Field(default="", description="Lane (role or phase); one of the Vorlage's spalten if it has any")


class Abfolge(BaseModel):
    typ: Literal["abfolge"] = "abfolge"
    karten: list[Karte]


Inhalt = Annotated[Matrix | Raster | Tabelle | Graph | Abfolge, Field(discriminator="typ")]


class Methodenblatt(BaseModel):
    schritt_id: str = Field(description="KI-4-KMU step ID, e.g. '1.1.2'")
    inhalt: Inhalt
    annahmen: list[str] = Field(default_factory=list, description="What was assumed because the SME did not say it")
    quellen: list[Quelle] = Field(default_factory=list)


def load_vorlagen() -> dict[str, dict]:
    """Vorlagen by schritt_id. A missing file raises: it is a packaging bug, not a case to hide."""
    return json.loads(VORLAGEN.read_text(encoding="utf-8"))


def validate_blatt(blatt: Methodenblatt, vorlage: dict) -> Methodenblatt:
    """Drops fields, cells, groups, edges and lanes the Vorlage does not know; raises if nothing is left."""
    inhalt = blatt.inhalt
    if inhalt.typ != vorlage["typ"]:
        raise ValueError(f"{blatt.schritt_id}: Vorlage is {vorlage['typ']}, got {inhalt.typ}")
    match inhalt:
        case Raster():
            erlaubt = set(vorlage["felder"])
            inhalt = inhalt.model_copy(update={"felder": [f for f in inhalt.felder if f.titel in erlaubt]})
            uebrig = inhalt.felder
        case Tabelle():
            breite = len(vorlage["spalten"])
            zeilen = [(zeile + [""] * breite)[:breite] for zeile in inhalt.zeilen]
            inhalt = inhalt.model_copy(update={"zeilen": zeilen})
            uebrig = zeilen
        case Graph():
            erlaubt = set(vorlage["gruppen"])
            knoten = [k for k in inhalt.knoten if k.gruppe in erlaubt]
            ids = {k.id for k in knoten}
            kanten = [k for k in inhalt.kanten if k.von in ids and k.nach in ids]
            inhalt = inhalt.model_copy(update={"knoten": knoten, "kanten": kanten})
            uebrig = knoten
        case Abfolge():
            lanes = set(vorlage.get("spalten", []))
            karten = [k for k in inhalt.karten if not lanes or k.spalte in lanes]
            inhalt = inhalt.model_copy(update={"karten": karten})
            uebrig = karten
        case Matrix():
            uebrig = inhalt.punkte
    if not uebrig:
        raise ValueError(f"{blatt.schritt_id}: nothing left that the Vorlage knows")
    return blatt.model_copy(update={"inhalt": inhalt})


def matrix_quadrant(punkt: MatrixPunkt, vorlage: dict) -> str:
    """Quadrant name from x/y and vorlage['schwelle'] (default 3): code decides, not the model."""
    schwelle = vorlage.get("schwelle", DEFAULT_SCHWELLE)
    hoehe = "oben" if punkt.y >= schwelle else "unten"
    seite = "rechts" if punkt.x >= schwelle else "links"
    return vorlage["quadranten"][f"{hoehe}_{seite}"]
