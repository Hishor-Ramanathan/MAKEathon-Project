"""Design-phase adviser offline: the recorded ACME run (fixtures/design_acme.json, live 30.11.2026, Haiku 5.5)
is replayed through a fake LLM, so order, gates and rule checks are tested without a network."""
import json
from pathlib import Path

from design.adviser import DesignAdviser, quadrant, rangliste
from design.llm import Antwort
from design.pruefung import pruefe, zitat_belegt
from design.schritte import (
    Loesung,
    Nutzer,
    Priorisierung,
    Problemstellung,
    Prozessebene,
    Unternehmensebene,
    Wissensaufgabe,
    Ziele,
)

ACME = json.loads((Path(__file__).parent / "fixtures" / "design_acme.json").read_text(encoding="utf-8"))
FELD = {Unternehmensebene: "unternehmen", Prozessebene: "prozess", Priorisierung: "priorisierung", Ziele: "ziele",
        Nutzer: "nutzer", Problemstellung: "problem", Loesung: "loesung"}


class AufgezeichnetesLLM:
    """Answers every step with the recorded result; `aendern` patches one step before it is returned."""

    def __init__(self, aufnahme: dict, aendern: dict | None = None):
        self.aufnahme, self.aendern, self.aufrufe = aufnahme, aendern or {}, []

    def strukturiert(self, system, aufgabe, schema):
        self.aufrufe.append(schema.__name__)
        daten = schema.model_validate(self.aufnahme[FELD[schema]])
        if schema in self.aendern:
            self.aendern[schema](daten)
        return Antwort(daten, 100)


def test_zitat_ignoriert_gross_klein_und_anfuehrungszeichen():
    steckbrief = "Neues Angebot «Air as a Service» geplant. Offerten  werden manuell erstellt."
    assert zitat_belegt("neues Angebot Air as a Service", steckbrief)
    assert zitat_belegt("Offerten werden manuell erstellt.", steckbrief)
    assert not zitat_belegt("Offerten dauern zu lange", steckbrief)  # paraphrase, not a quote
    assert not zitat_belegt("manuell", steckbrief)  # too short to prove anything


def test_quadrant_und_rang():
    assert quadrant(4, 3.0) == "Quick Win" and quadrant(4, 2.9) == "Big Bet"
    assert quadrant(2, 4) == "Maybe" and quadrant(2, 2) == "Time Sink"
    rang = rangliste(Priorisierung.model_validate(ACME["priorisierung"]))
    assert rang[0].quadrant == "Quick Win"


def test_ganzer_lauf_verwirft_erfundenes_zitat():
    erfunden = Wissensaufgabe(aufgabe="Preise verhandeln", typ="WIA", begruendung="Urteil", ki_art="hybrid",
                              zitat="Preisverhandlungen sind schwierig")
    llm = AufgezeichnetesLLM(ACME, {Prozessebene: lambda p: p.wissensaufgaben.append(erfunden)})
    e = DesignAdviser(llm).beraten(ACME["steckbrief"])
    assert e.status == "vollstaendig"
    assert "Preise verhandeln" not in [w.aufgabe for w in e.prozess.wissensaufgaben]
    assert any(not b.ok and "Preise verhandeln" in b.detail for b in e.befunde)
    assert e.gewaehlte_option.name == e.rangliste[0].name
    assert llm.aufrufe.count("Prozessebene") == 2  # one repair round for the failed quote


def test_unklares_ziel_bleibt_auf_unternehmensebene():
    def unklar(u):
        u.ziel_klar = False

    llm = AufgezeichnetesLLM(ACME, {Unternehmensebene: unklar})
    e = DesignAdviser(llm).beraten("Wir wollen auch etwas mit KI machen.")
    assert e.status == "nur_unternehmensebene" and llm.aufrufe == ["Unternehmensebene"]
    assert e.prozess is None and "Unternehmensebene" in e.fazit


def test_ohne_belegte_wissensaufgabe_kein_weiterer_schritt():
    def alles_erfunden(p):
        for w in p.wissensaufgaben:
            w.zitat = "steht so nirgends im Steckbrief"

    llm = AufgezeichnetesLLM(ACME, {Prozessebene: alles_erfunden})
    e = DesignAdviser(llm).beraten(ACME["steckbrief"])
    assert e.status == "keine_wissensaufgaben" and e.priorisierung is None


def test_regeln_finden_toolnamen_und_falsche_ideenzahl():
    e = DesignAdviser(AufgezeichnetesLLM(ACME)).beraten(ACME["steckbrief"])
    assert not [b for b in e.befunde if not b.ok and b.stufe == "fehler"], "Aufnahme selbst sollte sauber sein"
    e.loesung.ideen = e.loesung.ideen[:5]
    e.loesung.soll_szenario = "Die Vertriebsingenieurin fragt ChatGPT nach einer Offerte."
    fehler = {b.regel: b.detail for b in pruefe(e) if not b.ok}
    assert "Crazy 8: genau 8 Ideen" in fehler
    assert "chatgpt" in fehler["Keine Tool- oder Anbieternamen"]


def test_wissensgraph_zeigt_nur_echte_verknuepfungen():
    from design.graph import dot, kanten

    e = DesignAdviser(AufgezeichnetesLLM(ACME)).beraten(ACME["steckbrief"])
    k = kanten(e)
    arten = {t for _, _, t in k}
    assert {"belegt", "stützt", "Ziel", "für", "Problem", "Idee"} <= arten
    assert sum(t == "belegt" for _, _, t in k) == len(e.prozess.wissensaufgaben)
    ids = {z.id for z in e.ziele.ziele}
    assert all(b[1:] in ids for a, b, t in k if t == "wirkt auf")
    assert dot(e).startswith("digraph") and dot(e).count("->") == len(k)
