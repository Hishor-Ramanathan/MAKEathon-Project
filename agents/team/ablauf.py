"""Pythia-Team: the Unternehmensebene of the Fahrplan, run in code under the lead of the Moderator:in.

Branch feat/unternehmensebene: only the four parts of the Unternehmensebene in the workshop canvas (Kapitel und
Canvas S. 30), the entry point for an SME that suspects AI could help (S. 6). Prozess- and Aufgabenebene are the
workshops that follow; the Fahrplan lists them as such.

Stage 1  Moderator:in        1.1 Situation und Erwartungen, 1.2 Portfolio, 1.3 Fähigkeiten (Katalog 1.1.1, 1.1.2,
                             1.1.4); pain points with a verbatim quote, the code drops every other quote
Stage 2  in parallel         KI-Expert:in Reifegrad (output of 1.1.1; scores by maturity_score in code)
                             KI-Expert:in Anwendungsoptionen, 8 criteria and feasibility (1.4, Katalog 1.1.5)
Stage 3  Manager:in          Auswirkung (1.4, Katalog 1.1.6); quadrant and rank by prioritize in code
Stage 4  Moderator:in        Zusammenfassung and questions for the Prozessebene workshop; sheets of 1.1.x alongside

Why code and not an LLM orchestrator: the order of the method is fixed, and the LLM orchestrator of 24.10.
needed 263 s (agents/README.md). Every task belongs to exactly one role (team/rollen.py); numbers come only from
maturity_score and prioritize.
"""
import json
import logging
import os
import threading
import time
import uuid
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor, wait
from dataclasses import dataclass, field
from pathlib import Path

from pydantic import BaseModel
from strands import Agent

import llm_proxy
from methodenblatt import Methodenblatt, accept_group, load_vorlagen, sheet_task
from models import knowledge_tools, model
from schema import (
    Dimension,
    Fahrplan,
    FahrplanSchritt,
    Kosten,
    PythiaOutput,
    Reifegrad,
    RoadmapEintrag,
    TeamBeitrag,
)
from team.arbeitsstand import Arbeitsstand
from team.ausgaben import (
    Ausgangslage,
    Firmenprofil,
    Optionen,
    Priorisierung,
    Reifegradeinschaetzung,
    RollenErgebnis,
    Synthese,
)
from team.belege import zitat_belegt
from team.rollen import rollen, rollenkarte
from tools_stub import DIMENSIONEN, _ontologie, _stufe, kg_query, maturity_score_logic, prioritize_logic

PROMPTS = Path(__file__).resolve().parent.parent / "prompts" / "team"
MODELLNAME = {True: "Claude Haiku 4.5", False: "Claude Sonnet 5"}
EIGENE_SCHRITTE_MODERATION = {"1.1.2", "1.1.4"}  # the only steps the Moderator:in may skip
BLATT_GRUPPE = "unternehmen"  # method sheets of the Unternehmensebene only
NICHT_IM_CANVAS = {"1.1.3"}  # BMM4AI: in the Methodenkatalog, not in the workshop canvas of the Unternehmensebene
ROLLENFELDER = set(RollenErgebnis.model_fields)  # ergebnis, einwaende, offene_fragen: go to the Teamprotokoll
METHODENBLATT_PROMPT = Path(__file__).resolve().parent.parent / "prompts" / "methodenblatt.md"
# Readable label per task for the live view in the frontend (which agent is working on what)
AUFGABEN_TITEL = {
    "moderator_ausgangslage": "erfasst die Ausgangslage", "ki_expertin_reifegrad": "schätzt den Reifegrad ein",
    "ki_expertin_optionen": "findet KI-Optionen", "managerin_prioritaet": "priorisiert die Optionen",
    "moderator_synthese": "fasst zusammen", "methodenblaetter": "füllt die Methodenblätter",
}


class BlattGruppe(BaseModel):
    blaetter: list[Methodenblatt]


# One LLM call: (system prompt, task, output model, tools, fast, max_tokens) -> (structured output or None, tokens)
LLM = Callable[[str, str, type[BaseModel], list, bool, int | None], tuple[BaseModel | None, int]]


def standard_llm() -> LLM:
    """LiteLLM proxy when LITELLM_BASE_URL and LITELLM_API_KEY are set, else Strands (Gemini or Bedrock)."""
    return llm_proxy.LiteLLM() if llm_proxy.konfiguriert() else strands_llm


def strands_llm(system: str, task: str, out: type[BaseModel], tools: list, fast: bool,
                max_tokens: int | None) -> tuple[BaseModel | None, int]:
    agent = Agent(model=model(fast, max_tokens), system_prompt=system, tools=tools, callback_handler=None)
    try:
        result = agent(task, structured_output_model=out)
    finally:
        tokens = int(agent.event_loop_metrics.accumulated_usage.get("totalTokens", 0))
    return result.structured_output, tokens


@dataclass
class Rollenprotokoll:
    """What one role did in this run; becomes its TeamBeitrag."""
    latenz_s: float = 0.0
    tokens: int = 0
    modelle: list[str] = field(default_factory=list)
    ergebnisse: list[str] = field(default_factory=list)
    einwaende: list[str] = field(default_factory=list)
    offene_fragen: list[str] = field(default_factory=list)
    details: dict = field(default_factory=dict)


def _json(obj) -> str:
    return json.dumps(obj, ensure_ascii=False,
                      default=lambda o: o.model_dump() if isinstance(o, BaseModel) else str(o))


def _name(text: str) -> str:
    """Option names as the Manager:in may echo them: case and spacing do not count."""
    return " ".join(text.casefold().split())


def _einordnung(reife_gesamt: dict, quickcheck: bool = True) -> str:
    """Honest first sentence at the extremes, set in code so no model can bury it (Tim, 25.10.)."""
    gesamt = reife_gesamt["gesamt"]
    quelle = "Laut Quick-Check" if quickcheck else "Nach Einschätzung der KI-Expert:in"
    if gesamt >= 4:
        return (f"{quelle} ist das KMU bereits auf hohem KI-Niveau (Reifegrad {gesamt:.1f} von 5): "
                "Grundlagen-Aufbau ist nicht nötig, sinnvoll sind nur noch gezielte Optimierung, Skalierung und Monitoring. ")
    if gesamt < 1.5:
        return (f"{quelle} steht das KMU bei KI ganz am Anfang (Reifegrad {gesamt:.1f} von 5): "
                "Zuerst braucht es Grundlagen bei Daten, Regeln und Kompetenzen, bevor sich grössere KI-Projekte lohnen. ")
    return ""


def _gueltiger_quickcheck(quickcheck: dict | None) -> dict:
    """Only answers 1, 3 or 5 for known dimensions count (issue #23)."""
    return {d: v for d, v in (quickcheck or {}).items()
            if d in DIMENSIONEN and isinstance(v, list) and v and all(w in (1, 3, 5) for w in v)}


def _ohne_doppel(texte: list[str]) -> list[str]:
    return list(dict.fromkeys(t.strip() for t in texte if t and t.strip()))


def _workshop_grund(sid: str, k: dict) -> str:
    """Why a step is left to the people of the SME; the team does only the Unternehmensebene."""
    if sid in NICHT_IM_CANVAS:
        return "Steht im Methodenkatalog, nicht im Workshop-Canvas der Unternehmensebene"
    if not k["vereinfacht"]:
        return "Nur in der vertieften Variante"
    if k.get("phase") != "Design":
        return f"Phase {k.get('phase')}: erst nach der Design-Phase"
    return f"Im nächsten Workshop ({k.get('ebene')}) mit den Menschen aus dem KMU"


class PythiaTeam:
    def __init__(self, llm: LLM | None = None, tabelle: str | None = None,
                 melden: Callable[[dict], None] | None = None):
        """tabelle: DynamoDB table of the Arbeitsstand; default PYTHIA_SESSIONS_TABLE, unset = in memory.
        melden: live events for the frontend (stream); never allowed to break a run."""
        self.llm = llm or standard_llm()
        self.tabelle = tabelle or os.getenv("PYTHIA_SESSIONS_TABLE") or None
        self.stand: Arbeitsstand | None = None
        self.melden = melden
        self.blatt_tokens = 0
        self.rollen = rollen()
        self.protokoll = {name: Rollenprotokoll() for name in self.rollen}
        self._lock = threading.Lock()

    # One task of one role ------------------------------------------------------------------------------------
    def aufgabe(self, rolle: str, name: str, out: type[BaseModel], tools: list | None = None,
                schnell: bool | None = None, pruefen: Callable[[BaseModel], str | None] | None = None) -> BaseModel:
        """Runs one task with the role card plus the task prompt; its input is only what the task needs according
        to the ontology (Arbeitsstand, issue #58). One retry with a larger token budget when the model returns no
        structured output or `pruefen` rejects it (issue #23: None from assessment, MaxTokens)."""
        r = self.rollen[rolle]
        self._melde(rolle, r.kuerzel, name, "laeuft")
        system = rollenkarte(r) + (PROMPTS / f"{name}.md").read_text(encoding="utf-8").strip()
        task = self.stand.kontext(name)
        schnell = r.schnell if schnell is None else schnell
        start, tokens, fehler = time.perf_counter(), 0, None
        for max_tokens in (None, 16000):
            try:
                ergebnis, verbraucht = self.llm(system, task, out, list(tools or []), schnell, max_tokens)
            except Exception as e:  # noqa: BLE001 - retried once, then re-raised
                fehler = e
                continue
            tokens += verbraucht
            problem = "kein strukturiertes Ergebnis" if ergebnis is None else (pruefen(ergebnis) if pruefen else None)
            if problem is None:
                modell = getattr(self.llm, "modell", None) or MODELLNAME[schnell]
                self._buchen(rolle, name, ergebnis, time.perf_counter() - start, tokens, modell)
                self._melde(rolle, r.kuerzel, name, "fertig")
                return ergebnis
            fehler = RuntimeError(f"{rolle} ({name}): {problem}")
            task += f"\n\nHinweis nach dem ersten Versuch: {problem}."
        raise fehler

    def _melde(self, rolle: str, kuerzel: str, aufgabe: str, status: str) -> None:
        if not self.melden:
            return
        try:
            self.melden({"typ": "rolle", "rolle": rolle, "kuerzel": kuerzel, "aufgabe": aufgabe,
                         "titel": AUFGABEN_TITEL.get(aufgabe, aufgabe), "status": status})
        except Exception:  # noqa: BLE001 - the live view is optional
            pass

    def _methodenblaetter(self, profil: str, roadmap: list) -> dict:
        """Hishor's method sheets (#61) of the Unternehmensebene, BMM4AI left out; never breaks the main result."""
        self._melde("Pythia", "P", "methodenblaetter", "laeuft")
        vorlagen = {sid: v for sid, v in load_vorlagen().items() if sid not in NICHT_IM_CANVAS}
        system = METHODENBLATT_PROMPT.read_text(encoding="utf-8").strip()
        kontext = "Roadmap (KI-Anwendungsoptionen):\n" + "\n".join(f"- {e.name}" for e in roadmap)

        def gruppe() -> dict:
            try:
                out, verbraucht = self.llm(system, sheet_task(BLATT_GRUPPE, vorlagen, profil, kontext), BlattGruppe,
                                           [], True, None)
                with self._lock:
                    self.blatt_tokens += verbraucht
                return accept_group(BLATT_GRUPPE, out.blaetter, vorlagen) if out else {}
            except Exception:  # noqa: BLE001 - sheets never break the main result
                return {}

        # The sheets must not hold the answer back: after the time limit they are dropped (logged).
        frist = float(os.getenv("PYTHIA_SHEET_LIMIT_S", "75"))
        pool = ThreadPoolExecutor(1)
        future = pool.submit(gruppe)
        fertig, _ = wait([future], timeout=frist)
        pool.shutdown(wait=False, cancel_futures=True)
        if not fertig:
            logging.warning("Methodenblaetter nach %.0f s nicht fertig", frist)
        self._melde("Pythia", "P", "methodenblaetter", "fertig")
        return future.result() if fertig else {}

    def _buchen(self, rolle: str, name: str, ergebnis: BaseModel, latenz: float, tokens: int, modell: str):
        with self._lock:
            p = self.protokoll[rolle]
            p.latenz_s += latenz
            p.tokens += tokens
            p.modelle.append(modell)
            p.details[name] = ergebnis.model_dump()
            p.ergebnisse.append(getattr(ergebnis, "ergebnis", ""))
            p.einwaende.extend(getattr(ergebnis, "einwaende", []))
            p.offene_fragen.extend(getattr(ergebnis, "offene_fragen", []))

    # The Unternehmensebene ------------------------------------------------------------------------------------
    def run(self, eingabe: str, quickcheck: dict | None = None, session_id: str | None = None) -> PythiaOutput:
        """Each task reads its artefacts from the Arbeitsstand and stores what it delivers there; which artefacts
        these are is set in the ontology (datenfluss.json), how they are cut from the outputs here."""
        start = time.perf_counter()
        stand = self.stand = Arbeitsstand(session_id or f"lokal-{uuid.uuid4().hex[:12]}", self.tabelle)
        qc = _gueltiger_quickcheck(quickcheck)
        stand.eingabe("Steckbrief", eingabe)
        if qc:
            stand.eingabe("QuickCheck", qc)

        # Stage 1: Moderator:in, then the quote check in code
        lage: Ausgangslage = self.aufgabe("Moderator:in", "moderator_ausgangslage", Ausgangslage)
        profil = lage.firmenprofil
        self._belege_pruefen(profil, eingabe)
        stand.ablegen("moderator_ausgangslage", {
            "Ausgangslage": profil.model_dump(include={"branche", "groesse", "pain_points", "pain_points_belegt",
                                                       "ziele_und_erwartungen", "ki_erfahrung"}),
            "Portfolio": profil.produkte,
            "CapabilityMap": profil.faehigkeiten})

        # Stage 2: KI-Expert:in, maturity and options in parallel (the options need only stage 1, canvas 1.4)
        with ThreadPoolExecutor(max_workers=2) as pool:
            f_reife = pool.submit(self._reifegrad, qc)
            f_optionen = pool.submit(self.aufgabe, "KI-Expert:in", "ki_expertin_optionen", Optionen,
                                     tools=[kg_query, *knowledge_tools()], pruefen=self._optionen_ok)
        reifegrad, reife_gesamt = f_reife.result()
        optionen: Optionen = f_optionen.result()
        stand.ablegen("ki_expertin_reifegrad", {"Reifegrad": {"dimensionen": reifegrad.model_dump(), **reife_gesamt}})
        stand.ablegen("ki_expertin_optionen", {
            "Anwendungsoptionen": [o.model_dump(include={"name", "beschreibung", "faehigkeit", "umsetzungstyp",
                                                         "schritt_id", "begruendung"}) for o in optionen.optionen],
            "Bewertung": [o.model_dump(include={"name", "kriterien", "machbarkeit", "machbarkeit_begruendung"})
                          for o in optionen.optionen]})

        # Stage 3: Manager:in, then prioritize in code
        namen = {_name(o.name): o.name for o in optionen.optionen}
        prio: Priorisierung = self.aufgabe("Manager:in", "managerin_prioritaet", Priorisierung,
                                           pruefen=lambda p: self._auswirkung_fehlt(namen, p))
        roadmap = self._roadmap(optionen, prio)
        beste = roadmap[0]
        beste_option = next(o for o in optionen.optionen if o.name == beste.name)
        gewaehlt = {**beste_option.model_dump(), "quadrant": beste.quadrant, "auswirkung": beste.auswirkung,
                    "machbarkeit_gesamt": beste.machbarkeit}
        stand.ablegen("managerin_prioritaet", {"Auswirkung": prio.auswirkungen, "Roadmap": roadmap,
                                               "GewaehlteOption": gewaehlt})

        # Stage 4: Moderator:in, method sheets of 1.1.x in parallel
        stand.eingabe("Teamprotokoll", self._kurzbeitraege())
        with ThreadPoolExecutor(max_workers=1) as pool:
            f_blaetter = pool.submit(self._methodenblaetter, _json(profil), roadmap)
            synthese: Synthese = self.aufgabe("Moderator:in", "moderator_synthese", Synthese)
            methodenblaetter = f_blaetter.result()
        stand.ablegen("moderator_synthese", {
            "Zusammenfassung": synthese.model_dump(include={"ergebnis", "begruendung", "naechste_schritte"})})

        out = PythiaOutput(
            ergebnis=_einordnung(reife_gesamt, bool(qc)) + synthese.ergebnis, begruendung=synthese.begruendung,
            quellen=optionen.quellen, confidence=synthese.confidence, reifegrad=reifegrad, roadmap=roadmap,
            business_case=None, naechste_schritte=synthese.naechste_schritte,
            offene_fragen=_ohne_doppel(synthese.offene_fragen)[:5],
            team=self._team(reife_gesamt, roadmap), fahrplan=self._fahrplan(lage),
            methodenblaetter=methodenblaetter,
            kosten=Kosten(tokens=sum(p.tokens for p in self.protokoll.values()) + self.blatt_tokens,
                          latenz_s=round(time.perf_counter() - start, 1)))
        # Swiss spelling in every field (models sometimes write ß).
        out = PythiaOutput.model_validate_json(out.model_dump_json().replace("ß", "ss"))
        stand.ergebnis(out)
        return out

    # Stages with code around the model ------------------------------------------------------------------------
    def _belege_pruefen(self, profil: Firmenprofil, eingabe: str) -> None:
        """Drops every pain point whose quote is not in the description and says so in the team protocol;
        the stored task result is corrected too, so the team card shows only checked quotes."""
        verworfen = [b for b in profil.pain_points_belegt if not zitat_belegt(b.zitat, eingabe)]
        if not verworfen:
            return
        profil.pain_points_belegt = [b for b in profil.pain_points_belegt if b not in verworfen]
        with self._lock:
            p = self.protokoll["Moderator:in"]
            p.details["moderator_ausgangslage"]["firmenprofil"]["pain_points_belegt"] = [
                b.model_dump() for b in profil.pain_points_belegt]
            p.einwaende.append("Ohne wörtliches Zitat verworfen (Regel im Code): "
                               + "; ".join(f"«{b.aussage}»" for b in verworfen))

    @staticmethod
    def _auswirkung_fehlt(namen: dict[str, str], p: Priorisierung) -> str | None:
        bewertet = {_name(a.name) for a in p.auswirkungen}
        fehlt = [original for key, original in namen.items() if key not in bewertet]
        return f"Auswirkung fehlt für {fehlt}, verwende exakt diese Namen" if fehlt else None

    @staticmethod
    def _optionen_ok(o: Optionen) -> str | None:
        if not any(x.umsetzungstyp != "Massnahme" for x in o.optionen):
            return "mindestens eine KI-Option (nicht nur Massnahmen) nötig"
        if len({_name(x.name) for x in o.optionen}) < len(o.optionen):
            return "die Namen der Optionen müssen eindeutig sein"
        return None

    def _reifegrad(self, qc: dict) -> tuple[Reifegrad, dict]:
        """Quick-check answers go straight into maturity_score; the KI-Expert:in rates only missing dimensions
        and writes the reasons, so stages are deterministic (issue #23)."""
        out: Reifegradeinschaetzung = self.aufgabe("KI-Expert:in", "ki_expertin_reifegrad", Reifegradeinschaetzung,
                                                   schnell=True)
        antworten = {d: qc.get(d) or [w for w in getattr(out, d).werte if w in (1, 3, 5)] or [1] for d in DIMENSIONEN}
        score = maturity_score_logic(antworten)
        reifegrad = Reifegrad(**{d: Dimension(score=score["dimensionen"][d]["score"],
                                              stufe=score["dimensionen"][d]["stufe"],
                                              begruendung=getattr(out, d).begruendung) for d in DIMENSIONEN})
        stufe = _stufe(score["gesamt"])  # local: the gateway rejects averages like 2.0 (eval R2 crash)
        # A dimension at 4 or more blocks nothing (all 5: no "Governance blocker"), as in the pipeline (dfb623d).
        blocker = score["blocker"] if score["dimensionen"][score["blocker"]]["score"] < 4 else "keiner"
        return reifegrad, {"gesamt": score["gesamt"], "stufe": stufe, "blocker": blocker}

    @staticmethod
    def _roadmap(optionen: Optionen, prio: Priorisierung) -> list[RoadmapEintrag]:
        """prioritize decides quadrant and rank; preparatory measures run alongside and never take rank 1."""
        auswirkung = {_name(a.name): a.auswirkung for a in prio.auswirkungen}
        eingabe = [{"name": o.name, "kriterien": o.kriterien, "auswirkung": auswirkung[_name(o.name)],
                    "machbarkeit": o.machbarkeit.model_dump()} for o in optionen.optionen]
        rang = {p["name"]: p for p in prioritize_logic(eingabe)["optionen"]}
        eintraege = [RoadmapEintrag(name=o.name, quadrant=rang[o.name]["quadrant"], schritt_id=o.schritt_id,
                                    umsetzungstyp=o.umsetzungstyp, auswirkung=rang[o.name]["auswirkung"],
                                    machbarkeit=max(1.0, rang[o.name]["machbarkeit"])) for o in optionen.optionen]
        eintraege.sort(key=lambda e: (e.umsetzungstyp == "Massnahme", rang[e.name]["rang"]))
        return eintraege

    # Output for the frontend ----------------------------------------------------------------------------------
    def _kurzbeitraege(self) -> dict:
        return {name: {"ergebnis": " ".join(p.ergebnisse), "einwaende": p.einwaende}
                for name, p in self.protokoll.items() if p.ergebnisse}

    def _team(self, reife: dict, roadmap: list[RoadmapEintrag]) -> list[TeamBeitrag]:
        punkte = self._punkte(reife, roadmap)
        return [TeamBeitrag(rolle=name, kuerzel=r.kuerzel, auftrag=r.auftrag, schritt_ids=list(r.schritt_ids),
                            ergebnis=" ".join(t for t in p.ergebnisse if t), punkte=punkte.get(name, []),
                            einwaende=_ohne_doppel(p.einwaende), offene_fragen=_ohne_doppel(p.offene_fragen),
                            details=p.details, modell=", ".join(dict.fromkeys(p.modelle)),
                            latenz_s=round(p.latenz_s, 1), tokens=p.tokens)
                for name, r in self.rollen.items() for p in [self.protokoll[name]]]

    def _punkte(self, reife: dict, roadmap: list[RoadmapEintrag]) -> dict[str, list[str]]:
        profil = self.protokoll["Moderator:in"].details["moderator_ausgangslage"]["firmenprofil"]
        return {
            "Moderator:in": [f"{profil['branche']}, {profil['groesse']}",
                             *[b["aussage"] for b in profil["pain_points_belegt"][:2]]],
            "KI-Expert:in": [f"Reifegrad {reife['gesamt']} ({reife['stufe']}), Blocker {reife['blocker']}",
                             *[f"{e.name}: Machbarkeit {e.machbarkeit}" for e in roadmap[:3]]],
            "Manager:in": [f"Rang 1: {roadmap[0].name} ({roadmap[0].quadrant})",
                           *[f"{e.name}: Auswirkung {e.auswirkung:g}" for e in roadmap[1:3]]],
        }

    def _fahrplan(self, lage: Ausgangslage) -> Fahrplan:
        """Every step of the method with its status; only the Unternehmensebene is done before the workshop."""
        knoten, _ = _ontologie()
        uebersprungen = {u.schritt_id: u.grund for u in lage.uebersprungen
                         if u.schritt_id in EIGENE_SCHRITTE_MODERATION}
        schritte = []
        for sid, k in knoten.items():
            rolle = k.get("pythia_rolle", "")
            if rolle and sid in uebersprungen:
                status, grund = "uebersprungen", uebersprungen[sid]
            elif rolle:
                status, grund = "bearbeitet", ""
            else:
                status, grund = "workshop", _workshop_grund(sid, k)
            schritte.append(FahrplanSchritt(schritt_id=sid, titel=k["titel"], rolle=rolle, status=status, grund=grund))
        return Fahrplan(schritte=schritte)


def beraten_im_team(eingabe: str, quickcheck: dict | None = None, session_id: str | None = None) -> PythiaOutput:
    return PythiaTeam().run(eingabe, quickcheck, session_id)
