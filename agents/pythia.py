"""Pythia: AgentCore Runtime entrypoint. Default is the Pythia-Team of seven role agents (team/, issue #44);
the earlier pipeline of four specialised agents below stays available with "pipeline": "klassisch".

Pipeline (klassisch):

The order of the KI-4-KMU method is fixed, so the code (not an LLM) orchestrates:
intake -> assessment -> recommendation -> business case -> summary. Each agent has a
narrow task, its own prompt, only the tools it needs and a typed output. This is faster
than an LLM orchestrator and keeps numbers and step IDs consistent.

Request:  {"prompt": "<Steckbrief des KMU>", "session_id": "...", "quickcheck": {optional},
           "pipeline": "team" (default) | "klassisch"}
Response: Pythia standard output (schema.py); the team adds `team` and `fahrplan`

Local:  python pythia.py "Steckbrief ..."
Deploy: agentcore deploy (config in .bedrock_agentcore.yaml)
"""
import json
import logging
import sys
import time

from bedrock_agentcore.runtime import BedrockAgentCoreApp
from pydantic import BaseModel, Field
from strands import Agent

from models import check_input, knowledge_tools, model, prompt
from schema import BusinessCase, Dimension, Kosten, PythiaOutput, Quelle, Reifegrad, RoadmapEintrag
from team.ablauf import PythiaTeam
from tools_stub import DIMENSIONEN, kg_query, maturity_score_logic, prioritize, roi_calc

app = BedrockAgentCoreApp()


class DimAntwort(BaseModel):
    werte: list[int] = Field(description="One or more answers per dimension, each 1, 3 or 5")
    begruendung: str = Field(description="One sentence why")


class AssessmentOut(BaseModel):
    """The LLM only rates; scores, stages and blocker are computed in code (maturity_score_logic)."""
    Strategie: DimAntwort
    Daten: DimAntwort
    Prozesse: DimAntwort
    Technologie: DimAntwort
    Skills: DimAntwort
    Governance: DimAntwort


class RecommendationOut(BaseModel):
    roadmap: list[RoadmapEintrag] = Field(description="Sorted by rang from prioritize; one step ID per entry")
    ziele_kpis: list[str] = Field(description="Balanced Scorecard goals with KPI and target value")
    quellen: list[Quelle] = Field(default_factory=list)


class BusinessCaseOut(BaseModel):
    business_case: BusinessCase
    annahmen: list[str] = Field(description="Every input of roi_calc, marked as assumption")


class SummaryOut(BaseModel):
    ergebnis: str
    begruendung: str
    confidence: float = Field(ge=0, le=1)
    naechste_schritte: list[str]
    offene_fragen: list[str]


def _stufe_gesamt(score: float) -> str:
    return maturity_score_logic({d: [score] for d in DIMENSIONEN})["dimensionen"]["Strategie"]["stufe"]


class Pipeline:
    def __init__(self):
        self.tokens = 0

    def _agent(self, name: str, tools: list, task: str, out: type[BaseModel] | None = None, fast: bool = False):
        """Runs one specialised agent. One retry with a larger token budget if the model stops
        early or returns no structured output (issue #23: None from assessment, MaxTokens in summary)."""
        fehler = None
        for versuch, max_tokens in enumerate((None, 16000)):
            agent = Agent(model=model(fast, max_tokens), system_prompt=prompt(name), tools=tools,
                          callback_handler=None)
            try:
                result = agent(task, structured_output_model=out) if out else agent(task)
            except Exception as e:  # noqa: BLE001 - retried once, then re-raised
                fehler = e
                continue
            finally:
                self.tokens += int(agent.event_loop_metrics.accumulated_usage.get("totalTokens", 0))
            if not out:
                return str(result)
            if result.structured_output is not None:
                return result.structured_output
            fehler = RuntimeError(f"Agent {name} lieferte kein strukturiertes Ergebnis")
        raise fehler

    def _assessment(self, profil: str, quickcheck: dict | None) -> tuple[Reifegrad, dict]:
        """Quick-check answers go straight into maturity_score (code). The LLM rates only missing
        dimensions and writes the reasons, so stages are deterministic (issue #23)."""
        # Client input: a dimension with anything but a list of 1/3/5 is rated by the LLM instead.
        qc = {d: v for d, v in (quickcheck or {}).items()
              if d in DIMENSIONEN and isinstance(v, list) and v and all(w in (1, 3, 5) for w in v)}
        task = f"Firmenprofil:\n{profil}"
        if qc:
            task += ("\n\nQuick-Check-Antworten (verbindlich, nicht ändern, nur begründen):\n"
                     + json.dumps(qc, ensure_ascii=False))
        out: AssessmentOut = self._agent("assessment", [], task, AssessmentOut, fast=True)
        antworten = {d: qc.get(d) or [w for w in getattr(out, d).werte if w in (1, 3, 5)] or [1]
                     for d in DIMENSIONEN}
        score = maturity_score_logic(antworten)
        reifegrad = Reifegrad(**{d: Dimension(score=score["dimensionen"][d]["score"],
                                              stufe=score["dimensionen"][d]["stufe"],
                                              begruendung=getattr(out, d).begruendung)
                                 for d in DIMENSIONEN})
        return reifegrad, {"gesamt": score["gesamt"], "stufe": _stufe_gesamt(score["gesamt"]),
                           # A dimension at 4 or more blocks nothing (all 5: no "Governance blocker").
                           "blocker": score["blocker"] if score["dimensionen"][score["blocker"]]["score"] < 4
                           else "keiner"}

    def run(self, eingabe: str, quickcheck: dict | None = None) -> PythiaOutput:
        start = time.perf_counter()
        profil = self._agent("intake", [], eingabe, fast=True)
        reifegrad, gesamt = self._assessment(profil, quickcheck)
        reife = json.dumps({"dimensionen": reifegrad.model_dump(), **gesamt}, ensure_ascii=False)
        rec: RecommendationOut = self._agent("recommendation", [prioritize, kg_query, *knowledge_tools()],
                                             f"Firmenprofil:\n{profil}\n\nReifegrad:\n{reife}", RecommendationOut)
        # Preparatory measures (KI-Richtlinie, Datenablage) run alongside, never on rank 1 (issue #23).
        ki_optionen = [o for o in rec.roadmap if o.umsetzungstyp.strip().lower() != "massnahme"]
        massnahmen = [o for o in rec.roadmap if o.umsetzungstyp.strip().lower() == "massnahme"]
        rec.roadmap = ki_optionen + massnahmen
        beste = rec.roadmap[0]
        bc: BusinessCaseOut = self._agent(
            "business_case", [roi_calc],
            f"Firmenprofil:\n{profil}\n\nBeste KI-Option:\n{beste.model_dump_json()}\n\nZiele und KPIs:\n{rec.ziele_kpis}",
            BusinessCaseOut, fast=True)
        summary: SummaryOut = self._agent(
            "summary", [],
            f"Firmenprofil:\n{profil}\n\nReifegrad:\n{reife}\n\nRoadmap:\n{rec.model_dump_json()}\n\n"
            f"Business Case:\n{bc.model_dump_json()}", SummaryOut, fast=True)

        out = PythiaOutput(
            ergebnis=summary.ergebnis, begruendung=summary.begruendung, quellen=rec.quellen,
            confidence=summary.confidence, reifegrad=reifegrad, roadmap=rec.roadmap,
            business_case=bc.business_case, naechste_schritte=summary.naechste_schritte,
            offene_fragen=summary.offene_fragen,
            kosten=Kosten(tokens=self.tokens, latenz_s=round(time.perf_counter() - start, 1)))
        # Swiss spelling in every field (models sometimes write ß).
        return PythiaOutput.model_validate_json(out.model_dump_json().replace("ß", "ss"))


def beraten(eingabe: str, quickcheck: dict | None = None, pipeline: str = "team") -> PythiaOutput:
    if pipeline == "klassisch":
        return Pipeline().run(eingabe, quickcheck)
    return PythiaTeam().run(eingabe, quickcheck)


@app.entrypoint
def invoke(payload: dict) -> dict:
    eingabe = (payload.get("prompt") or "").strip()
    if not eingabe:
        return {"error": "Feld 'prompt' fehlt oder ist leer."}
    try:
        sperre = check_input(eingabe)
        if sperre:
            return {"error": f"Guardrail: {sperre}"}
        return beraten(eingabe, payload.get("quickcheck"), payload.get("pipeline") or "team").model_dump()
    except Exception as e:  # noqa: BLE001 - the app shows the message instead of a bare HTTP 500
        logging.exception("Pythia-Lauf fehlgeschlagen")
        return {"error": f"Pythia konnte die Anfrage nicht abschliessen ({type(e).__name__}: {e})"}


if __name__ == "__main__":
    if len(sys.argv) > 1:
        print(beraten(" ".join(sys.argv[1:])).model_dump_json(indent=2))
    else:
        app.run()
