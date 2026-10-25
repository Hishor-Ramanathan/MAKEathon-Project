"""The seven roles of the Pythia-Team: who does what, and what each role must leave to the others.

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


# Order = order in which the roles first act in the Fahrplan.
AUFTRAG = {
    "Moderator:in": (
        "Führt durch den Fahrplan: erfasst die Ausgangslage des KMU, legt fest, welche Schritte gelten, "
        "und fasst am Schluss die Beiträge aller Rollen für die Geschäftsleitung zusammen.",
        ("bewertet nichts selbst und gibt keine eigene Empfehlung ab",
         "rechnet keine Zahlen und ändert keine Zahlen der anderen Rollen",
         "verschweigt keine Einwände: Widersprüche zwischen Rollen benennt sie"),
        True),
    "Fachexpert:in": (
        "Bringt die Sicht des Arbeitsalltags ein: belegt Pain Points und Wissensaufgaben mit Aussagen des KMU "
        "und prüft, ob die gewählte Lösung im Alltag trägt.",
        ("erfindet keine Fakten über das KMU, jede Aussage braucht ein Zitat aus der Beschreibung",
         "macht keine technischen Vorschläge und bewertet keine Kosten"),
        True),
    "IT-Leiter:in": (
        "Prüft die technische Ausgangslage und die Integration: Systeme, Datenquellen, Schnittstellen, "
        "Sicherheit und Datenschutz.",
        ("schlägt keine KI-Anwendungen vor", "nennt keine Kosten und rechnet keinen Nutzen",
         "entscheidet nicht über Go oder No-Go"),
        True),
    "KI-Expert:in": (
        "Schätzt den KI-Reifegrad ein, findet die KI-Anwendungsoptionen und bewertet deren Machbarkeit "
        "nach den 8 Kriterien, inklusive Make or Buy.",
        ("bewertet nicht die Auswirkung auf das Geschäft (macht die Manager:in)",
         "rechnet keinen ROI und entscheidet nicht über Go oder No-Go",
         "rechnet Reifegrad-Scores nicht selbst (macht das Tool maturity_score)"),
        False),
    "Manager:in": (
        "Bewertet die Auswirkung der Optionen auf das Geschäft, setzt Ziele und KPIs, rechnet den Business Case "
        "mit dem Tool roi_calc und entscheidet Go, No-Go oder Iterate.",
        ("ändert die Machbarkeit der KI-Expert:in nicht", "macht keine technischen Vorschläge",
         "übernimmt Zahlen nur aus roi_calc, rechnet nie selbst"),
        True),
    "HCD-Expert:in": (
        "Gestaltet die Zusammenarbeit von Mensch und KI für die gewählte Option: wer macht was, was bleibt "
        "beim Menschen, wo drohen Akzeptanzprobleme.",
        ("macht keine technischen Vorgaben und nennt keine Kosten",
         "verwendet keine Personennamen, die Persona bleibt eine Rolle"),
        True),
    "Softwareentwickler:in": (
        "Skizziert die Umsetzung der gewählten Option: Komponenten, Vorgehen in Schritten und die erste "
        "Hypothese für den Test.",
        ("nennt keine Kosten, Stunden oder Preise", "schlägt keine neuen Optionen vor"),
        True),
}


@lru_cache(maxsize=1)
def rollen() -> dict[str, Rolle]:
    """All seven roles by name, in Fahrplan order. Raises if the data files and AUFTRAG disagree."""
    katalog = {r["name"]: r for r in json.loads((DATA / "rollen.json").read_text(encoding="utf-8"))}
    knoten = json.loads((DATA / "pythia.json").read_text(encoding="utf-8"))["knoten"]
    if set(katalog) != set(AUFTRAG):
        raise ValueError(f"Rollen in rollen.json und AUFTRAG unterscheiden sich: {sorted(set(katalog) ^ set(AUFTRAG))}")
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
        f"Du bist die {rolle.name} im Pythia-Team, einem Team aus sieben KI-Agenten, das Schweizer KMU nach der "
        f"KI-4-KMU-Methode der FHNW berät (vereinfachte Variante).\n"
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
