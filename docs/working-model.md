# How the team worked (MAKEathon, 24–25 Oct 2026)

Hackathon project for **Challenge 5 — AI Adoption Advisor for SMEs**
([brief](../.claude/docs/challenge.md)). Team Pythia, 5 people. Humans decide *what* and *why*;
Claude Code writes most of the code from GitHub issues.

> Pythia is an AI adoption advisor on AWS Bedrock AgentCore, built at the MAKEathon
> (Sat 24 – Sun 25 Oct 2026). How the parts fit: [`docs/architecture.md`](architecture.md).

## 0. Team, planning and links

| | |
|---|---|
| Team, roles, dates | [`.claude/docs/team.md`](../.claude/docs/team.md) |
| Planning sheet (tasks `M00`…, work log, meetings, prompts) | [MAKEathon HS26 · Team Pythia · Projektplanung & Log](https://docs.google.com/spreadsheets/d/1qAXli7WYAo0oeMKXh0W0G7WC2py9XbMVPvP2IVibEXc/edit) |
| Drive (docs, slides, poster, videos) | [Projektarbeit, folders 01–13](https://drive.google.com/drive/folders/1RQdct6yGTj0DGN9it8d4esz96z7cIVkz) |

Code tasks are GitHub issues **and** carry their sheet task ID (`Sheet task: M14`).
Orga, pitch and poster tasks live only in the sheet. After a merged PR, log one
line in the sheet (tell Claude `Log MAKEathon`; prompts in the tab «Anleitung»).

## 1. Set up your machine (once)

1. Install [Claude Code](https://code.claude.com/docs/en/setup) and sign in.
2. Clone and open the repo:
   ```bash
   gh repo clone Hishor-Ramanathan/MAKEathon-Project
   cd MAKEathon-Project
   claude
   ```
3. **Trust the folder** when asked. That unlocks the team plugins declared in
   [`.claude/settings.json`](../.claude/settings.json) — accept the install prompts:

   | Plugin | Gives us |
   |---|---|
   | superpowers | process skills: brainstorming, plans, TDD, debugging, code review |
   | mattpocock-skills | `/grill-with-docs`, `/prototype`, `/tdd`, `/domain-modeling` — the planning backbone |
   | context7 | current library docs, so the agent doesn't code against 2023 APIs |
   | playwright | agent can click through the frontend and read console errors |

4. Check with `/plugin` — all four enabled.

## 2. How we work

```
grill → glossary + decisions → spec → GitHub issues → agent implements → PR review → merge
```

| Step | Who | Tool | Output |
|---|---|---|---|
| **Grill** | whole team, one screen | `/grill-with-docs` on the brief | `CONTEXT.md` (glossary) + `docs/adr/` (decisions) |
| **Look & feel** | frontend owner | `/prototype` | throwaway mockup to react to |
| **Spec** | whoever drove the grill | ask Claude: "write the spec" | `.claude/mrs/<n>-<slug>/spec.md` |
| **Issues** | team | [Agent task template](../.github/ISSUE_TEMPLATE/agent-task.md) | GitHub issues, each `ready-for-agent` |
| **Build** | Claude, one issue per branch | "implement #12" | branch `12-<slug>` + PR `Closes #12` |
| **Review** | a human who didn't write the issue | GitHub PR | merge to `main` |

Rules that keep five people + agents from colliding:

- **Data shapes first.** The first issue defines the shared formats every part
  uses. Once merged, everyone builds in parallel against them.
- **One issue = one branch = one PR.** Never push to `main`.
- **Issues are vertical slices.** "User answers 3 questions, sees a score" —
  not "build the database layer".
- **Agree words once.** `CONTEXT.md` is the glossary. If two people use different
  words for the same thing, fix the glossary, not the code.

## 3. Repo map

| Path | What |
|---|---|
| [`.claude/CLAUDE.md`](../.claude/CLAUDE.md) | instructions every agent session loads |
| [`.claude/docs/challenge.md`](../.claude/docs/challenge.md) | the brief, verbatim |
| `.claude/docs/ai4smes/` | AI4SMEs method material (added at the hackathon) |
| `.claude/mrs/` | one folder per bigger change: spec, plan, diagrams |
| [`.claude/reference/`](../.claude/reference/) | code standard + agent skill config |
| [`.claude/skills/`](../.claude/skills/) | project skills shared via git (`eval-harness`, `security-review` from ECC) |
| [`.github/ISSUE_TEMPLATE/`](../.github/ISSUE_TEMPLATE/) | the agent-ready issue format |
| [`agents/`](../agents/README.md) | Pythia runtime `pythia_agent`: pipeline of five agents, prompts, output schema (Tim) |
| [`tools/`](../tools/README.md) | the four tool Lambdas and the gateway `pythia-gateway` (Hishor) |
| [`ontology/`](../ontology/README.md) | AI4SMEs method as an ontology, source of `kg_query` (Tim) |
| [`content/`](../content/) | quick-check questions, maturity grid, ROI assumptions (Mikail) |
| [`eval/`](../eval/run_eval.py) | Pythia vs. Sonnet 5 baseline on the test SMEs, Opus 5 as judge |
| [`docs/`]() | [architecture](architecture.md) and [data contracts](schnittstellen.md) |

## 4. Run Pythia

Python 3.12 locally (Lambdas 3.12, AgentCore runtime 3.11), AWS credentials from Workshop Studio exported in the shell (they expire).
Env vars: copy [`.env.example`](../.env.example) (root: gateway, runtime, eval) and
[`agents/.env.example`](../agents/.env.example) (models, Knowledge Base, Guardrail) to `.env` and export the values in your shell
(nothing loads `.env` automatically); never commit them. All commands: «Stack notes» in [`.claude/CLAUDE.md`](../.claude/CLAUDE.md).

| Part | Setup and commands | Quick start (repo root) |
|---|---|---|
| Agents | [`agents/README.md`](../agents/README.md) | `pip install -r agents/requirements.txt`, then `(cd agents && python test_local.py)` |
| Tools + gateway | [`tools/README.md`](../tools/README.md) | `pip install -r requirements-dev.txt`, then `python tools/deploy.py && python tools/smoke_gateway.py` (needs `.env.gateway` from `python tools/create_gateway.py` or handed over) |
| Ontology | [`ontology/README.md`](../ontology/README.md) | `pip install rdflib`, then `(cd ontology && python build.py)` |
| Eval | [`eval/run_eval.py`](../eval/run_eval.py) (docstring) | `python eval/run_eval.py`, needs `PYTHIA_RUNTIME_ARN` |
| Tests, lint | [`requirements-dev.txt`](../requirements-dev.txt), [`ruff.toml`](../ruff.toml) | `python -m pytest tools eval -q`, `ruff check tools eval` |

Gateway credentials land in `.env.gateway` (git-ignored) and are handed over in person.

## 5. Before the hackathon starts

- [ ] All 5: section 1 done, `/plugin` shows four plugins (sheet task M21)
- [ ] Run `/setup-matt-pocock-skills` once (answers in [`.claude/reference/agents/README.md`](../.claude/reference/agents/README.md))
- [x] Decide the stack → fill "Stack notes" in `.claude/CLAUDE.md` (M22; proposal in the sheet: AWS Bedrock AgentCore + Streamlit)
- [ ] LLM API key: who pays, where it's stored (`.env`, never committed) (M23)
- [ ] Everyone saved the `Log MAKEathon` prompt from the sheet tab «Anleitung» in Claude
