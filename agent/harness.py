"""Pythia agent harness (MAKEathon M10 / M3 "Agent").

Swappable system prompt + one deterministic tool + fixed output format.
Locally this runs as a Strands agent; at the event the same agent runs in the
AgentCore Runtime (model via Bedrock).

Usage:
  python harness.py --check                         # no model: tool + schema tests
  python harness.py --prompt kmu_advisor "Schreinerei, 25 MA, Offerten in Excel ..."
  python harness.py --prompt eniwa "Text einer ElCom-Mitteilung ..."

Model selection like strands_starter.py:
  STRANDS_PROVIDER=bedrock (default, workshop account us-east-1, Claude Sonnet 5) or litellm (LITELLM_API_BASE, LITELLM_API_KEY)
"""
import argparse
import json
import os
import sys
import time
from pathlib import Path

from strands import Agent, tool

from pythia_output import Kosten, PythiaAntwort, PythiaOutput

PROMPT_DIR = Path(__file__).parent / "prompts"


def build_model():
    provider = os.getenv("STRANDS_PROVIDER", "bedrock").lower()
    if provider == "litellm":
        from strands.models.litellm import LiteLLMModel
        return LiteLLMModel(
            client_args={"api_base": os.environ["LITELLM_API_BASE"],
                         "api_key": os.environ["LITELLM_API_KEY"]},
            model_id=os.getenv("STRANDS_MODEL_ID", "openai/gpt-4o-mini"),
            params={"temperature": 0.2},
        )
    from strands.models.bedrock import BedrockModel
    # Newer models (Claude Sonnet 5, GPT-5.x) reject `temperature`; set STRANDS_TEMPERATURE only for older ones.
    extra = {"temperature": float(os.environ["STRANDS_TEMPERATURE"])} if os.getenv("STRANDS_TEMPERATURE") else {}
    return BedrockModel(
        model_id=os.getenv("STRANDS_MODEL_ID", "us.anthropic.claude-sonnet-5"),
        region_name=os.getenv("AWS_REGION", os.getenv("AWS_DEFAULT_REGION", "us-east-1")),
        **extra,
    )


def roi(stunden_pro_woche: float, zeitersparnis: float, stundensatz: float,
        einmalkosten: float, laufende_kosten: float, wochen_pro_jahr: int = 46) -> dict:
    """Same formula as the ROI calculator in sheet tab "Übung 17.10."."""
    ersparnis = stunden_pro_woche * zeitersparnis * stundensatz * wochen_pro_jahr
    netto = ersparnis - laufende_kosten
    amortisation = einmalkosten / netto * 12 if netto > 0 else None
    roi_3j = (3 * netto - einmalkosten) / einmalkosten if einmalkosten else None
    return {"ersparnis_pro_jahr_chf": round(ersparnis),
            "netto_nutzen_pro_jahr_chf": round(netto),
            "amortisation_monate": None if amortisation is None else round(amortisation, 1),
            "roi_3_jahre_prozent": None if roi_3j is None else round(roi_3j * 100)}


@tool
def roi_rechner(stunden_pro_woche: float, zeitersparnis: float, stundensatz: float,
                einmalkosten: float, laufende_kosten: float) -> str:
    """Berechnet Ersparnis, Netto-Nutzen, Amortisation und ROI nach 3 Jahren fuer eine KI-Massnahme.

    Args:
        stunden_pro_woche: Stunden pro Woche, die heute fuer den Prozess anfallen.
        zeitersparnis: Erwartete Zeitersparnis durch KI als Anteil 0 bis 1 (z. B. 0.4).
        stundensatz: Interner Stundensatz in CHF.
        einmalkosten: Einmalige Einfuehrungskosten in CHF.
        laufende_kosten: Laufende Kosten pro Jahr inklusive KI-Betrieb in CHF.
    """
    return json.dumps(roi(stunden_pro_woche, zeitersparnis, stundensatz,
                          einmalkosten, laufende_kosten))


def load_prompt(name: str) -> str:
    return (PROMPT_DIR / f"{name}.md").read_text(encoding="utf-8").strip()


def run(prompt_name: str, eingabe: str) -> PythiaOutput:
    agent = Agent(model=build_model(), system_prompt=load_prompt(prompt_name),
                  tools=[roi_rechner], callback_handler=None)
    start = time.perf_counter()
    # Normal agent loop (tool calls allowed) with schema enforcement and automatic retry on invalid output.
    result = agent(eingabe, structured_output_model=PythiaAntwort)
    antwort = result.structured_output
    latenz = time.perf_counter() - start
    usage = agent.event_loop_metrics.accumulated_usage
    tokens = int(usage.get("totalTokens", 0))
    return PythiaOutput(**antwort.model_dump(), kosten=Kosten(tokens=tokens, latenz_s=round(latenz, 1)))


def check() -> int:
    """Offline checks without a model. Returns number of failures."""
    fails = 0
    r = roi(20, 0.4, 80, 15000, 3000)
    expected = {"ersparnis_pro_jahr_chf": 29440, "netto_nutzen_pro_jahr_chf": 26440,
                "amortisation_monate": 6.8, "roi_3_jahre_prozent": 429}
    ok = r == expected
    fails += not ok
    print("ROI wie im Sheet (29'440 / 26'440 / 6.8 Mte / 429 %):", "ok" if ok else f"FEHLER {r}")

    beispiel = {
        "ergebnis": "KI-Reifegrad 2 von 5: Daten vorhanden, aber nicht strukturiert",
        "begruendung": "Auftraege kommen per Mail, das ERP hat 10 Jahre Daten, es gibt keine KI-Strategie.",
        "quellen": [{"titel": "Eingabe des KMU", "fundstelle": "Steckbrief"}],
        "confidence": {"wert": 0.62, "grund": "Angaben zur Datenqualitaet fehlen"},
        "betroffen": "Auftragsbearbeitung",
        "naechste_schritte": [{"aktion": "Auftragseingang automatisieren", "prioritaet": "hoch", "frist": "offen"}],
        "kosten": {"tokens": 4210, "latenz_s": 6.3},
    }
    try:
        PythiaOutput.model_validate(beispiel)
        print("Beispiel-Output aus dem Sheet passt ins Schema: ok")
    except Exception as e:  # noqa: BLE001
        fails += 1
        print("Schema-FEHLER:", e)

    kaputt = dict(beispiel, confidence={"wert": 1.7, "grund": "x"})
    try:
        PythiaOutput.model_validate(kaputt)
        fails += 1
        print("Schema lehnt confidence 1.7 NICHT ab: FEHLER")
    except Exception:  # noqa: BLE001
        print("Schema lehnt confidence ausserhalb 0..1 ab: ok")

    for name in ("kmu_advisor", "eniwa"):
        ok = len(load_prompt(name)) > 50
        fails += not ok
        print(f"Prompt {name} geladen:", "ok" if ok else "FEHLER")

    agent = Agent(tools=[roi_rechner], callback_handler=None)
    ok = agent.tool_names == ["roi_rechner"]
    fails += not ok
    print("Agent mit Tool roi_rechner aufgebaut:", "ok" if ok else "FEHLER")
    return fails


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--check", action="store_true")
    p.add_argument("--prompt", default="kmu_advisor")
    p.add_argument("eingabe", nargs="*")
    a = p.parse_args()
    if a.check:
        sys.exit(1 if check() else 0)
    eingabe = " ".join(a.eingabe) or ("Schreinerei, 25 Mitarbeitende. Offerten werden manuell in Excel "
                                     "erstellt, Kunden schicken Fotos und Masse per WhatsApp. Kein ERP.")
    print(run(a.prompt, eingabe).model_dump_json(indent=2))


if __name__ == "__main__":
    main()
