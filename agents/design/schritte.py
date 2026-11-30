"""Typed results of the design phase, one model per step of the Praxisleitfaden KI-4-KMU (Teil 2, S. 24–44).

Field descriptions are the instructions the model sees (JSON schema), so they are German and name the page.
"""
from typing import Literal

from pydantic import BaseModel, Field

KIArt = Literal["datenbasiert", "wissensbasiert", "hybrid"]
Perspektive = Literal["Finanzen", "Kunden", "Prozesse", "Potenzial"]
BCG = Literal["Star", "Cash Cow", "Question Mark", "Poor Dog", "offen"]


class Belegt(BaseModel):
    aussage: str
    zitat: str = Field(description="Wörtliches, kurzes Zitat aus dem Steckbrief, das die Aussage belegt")


# Unternehmensebene (S. 29–32) -------------------------------------------------------------------------------
class Produkt(BaseModel):
    name: str
    ist: BCG = Field(description="BCG-Quadrant heute")
    soll: BCG = Field(description="BCG-Quadrant angestrebt")
    ki_frage: str = Field(description="Leitfrage S. 29, z. B. «Kann KI aus dem Question Mark einen Star machen?»")


class Faehigkeit(BaseModel):
    name: str = Field(description="Was das Unternehmen tut (nicht wie), z. B. «Offerten erstellen»")
    art: Literal["operativ", "unterstützend", "strategisch"]
    bewertung: Literal["sehr gut", "gut", "verbesserungsfähig", "offen"]
    engpass: str = Field(description="Warum verbesserungsfähig, z. B. Fachpersonal fehlt, Wissen nur bei einer Person; "
                                     "leer wenn gut")


class Unternehmensebene(BaseModel):
    situation: str = Field(description="Was verändert sich im Markt, welche Pain Points, 2–3 Sätze")
    ki_verstaendnis: str = Field(description="Was das KMU unter KI versteht und schon umgesetzt hat; "
                                                 "'offen' wenn unbekannt")
    produkte: list[Produkt] = Field(description="Die wichtigsten Produkte/Dienstleistungen (BCG-Matrix, S. 29)")
    faehigkeiten: list[Faehigkeit] = Field(description="Capability Map nur für diese Produkte (S. 30)")
    ziel_klar: bool = Field(description="true nur wenn der Steckbrief ein konkretes Problem oder Ziel nennt, an dem KI "
                                        "ansetzen kann; bei «wir wollen auch etwas mit KI» false")
    fehlende_infos: list[str] = Field(description="Fragen an die Geschäftsleitung für den Einstiegs-Workshop, max. 5")


# Prozessebene: Wissensaufgaben (S. 32, S. 39) -----------------------------------------------------------------
class Wissensaufgabe(BaseModel):
    aufgabe: str
    typ: Literal["WIA", "DIA"] = Field(description="WIA = wissensintensiv (Erfahrung, Urteil, Kreativität); "
                                                   "DIA = datenintensiv (viele Daten sammeln, bereinigen, analysieren)")
    begruendung: str = Field(description="Welches Kriterium von S. 32 bzw. S. 39 zutrifft")
    ki_art: KIArt = Field(description="S. 27: datenbasiert bei vielen historischen Daten, wissensbasiert "
                                      "bei Regeln und Erklärbarkeit, hybrid wenn beides")
    zitat: str = Field(description="Wörtliches, kurzes Zitat aus dem Steckbrief")


class Prozessebene(BaseModel):
    prozess: str = Field(description="Der betroffene Prozess in einem Satz")
    schritte: list[str] = Field(description="Vereinfachte Prozessvisualisierung (S. 32): 3–7 Schritte "
                                            "«Wer: macht was → Ergebnis»")
    wissensaufgaben: list[Wissensaufgabe]


# Priorisierung: Wirkung × Machbarkeit (S. 31–32) -------------------------------------------------------------
class Machbarkeit(BaseModel):
    """Die sechs Kriterien von S. 32, je 1 (schlecht) bis 5 (gut)."""
    daten_verfuegbar: int = Field(ge=1, le=5)
    datenzugriff: int = Field(ge=1, le=5)
    ressourcen: int = Field(ge=1, le=5, description="Mitarbeitende, Expert:innen")
    kompetenzen: int = Field(ge=1, le=5)
    risiko: int = Field(ge=1, le=5, description="5 = geringes Risiko beim Scheitern")
    aufwand: int = Field(ge=1, le=5, description="5 = geringer Aufwand / kleine Investition")

    @property
    def mittel(self) -> float:
        werte = self.model_dump().values()
        return round(sum(werte) / len(werte), 2)


class Anwendungsoption(BaseModel):
    name: str = Field(description="Genau ein klar abgegrenzter Anwendungsfall")
    bereich: str = Field(description="Bereich aus Tabelle 1 (S. 31), z. B. «Marketing und Vertrieb»")
    ki_art: KIArt
    wissensaufgaben: list[str] = Field(description="Namen der Wissensaufgaben, die die Option unterstützt")
    wirkung: int = Field(ge=1, le=5, description="Nachhaltige Resultate: hoch wenn eine verbesserungsfähige Fähigkeit "
                                                 "gestärkt wird UND das Produkt laut BCG Investition lohnt")
    wirkung_begruendung: str
    machbarkeit: Machbarkeit
    machbarkeit_begruendung: str


class Priorisierung(BaseModel):
    optionen: list[Anwendungsoption] = Field(description="3 bis 4 Optionen")


# Ziele (S. 33–34) ---------------------------------------------------------------------------------------------
class Ziel(BaseModel):
    id: str = Field(description="Z1, Z2, …")
    ziel: str
    perspektive: Perspektive = Field(description="Extern (Kundschaft profitiert) meist Kunden, intern meist Prozesse, "
                                                 "Neues Potenzial; Wirkung am Ende auf Finanzen")
    herkunft: Literal["extern", "intern", "neu"]
    kpi: str = Field(description="Konkrete Messgrösse")
    zielwert: str = Field(description="z. B. «< 2 Tage», «85 %»; als Vorschlag")
    wirkt_auf: list[str] = Field(default_factory=list,
                                 description="IDs der Ziele, zu denen es beiträgt (Ursache-Wirkung)")


class Ziele(BaseModel):
    marktpotenzial: str = Field(description="S. 33: Wo profitiert die Kundschaft nachhaltig?")
    optimierungspotenzial: str = Field(description="S. 33: Wo profitiert das Unternehmen nachhaltig?")
    ziele: list[Ziel] = Field(description="2 bis 4 Ziele")


# Aufgabenebene, Design Thinking (S. 35–43) --------------------------------------------------------------------
class Persona(BaseModel):
    rolle: str = Field(description="Sachbearbeiter:in im Prozess als Rolle, ohne Personennamen")
    use_cases: list[str]
    jobs_to_be_done: list[str] = Field(description="«Als … möchte ich …, um …»")
    gains: list[str] = Field(description="Was die Person heute motiviert (darf die KI nicht wegnehmen)")
    pains: list[str]


class Nutzer(BaseModel):
    persona: Persona
    szene_vorher: str = Field(description="Storyboard Szene 1: Situation, bevor das Problem auftritt")
    szene_problem: str = Field(description="Szene 2: das Problem tritt auf")
    szene_geloest: str = Field(description="Szene 3: nachdem das Problem gelöst ist")
    im_workshop_pruefen: list[str] = Field(description="Annahmen, die die Fokusgruppe bestätigen muss")


class Problemstellung(BaseModel):
    """Vorlage S. 40: sechs W-Fragen, dann Point of View."""
    was: str
    wer: str
    warum: str
    wann: str
    wo: str
    wie_heute: str
    point_of_view: str = Field(description="Wer hat welches Bedürfnis und warum ist es relevant, ein Satz")
    wie_koennen_wir: str = Field(description="«Wie können wir …?» – Übergang zur Ideenfindung")


class Idee(BaseModel):
    titel: str
    beschreibung: str
    technische_machbarkeit: int = Field(ge=1, le=5)
    wirtschaftliche_tragfaehigkeit: int = Field(ge=1, le=5)


class BestehendeLoesung(BaseModel):
    art: str = Field(description="Art der Lösung am Markt, KEINE erfundenen Produkt- oder Firmennamen")
    staerken: str
    luecken: str


class Testplan(BaseModel):
    """Vorlage S. 43 (Demo-Methode)."""
    szenario: str
    kriterien: list[str]
    rollen: list[str] = Field(description="Wer testet: Endnutzer:innen und Entscheidungsträger:innen")
    ablauf: list[str]


class Loesung(BaseModel):
    ideen: list[Idee] = Field(description="Crazy 8: genau 8 verschiedene Ideen")
    gewaehlte_idee: str = Field(description="Titel exakt einer der Ideen")
    auswahl_begruendung: str
    bestehende_loesungen: list[BestehendeLoesung] = Field(description="S. 41–42: Arten ähnlicher Lösungen, als "
                                                                      "Recherche-Auftrag; 2–3")
    prototyp_typ: Literal["Proof of Concept", "Prototyp", "Pilot", "MVP"]
    fidelity: Literal["Low-Fidelity", "High-Fidelity"]
    soll_szenario: str = Field(description="Soll-Storyboard: wie die Persona die KI-Lösung in der Aufgabe nutzt")
    testplan: Testplan
