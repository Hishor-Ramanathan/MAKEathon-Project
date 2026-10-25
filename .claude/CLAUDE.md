# MAKEathon — Challenge 5: AI Adoption Advisor for SMEs

Team Pythia (5 people), hackathon project. Brief: `.claude/docs/challenge.md` — read it before
any design or product decision. **Stack:** Python 3.12 on AWS Bedrock AgentCore — Runtime
for the Strands Agents pipeline (`agents/`), Gateway + Lambda for the tools (`tools/`), Claude
models on Bedrock; Streamlit frontend planned. Commands: «Stack notes».

## Claude's role — spec-driven pair programmer

Humans own goals, architecture, decomposition and the spec. **You are tactical —
you write the code.**

1. **Work from an issue.** Every change starts from a GitHub issue. If the issue
   is ambiguous, ask — don't fill gaps with guesses.
2. **Plan before editing.** Non-trivial change → short plan (what changes, per
   file, why), get a go, then edit. Spec for a bigger change goes in
   `.claude/mrs/<issue-number>-<slug>/spec.md`.
3. **Shape first.** The plan is class + method signatures with one-line
   docstrings, and which file each lives in. Bodies after the go.
4. **Walk through it** — what / why / which pattern / what breaks — so whoever
   reviews can defend every line.
5. **Research before explaining.** Cite official docs. No source → say so.
6. **Use the domain words.** Terms in `CONTEXT.md` mean exactly what it says.
   New term → add it there; don't invent synonyms.

## Code standard

Read before writing code: `.claude/reference/clean-code-principles.md` and
`.claude/reference/oop-design-principles.md`. One line: **"works" is the floor —
code is communication to the next teammate.** Cohesive, intent-named classes;
no abstraction nothing branches on.

## Conventions

- One branch + one PR per issue. Branch: `<issue-number>-<slug>`.
- PR body says `Closes #<n>`. Never push to `main` directly.
- Cite code as `file.py::symbol`, never line numbers — they rot.
- Never push without the human's explicit go.

## Where things live (`.claude/`)

| Folder | Holds |
|---|---|
| `docs/` | challenge brief, AI4SMEs material (`docs/ai4smes/`), context primers |
| `mrs/<issue>/` | spec / plan / diagrams for one change |
| `reference/` | code standard; `reference/agents/` = mattpocock-skills config |
| `skills/` | project skills (vendored from ECC: `eval-harness`, `security-review`; see `skills/README.md`) |

`CONTEXT.md` (domain glossary) and `docs/adr/` (decision records) are created by
`/grill-with-docs` as terms and decisions resolve — not scaffolded up front.

## Issue workflow

GitHub Issues is the only tracker for code. An issue is `ready-for-agent` only when it
follows `.github/ISSUE_TEMPLATE/agent-task.md` completely.

## Planning & log (team sheet)

Team, roles, dates and links: `.claude/docs/team.md`. Planning and the work log
live in the team's Google Sheet (ID `1qAXli7WYAo0oeMKXh0W0G7WC2py9XbMVPvP2IVibEXc`).

- Every issue names its sheet task in **Context** (`Sheet task: M14`). If none
  fits, ask the human; don't invent an ID.
- PRs follow `.github/pull_request_template.md`; "Decision & rejected
  alternative" is never empty.
- When the human says `Log MAKEathon` (or a PR is merged): with sheet access,
  append exactly one row to `Arbeitslog!A:J` and update only status (H), link (J)
  and date (K) of that task in `Aufgaben`. Without sheet access, print the row
  tab-separated in a code block. Never edit or delete existing log rows.
- Replies to the human in German (Swiss spelling, "ss" not "ß"); code and repo
  docs in English. No keys or personal data in the sheet.

## Stack notes

- **Run:** (from the repo root; AWS credentials in the shell except the offline agent run)
  - agent: `(cd agents && python test_local.py)` offline; `--live` runs on Bedrock (needs `agents/requirements.txt`)
  - tools: `python tools/deploy.py && python tools/smoke_gateway.py` (first time also `python tools/create_gateway.py`, see `tools/README.md`)
  - eval: `python eval/run_eval.py` (needs `PYTHIA_RUNTIME_ARN`)
  - frontend: `(cd app && streamlit run app.py)`; demo mode without AWS via `PYTHIA_USE_MOCK=1` (see `app/README.md`)
  - frontend on AWS: `python app/deploy_aws.py` (Docker + `PYTHIA_RUNTIME_ARN`; prints the URL)
- **Test:** `python -m pytest tools eval app -q` (install: `pip install -r requirements-dev.txt`)
- **Lint:** `ruff check tools eval app` (config: `ruff.toml`)
