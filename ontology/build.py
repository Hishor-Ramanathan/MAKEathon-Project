"""Builds the Pythia method ontology from methode.json (KI-4-KMU-Methodenkatalog, Entwurf 08.05.2026).

Outputs:
- pythia.ttl            OWL/RDF ontology (classes, relations, all method steps as individuals)
- pythia.json           node list for kg_query: the Lambda (tools/kg_query.py) reads this one
- ../agents/data/pythia.json  same file for the agent's local kg_query; AgentCore only packages agents/
- ../agents/data/rollen.json  copy of rollen.json (the 7 roles, Katalog S. 4) for the Pythia-Team

datenfluss.json adds the Pythia-Team data flow: which task (one agent call of a role) needs and delivers
which artefacts. pythia.json carries it as `artefakte` and `aufgaben` (with the derived `stufe`), and every
step as `pythia_aufgabe` and `liefert`.

python build.py && python kompetenzfragen.py
"""
import json
from pathlib import Path

from rdflib import RDF, RDFS, OWL, XSD, Graph, Literal, Namespace, URIRef

HERE = Path(__file__).parent
P = Namespace("https://pythia.team/ontology#")
STEP = Namespace("https://pythia.team/schritt/")

# Classes: method structure, BMM4AI (Katalog S. 9), design artefacts, Pythia extensions
CLASSES = {
    "Schritt": "Methodenschritt des KI-4-KMU-Methodenkatalogs (Onepager mit Schritt-ID)",
    "Phase": "Design, Build oder Run",
    "Ebene": "Unternehmens-, Prozess- oder Aufgabenebene der Design-Phase",
    "Rolle": "Rolle im Workshop, z. B. Moderator:in, KI-Expert:in (Katalog S. 4)",
    "Unternehmen": "Das beratene KMU",
    "Produkt": "Produkt oder Dienstleistung, eingeordnet in der Portfolio-Matrix (1.1.2)",
    "BCGQuadrant": "Star, Question Mark, Cash Cow oder Poor Dog",
    "Influencer": "BMM4AI: interner oder externer Einflussfaktor (1.1.3)",
    "Assessment": "BMM4AI: Bewertung eines Influencers, z. B. SWOT (1.1.3)",
    "AIVision": "BMM4AI: KI-Vision (1.1.3)",
    "Goal": "BMM4AI: Ziel (1.1.3)",
    "Objective": "BMM4AI: messbares Teilziel (1.1.3)",
    "Strategy": "BMM4AI: Strategie (1.1.3)",
    "Capability": "Fähigkeit in der Capability Map, Stufe gut / sehr gut / verbesserungsfähig (1.1.4)",
    "Anwendungsoption": "KI-Anwendungsoption bzw. Use Case (1.1.5, 1.1.6)",
    "Kriterium": "Bewertungskriterium für Anwendungsoptionen (1.1.6)",
    "Prozess": "Geschäftsprozess (1.2.1)",
    "Wissensaufgabe": "Wissens- oder datenintensive Aufgabe (1.2.1)",
    "Potenzial": "KI-Markt- oder Prozessoptimierungspotenzial (1.2.2)",
    "Ziel": "Ziel nach Balanced Scorecard (1.2.3)",
    "BSCPerspektive": "Finanzen, Kunden, Prozesse, Lernen und Entwicklung",
    "KPI": "Kennzahl mit Zielwert (1.2.3)",
    "Quadrant": "Wert-Aufwand-Matrix: Quick Win, Big Bet, Maybe, Time Sink (1.3.3.4)",
    "Umsetzungstyp": "PoC, Prototyp, Pilot, MVP",
    "Risiko": "Risiko im Betrieb (3.1)",
    "Mitigation": "Massnahme gegen ein Risiko (3.1)",
    "Reifegraddimension": "Pythia-Erweiterung: Strategie, Daten, Prozesse, Technologie, Skills, Governance",
    "Aufgabe": "Pythia-Team: ein Agent-Aufruf einer Rolle, braucht und liefert Artefakte (datenfluss.json)",
    "Artefakt": "Ergebnis eines Methodenschritts, das eine Aufgabe liefert und andere Aufgaben brauchen",
}
OBJ_PROPS = {  # name: (domain, range, label)
    "inPhase": ("Schritt", "Phase", "gehört zur Phase"),
    "aufEbene": ("Schritt", "Ebene", "liegt auf Ebene"),
    "vorgaenger": ("Schritt", "Schritt", "hat Vorgänger"),
    "nachfolger": ("Schritt", "Schritt", "hat Nachfolger"),
    "rolleVereinfacht": ("Schritt", "Rolle", "Rolle in der vereinfachten Variante"),
    "rolleVertieft": ("Schritt", "Rolle", "Rolle in der vertieften Variante"),
    "bearbeitetVon": ("Schritt", "Rolle", "im Pythia-Team bearbeitet von"),
    "hatProdukt": ("Unternehmen", "Produkt", "bietet an"),
    "inQuadrant": ("Produkt", "BCGQuadrant", "liegt im BCG-Quadranten"),
    "benoetigt": ("Produkt", "Capability", "benötigt Fähigkeit"),
    "judges": ("Assessment", "Influencer", "BMM4AI: beurteilt"),
    "affectsAchievementOf": ("Assessment", "Goal", "BMM4AI: beeinflusst Erreichung von"),
    "quantifies": ("Objective", "Goal", "BMM4AI: quantifiziert"),
    "channelsEffortsTowards": ("Strategy", "Goal", "BMM4AI: lenkt Anstrengungen auf"),
    "unterstuetzt": ("Anwendungsoption", "Capability", "stärkt Fähigkeit"),
    "erfuellt": ("Anwendungsoption", "Kriterium", "erfüllt Kriterium"),
    "betrifft": ("Anwendungsoption", "Wissensaufgabe", "betrifft Aufgabe"),
    "teilVon": ("Wissensaufgabe", "Prozess", "ist Teil von"),
    "fuehrtZu": ("Potenzial", "Ziel", "führt zu"),
    "gemessenDurch": ("Ziel", "KPI", "gemessen durch"),
    "beeinflusst": ("Ziel", "Ziel", "Ursache-Wirkung"),
    "perspektive": ("Ziel", "BSCPerspektive", "BSC-Perspektive"),
    "inWertAufwand": ("Anwendungsoption", "Quadrant", "liegt im Quadranten"),
    "umsetzungAls": ("Anwendungsoption", "Umsetzungstyp", "umgesetzt als"),
    "hatRisiko": ("Anwendungsoption", "Risiko", "hat Risiko"),
    "gemindertDurch": ("Risiko", "Mitigation", "gemindert durch"),
    "verankertIn": ("Anwendungsoption", "Schritt", "verankert im Methodenschritt"),
    "vonRolle": ("Aufgabe", "Rolle", "ausgeführt von"),
    "bearbeitet": ("Aufgabe", "Schritt", "bearbeitet Methodenschritt"),
    "braucht": ("Aufgabe", "Artefakt", "braucht"),
    "liefert": ("Aufgabe", "Artefakt", "liefert"),
    "ausSchritt": ("Artefakt", "Schritt", "Ergebnis von Schritt"),
}
DATA_PROPS = ["schrittId", "titel", "titelFahrplan", "leitfrage", "vorbedingung", "kurz", "quelle", "designThinking", "vereinfacht",
              "feld", "stufe"]
INDIVIDUALS = {
    "Phase": ["Design", "Build", "Run"],
    "Ebene": ["Unternehmensebene", "Prozessebene", "Aufgabenebene"],
    "BCGQuadrant": ["Star", "QuestionMark", "CashCow", "PoorDog"],
    "BSCPerspektive": ["Finanzen", "Kunden", "Prozesse", "LernenEntwicklung"],
    "Quadrant": ["QuickWin", "BigBet", "Maybe", "TimeSink"],
    "Umsetzungstyp": ["PoC", "Prototyp", "Pilot", "MVP"],
    "Reifegraddimension": ["Strategie", "Daten", "ProzesseDim", "Technologie", "Skills", "Governance"],
}
# 8 criteria for application options (Canvas 1.4 / Praxisleitfaden S. 31; in the catalogue under 1.1.6)
KRITERIEN = [
    "Nutzt eine heute verbesserungsfähige Fähigkeit",
    "Trägt zum Marktpotenzial bei",
    "Erfordert hohe Kompetenz oder langjährige Erfahrung",
    "Nutzt, verarbeitet oder erzeugt Daten",
    "Viele Systembrüche oder Datenquellen",
    "Langwierig, zeitkritisch, fehleranfällig oder teuer",
    "Mehrere Beteiligte",
    "Häufig ausgeführt",
]


def key(sid: str) -> str:
    return "s" + sid.replace(".", "_")


def rolle_key(name: str) -> str:
    """'KI-Expert:in' -> 'Rolle_KIExpertin' (IRI-safe, label keeps the catalogue name)."""
    return "Rolle_" + "".join(ch for ch in name if ch.isalnum())


def stufen(datenfluss: dict, steps: list[dict]) -> dict[str, int]:
    """Checks the data flow against the steps and returns the stage of every task (1 = runs first).

    Tasks of the same stage need nothing from each other and may run in parallel.
    """
    artefakte = {a["name"]: a for a in datenfluss["artefakte"]}
    aufgaben = datenfluss["aufgaben"]
    by_id = {s["schritt_id"]: s for s in steps}
    quelle = {}  # artefact -> task that delivers it
    for t in aufgaben:
        for name in t["liefert"]:
            if name not in artefakte or name in quelle:
                raise ValueError(f"{t['name']}: liefert {name!r}, unbekannt oder schon von {quelle.get(name)}")
            quelle[name] = t["name"]
        for name in t["braucht"]:
            if name not in artefakte:
                raise ValueError(f"{t['name']}: braucht unbekanntes Artefakt {name!r}")
        for sid in t["schritte"]:
            if by_id[sid]["pythia_rolle"] != t["rolle"]:
                raise ValueError(f"{t['name']}: Schritt {sid} gehört laut pythia_rolle {by_id[sid]['pythia_rolle']!r}")
    for a in artefakte.values():
        ist_eingabe = not a["schritt"]
        if not ist_eingabe and a["schritt"] not in by_id:
            raise ValueError(f"Artefakt {a['name']}: Schritt {a['schritt']} unbekannt")
        if ist_eingabe == (a["name"] in quelle):
            raise ValueError(f"Artefakt {a['name']}: ohne Schritt liefert es keine Aufgabe, mit Schritt genau eine")
    bearbeitet = [sid for t in aufgaben for sid in t["schritte"]]
    if sorted(bearbeitet) != sorted(s["schritt_id"] for s in steps if s["pythia_rolle"]):
        raise ValueError("Jeder Schritt mit pythia_rolle braucht genau eine Aufgabe, die ihn bearbeitet")
    stufe: dict[str, int] = {}
    while len(stufe) < len(aufgaben):
        bereit = [t["name"] for t in aufgaben if t["name"] not in stufe
                  and all(not artefakte[n]["schritt"] or quelle[n] in stufe for n in t["braucht"])]
        if not bereit:
            raise ValueError(f"Zyklus im Datenfluss: {[t['name'] for t in aufgaben if t['name'] not in stufe]}")
        naechste = max(stufe.values(), default=0) + 1
        stufe.update(dict.fromkeys(bereit, naechste))
    return stufe


def build():
    steps = json.loads((HERE / "methode.json").read_text(encoding="utf-8"))
    rollen = json.loads((HERE / "rollen.json").read_text(encoding="utf-8"))
    datenfluss = json.loads((HERE / "datenfluss.json").read_text(encoding="utf-8"))
    stufe = stufen(datenfluss, steps)
    namen = {r["name"] for r in rollen}
    g = Graph()
    g.bind("p", P)
    g.bind("schritt", STEP)
    g.add((URIRef(str(P)), RDF.type, OWL.Ontology))
    g.add((URIRef(str(P)), RDFS.comment, Literal("Pythia: KI-4-KMU-Methode der FHNW als Ontologie (Methodenkatalog, Entwurf 08.05.2026)", lang="de")))
    for c, d in CLASSES.items():
        g.add((P[c], RDF.type, OWL.Class)); g.add((P[c], RDFS.comment, Literal(d, lang="de")))
    for n, (dom, rng, lab) in OBJ_PROPS.items():
        g.add((P[n], RDF.type, OWL.ObjectProperty)); g.add((P[n], RDFS.domain, P[dom]))
        g.add((P[n], RDFS.range, P[rng])); g.add((P[n], RDFS.label, Literal(lab, lang="de")))
    for n in DATA_PROPS:
        g.add((P[n], RDF.type, OWL.DatatypeProperty))
    for cls, items in INDIVIDUALS.items():
        for i in items:
            g.add((P[i], RDF.type, P[cls])); g.add((P[i], RDFS.label, Literal(i)))
    for i, k in enumerate(KRITERIEN, 1):
        g.add((P[f"Kriterium{i}"], RDF.type, P.Kriterium)); g.add((P[f"Kriterium{i}"], RDFS.label, Literal(k, lang="de")))
    for r in rollen:
        u = P[rolle_key(r["name"])]
        g.add((u, RDF.type, P.Rolle)); g.add((u, RDFS.label, Literal(r["name"], lang="de")))
        g.add((u, RDFS.comment, Literal(r["kurz"], lang="de")))
    for s in steps:
        u = STEP[key(s["schritt_id"])]
        for feld, prop in (("rollen_vereinfacht", P.rolleVereinfacht), ("rollen_vertieft", P.rolleVertieft)):
            for name in s[feld]:
                if name not in namen:
                    raise ValueError(f"{s['schritt_id']}: unbekannte Rolle {name!r}")
                g.add((u, prop, P[rolle_key(name)]))
        if s["pythia_rolle"]:
            if s["pythia_rolle"] not in s["rollen_vereinfacht"] + s["rollen_vertieft"]:
                raise ValueError(f"{s['schritt_id']}: {s['pythia_rolle']} ist im Katalog "
                                 "nicht für diesen Schritt vorgesehen")
            g.add((u, P.bearbeitetVon, P[rolle_key(s["pythia_rolle"])]))
        g.add((u, RDF.type, P.Schritt))
        g.add((u, P.schrittId, Literal(s["schritt_id"])))
        g.add((u, P.titel, Literal(s["titel"], lang="de")))
        g.add((u, P.titelFahrplan, Literal(s["titel_fahrplan"], lang="de")))
        g.add((u, P.quelle, Literal(s["quelle"])))
        g.add((u, P.vereinfacht, Literal(s["vereinfacht"], datatype=XSD.boolean)))
        g.add((u, P.inPhase, P[s["phase"]]))
        if s["ebene"]:
            g.add((u, P.aufEbene, P[s["ebene"]]))
        for f, prop in (("kurz", P.kurz), ("vorbedingung", P.vorbedingung), ("design_thinking", P.designThinking)):
            if s.get(f):
                g.add((u, prop, Literal(s[f], lang="de")))
        for q in s["leitfragen"]:
            g.add((u, P.leitfrage, Literal(q, lang="de")))
        for rel in ("vorgaenger", "nachfolger"):
            if s[rel]:
                g.add((u, P[rel], STEP[key(s[rel])]))
    for a in datenfluss["artefakte"]:
        u = P["Artefakt_" + a["name"]]
        g.add((u, RDF.type, P.Artefakt)); g.add((u, RDFS.label, Literal(a["name"])))
        g.add((u, RDFS.comment, Literal(a["beschreibung"], lang="de"))); g.add((u, P.feld, Literal(a["feld"])))
        if a["schritt"]:
            g.add((u, P.ausSchritt, STEP[key(a["schritt"])]))
    for t in datenfluss["aufgaben"]:
        u = P["Aufgabe_" + t["name"]]
        g.add((u, RDF.type, P.Aufgabe)); g.add((u, RDFS.label, Literal(t["name"])))
        g.add((u, P.vonRolle, P[rolle_key(t["rolle"])])); g.add((u, P.stufe, Literal(stufe[t["name"]])))
        for sid in t["schritte"]:
            g.add((u, P.bearbeitet, STEP[key(sid)]))
        for rel in ("braucht", "liefert"):
            for name in t[rel]:
                g.add((u, P[rel], P["Artefakt_" + name]))
    g.serialize(HERE / "pythia.ttl", format="turtle")

    aufgabe_von = {sid: t["name"] for t in datenfluss["aufgaben"] for sid in t["schritte"]}
    # A step delivers what its own task delivers for it; Reifegrad (1.1.1) and Praxischeck (1.3.5.1) come from
    # tasks without steps, so their step does not claim them.
    liefert_von = {t["name"]: set(t["liefert"]) for t in datenfluss["aufgaben"]}

    nodes = [{"schritt_id": s["schritt_id"], "titel": s["titel"], "titel_fahrplan": s["titel_fahrplan"],
              "phase": s["phase"], "ebene": s["ebene"], "design_thinking": s["design_thinking"],
              "vereinfacht": s["vereinfacht"], "kurz": s["kurz"], "vorbedingung": s["vorbedingung"],
              "leitfragen": s["leitfragen"], "quelle": s["quelle"],
              "vorgaenger": s["vorgaenger"], "nachfolger": s["nachfolger"],
              "rollen_vereinfacht": s["rollen_vereinfacht"], "rollen_vertieft": s["rollen_vertieft"],
              "pythia_rolle": s["pythia_rolle"], "pythia_aufgabe": aufgabe_von.get(s["schritt_id"], ""),
              "liefert": [a["name"] for a in datenfluss["artefakte"] if a["schritt"] == s["schritt_id"]
                          and a["name"] in liefert_von.get(aufgabe_von.get(s["schritt_id"], ""), ())]}
             for s in steps]
    aufgaben = sorted(({**t, "stufe": stufe[t["name"]]} for t in datenfluss["aufgaben"]), key=lambda t: t["stufe"])
    data = {"quelle": "KI-4-KMU-Methodenkatalog, Entwurf 08.05.2026 (FHNW); Seiten = PDF-Seiten",
            "kriterien_1_1_6": KRITERIEN, "knoten": nodes,
            "artefakte": datenfluss["artefakte"], "aufgaben": aufgaben}
    (HERE.parent / "agents" / "data").mkdir(exist_ok=True)
    for path in (HERE / "pythia.json", HERE.parent / "agents" / "data" / "pythia.json"):
        path.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8", newline="\n")
    (HERE.parent / "agents" / "data" / "rollen.json").write_text(
        (HERE / "rollen.json").read_text(encoding="utf-8"), encoding="utf-8", newline="\n")
    print(f"{len(g)} Tripel, {len(nodes)} Schritte, {len(aufgaben)} Aufgaben in {max(stufe.values())} Stufen")


if __name__ == "__main__":
    build()
