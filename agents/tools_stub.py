"""Local stubs of Hishor's tools with the same inputs and outputs (docs/schnittstellen.md).

Replaced by the AgentCore Gateway tools once PYTHIA_GATEWAY_URL is set.
The language model never calculates itself.
"""
import json
from functools import lru_cache
from pathlib import Path

from strands import tool

ONTOLOGIE = Path(__file__).parent / "data" / "pythia.json"


@lru_cache(maxsize=1)
def _ontologie() -> tuple[dict, list]:
    """Steps by ID and the 8 criteria of 1.1.6, from ontology/build.py.

    A missing file raises: it is a packaging bug, not a case to hide. lru_cache does not cache exceptions.
    """
    daten = json.loads(ONTOLOGIE.read_text(encoding="utf-8"))
    return {k["schritt_id"]: k for k in daten["knoten"]}, daten["kriterien_1_1_6"]


DIMENSIONEN = ["Strategie", "Daten", "Prozesse", "Technologie", "Skills", "Governance"]


def _stufe(score: float) -> str:
    if score < 2.0:
        return "Einsteiger"
    if score < 3.0:
        return "Entdecker"
    if score < 4.0:
        return "Anwender"
    return "Experte"


def maturity_score_logic(antworten: dict) -> dict:
    dimensionen = {}
    for d in DIMENSIONEN:
        werte = antworten.get(d) or [1]
        score = round(sum(werte) / len(werte), 1)
        dimensionen[d] = {"score": score, "stufe": _stufe(score)}
    gesamt = round(sum(v["score"] for v in dimensionen.values()) / len(dimensionen), 1)
    # Ties go to the later dimension, as in tools/maturity_score.py and eval/testcases.csv.
    blocker = min(reversed(DIMENSIONEN), key=lambda k: dimensionen[k]["score"])
    return {"dimensionen": dimensionen, "gesamt": gesamt, "blocker": blocker}


def prioritize_logic(optionen: list) -> dict:
    out = []
    for o in optionen:
        m = o.get("machbarkeit", {})
        mach = round(sum(m.values()) / len(m), 1) if m else 1.0
        a = o.get("auswirkung", 1)
        if a >= 3 and mach >= 3:
            q = "Quick Win"
        elif a >= 3:
            q = "Big Bet"
        elif mach >= 3:
            q = "Maybe"
        else:
            q = "Time Sink"
        out.append({"name": o.get("name"), "auswirkung": a, "machbarkeit": mach, "quadrant": q,
                    "kriterien": len(o.get("kriterien", []))})
    out.sort(key=lambda x: (x["auswirkung"] * x["machbarkeit"], x["kriterien"]), reverse=True)
    for i, o in enumerate(out, 1):
        o["rang"] = i
        o.pop("kriterien")
    return {"optionen": out}


def roi_calc_logic(stunden_pro_woche: float, zeitersparnis: float, stundensatz: float,
                   einmalkosten: float, laufende_kosten: float, wochen: int = 46) -> dict:
    ersparnis = stunden_pro_woche * zeitersparnis * stundensatz * wochen
    netto = ersparnis - laufende_kosten
    amort = round(einmalkosten / (netto / 12), 1) if netto > 0 else None
    roi = round((3 * netto - einmalkosten) / einmalkosten, 3) if einmalkosten else None
    return {"ersparnis_jahr": round(ersparnis), "netto_jahr": round(netto),
            "amortisation_monate": amort, "roi_3j": roi}


def kg_query_logic(schritt_id: str) -> dict:
    knoten, kriterien = _ontologie()
    if schritt_id not in knoten:
        return {"fehler": f"Schritt {schritt_id} unbekannt", "bekannt": sorted(knoten)}
    k = knoten[schritt_id]
    # Fahrplan title, not the onepager title: for 1.1.5/1.1.6 only the Fahrplan names the application options
    out = {"schritt": f"{schritt_id} {k['titel_fahrplan']}", "phase": k["phase"], "ebene": k["ebene"],
           "leitfragen": k["leitfragen"], "vorgaenger": k["vorgaenger"], "nachfolger": k["nachfolger"],
           "quelle": k["quelle"]}
    if schritt_id == "1.1.6":
        out["kriterien"] = kriterien
    return out


@tool
def maturity_score(antworten: dict) -> str:
    """Berechnet den KI-Reifegrad pro Dimension.

    Args:
        antworten: Dict mit den Schluesseln Strategie, Daten, Prozesse, Technologie, Skills, Governance;
            pro Dimension eine Liste von Werten 1, 3 oder 5.
    """
    return json.dumps(maturity_score_logic(antworten), ensure_ascii=False)


@tool
def prioritize(optionen: list) -> str:
    """Ordnet KI-Anwendungsoptionen nach Auswirkung x Machbarkeit in die Wert-Aufwand-Matrix ein.

    Args:
        optionen: Liste von {name, kriterien: erfuellte Kriterien 1-8 aus Schritt 1.1.6, auswirkung 1-5,
            machbarkeit: {daten, ressourcen, aufwand, risiko} je 1-5, 5 = gut machbar}.
    """
    return json.dumps(prioritize_logic(optionen), ensure_ascii=False)


@tool
def roi_calc(stunden_pro_woche: float, zeitersparnis: float, stundensatz: float,
             einmalkosten: float, laufende_kosten: float, wochen: int = 46) -> str:
    """Berechnet Ersparnis, Netto-Nutzen, Amortisation und ROI nach 3 Jahren (Pythia-Erweiterung).

    Args:
        stunden_pro_woche: Stunden pro Woche fuer den Prozess heute.
        zeitersparnis: Erwartete Zeitersparnis als Anteil 0 bis 1.
        stundensatz: Interner Stundensatz in CHF.
        einmalkosten: Einmalige Einfuehrungskosten in CHF.
        laufende_kosten: Laufende Kosten pro Jahr inkl. KI-Betrieb in CHF.
        wochen: Arbeitswochen pro Jahr.
    """
    return json.dumps(roi_calc_logic(stunden_pro_woche, zeitersparnis, stundensatz,
                                     einmalkosten, laufende_kosten, wochen))


@tool
def kg_query(schritt_id: str) -> str:
    """Liefert einen Schritt der KI-4-KMU-Methode: Titel, Phase, Ebene, Leitfragen, Vorgaenger,
    Nachfolger und Quelle (Dokument und Seite). Fuer 1.1.6 zusaetzlich die 8 Kriterien.
    Nutze die Leitfragen und Vorgaenger/Nachfolger, um Empfehlungen zu begruenden.

    Args:
        schritt_id: Schritt-ID aus dem Methodenkatalog, z. B. '1.1.6'.
    """
    return json.dumps(kg_query_logic(schritt_id), ensure_ascii=False)
