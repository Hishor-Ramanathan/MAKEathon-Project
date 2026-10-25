# Architecture (Pythia)

How the parts fit together on AWS (us-east-1) as of `main`. Solid edges run today, dashed
edges are planned. Data shapes: [`schnittstellen.md`](schnittstellen.md).

```mermaid
flowchart LR
    user["SME user (browser)"]
    cli["Team: agentcore invoke"]
    evalr["Eval: eval/run_eval.py"]

    subgraph aws["AWS us-east-1"]
        cf["CloudFront (HTTPS)"]
        fe["Streamlit frontend on EC2 pythia-frontend"]
        fdb["DynamoDB pythia-fragebogen: Methoden-Fragebogen progress"]
        tr["Amazon Transcribe (de-CH): dictation"]

        subgraph runtime["AgentCore Runtime: pythia_agent"]
            team["Pythia-Team: 7 roles, 12 tasks in 7 Stufen"]
            sheets["Methodenblätter: 4 sheet agents"]
            stubs["Tools: agents/tools_stub.py (gateway, local fallback)"]
        end

        models["Bedrock: Sonnet 5, Haiku 4.5"]
        judge["Bedrock: Sonnet 5 baseline, Opus 5 judge"]
        guard["Bedrock Guardrail: user input only"]
        kb["Bedrock Knowledge Base pythia-kb: KI-4-KMU PDFs"]
        ddb["DynamoDB pythia-sessions: Arbeitsstand, one item per artefact"]

        gw["AgentCore Gateway pythia-gateway (MCP, Cognito client credentials)"]
        l1["Lambda pythia-maturity-score"]
        l2["Lambda pythia-prioritize"]
        l3["Lambda pythia-roi-calc"]
        l4["Lambda pythia-kg-query"]

        cw["CloudWatch: Transaction Search, GenAI Observability"]
    end

    onto["Method ontology: ontology/pythia.ttl (OWL) → pythia.json (graph)"]

    user --> cf --> fe
    fe -->|"invoke_agent_runtime, stream: SSE events"| team
    fe --> fdb
    fe --> tr
    cli --> team
    evalr -->|"invoke_agent_runtime"| team
    evalr --> judge

    team --> guard
    team --> models
    team --> stubs
    team --> sheets
    team -->|"kb_search (KI-Expert:in)"| kb
    team -.->|"once PYTHIA_SESSIONS_TABLE is set"| ddb
    stubs -->|"copy in agents/data/"| onto
    stubs -->|"once PYTHIA_GATEWAY_URL is set"| gw

    gw -->|"maturity-score___maturity_score"| l1
    gw -->|"prioritize___prioritize"| l2
    gw -->|"roi-calc___roi_calc"| l3
    gw -->|"kg-query___kg_query"| l4
    l4 -->|"bundled at deploy"| onto

    team --> cw
    gw --> cw
```

The agent calls its four tools over the gateway: `agents/tools_stub.py::_ueber_gateway` gets a Cognito token
and calls the Lambda as soon as `PYTHIA_GATEWAY_URL` is set, and computes the same function locally when the
variable is missing or the call fails (logged, never fatal). The runtime needs `KNOWLEDGE_BASE_ID`,
`PYTHIA_GUARDRAIL_ID`, `PYTHIA_GUARDRAIL_VERSION` and the four `PYTHIA_GATEWAY_*`; without them it still answers,
but silently without Knowledge Base sources, guardrail and gateway (v22 and v23 on 25.10.). Every
`agentcore deploy` passes all of them as `--env`.

## Components

| Component | AWS service | Repo path | Owner | Status |
|---|---|---|---|---|
| Frontend (Quick-Check, Methoden-Fragebogen, chat, results, tabs «Fahrplan & Rollen» and «Bericht», PDF) | EC2 `pythia-frontend` (Docker image in ECR) behind CloudFront | [`app/`](../app/README.md), `app/deploy_aws.py` | Jessey, Hishor (deploy) | live: https://d35tps2niia5l7.cloudfront.net |
| Fragebogen progress `pythia-fragebogen` | DynamoDB | `app/answer_store.py` | Jessey | live |
| Dictation in the chat | Amazon Transcribe Streaming (de-CH) | `app/voice.py` | Tim | live (HTTPS only) |
| Pythia runtime `pythia_agent` | Bedrock AgentCore Runtime, Direct Code Deploy | [`agents/`](../agents/README.md) | Tim | live (v24 with all variables); default `"pipeline": "team"`, old pipeline with `"klassisch"` |
| Pythia-Team (7 roles, 12 tasks) | in the runtime | `agents/team/` | Tim | live |
| Methodenblätter (one result sheet per method step) | in the runtime (4 sheet agents) | `agents/methodenblatt.py`, `content/vorlagen.json`, `app/blatt_view.py` | Hishor | live |
| Models (Sonnet 5, Haiku 4.5 for fast tasks) | Amazon Bedrock | `agents/models.py` | Tim | live |
| Guardrail | Bedrock Guardrails, on the user input only | `agents/models.py::check_input` | Jack, Tim | live |
| Knowledge Base `pythia-kb` (KI-4-KMU PDFs) | Bedrock Knowledge Bases (S3 Vectors, Titan V2) | `agents/kb.py` (`KNOWLEDGE_BASE_ID`) | Jessey | live |
| Arbeitsstand `pythia-sessions` (one item per artefact and session) | DynamoDB | [`tools/create_sessions_table.py`](../tools/create_sessions_table.py), `agents/team/arbeitsstand.py` | Hishor | table live; runtime writes once `PYTHIA_SESSIONS_TABLE` is set (#58) |
| Tools in the agent | – (in-process) | `agents/tools_stub.py` | Tim | live; gateway first, local fallback |
| Gateway `pythia-gateway` | Bedrock AgentCore Gateway (MCP) + Cognito client credentials | `tools/create_gateway.py` | Hishor | live, called by the agent |
| Tools `pythia-maturity-score`, `pythia-prioritize`, `pythia-roi-calc`, `pythia-kg-query` | AWS Lambda (Python 3.12) | [`tools/`](../tools/README.md) | Hishor | live |
| Method ontology (32 steps, roles, data flow) | – (files, bundled into Lambda, agent and app) | [`ontology/`](../ontology/README.md) | Tim | live |
| Quick-check, maturity grid, ROI assumptions, test cases | – | `content/`, `eval/testcases.csv` | Mikail | live |
| Observability | CloudWatch Transaction Search, AgentCore Observability | `agents/.bedrock_agentcore.yaml`, `tools/README.md` | Hishor | live |
| Evaluation | AgentCore Runtime + Bedrock Converse (Sonnet 5 baseline, Opus 5 judge) | `eval/run_eval.py` | Mikail, Hishor, Tim | live |

## One consultation, step by step

`agents/pythia.py::invoke` checks the user input with the guardrail, then
`agents/team/ablauf.py::PythiaTeam.run` runs the tasks in the order of the KI-4-KMU Fahrplan. The order is
fixed in code; each task gets only the artefacts its `braucht` lists in the ontology (#58), and numbers come
only from `maturity_score`, `prioritize` and `roi_calc`.

| Stufe | Role (task) | Method steps | Delivers |
|---|---|---|---|
| 1 | Moderator:in | 1.1.1 to 1.1.4 | Ausgangslage, Portfolio, BMM4AI, Capability Map |
| 2 | Fachexpert:in, IT-Leiter:in, KI-Expert:in in parallel | 1.2.1, 1.3.2.2, 1.3.1.1, output of 1.1.1 | Problem, IT-Landschaft, Reifegrad (`maturity_score` in code) |
| 3 | KI-Expert:in (with `kg_query`, `kb_search`) | 1.1.5, 1.1.6, 1.3.2.3 | Anwendungsoptionen, Bewertung, Make or Buy |
| 4 | Manager:in, then `prioritize` in code | 1.2.2, 1.2.3, 1.3.3.4 | Potenziale, Ziele und KPIs, Roadmap |
| 5 | IT-Leiter:in, HCD-Expert:in, Softwareentwickler:in, Fachexpert:in in parallel on the best option | 1.3.4.2, 3.1, 1.3.1.3, 1.3.3.3, 2.1 to 2.3 | Systemkontext, Mensch-KI, Umsetzung, Praxischeck |
| 6 | Manager:in with `roi_calc` | 1.3.5.1 | Business Case, Go / No-Go / Iterate |
| 7 | Moderator:in, Methodenblätter in parallel | 1.2.4, 1.3.3.6 | Synthese, one sheet per step |

The runtime returns the **Pythia-Standard-Output** (`agents/schema.py`) with `team`, `fahrplan`,
`methodenblaetter` and `kosten` (tokens, latency). With `"stream": true` it sends server-sent events
(start, one per role, ping, ergebnis or fehler) so the frontend shows the team at work. Every field:
[`schnittstellen.md`](schnittstellen.md).

## Ontology and graph

The KI-4-KMU method is **modelled as an ontology** and **used as a graph**:

- `ontology/build.py` builds `pythia.ttl` (OWL/RDF: classes, relations, rules; checked by
  `kompetenzfragen.py` with SPARQL) and `pythia.json`, the same content as plain nodes and edges.
- At runtime nobody reads the RDF. The app, the agents and `kg_query` read `pythia.json`: the Fahrplan as a
  chain (`vorgaenger`, `nachfolger`), the data flow as a directed acyclic graph (task `braucht` / `liefert`
  artefact), roles per step.
- The data of one SME is **not** in the ontology: it lives as JSON artefacts of the Arbeitsstand in
  DynamoDB `pythia-sessions` and in the result (PDF).

Decided against for now: a graph database (Neptune). The method has 32 steps, a file is enough, and the SME
gets its result as a PDF either way. A graph database pays off only for questions across many consultations
(for example typical blockers per industry); that is the outlook, not part of the prototype.

## Why this shape

- **Deterministic tools outside the LLM:** scores, quadrants and ROI come from deterministic Python (unit-tested),
  so the numbers are reproducible and the model only explains them.
- **Method grounding:** every roadmap entry and every Methodenblatt carries a step ID from the ontology, and
  the Knowledge Base adds page-level sources, so recommendations trace back to the KI-4-KMU method.
- **Only what each agent needs:** the ontology's data flow decides each task's context, which keeps prompts
  small and makes the path from input to recommendation traceable.
- **Measurable:** `eval/run_eval.py` runs the same test SMEs through Pythia and a plain Sonnet 5 baseline;
  Opus 5 grades both.
