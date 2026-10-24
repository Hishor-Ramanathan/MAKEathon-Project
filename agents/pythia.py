"""Pythia: pipeline of four specialised agents and AgentCore Runtime entrypoint.

The order of the KI-4-KMU method is fixed, so the code (not an LLM) orchestrates:
intake -> assessment -> recommendation -> business case -> summary. Each agent has a
narrow task, its own prompt, only the tools it needs and a typed output. This is faster
than an LLM orchestrator and keeps numbers and step IDs consistent.

Request:  {"prompt": "<Steckbrief des KMU>", "session_id": "...", "quickcheck": {optional}}
Response: Pythia standard output v2 (schema.py)

Local:  python pythia.py "Steckbrief ..."
Deploy: agentcore deploy (config in .bedrock_agentcore.yaml)
"""
import json
import sys
import time

from bedrock_agentcore.runtime import BedrockAgentCoreApp
from pydantic import BaseModel, Field
from strands import Agent

from models import knowledge_tools, model, prompt
from schema import BusinessCase, Kosten, PythiaOutput, Quelle, Reifegrad, RoadmapEintrag
from tools_stub import kg_query, maturity_score, prioritize, roi_calc

app = BedrockAgentCoreApp()


class AssessmentOut(BaseModel):
    reifegrad: Reifegrad
    gesamt: float
    blocker: str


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


class Pipeline:
    def __init__(self):
        self.tokens = 0

    def _agent(self, name: str, tools: list, task: str, out: type[BaseModel] | None = None, fast: bool = False):
        agent = Agent(model=model(fast), system_prompt=prompt(name), tools=tools, callback_handler=None)
        result = agent(task, structured_output_model=out) if out else agent(task)
        self.tokens += int(agent.event_loop_metrics.accumulated_usage.get("totalTokens", 0))
        return result.structured_output if out else str(result)

    def run(self, eingabe: str, quickcheck: dict | None = None) -> PythiaOutput:
        start = time.perf_counter()
        if quickcheck:
            eingabe += "\n\nQuick-Check-Antworten (Werte 1/3/5):\n" + json.dumps(quickcheck, ensure_ascii=False)

        profil = self._agent("intake", knowledge_tools(), eingabe, fast=True)
        assess: AssessmentOut = self._agent("assessment", [maturity_score],
                                            f"Firmenprofil:\n{profil}", AssessmentOut, fast=True)
        reife = assess.model_dump_json()
        rec: RecommendationOut = self._agent("recommendation", [prioritize, kg_query, *knowledge_tools()],
                                             f"Firmenprofil:\n{profil}\n\nReifegrad:\n{reife}", RecommendationOut)
        ki_optionen = [o for o in rec.roadmap if o.umsetzungstyp.lower() != "massnahme"] or rec.roadmap
        beste = ki_optionen[0]
        bc: BusinessCaseOut = self._agent(
            "business_case", [roi_calc, *knowledge_tools()],
            f"Firmenprofil:\n{profil}\n\nBeste KI-Option:\n{beste.model_dump_json()}\n\nZiele und KPIs:\n{rec.ziele_kpis}",
            BusinessCaseOut, fast=True)
        summary: SummaryOut = self._agent(
            "summary", [],
            f"Firmenprofil:\n{profil}\n\nReifegrad:\n{reife}\n\nRoadmap:\n{rec.model_dump_json()}\n\n"
            f"Business Case:\n{bc.model_dump_json()}", SummaryOut, fast=True)

        return PythiaOutput(
            ergebnis=summary.ergebnis, begruendung=summary.begruendung, quellen=rec.quellen,
            confidence=summary.confidence, reifegrad=assess.reifegrad, roadmap=rec.roadmap,
            business_case=bc.business_case, naechste_schritte=summary.naechste_schritte,
            offene_fragen=summary.offene_fragen,
            kosten=Kosten(tokens=self.tokens, latenz_s=round(time.perf_counter() - start, 1)))


def beraten(eingabe: str, quickcheck: dict | None = None) -> PythiaOutput:
    return Pipeline().run(eingabe, quickcheck)


@app.entrypoint
def invoke(payload: dict) -> dict:
    eingabe = (payload.get("prompt") or "").strip()
    if not eingabe:
        return {"error": "Feld 'prompt' fehlt oder ist leer."}
    return beraten(eingabe, payload.get("quickcheck")).model_dump()


if __name__ == "__main__":
    if len(sys.argv) > 1:
        print(beraten(" ".join(sys.argv[1:])).model_dump_json(indent=2))
    else:
        app.run()
