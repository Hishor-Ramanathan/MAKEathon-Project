# Agent configs — how mattpocock-skills is wired to this project

The `mattpocock-skills` plugin ships ~35 skills that are **deliberately generic**.
Three config files tell them what *this* project does. Without them the skills
guess: they'll invent labels you don't use and file issues where you don't want
them.

Generate them once per project:

```
/setup-matt-pocock-skills
```

It interviews you (which issue tracker, which triage labels, where docs live) and
writes three files. **Don't hand-write them and don't copy them between projects**
— they'd drift from whatever the plugin currently expects.

| File | Answers |
|------|---------|
| `issue-tracker.md` | Where issues live. What "create an issue" / "fetch the ticket" / "publish to the tracker" resolve to. Whether PRs count as an incoming request surface. |
| `triage-labels.md` | How the five canonical roles — `needs-triage`, `needs-info`, `ready-for-agent`, `ready-for-human`, `wontfix` — map onto this project's real vocabulary. |
| `domain.md` | Single-context or multi-context. Where `CONTEXT.md` and `docs/adr/` live, and what to read before exploring the code. |

## In this repo

The setup skill writes to **`docs/agents/`** by default. Move the three files
here (`.claude/reference/agents/`) so all agent config lives under `.claude/`,
and commit them — the whole team shares one config.

Answers to give the setup skill:

| Question | Answer |
|---|---|
| Issue tracker | GitHub Issues, this repo. No local issue notes. |
| Triage labels | the five canonical roles, as-is |
| Domain | single-context; `CONTEXT.md` + `docs/adr/` at repo root |
