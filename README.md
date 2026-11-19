# Pythia – AI adoption advisor for SMEs

Pythia tells a small or medium-sized company where it stands with AI and what to do first. You answer six
questions (or describe your company in a few sentences); a team of seven AI agents works through the
FHNW KI-4-KMU method and returns a maturity score per dimension, a roadmap of quick
wins and big bets, a business case with savings and payback, a Go / No-Go and a PDF. The app is in German.

Built by Team Pythia at the MAKEathon (24–25 Oct 2026, Challenge 5 «AI Adoption Advisor for SMEs»).

![Result page for the demo company GA Weissenstein](docs/img/result.png)

## Try it (10 minutes)

You need Python 3.11 or newer and git. A live analysis needs a free Google AI Studio key; the demo works
without any key.

```bash
git clone https://github.com/Hishor-Ramanathan/MAKEathon-Project.git
cd MAKEathon-Project
pip install -r app/requirements.txt -r agents/requirements.txt
cd app
cp .env.example .env        # Windows PowerShell: copy .env.example .env
```

Open `app/.env` in an editor and set:

```
PYTHIA_USE_MOCK=0
GOOGLE_API_KEY=<your key from https://aistudio.google.com/apikey>
```

Then, still in `app/`:

```bash
streamlit run app.py
```

The browser opens http://localhost:8501. Your key stays in `app/.env` on your machine (git ignores the file).

## What to click

| Button | What happens | Time |
|---|---|---|
| **Demo-Ergebnis ansehen** | the finished consultation of the sample company GA Weissenstein, no AI call | instant |
| **Quick-Check starten** | six questions, one per dimension; «Demo: GA Weissenstein ausfüllen» fills them in | ~1.5 min |
| **Vertiefte Variante starten** | the Fahrplan map of the FHNW method to click through (all 114 inputs), below it the 13 core questions that are enough (6 required) | ~5 min + 1.5 min |

The bar at the top (Startseite · Quick-Check · Ergebnis) moves between pages; your answers stay. After a result
you can ask follow-up questions in the chat («Und das Budget?»). The switch «Echte KI-Analyse» in the header
turns the live analysis off; Pythia then answers with the demo case.

## Good to know

- **Gemini models:** by default `gemini-3.8-flash`, with `gemini-3.5-flash-lite` for quick steps. When Google
  answers «503 high demand», add to `app/.env`:
  `PYTHIA_GEMINI_MODEL_ID=gemini-3.5-flash-lite` and `PYTHIA_GEMINI_FAST_MODEL_ID=gemini-3.1-flash-lite`.
- **PDF with charts:** «Ergebnis als PDF herunterladen» puts the radar, the impact × feasibility matrix and
  the sheet matrices in as images. That needs Google Chrome; without it, run
  `python -c "import kaleido; kaleido.get_chrome_sync()"` once, or the PDF comes without charts.
- **Gemini busy:** on «503 high demand» each call retries with backoff (up to 6 attempts) before the run
  falls back to the demo answer.
- **Cost:** one analysis is a few dozen model calls on your key; check your limits in AI Studio.
- **Numbers are computed, not guessed:** maturity score, savings, payback and ROI come from fixed formulas
  (`tools/`), not from the language model.
- **Missing without AWS:** at the hackathon Pythia ran on AWS Bedrock AgentCore with a knowledge base of the
  KI-4-KMU PDFs, a guardrail, company logins and dictation. Locally there are fewer cited sources, no input
  guardrail, no login (questionnaire answers stay in `app/.fragebogen/`) and no dictation.
- **Quality:** the prompts were written for Claude on Bedrock; on Gemini the results are good but less tested.

## How it works

`app/` is a Streamlit frontend. Without AWS it calls `agents/pythia.py` in the same process: a moderator,
domain expert, IT lead, AI expert, manager, HCD expert and software developer work through 12 tasks of the
method, then four sheet agents fill the Methodenblätter. Details: [`docs/architecture.md`](docs/architecture.md),
data shapes [`docs/schnittstellen.md`](docs/schnittstellen.md), agents [`agents/README.md`](agents/README.md),
frontend [`app/README.md`](app/README.md).

| Folder | What |
|---|---|
| `app/` | Streamlit frontend (FHNW design system), PDF export |
| `agents/` | the Pythia-Team: roles, prompts, output schema, model choice (`models.py`) |
| `tools/` | maturity score, ROI, prioritisation and knowledge-graph tools |
| `content/` | quick-check questions, maturity grid, ROI assumptions |
| `ontology/` | the KI-4-KMU method as an ontology |
| `eval/` | Pythia against a plain-model baseline on test companies |

## Tests

```bash
python -m pytest app -q
python -m pytest agents -q
```

The tests never call Gemini (`app/tests/conftest.py` blanks the key).

## The team and the hackathon

How five people and Claude Code built this in a weekend (issues, specs, review rules):
[`docs/working-model.md`](docs/working-model.md).
