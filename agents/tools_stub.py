"""Hishor's four tools (maturity_score, prioritize, roi_calc, kg_query) with the same inputs and outputs.

With PYTHIA_GATEWAY_URL set, every call goes over the AgentCore Gateway (MCP, Cognito client credentials) to
Hishor's Lambdas; the local functions below are only the fallback if the gateway does not answer. Without the
variable everything runs locally (offline tests). The language model never calculates itself.
"""
import base64
import json
import logging
import os
import threading
import time
import urllib.parse
import urllib.request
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


GATEWAY_TOOLS = {"maturity_score": "maturity-score___maturity_score", "prioritize": "prioritize___prioritize",
                 "roi_calc": "roi-calc___roi_calc", "kg_query": "kg-query___kg_query"}
GATEWAY_AUFRUFE: list[dict] = []  # protocol of this process: tool, source (gateway/lokal), seconds
_token = {"wert": "", "bis": 0.0}
_lock = threading.Lock()


def _gateway_token() -> str:
    with _lock:
        if _token["wert"] and time.time() < _token["bis"] - 60:
            return _token["wert"]
        paar = f"{os.environ['PYTHIA_GATEWAY_CLIENT_ID']}:{os.environ['PYTHIA_GATEWAY_CLIENT_SECRET']}"
        anfrage = urllib.request.Request(
            os.environ["PYTHIA_GATEWAY_TOKEN_URL"],
            data=urllib.parse.urlencode({"grant_type": "client_credentials",
                                         "scope": os.getenv("PYTHIA_GATEWAY_SCOPE", "pythia-gateway/invoke")}).encode(),
            headers={"Authorization": "Basic " + base64.b64encode(paar.encode()).decode(),
                     "Content-Type": "application/x-www-form-urlencoded"})
        antwort = json.loads(urllib.request.urlopen(anfrage, timeout=15).read())
        _token.update(wert=antwort["access_token"], bis=time.time() + int(antwort.get("expires_in", 3600)))
        return _token["wert"]


def _ueber_gateway(werkzeug: str, argumente: dict, lokal):
    """Calls the tool over the gateway; falls back to the local function and logs why."""
    start = time.perf_counter()
    if os.getenv("PYTHIA_GATEWAY_URL"):
        try:
            anfrage = urllib.request.Request(
                os.environ["PYTHIA_GATEWAY_URL"],
                data=json.dumps({"jsonrpc": "2.0", "id": 1, "method": "tools/call",
                                 "params": {"name": GATEWAY_TOOLS[werkzeug], "arguments": argumente}}).encode(),
                headers={"Authorization": "Bearer " + _gateway_token(), "Content-Type": "application/json",
                         "Accept": "application/json, text/event-stream"})
            text = urllib.request.urlopen(anfrage, timeout=30).read().decode()
            if text.startswith("event:") or "\ndata:" in text:  # streamable HTTP may answer as SSE
                text = next(z[5:].strip() for z in text.splitlines() if z.startswith("data:"))
            ergebnis = json.loads(text)["result"]
            if ergebnis.get("isError"):
                raise RuntimeError(ergebnis["content"][0]["text"])
            daten = json.loads(ergebnis["content"][0]["text"])
            if isinstance(daten, dict) and "error" in daten:
                raise RuntimeError(daten["error"])
            GATEWAY_AUFRUFE.append({"tool": werkzeug, "quelle": "gateway",
                                    "sekunden": round(time.perf_counter() - start, 2)})
            return daten
        except Exception as e:  # noqa: BLE001 - the demo must not fail on the gateway, the log shows it
            logging.warning("Gateway-Aufruf %s fehlgeschlagen, lokal gerechnet: %s", werkzeug, e)
    daten = lokal(**argumente)
    GATEWAY_AUFRUFE.append({"tool": werkzeug, "quelle": "lokal", "sekunden": round(time.perf_counter() - start, 2)})
    return daten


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
    return _ueber_gateway("maturity_score", {"antworten": antworten}, _maturity_score_logic)


def _maturity_score_logic(antworten: dict) -> dict:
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
    return _ueber_gateway("prioritize", {"optionen": optionen}, _prioritize_logic)


def _prioritize_logic(optionen: list) -> dict:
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
    return _ueber_gateway("roi_calc", {"stunden_pro_woche": stunden_pro_woche, "zeitersparnis": zeitersparnis,
                                       "stundensatz": stundensatz, "einmalkosten": einmalkosten,
                                       "laufende_kosten": laufende_kosten, "wochen": wochen}, _roi_calc_logic)


def _roi_calc_logic(stunden_pro_woche: float, zeitersparnis: float, stundensatz: float,
                    einmalkosten: float, laufende_kosten: float, wochen: int = 46) -> dict:
    ersparnis = stunden_pro_woche * zeitersparnis * stundensatz * wochen
    netto = ersparnis - laufende_kosten
    amort = round(einmalkosten / (netto / 12), 1) if netto > 0 else None
    roi = round((3 * netto - einmalkosten) / einmalkosten, 3) if einmalkosten else None
    return {"ersparnis_jahr": round(ersparnis), "netto_jahr": round(netto),
            "amortisation_monate": amort, "roi_3j": roi}


def kg_query_logic(schritt_id: str) -> dict:
    # Hishor's Lambda answers title, guiding questions, neighbours and source; phase, level and the
    # 1.1.6 criteria come from the same ontology file locally, so the gateway answer is completed, not replaced.
    lokal = _kg_query_logic(schritt_id)
    entfernt = _ueber_gateway("kg_query", {"schritt_id": schritt_id}, _kg_query_logic)
    if "fehler" in lokal:
        return lokal
    return {**lokal, **{k: v for k, v in entfernt.items() if k not in ("error", "fehler")}}


def _kg_query_logic(schritt_id: str) -> dict:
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
