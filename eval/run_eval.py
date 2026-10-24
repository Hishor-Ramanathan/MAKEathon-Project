"""Measure Pythia against a plain Sonnet 5 baseline on the test SMEs; Claude Opus 5 grades both.

    python eval/run_eval.py                      # eval/testcases.csv -> eval/results.csv
    python eval/run_eval.py --runs 3             # consistency: every case three times

Needs PYTHIA_RUNTIME_ARN (Tim's runtime) and AWS credentials in the shell.
The baseline gets the same SME profile and the same questions, but no method, tools or sources:
that difference is exactly what the evaluation measures.
"""
import argparse
import csv
import io
import json
import os
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, dataclass
from pathlib import Path

import boto3
from botocore.config import Config

REGION = os.environ.get("AWS_REGION", "us-east-1")
EVAL_DIR = Path(__file__).resolve().parent
RESULT_COLUMNS = ["id", "lauf", "system", "bewertung", "begruendung", "tokens", "latenz_s"]
VERDICTS = ["passt", "teilweise", "falsch"]
CASE_COLUMNS = ["id", "steckbrief", "erwartete_stufen", "erwartete_massnahme", "erwarteter_quadrant"]
QUICKCHECK_COLUMN = "quickcheck_annahme"  # optional: the answers erwartete_stufen was computed from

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
    quickcheck: dict | None = None  # dimension -> answers (1/3/5), sent to both systems


@dataclass(frozen=True)
class Answer:
    text: str
    tokens: int | None  # None when Pythia reports no token count; written as an empty cell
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
        # One Pythia consultation takes about two minutes (Tim, #6); a retry would double that and its tokens.
        self._runtime = boto3.client("bedrock-agentcore", region_name=REGION,
                                     config=Config(read_timeout=600, retries={"total_max_attempts": 1}))
        # Adaptive retries absorb the throttling that --parallel 5 provokes.
        self._bedrock = boto3.client("bedrock-runtime", region_name=REGION, config=Config(
            read_timeout=300, retries={"max_attempts": 5, "mode": "adaptive"}))

    def result_row(self, case: TestCase, run: int, system: str) -> dict:
        """A failing call becomes an error row, so one broken case never stops the whole run.

        If only the judge fails, the answer's tokens and latency are still recorded.
        """
        row = {"id": case.id, "lauf": run, "system": system}
        try:
            answer = self.ask_pythia(case) if system == "pythia" else self.ask_baseline(case)
        except Exception as error:  # noqa: BLE001 - recorded in the CSV, not swallowed
            return {**row, **asdict(error_verdict("answer", error)), "tokens": "", "latenz_s": ""}
        try:
            verdict = self.judge(case, answer)
        except Exception as error:  # noqa: BLE001 - recorded in the CSV, not swallowed
            verdict = error_verdict("judge", error)
        return {**row, **asdict(verdict), "tokens": answer.tokens, "latenz_s": answer.latency_s}

    def ask_pythia(self, case: TestCase) -> Answer:
        start = time.perf_counter()
        response = self._runtime.invoke_agent_runtime(
            agentRuntimeArn=self._runtime_arn,
            runtimeSessionId=f"eval-{case.id}-{uuid.uuid4().hex}",  # the runtime wants at least 33 characters
            payload=json.dumps(pythia_payload(case)).encode(),
        )
        output = json.loads(response["response"].read())
        if "error" in output:
            raise RuntimeError(output["error"])
        kosten = output.pop("kosten", {})
        return Answer(text=json.dumps(output, ensure_ascii=False),
                      tokens=kosten.get("tokens"),
                      latency_s=kosten.get("latenz_s") or round(time.perf_counter() - start, 1))

    def ask_baseline(self, case: TestCase) -> Answer:
        response = self._bedrock.converse(
            modelId=self._baseline_model,
            system=[{"text": BASELINE_SYSTEM_PROMPT}],
            messages=[{"role": "user", "content": [{"text": baseline_prompt(case)}]}],
        )
        # The answer may start with a non-text block (e.g. reasoning), so take every text block.
        texts = [block["text"] for block in response["output"]["message"]["content"] if "text" in block]
        if not texts:
            raise ValueError(f"baseline answered without text (stopReason {response.get('stopReason')!r})")
        return Answer(text="\n".join(texts),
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
        verdict = tool_use["input"]
        if verdict.get("bewertung") not in VERDICTS:
            raise ValueError(f"judge answered {verdict!r}, expected one of {VERDICTS}")
        return Verdict(bewertung=verdict["bewertung"], begruendung=verdict.get("begruendung", ""))


def error_verdict(stage: str, error: Exception) -> Verdict:
    return Verdict("fehler", f"{stage} failed: {type(error).__name__}: {error}")


def pythia_payload(case: TestCase) -> dict:
    """The request agents/pythia.py::invoke accepts; quickcheck only when the case has one."""
    payload = {"prompt": case.steckbrief}
    if case.quickcheck:
        payload["quickcheck"] = case.quickcheck
    return payload


def baseline_prompt(case: TestCase) -> str:
    """The Steckbrief plus the quick-check answers, worded like agents/pythia.py::Pipeline.run."""
    if not case.quickcheck:
        return case.steckbrief
    answers = json.dumps(case.quickcheck, ensure_ascii=False)
    return f"{case.steckbrief}\n\nQuick-Check-Antworten (Werte 1/3/5):\n{answers}"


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
    """Accepts comma or semicolon (Swiss Excel exports), multi-line quoted cells and UTF-8 or cp1252.

    The quickcheck_annahme column is optional, and so is its cell.
    Raises ValueError naming the problem: empty file, missing columns, the line with an empty field
    or with a quick-check that is not a JSON object.
    """
    columns = CASE_COLUMNS
    text = read_spreadsheet_text(path)
    if not text.strip():
        raise ValueError(f"{path}: file is empty, expected a header with {', '.join(columns)}")
    text = text.lstrip("\r\n")
    header = text.splitlines()[0]
    # Count instead of csv.Sniffer: the sniffer guesses doublequote=False on a quote-free header,
    # which splits Excel's escaped "" quotes into the wrong columns.
    delimiter = ";" if header.count(";") > header.count(",") else ","
    reader = csv.DictReader(io.StringIO(text), delimiter=delimiter)
    reader.fieldnames = [name.strip() for name in reader.fieldnames]
    missing = [column for column in columns if column not in reader.fieldnames]
    if missing:
        raise ValueError(f"{path}: missing column(s) {', '.join(missing)}")
    cases = []
    for row in reader:
        values = {column: (row[column] or "").strip() for column in columns}
        if not any(values.values()):  # Excel writes ";;;;" for touched but empty rows
            continue
        empty = [column for column, value in values.items() if not value]
        if empty:
            raise ValueError(f"{path}, line {reader.line_num}: empty field(s) {', '.join(empty)}")
        quickcheck = parse_quickcheck((row.get(QUICKCHECK_COLUMN) or "").strip(), f"{path}, line {reader.line_num}")
        cases.append(TestCase(**values, quickcheck=quickcheck))
    if not cases:
        raise ValueError(f"{path}: no cases below the header")
    return cases


def parse_quickcheck(cell: str, where: str) -> dict | None:
    """An empty cell means the case has no quick-check answers."""
    if not cell:
        return None
    try:
        quickcheck = json.loads(cell)
    except json.JSONDecodeError as error:
        raise ValueError(f"{where}: {QUICKCHECK_COLUMN} is not valid JSON ({error})") from None
    if not isinstance(quickcheck, dict):
        raise ValueError(f"{where}: {QUICKCHECK_COLUMN} must be a JSON object, got {type(quickcheck).__name__}")
    return quickcheck


def read_spreadsheet_text(path: Path) -> str:
    """UTF-8 (BOM ok) first; Swiss Excel's plain "CSV" save is cp1252."""
    raw = path.read_bytes()
    try:
        return raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        return raw.decode("cp1252")


def write_results(path: Path, rows: list[dict]) -> None:
    with path.open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=RESULT_COLUMNS)
        writer.writeheader()
        writer.writerows(sorted(rows, key=lambda r: (case_order(r["id"]), r["lauf"], r["system"])))


def case_order(case_id: str) -> tuple:
    """Numeric ids in numeric order (9 before 10), any other ids after them as text."""
    return (0, int(case_id), "") if case_id.isdecimal() else (1, 0, case_id)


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
