"""Measure Pythia against a plain Sonnet 5 baseline on the test SMEs; Claude Opus 5 grades both.

    python eval/run_eval.py                      # eval/testcases.csv -> eval/results.csv
    python eval/run_eval.py --runs 3             # consistency: every case three times

Needs PYTHIA_RUNTIME_ARN (Tim's runtime) and AWS credentials in the shell.
The baseline gets the same SME profile and the same questions, but no method, tools or sources:
that difference is exactly what the evaluation measures.
"""
import argparse
import csv
import json
import os
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path

import boto3
from botocore.config import Config

REGION = os.environ.get("AWS_REGION", "us-east-1")
EVAL_DIR = Path(__file__).resolve().parent
RESULT_COLUMNS = ["id", "lauf", "system", "bewertung", "begruendung", "tokens", "latenz_s"]
VERDICTS = ["passt", "teilweise", "falsch"]

BASELINE_SYSTEM_PROMPT = (
    "Du bist KI-Berater für Schweizer KMU. Beurteile für das beschriebene Unternehmen den KI-Reifegrad "
    "(1–5) in den Dimensionen Strategie, Daten, Prozesse, Technologie, Skills und Governance, empfiehl "
    "die wichtigste erste Massnahme und ordne sie als Quick Win, Big Bet, Maybe oder Time Sink ein."
)
JUDGE_TOOL = {"toolSpec": {
    "name": "bewertung",
    "description": "Bewertung einer Beratungsantwort gegen die Erwartung.",
    "inputSchema": {"json": {
        "type": "object",
        "properties": {
            "bewertung": {"type": "string", "enum": VERDICTS},
            "begruendung": {"type": "string", "description": "Ein bis zwei Sätze, warum."},
        },
        "required": ["bewertung", "begruendung"],
    }},
}}


@dataclass(frozen=True)
class TestCase:
    __test__ = False  # a test SME, not a pytest class

    id: str
    steckbrief: str
    erwartete_stufen: str
    erwartete_massnahme: str
    erwarteter_quadrant: str


@dataclass(frozen=True)
class Answer:
    text: str
    tokens: int
    latency_s: float


@dataclass(frozen=True)
class Verdict:
    bewertung: str
    begruendung: str


class Evaluation:
    """Asks Pythia and the baseline the same case, then lets the judge grade each answer."""

    def __init__(self, runtime_arn: str, baseline_model: str, judge_model: str):
        self._runtime_arn = runtime_arn
        self._baseline_model = baseline_model
        self._judge_model = judge_model
        # One Pythia consultation takes about two minutes (Tim, #6).
        self._runtime = boto3.client("bedrock-agentcore", region_name=REGION,
                                     config=Config(read_timeout=600, retries={"max_attempts": 1}))
        self._bedrock = boto3.client("bedrock-runtime", region_name=REGION, config=Config(read_timeout=300))

    def result_row(self, case: TestCase, run: int, system: str) -> dict:
        """A failing call becomes an error row, so one broken case never stops the whole run."""
        row = {"id": case.id, "lauf": run, "system": system}
        try:
            answer = self.ask_pythia(case) if system == "pythia" else self.ask_baseline(case)
            verdict = self.judge(case, answer)
        except Exception as error:  # noqa: BLE001 - recorded in the CSV, not swallowed
            return {**row, "bewertung": "fehler", "begruendung": f"{type(error).__name__}: {error}",
                    "tokens": "", "latenz_s": ""}
        return {**row, "bewertung": verdict.bewertung, "begruendung": verdict.begruendung,
                "tokens": answer.tokens, "latenz_s": answer.latency_s}

    def ask_pythia(self, case: TestCase) -> Answer:
        start = time.perf_counter()
        response = self._runtime.invoke_agent_runtime(
            agentRuntimeArn=self._runtime_arn,
            runtimeSessionId=f"eval-{case.id}-{uuid.uuid4().hex}",  # the runtime wants at least 33 characters
            payload=json.dumps({"prompt": case.steckbrief}).encode(),
        )
        output = json.loads(response["response"].read())
        if "error" in output:
            raise RuntimeError(output["error"])
        kosten = output.pop("kosten", {})
        return Answer(text=json.dumps(output, ensure_ascii=False),
                      tokens=kosten.get("tokens", 0),
                      latency_s=kosten.get("latenz_s") or round(time.perf_counter() - start, 1))

    def ask_baseline(self, case: TestCase) -> Answer:
        response = self._bedrock.converse(
            modelId=self._baseline_model,
            system=[{"text": BASELINE_SYSTEM_PROMPT}],
            messages=[{"role": "user", "content": [{"text": case.steckbrief}]}],
        )
        return Answer(text=response["output"]["message"]["content"][0]["text"],
                      tokens=response["usage"]["totalTokens"],
                      latency_s=round(response["metrics"]["latencyMs"] / 1000, 1))

    def judge(self, case: TestCase, answer: Answer) -> Verdict:
        # A forced tool call returns structured JSON, so there is no free text to parse.
        response = self._bedrock.converse(
            modelId=self._judge_model,
            messages=[{"role": "user", "content": [{"text": judge_prompt(case, answer.text)}]}],
            toolConfig={"tools": [JUDGE_TOOL], "toolChoice": {"tool": {"name": "bewertung"}}},
        )
        tool_use = next(block["toolUse"] for block in response["output"]["message"]["content"] if "toolUse" in block)
        return Verdict(**tool_use["input"])


def judge_prompt(case: TestCase, answer_text: str) -> str:
    return (
        "Du prüfst die Antwort einer KI-Beratung für ein Schweizer KMU gegen eine Erwartung.\n\n"
        f"KMU-Steckbrief:\n{case.steckbrief}\n\n"
        "Erwartung:\n"
        f"- Reifegrad-Stufen: {case.erwartete_stufen}\n"
        f"- Top-Massnahme: {case.erwartete_massnahme}\n"
        f"- Quadrant der Top-Massnahme: {case.erwarteter_quadrant}\n\n"
        f"Antwort:\n{answer_text}\n\n"
        "Bewerte: «passt», wenn Reifegrad, Top-Massnahme und Quadrant im Kern stimmen; «teilweise», wenn "
        "eines davon abweicht; sonst «falsch». Die Form der Antwort zählt nicht, nur der Inhalt."
    )


def load_cases(path: Path) -> list[TestCase]:
    """Accepts comma or semicolon (Swiss Excel exports) and an optional BOM."""
    text = path.read_text(encoding="utf-8-sig")
    dialect = csv.Sniffer().sniff(text.splitlines()[0], delimiters=",;")
    return [TestCase(**{field: row[field].strip() for field in TestCase.__dataclass_fields__})
            for row in csv.DictReader(text.splitlines(), dialect=dialect)]


def write_results(path: Path, rows: list[dict]) -> None:
    with path.open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=RESULT_COLUMNS)
        writer.writeheader()
        writer.writerows(sorted(rows, key=lambda r: (r["id"], r["lauf"], r["system"])))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--cases", type=Path, default=EVAL_DIR / "testcases.csv")
    parser.add_argument("--out", type=Path, default=EVAL_DIR / "results.csv")
    parser.add_argument("--runs", type=int, default=1, help="runs per case, 3 for the consistency metric")
    parser.add_argument("--parallel", type=int, default=5)
    parser.add_argument("--runtime-arn", default=os.environ.get("PYTHIA_RUNTIME_ARN"))
    parser.add_argument("--baseline-model", default=os.environ.get("PYTHIA_MODEL_ID", "us.anthropic.claude-sonnet-5"))
    parser.add_argument("--judge-model", default=os.environ.get("PYTHIA_JUDGE_MODEL_ID", "us.anthropic.claude-opus-5"))
    args = parser.parse_args()
    if not args.runtime_arn:
        parser.error("PYTHIA_RUNTIME_ARN is not set (Tim's runtime ARN), or pass --runtime-arn")

    evaluation = Evaluation(args.runtime_arn, args.baseline_model, args.judge_model)
    jobs = [(case, run, system) for case in load_cases(args.cases)
            for run in range(1, args.runs + 1) for system in ("pythia", "baseline")]
    print(f"{len(jobs)} answers to collect and grade")
    with ThreadPoolExecutor(max_workers=args.parallel) as pool:
        rows = list(pool.map(lambda job: evaluation.result_row(*job), jobs))
    write_results(args.out, rows)
    for system in ("pythia", "baseline"):
        verdicts = [r["bewertung"] for r in rows if r["system"] == system]
        print(system, {v: verdicts.count(v) for v in [*VERDICTS, "fehler"] if verdicts.count(v)})
    print(f"-> {args.out}")


if __name__ == "__main__":
    main()
