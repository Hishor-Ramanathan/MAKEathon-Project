"""AgentCore Runtime entrypoint for the Pythia agent.

Wraps harness.run() so the same agent runs locally and in the AgentCore Runtime.
Request payload:  {"prompt": "<Steckbrief des KMU>", "prompt_name": "kmu_advisor"}
Response:         Pythia standard output (see pythia_output.py)
"""
from bedrock_agentcore.runtime import BedrockAgentCoreApp

from harness import run

app = BedrockAgentCoreApp()


@app.entrypoint
def invoke(payload: dict) -> dict:
    eingabe = payload.get("prompt", "").strip()
    if not eingabe:
        return {"error": "Feld 'prompt' fehlt oder ist leer."}
    return run(payload.get("prompt_name", "kmu_advisor"), eingabe).model_dump()


if __name__ == "__main__":
    app.run()
