"""Pythia-Team: the order of the Fahrplan, run in code under the lead of the Moderator:in.

Stage 1  Moderator:in        Ausgangslage (1.1.1 to 1.1.4)
Stage 2  in parallel         Fachexpert:in Problemverständnis (1.2.1, 1.3.2.2)
                             IT-Leiter:in IT-Landschaft (1.3.1.1)
                             KI-Expert:in Reifegrad (output of 1.1.1; scores by maturity_score in code)
Stage 3  KI-Expert:in        Optionen and Machbarkeit (1.1.5, 1.1.6, 1.3.2.3)
Stage 4  Manager:in          Auswirkung, goals and KPIs (1.2.2, 1.2.3); prioritize in code (1.3.3.4)
Stage 5  in parallel on the best AI option
                             IT-Leiter:in Systemkontext and operation (1.3.4.2, 3.1)
                             HCD-Expert:in Mensch-KI (1.3.1.3, 1.3.3.3)
                             Softwareentwickler:in Umsetzung (2.1 to 2.3)
                             Fachexpert:in Praxischeck (input to 1.3.5.1)
Stage 6  Manager:in          Business case with roi_calc, Entscheid (1.3.5.1)
Stage 7  Moderator:in        Synthese (1.2.4, 1.3.3.6)

Why code and not an LLM orchestrator: the order of the method is fixed, and the LLM orchestrator of 24.10.
needed 263 s and computed the business case for the wrong option (agents/README.md). Every task belongs to
exactly one role (team/rollen.py); numbers come only from maturity_score, prioritize and roi_calc.
"""
import json
import logging
import os
import threading
import time
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor, wait
from dataclasses import dataclass, field
from pathlib import Path

from pydantic import BaseModel
from strands import Agent, tool

from models import knowledge_tools, model
from schema import (
    BusinessCase,
    Dimension,
    Fahrplan,
    FahrplanSchritt,
    Kosten,
    PythiaOutput,
    Reifegrad,
    RoadmapEintrag,
    TeamBeitrag,
)
from team.ausgaben import (
    Ausgangslage,
    Entscheid,
    ITLandschaft,
    MenschKI,
    Optionen,
    Praxischeck,
    Priorisierung,
    Problemverstaendnis,
    Reifegradeinschaetzung,
    Synthese,
    Systemkontext,
    Umsetzung,
)
from methodenblatt import GRUPPEN, Methodenblatt, accept_group, load_vorlagen, sheet_task
from team.rollen import rollen, rollenkarte
from tools_stub import DIMENSIONEN, _ontologie, _stufe, kg_query, maturity_score_logic, prioritize_logic, roi_calc_logic

PROMPTS = Path(__file__).resolve().parent.parent / "prompts" / "team"
MODELLNAME = {True: "Claude Haiku 4.5", False: "Claude Sonnet 5"}
EIGENE_SCHRITTE_MODERATION = {"1.1.2", "1.1.3", "1.1.4"}  # the only steps the Moderator:in may skip
METHODENBLATT_PROMPT = Path(__file__).resolve().parent.parent / "prompts" / "methodenblatt.md"
# Readable label per task for the live view in the frontend (which agent is working on what)
AUFGABEN_TITEL = {
    "moderator_ausgangslage": "erfasst die Ausgangslage", "fachexpertin_problem": "klärt das Problem",
    "it_leiterin_landschaft": "prüft die IT-Landschaft", "ki_expertin_reifegrad": "schätzt den Reifegrad ein",
    "ki_expertin_optionen": "findet KI-Optionen", "managerin_prioritaet": "priorisiert die Optionen",
    "it_leiterin_systemkontext": "prüft die Integration", "hcd_expertin_mensch_ki": "gestaltet Mensch und KI",
    "softwareentwicklerin_umsetzung": "skizziert die Umsetzung", "fachexpertin_praxis": "prüft den Alltag",
    "managerin_entscheid": "rechnet den Business Case", "moderator_synthese": "fasst zusammen",
    "methodenblaetter": "füllt die Methodenblätter",
}


class BlattGruppe(BaseModel):
    blaetter: list[Methodenblatt]

# One LLM call: (system prompt, task, output model, tools, fast, max_tokens) -> (structured output or None, tokens)
LLM = Callable[[str, str, type[BaseModel], list, bool, int | None], tuple[BaseModel | None, int]]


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


class RoiProtokoll:
    """roi_calc as a tool that records its last call, so the business case carries the tool's numbers."""

    def __init__(self):
        self.eingaben: dict | None = None
        self.ergebnis: dict | None = None

    def tool(self):
        protokoll = self

        @tool
        def roi_calc(stunden_pro_woche: float, zeitersparnis: float, stundensatz: float,
                     einmalkosten: float, laufende_kosten: float, wochen: int = 46) -> str:
            """Berechnet Ersparnis, Netto-Nutzen, Amortisation und ROI nach 3 Jahren (Pythia-Erweiterung).

            Args:
                stunden_pro_woche: Stunden pro Woche, die der Prozess heute kostet.
                zeitersparnis: Anteil der Zeit, den die KI spart, zwischen 0 und 1.
                stundensatz: Interner Stundensatz in CHF.
                einmalkosten: Einmalige Kosten der Einführung in CHF.
                laufende_kosten: Laufende Kosten pro Jahr in CHF, inklusive KI-Betrieb.
                wochen: Arbeitswochen pro Jahr, Standard 46.
            """
            protokoll.eingaben = {"stunden_pro_woche": stunden_pro_woche, "zeitersparnis": zeitersparnis,
                                  "stundensatz": stundensatz, "einmalkosten": einmalkosten,
                                  "laufende_kosten": laufende_kosten, "wochen": wochen}
            protokoll.ergebnis = roi_calc_logic(stunden_pro_woche, zeitersparnis, stundensatz, einmalkosten,
                                                laufende_kosten, wochen)
            return json.dumps(protokoll.ergebnis)

        return roi_calc


def _json(obj) -> str:
    return json.dumps(obj, ensure_ascii=False,
                      default=lambda o: o.model_dump() if isinstance(o, BaseModel) else str(o))


def _name(text: str) -> str:
    """Option names as the Manager:in may echo them: case and spacing do not count."""
    return " ".join(text.casefold().split())


def _einordnung(reife_gesamt: dict) -> str:
    """Honest first sentence at the extremes, set in code so no model can bury it (Tim, 25.10.)."""
    gesamt = reife_gesamt["gesamt"]
    if gesamt >= 4:
        return (f"Laut Quick-Check ist das KMU bereits auf hohem KI-Niveau (Reifegrad {gesamt:.1f} von 5): "
                "Grundlagen-Aufbau ist nicht nötig, sinnvoll sind nur noch gezielte Optimierung, Skalierung und Monitoring. ")
    if gesamt < 1.5:
        return (f"Laut Quick-Check steht das KMU bei KI ganz am Anfang (Reifegrad {gesamt:.1f} von 5): "
                "Zuerst braucht es Grundlagen bei Daten, Regeln und Kompetenzen, bevor sich grössere KI-Projekte lohnen. ")
    return ""


def _ohne_doppel(texte: list[str]) -> list[str]:
    return list(dict.fromkeys(t.strip() for t in texte if t and t.strip()))


class PythiaTeam:
    def __init__(self, llm: LLM = strands_llm, melden: Callable[[dict], None] | None = None):
        self.llm = llm
        self.melden = melden  # live events for the frontend (stream); never allowed to break a run
        self.blatt_tokens = 0
        self.rollen = rollen()
        self.protokoll = {name: Rollenprotokoll() for name in self.rollen}
        self._lock = threading.Lock()

    # One task of one role ------------------------------------------------------------------------------------
    def aufgabe(self, rolle: str, name: str, task: str, out: type[BaseModel], tools: list | None = None,
                schnell: bool | None = None, pruefen: Callable[[BaseModel], str | None] | None = None) -> BaseModel:
        """Runs one task with the role card plus the task prompt. One retry with a larger token budget when the
        model returns no structured output or `pruefen` rejects it (issue #23: None from assessment, MaxTokens)."""
        r = self.rollen[rolle]
        self._melde(rolle, r.kuerzel, name, "laeuft")
        system = rollenkarte(r) + (PROMPTS / f"{name}.md").read_text(encoding="utf-8").strip()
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
                self._buchen(rolle, name, ergebnis, time.perf_counter() - start, tokens, MODELLNAME[schnell])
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

    def _methodenblaetter(self, profil: str, roadmap: list, beste_json: str, ziele_kpis, bc) -> dict:
        """Hishor's method sheets (#61) for the team, same four groups as the pipeline; a failing group is skipped."""
        self._melde("Pythia", "P", "methodenblaetter", "laeuft")
        vorlagen = load_vorlagen()
        system = METHODENBLATT_PROMPT.read_text(encoding="utf-8").strip()
        liste = "Roadmap (KI-Anwendungsoptionen):\n" + "\n".join(f"- {e.name}" for e in roadmap)
        kontext = {"unternehmen": liste, "prozess": liste,
                   "aufgabe": f"Beste KI-Option:\n{beste_json}\n\nZiele und KPIs:\n{_json(ziele_kpis)}",
                   "run": f"Business Case:\n{_json(bc)}"}

        def gruppe(name: str) -> dict:
            try:
                out, verbraucht = self.llm(system, sheet_task(name, vorlagen, profil, kontext[name]), BlattGruppe,
                                           [], True, None)
                with self._lock:
                    self.blatt_tokens += verbraucht
                return accept_group(name, out.blaetter, vorlagen) if out else {}
            except Exception:  # noqa: BLE001 - sheets never break the main result
                return {}

        # The sheets must not hold the answer back: whatever is ready after the time limit is shown, the rest
        # is dropped (logged). Live run 25.10.: sheets alone took up to 200 s, the whole team 170 s.
        frist = float(os.getenv("PYTHIA_SHEET_LIMIT_S", "75"))
        pool = ThreadPoolExecutor(len(GRUPPEN))
        futures = [pool.submit(gruppe, g) for g in GRUPPEN]
        fertig, offen = wait(futures, timeout=frist)
        pool.shutdown(wait=False, cancel_futures=True)
        if offen:
            logging.warning("Methodenblaetter: %d von %d Gruppen nach %.0f s nicht fertig", len(offen), len(futures), frist)
        blaetter = {sid: b for f in fertig for sid, b in f.result().items()}
        self._melde("Pythia", "P", "methodenblaetter", "fertig")
        return blaetter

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

    # The Fahrplan -------------------------------------------------------------------------------------------
    def run(self, eingabe: str, quickcheck: dict | None = None) -> PythiaOutput:
        start = time.perf_counter()
        kmu = f"Beschreibung des KMU:\n{eingabe}"

        # Stage 1: Moderator:in
        lage: Ausgangslage = self.aufgabe("Moderator:in", "moderator_ausgangslage", kmu, Ausgangslage)
        profil = _json(lage.firmenprofil)

        # Stage 2: Fachexpert:in, IT-Leiter:in, KI-Expert:in in parallel
        with ThreadPoolExecutor(max_workers=3) as pool:
            f_problem = pool.submit(self.aufgabe, "Fachexpert:in", "fachexpertin_problem",
                                    f"{kmu}\n\nFirmenprofil der Moderator:in:\n{profil}", Problemverstaendnis)
            f_it = pool.submit(self.aufgabe, "IT-Leiter:in", "it_leiterin_landschaft",
                               f"{kmu}\n\nFirmenprofil der Moderator:in:\n{profil}", ITLandschaft)
            f_reife = pool.submit(self._reifegrad, profil, quickcheck)
        problem: Problemverstaendnis = f_problem.result()
        it: ITLandschaft = f_it.result()
        reifegrad, reife_gesamt = f_reife.result()
        reife = _json({"dimensionen": reifegrad.model_dump(), **reife_gesamt})

        # Stage 3: KI-Expert:in
        optionen: Optionen = self.aufgabe(
            "KI-Expert:in", "ki_expertin_optionen",
            f"Firmenprofil:\n{profil}\n\nProblemverständnis der Fachexpert:in:\n{_json(problem)}\n\n"
            f"IT-Landschaft der IT-Leiter:in:\n{_json(it)}\n\nReifegrad:\n{reife}",
            Optionen, tools=[kg_query, *knowledge_tools()], pruefen=self._optionen_ok)

        # Stage 4: Manager:in, then prioritize in code
        namen = {_name(o.name): o.name for o in optionen.optionen}
        prio: Priorisierung = self.aufgabe(
            "Manager:in", "managerin_prioritaet",
            f"Firmenprofil:\n{profil}\n\nOptionen der KI-Expert:in:\n{_json(optionen.optionen)}",
            Priorisierung,
            pruefen=lambda p: self._auswirkung_fehlt(namen, p))
        roadmap = self._roadmap(optionen, prio)
        beste = roadmap[0]
        beste_option = next(o for o in optionen.optionen if o.name == beste.name)
        fall = ("Gewählte KI-Option (Rang 1):\n"
                + _json({**beste_option.model_dump(), "quadrant": beste.quadrant, "auswirkung": beste.auswirkung,
                         "machbarkeit_gesamt": beste.machbarkeit}))

        # Stage 5: four checks of the best option in parallel
        with ThreadPoolExecutor(max_workers=4) as pool:
            f_kontext = pool.submit(self.aufgabe, "IT-Leiter:in", "it_leiterin_systemkontext",
                                    f"{fall}\n\nIT-Landschaft:\n{_json(it)}", Systemkontext)
            f_mensch = pool.submit(self.aufgabe, "HCD-Expert:in", "hcd_expertin_mensch_ki",
                                   f"{fall}\n\nFirmenprofil:\n{profil}\n\nProblemverständnis:\n{_json(problem)}",
                                   MenschKI)
            f_umsetzung = pool.submit(self.aufgabe, "Softwareentwickler:in", "softwareentwicklerin_umsetzung",
                                      f"{fall}\n\nIT-Landschaft:\n{_json(it)}\n\nReifegrad:\n{reife}", Umsetzung)
            f_praxis = pool.submit(self.aufgabe, "Fachexpert:in", "fachexpertin_praxis",
                                   f"{fall}\n\n{kmu}\n\nProblemverständnis:\n{_json(problem)}", Praxischeck)
        kontext, mensch, umsetzung, praxis = (f.result() for f in (f_kontext, f_mensch, f_umsetzung, f_praxis))
        pruefungen = {"IT-Leiter:in": kontext, "HCD-Expert:in": mensch, "Softwareentwickler:in": umsetzung,
                      "Fachexpert:in": praxis}

        # Stage 6: Manager:in decides, numbers only from roi_calc
        bc = self._entscheid(profil, fall, prio, pruefungen)

        # Stage 7: Moderator:in, method sheets in parallel (they need only profile, roadmap and business case)
        with ThreadPoolExecutor(max_workers=1) as pool:
            f_blaetter = pool.submit(self._methodenblaetter, profil, roadmap, fall, prio.ziele_kpis, bc)
            synthese: Synthese = self.aufgabe(
                "Moderator:in", "moderator_synthese",
                f"Firmenprofil:\n{profil}\n\nReifegrad:\n{reife}\n\nRoadmap:\n{_json([e.model_dump() for e in roadmap])}"
                f"\n\nBusiness Case:\n{_json(bc)}\n\nBeiträge der Rollen:\n{_json(self._kurzbeitraege())}",
                Synthese)
            methodenblaetter = f_blaetter.result()

        out = PythiaOutput(
            ergebnis=_einordnung(reife_gesamt) + synthese.ergebnis, begruendung=synthese.begruendung, quellen=optionen.quellen,
            confidence=synthese.confidence, reifegrad=reifegrad, roadmap=roadmap, business_case=bc,
            naechste_schritte=synthese.naechste_schritte,
            offene_fragen=_ohne_doppel(synthese.offene_fragen)[:5],
            team=self._team(reife_gesamt, roadmap, bc), fahrplan=self._fahrplan(lage),
            methodenblaetter=methodenblaetter,
            kosten=Kosten(tokens=sum(p.tokens for p in self.protokoll.values()) + self.blatt_tokens,
                          latenz_s=round(time.perf_counter() - start, 1)))
        # Swiss spelling in every field (models sometimes write ß).
        return PythiaOutput.model_validate_json(out.model_dump_json().replace("ß", "ss"))

    # Stages with code around the model ------------------------------------------------------------------------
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

    def _reifegrad(self, profil: str, quickcheck: dict | None) -> tuple[Reifegrad, dict]:
        """Quick-check answers go straight into maturity_score; the KI-Expert:in rates only missing dimensions
        and writes the reasons, so stages are deterministic (issue #23)."""
        qc = {d: v for d, v in (quickcheck or {}).items()
              if d in DIMENSIONEN and isinstance(v, list) and v and all(w in (1, 3, 5) for w in v)}
        task = f"Firmenprofil:\n{profil}"
        if qc:
            task += f"\n\nQuick-Check-Antworten (verbindlich, nicht ändern, nur begründen):\n{_json(qc)}"
        out: Reifegradeinschaetzung = self.aufgabe("KI-Expert:in", "ki_expertin_reifegrad", task,
                                                   Reifegradeinschaetzung, schnell=True)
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

    def _entscheid(self, profil: str, fall: str, prio: Priorisierung, pruefungen: dict) -> BusinessCase:
        roi = RoiProtokoll()
        befunde = {rolle: {"ergebnis": p.ergebnis, "einwaende": p.einwaende,
                           "risiken": getattr(p, "praxisrisiken", None) or getattr(p, "akzeptanzrisiken", None) or []}
                   for rolle, p in pruefungen.items()}
        e: Entscheid = self.aufgabe(
            "Manager:in", "managerin_entscheid",
            f"Firmenprofil:\n{profil}\n\n{fall}\n\nZiele und KPIs:\n{_json(prio.ziele_kpis)}\n\n"
            f"Prüfungen der anderen Rollen:\n{_json(befunde)}", Entscheid, tools=[roi.tool()],
            pruefen=lambda _: None if roi.ergebnis else "roi_calc wurde nicht aufgerufen")
        zahlen = roi.ergebnis
        entscheid = e.entscheid
        if entscheid == "Go" and zahlen["netto_jahr"] <= 0:
            entscheid = "Iterate"
            self.protokoll["Manager:in"].einwaende.append(
                "Go widerspricht dem negativen Netto-Nutzen aus roi_calc, darum Iterate (Regel im Code).")
        self.protokoll["Manager:in"].details["roi_calc"] = {"eingaben": roi.eingaben, "ergebnis": zahlen}
        return BusinessCase(ersparnis_jahr=zahlen["ersparnis_jahr"], amortisation_monate=zahlen["amortisation_monate"],
                            roi_3j=zahlen["roi_3j"], kpis=e.kpis, risiken=e.risiken, mitigation=e.mitigation,
                            entscheid=entscheid)

    # Output for the frontend ----------------------------------------------------------------------------------
    def _kurzbeitraege(self) -> dict:
        return {name: {"ergebnis": " ".join(p.ergebnisse), "einwaende": p.einwaende}
                for name, p in self.protokoll.items() if p.ergebnisse}

    def _team(self, reife: dict, roadmap: list[RoadmapEintrag], bc: BusinessCase) -> list[TeamBeitrag]:
        punkte = self._punkte(reife, roadmap, bc)
        return [TeamBeitrag(rolle=name, kuerzel=r.kuerzel, auftrag=r.auftrag, schritt_ids=list(r.schritt_ids),
                            ergebnis=" ".join(t for t in p.ergebnisse if t), punkte=punkte.get(name, []),
                            einwaende=_ohne_doppel(p.einwaende), offene_fragen=_ohne_doppel(p.offene_fragen),
                            details=p.details, modell=", ".join(dict.fromkeys(p.modelle)),
                            latenz_s=round(p.latenz_s, 1), tokens=p.tokens)
                for name, r in self.rollen.items() for p in [self.protokoll[name]]]

    def _punkte(self, reife: dict, roadmap: list[RoadmapEintrag], bc: BusinessCase) -> dict[str, list[str]]:
        d = {name: p.details for name, p in self.protokoll.items()}
        profil = d["Moderator:in"]["moderator_ausgangslage"]["firmenprofil"]
        problem = d["Fachexpert:in"]["fachexpertin_problem"]
        it, kontext = d["IT-Leiter:in"]["it_leiterin_landschaft"], d["IT-Leiter:in"]["it_leiterin_systemkontext"]
        mensch = d["HCD-Expert:in"]["hcd_expertin_mensch_ki"]
        umsetzung = d["Softwareentwickler:in"]["softwareentwicklerin_umsetzung"]
        return {
            "Moderator:in": [f"{profil['branche']}, {profil['groesse']}", *profil["pain_points"][:2]],
            "Fachexpert:in": [problem["problemstellung"], *d["Fachexpert:in"]["fachexpertin_praxis"]
                              ["fragen_an_mitarbeitende"][:2]],
            "IT-Leiter:in": [f"Systeme: {', '.join(it['systeme'][:4])}", f"Integration: {kontext['integrierbar']}"],
            "KI-Expert:in": [f"Reifegrad {reife['gesamt']} ({reife['stufe']}), Blocker {reife['blocker']}",
                             *[f"{e.name}: Machbarkeit {e.machbarkeit}" for e in roadmap[:3]]],
            "Manager:in": [f"Rang 1: {roadmap[0].name} ({roadmap[0].quadrant})", f"Entscheid: {bc.entscheid}"],
            "HCD-Expert:in": [mensch["muster"], *mensch["aufgaben_mensch"][:2]],
            "Softwareentwickler:in": [umsetzung["umsetzungstyp"], *umsetzung["komponenten"][:3]],
        }

    def _fahrplan(self, lage: Ausgangslage) -> Fahrplan:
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
                status = "workshop"
                grund = ("Nur in der vertieften Variante" if not k["vereinfacht"]
                         else "Braucht die Menschen aus dem KMU im Workshop")
            schritte.append(FahrplanSchritt(schritt_id=sid, titel=k["titel"], rolle=rolle, status=status, grund=grund))
        return Fahrplan(schritte=schritte)


def beraten_im_team(eingabe: str, quickcheck: dict | None = None) -> PythiaOutput:
    return PythiaTeam().run(eingabe, quickcheck)
