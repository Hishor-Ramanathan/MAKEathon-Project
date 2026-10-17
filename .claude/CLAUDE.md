# MAKEathon — Challenge 5: AI Adoption Advisor for SMEs

Team of 4, hackathon project. Brief: `.claude/docs/challenge.md` — read it before
any design or product decision. **Stack: not decided yet** — update this file the
moment it is.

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

GitHub Issues is the only tracker. An issue is `ready-for-agent` only when it
follows `.github/ISSUE_TEMPLATE/agent-task.md` completely.

## Stack notes

- **Run:** `<TBD>`
- **Test:** `<TBD>`
- **Lint:** `<TBD>`
