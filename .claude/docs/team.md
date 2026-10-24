# Team Pythia — people, planning and links

> Who does what, where planning lives, and how GitHub connects to it.
> Source of truth for tasks and the work log is the planning sheet below;
> this file only points there. Keep it short and update it when roles change.

## Event facts

| What | When / where |
|---|---|
| Module | FHNW «MAKEathon – Innovative KI-Prototypen erstellen» HS26, Dr. Emanuele Laurenzi, Dr. Maja Spahic |
| MAKEathon event | Sat 24 – Sun 25 Oct 2026, FHNW Olten. Challenges are assigned on the 24th around 12:00 |
| Our pick | **1st choice: Challenge 5, AI Adoption Advisor for SMEs.** Plan B: Challenge 3, Eniwa regulatory monitoring |
| Submission | Moodle ZIP by 10 Jan 2027: event presentation, prototype code, A0 poster |
| Demo & poster fair | 19 or 26 Jan 2027, 11:00 (tbd) |

## Team and roles

One accountable person per role decides and delivers; everyone may support.

| Person | Accountable for | Supports |
|---|---|---|
| Jack | Team lead, pitch (main speaker), AWS access and budget | LLM/agent use case and prompts, business case |
| Mikail | Business case (ROI, payback, KPIs), pitch deck, quality and evaluation | Test set and measurement with Hishor |
| Tim | LLM/agents (AI core), knowledge graph | Architecture |
| Hishor | Architecture, backend, tools and infrastructure, this repo | Test set and evaluation, pitch (tech part) |
| Jessey | Frontend and demo, knowledge base, automation, documentation | RAG/agents with Tim, live demo in the pitch |

Full role sheet: tab «Rollen» in the planning sheet.

## Where things live

| Thing | Place |
|---|---|
| Code, tests, issues, ADRs | this repo |
| Planning, status, work log, meetings | [Planning sheet «MAKEathon HS26 · Team Pythia · Projektplanung & Log»](https://docs.google.com/spreadsheets/d/1qAXli7WYAo0oeMKXh0W0G7WC2py9XbMVPvP2IVibEXc/edit) |
| Documents, slides, poster, videos, results | [Drive folder «Projektarbeit»](https://drive.google.com/drive/folders/1RQdct6yGTj0DGN9it8d4esz96z7cIVkz), folders `01`–`13` (filing rules: tab «Ablage») |
| Challenge descriptions | <https://www.makeathonfhnw.ch/challenges/> |

Never put API keys, passwords or personal data in the repo, the sheet or Drive.
Keys live in `.env` (git-ignored).

## How the sheet and GitHub connect

- Every task has an ID in the sheet tab «Aufgaben» (`M00`, `M01`, …). Orga, pitch
  and poster tasks live only there; **code tasks also get a GitHub issue**.
- An issue names its sheet task in **Context**: `Sheet task: M14`.
- The PR uses the [PR template](../../.github/pull_request_template.md): `Closes #<n>`,
  sheet task, and **decision & rejected alternative**. That last field feeds
  our pitch and poster, so never leave it empty.
- After a PR is merged (or at the end of a work session), add **one** line to the
  sheet tab «Arbeitslog» and update status, link and date of the task in
  «Aufgaben». Easiest: tell Claude `Log MAKEathon` — the prompts for this
  are in the sheet tab «Anleitung».

## Prepared before the event

- Tab «Grundgerüst»: «Pythia Core», the seven building blocks we prepare for any
  challenge (ingest, knowledge base, agent, tools, trigger, frontend, evaluation)
  and the shared output format (`ergebnis`, `begruendung`, `quellen`,
  `confidence`, `betroffen`, `naechste_schritte`, `kosten`). This is a
  candidate for the first "data shapes" issue on event day.
- Tab «Übung 17.10.»: a 60-minute dry run with five SME test cases, an ROI
  calculator and starter prompts.
