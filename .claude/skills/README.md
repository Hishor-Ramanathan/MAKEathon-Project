# Project skills

Skills in this folder are loaded by every Claude Code session in this repo
(project skills), next to the four plugins declared in `.claude/settings.json`.
They are shared via git, so one PR updates the whole team.

## Vendored from ECC

| Skill | What it is for here |
|---|---|
| `eval-harness` | Define evals *before* building: capability and regression cases, code / model / human graders, `pass@k` and `pass^k`. We apply it to the advisor's output (Challenge 5 demands explainable, traceable, consistent assessments), e.g. fixed SME personas that must always land in the same maturity stage. |
| `security-review` | Checklist for secrets, input validation and sensitive data. Relevant because we use an LLM API key (`.env`, never committed) and process company documents uploaded by SMEs. |

- Source: https://github.com/affaan-m/ECC (`.agents/skills/<name>/SKILL.md`)
- Pinned commit: `76aaa77df6adc5b889e689007bf99b9a4f74af34` (2026-10-15, ECC v2.2.3)
- License: MIT, Copyright (c) 2026 Affaan Mustafa. The upstream license text is
  at https://github.com/affaan-m/ECC/blob/main/LICENSE
- Copied **verbatim**; the upstream `agents/openai.yaml` (Codex metadata) is not included.
  If you adapt a skill, say so here and keep the pinned commit as the baseline.
- Not vendored on purpose: ECC hooks, rules, scripts, MCP config and the ECC plugin.

## Notes on use

- `eval-harness` is written for Claude Code coding sessions. Its concepts carry over
  to our product (graders, `pass^k` for consistency), but the shell examples
  (`npm test` etc.) are placeholders until the stack is decided.
- `security-review` examples are TypeScript-flavoured; the rules (no hardcoded
  secrets, validate input, minimise data exposure) hold for any stack.

## Adding a skill

One issue, one branch, one PR as usual. Put it in `.claude/skills/<name>/SKILL.md`,
add a row above, and name the source and commit if it is vendored. Prefer skills
that fill a gap our plugins do not cover (superpowers, mattpocock-skills, context7,
playwright already cover planning, TDD, verification, docs lookup and browser tests).
