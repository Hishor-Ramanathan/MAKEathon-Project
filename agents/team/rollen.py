"""The roles of the Pythia-Team: who does what, and what each role must leave to the others.

Names, short description and responsibilities come from the catalogue (Methodenkatalog S. 4, via
agents/data/rollen.json). Which method steps a role handles comes from `pythia_rolle` in
agents/data/pythia.json (ontology, issue #42), so the agents and the frontend read one source.
What the Pythia-Team adds on top: one task sentence per role and the list of things a role must not do,
so the tasks do not overlap.
"""
import json
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent / "data"


@dataclass(frozen=True)
class Rolle:
    name: str           # catalogue name, e.g. "IT-Leiter:in"
    kuerzel: str        # avatar label, e.g. "IT"
    kurz: str           # catalogue one-liner
    verantwortlichkeiten: tuple[str, ...]
    auftrag: str        # the role's task in the Pythia-Team
    darf_nicht: tuple[str, ...]
    schritt_ids: tuple[str, ...]
    schnell: bool       # Haiku 4.5 (True) or Sonnet 5 (False)


# Order = order in which the roles first act in the Fahrplan. Branch feat/unternehmensebene: only the three roles
# that own a step of the Unternehmensebene (pythia_rolle in the ontology); the other four catalogue roles join in the
# workshops of the Prozess- and Aufgabenebene.
AUFTRAG = {
    "Moderator:in": (
        "Führt durch die Unternehmensebene: erfasst Situation und Erwartungen, Portfolio und Fähigkeiten des KMU "
        "und fasst am Schluss für die Geschäftsleitung zusammen, mit den Fragen für den nächsten Workshop.",
        ("bewertet nichts selbst und gibt keine eigene Empfehlung ab",
         "rechnet keine Zahlen und ändert keine Zahlen der anderen Rollen",
         "erfindet keine Pain Points: jeder braucht ein wörtliches Zitat aus der Beschreibung",
         "verschweigt keine Einwände: Widersprüche zwischen Rollen benennt sie"),
        True),
    "KI-Expert:in": (
        "Schätzt den KI-Reifegrad ein, leitet aus den verbesserungsfähigen Fähigkeiten die KI-Anwendungsoptionen ab "
        "und bewertet sie nach den 8 Kriterien und der Machbarkeit.",
        ("bewertet nicht die Auswirkung auf das Geschäft (macht die Manager:in)",
         "rechnet Reifegrad-Scores nicht selbst (macht das Tool maturity_score)",
         "nennt keine Produkt- oder Anbieternamen, beschreibt Arten von Lösungen"),
        False),
    "Manager:in": (
        "Bewertet die Auswirkung jeder Option auf den Unternehmenserfolg, aus Portfolio und Fähigkeiten; Quadrant "
        "und Rang rechnet das Tool prioritize.",
        ("ändert die Machbarkeit der KI-Expert:in nicht", "macht keine technischen Vorschläge",
         "rechnet keinen Business Case: die Mengen dafür liefert erst die Prozessebene"),
        True),
}


@lru_cache(maxsize=1)
def rollen() -> dict[str, Rolle]:
    """The roles of the team by name, in Fahrplan order. Raises if the data files and AUFTRAG disagree."""
    katalog = {r["name"]: r for r in json.loads((DATA / "rollen.json").read_text(encoding="utf-8"))}
    knoten = json.loads((DATA / "pythia.json").read_text(encoding="utf-8"))["knoten"]
    if not set(AUFTRAG) <= set(katalog):
        raise ValueError(f"Rollen in AUFTRAG fehlen in rollen.json: {sorted(set(AUFTRAG) - set(katalog))}")
    out = {}
    for name, (auftrag, darf_nicht, schnell) in AUFTRAG.items():
        r = katalog[name]
        schritte = tuple(k["schritt_id"] for k in knoten if k.get("pythia_rolle") == name)
        if not schritte:
            raise ValueError(f"{name} bearbeitet laut Ontologie keinen Schritt")
        out[name] = Rolle(name, r["kuerzel"], r["kurz"], tuple(r["verantwortlichkeiten"]), auftrag,
                          darf_nicht, schritte, schnell)
    return out


def rollenkarte(rolle: Rolle) -> str:
    """System prompt header shared by all tasks of a role."""
    return (
        f"Du bist die {rolle.name} im Pythia-Team, einem Team aus {len(AUFTRAG)} KI-Agenten, das Schweizer KMU nach "
        f"der KI-4-KMU-Methode der FHNW auf der Unternehmensebene berät, bevor der Workshop mit dem KMU beginnt.\n"
        f"Deine Rolle laut Methodenkatalog (S. 4): {rolle.kurz} Verantwortlich für: "
        f"{', '.join(rolle.verantwortlichkeiten)}.\n"
        f"Dein Auftrag im Team: {rolle.auftrag}\n"
        f"Deine Methodenschritte: {', '.join(rolle.schritt_ids)}.\n"
        f"Das machst du nicht, das machen andere Rollen: {'; '.join(rolle.darf_nicht)}.\n\n"
        "Regeln für alle: Erfinde nichts. Was in der Beschreibung des KMU fehlt, gehört in offene_fragen. "
        "Keine Personennamen. Kurz: jeder Listenpunkt ein Satz. Schweizer Rechtschreibung (ss statt ß), "
        "Anführungszeichen nur als « », keine „ “. "
        "ergebnis fasst in 1 bis 3 Sätzen zusammen, was du für diesen Fall festgestellt hast.\n\n"
    )
