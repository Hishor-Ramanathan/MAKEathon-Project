# tools/: Pythia's fixed tools

The four tools the language model must never calculate itself, as AWS Lambdas behind the
AgentCore Gateway `pythia-gateway` (us-east-1). Contracts: [`docs/schnittstellen.md`](../docs/schnittstellen.md).

| Tool | Lambda | Gateway tool name (what the agent sees) |
|---|---|---|
| `maturity_score` | `pythia-maturity-score` | `maturity-score___maturity_score` |
| `prioritize` | `pythia-prioritize` | `prioritize___prioritize` |
| `roi_calc` | `pythia-roi-calc` | `roi-calc___roi_calc` |
| `kg_query` | `pythia-kg-query` | `kg-query___kg_query` |

The gateway prefixes every tool with its target name and `___`.

## Commands (from the repo root)

```bash
pip install -r requirements-dev.txt bedrock-agentcore-starter-toolkit==0.3.14   # once
python -m pytest tools          # tests, no AWS needed
python tools/deploy.py          # create or update the 4 Lambdas, after every code change
python tools/create_gateway.py  # gateway + targets; re-run after a schema change, rewrites .env.gateway
python tools/smoke_gateway.py   # token -> tools/list -> roi_calc through the gateway
```

AWS credentials: Workshop Studio event page → «Get AWS CLI credentials», export in the shell.
They expire; on `ExpiredToken`, fetch new ones.

## Handover to the agents (Tim)

`create_gateway.py` writes `.env.gateway` (git-ignored) with `PYTHIA_GATEWAY_URL`,
`PYTHIA_GATEWAY_CLIENT_ID`, `PYTHIA_GATEWAY_CLIENT_SECRET`, `PYTHIA_GATEWAY_TOKEN_URL` and
`PYTHIA_GATEWAY_SCOPE`. Hand it over in person, never via the repo or the sheet. The agent
fetches a token with the OAuth client-credentials grant and calls the gateway URL as an MCP
server; `smoke_gateway.py` shows the exact calls.

## Observability

CloudWatch Transaction Search is on for the account; gateway calls show up as traces in
CloudWatch → GenAI Observability, and as logs in
`/aws/vendedlogs/bedrock-agentcore/gateway/APPLICATION_LOGS/<gateway id>`.

## kg_query and the ontology

`kg_query` reads `ontology/pythia.json` (Tim, step T7). It is bundled into the Lambda at deploy
time: once the file lands, run `python tools/deploy.py` again. Until then every call answers
`{"error": "Ontologie fehlt ..."}`.

## Why it is built this way

- **Stdlib only:** no Lambda layers, one zip for all four functions.
- **Payload direct or in `body`:** the gateway sends the arguments as the event; console test
  events often wrap them in `body`.
- **Errors as `{"error": ...}`:** the agent reads the message and corrects its call instead of
  seeing a stack trace.
- **`create_gateway.py` retries:** fresh IAM roles and policies take up to a minute to propagate.
