# Architecture (Pythia)

How the parts fit together on AWS (us-east-1) as of `main`. Solid edges run today, dashed
edges are planned. Data shapes: [`schnittstellen.md`](schnittstellen.md).

```mermaid
flowchart LR
    user["SME user"]
    cli["Team: agentcore invoke"]
    evalr["Eval: eval/run_eval.py"]

    subgraph aws["AWS us-east-1"]
        fe["Streamlit frontend (planned)"]

        subgraph runtime["AgentCore Runtime: pythia_agent"]
            pipe["Pipeline: intake, assessment, recommendation, business case, summary"]
            stubs["Local tool stubs: agents/tools_stub.py"]
        end

        models["Bedrock: Haiku 4.5, Sonnet 5"]
        judge["Bedrock: Sonnet 5 baseline, Opus 5 judge"]
        guard["Bedrock Guardrail (planned)"]
        kb["Bedrock Knowledge Base pythia-kb: AI4SMEs PDFs (planned)"]
        ddb["DynamoDB pythia-sessions: Arbeitsstand, one item per artefact"]

        gw["AgentCore Gateway pythia-gateway (MCP, Cognito client credentials)"]
        l1["Lambda pythia-maturity-score"]
        l2["Lambda pythia-prioritize"]
        l3["Lambda pythia-roi-calc"]
        l4["Lambda pythia-kg-query"]

        cw["CloudWatch: Transaction Search, GenAI Observability"]
    end

    onto["Ontology: ontology/pythia.json (32 steps)"]

    user -.-> fe
    fe -.->|"invoke_agent_runtime"| pipe
    cli --> pipe
    evalr -->|"invoke_agent_runtime"| pipe
    evalr --> judge

    pipe --> models
    pipe --> stubs
    stubs -->|"copy in agents/data/"| onto
    pipe -.->|"planned: via Gateway"| gw
    pipe -.->|"retrieve, once KNOWLEDGE_BASE_ID is set"| kb
    models -.-> guard
    pipe -.-> ddb

    gw -->|"maturity-score___maturity_score"| l1
    gw -->|"prioritize___prioritize"| l2
    gw -->|"roi-calc___roi_calc"| l3
    gw -->|"kg-query___kg_query"| l4
    l4 -->|"bundled at deploy"| onto

    pipe --> cw
    gw --> cw
```

The gateway and its four Lambdas are deployed and pass `tools/smoke_gateway.py`, but the agent
does not call them yet: `agents/pythia.py` imports the four tools from `agents/tools_stub.py`,
which computes the same calculations in-process (`kg_query`: `schritt_id` lookup only, no `begriff` search).

## Components

| Component | AWS service | Repo path | Owner | Status |
|---|---|---|---|---|
| Frontend | Streamlit (hosting not decided) | – | Jessey | planned |
| Pythia runtime `pythia_agent` | Bedrock AgentCore Runtime, Direct Code Deploy | [`agents/`](../agents/README.md) | Tim | live |
| Models (Haiku 4.5 fast steps, Sonnet 5 recommendation) | Amazon Bedrock | `agents/models.py` | Tim | live |
| Tool stubs | – (in-process in the runtime) | `agents/tools_stub.py` | Tim | live, what the agent uses today |
| Gateway `pythia-gateway` | Bedrock AgentCore Gateway (MCP) + Cognito client credentials | `tools/create_gateway.py` | Hishor | live, not yet called by the agent |
| Tools `pythia-maturity-score`, `pythia-prioritize`, `pythia-roi-calc`, `pythia-kg-query` | AWS Lambda (Python 3.12) | [`tools/`](../tools/README.md) | Hishor | live |
| Method ontology (32 steps, 1.1.1 to 3.1) | – (JSON bundled into Lambda and agent) | [`ontology/`](../ontology/README.md) | Tim | merged (PR #11) |
| Quick-check, maturity grid, ROI assumptions, test cases | – | `content/`, `eval/testcases.csv` | Mikail | merged |
| Knowledge Base `pythia-kb` (AI4SMEs PDFs) | Bedrock Knowledge Bases | – (`KNOWLEDGE_BASE_ID`) | Jessey | planned |
| Guardrail | Bedrock Guardrails | – (`PYTHIA_GUARDRAIL_ID`, read in `agents/models.py`) | Jack | planned |
| Arbeitsstand `pythia-sessions` (one item per artefact and session) | DynamoDB | [`tools/create_sessions_table.py`](../tools/create_sessions_table.py), `agents/team/arbeitsstand.py` | Hishor | live once `PYTHIA_SESSIONS_TABLE` is set (#58) |
| Observability | CloudWatch Transaction Search, AgentCore Observability | `agents/.bedrock_agentcore.yaml`, `tools/README.md` | Hishor | live |
| Evaluation | AgentCore Runtime + Bedrock Converse (Sonnet 5 baseline, Opus 5 judge) | `eval/run_eval.py` | Mikail, Hishor | live |

## One consultation, step by step

`agents/pythia.py::Pipeline.run` calls the agents in this fixed order; each gets only the
tools it needs. Tool names below are the contract names; through the gateway they become
`<target>___<tool>`, e.g. `roi-calc___roi_calc`.

1. **Intake** (Haiku 4.5): SME profile ("Steckbrief", optional quick-check answers) to a
   company profile. Tools: Knowledge Base `retrieve` once configured, otherwise none.
2. **Assessment** (Haiku 4.5): profile to `reifegrad`, `gesamt`, `blocker`. Tool: `maturity_score`.
3. **Recommendation** (Sonnet 5): profile + maturity to a ranked `roadmap`, one `schritt_id`
   per entry, goals and KPIs, `quellen`. Tools: `prioritize`, `kg_query`, Knowledge Base once configured.
4. **Business case** (Haiku 4.5): the best AI option to `business_case` with Go / No-Go / Iterate.
   Tools: `roi_calc`, Knowledge Base once configured.
5. **Summary** (Haiku 4.5): everything above to `ergebnis`, `begruendung`, `confidence`,
   `naechste_schritte`, `offene_fragen`. No tools.

The runtime assembles the **Pythia-Standard-Output** (`agents/schema.py`) and adds `kosten`
(tokens, latency). Every field: [`schnittstellen.md`](schnittstellen.md).

## Why this shape

- **Deterministic tools outside the LLM:** scores, quadrants and ROI come from deterministic Python (Lambdas unit-tested),
  so the numbers are reproducible and the model only explains them.
- **Method grounding:** every roadmap entry carries a step ID from the ontology, and the
  Knowledge Base (once configured) adds page-level sources, so recommendations trace back to the AI4SMEs method.
- **Measurable:** `eval/run_eval.py` runs the same test SMEs through Pythia and a plain
  Sonnet 5 baseline; Opus 5 grades both.
