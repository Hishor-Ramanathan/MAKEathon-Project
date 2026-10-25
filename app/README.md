# Pythia frontend (Streamlit)

«Pythia – KI-Adoptions-Copilot für KMU»: Quick-Check, conversation with the Pythia runtime, results
(Reifegrad radar, Auswirkung × Machbarkeit matrix, roadmap, business case, sources) and the two
communication sheets (KI-Strategie, KI-Ideen) as PDF. Design: FHNW design system, tokens in `style.py`.

## Start

```bash
cd app
pip install -r requirements.txt          # Python 3.11+
cp .env.example .env                     # PYTHIA_USE_MOCK=1: the app starts in demo mode, no AWS
streamlit run app.py
```

Run it from `app/`: Streamlit reads the theme from `.streamlit/config.toml` in the working directory.

For the real runtime set `PYTHIA_RUNTIME_ARN` in `.env`, export the AWS credentials from the workshop
dashboard in the same shell (`aws sts get-caller-identity` must show the workshop account) and switch on
«Live-Runtime» in the header. One consultation takes about 110 s with the guardrail.

## Configuration (`.env`)

| Variable | Meaning |
|---|---|
| `PYTHIA_RUNTIME_ARN` | ARN of the AgentCore Runtime `pythia_agent` (Tim) |
| `PYTHIA_USE_MOCK` | start value of the header switch: `1` demo mode (`mock_output.json`, no AWS call), `0` live runtime |
| `PYTHIA_TIMEOUT_S` | read timeout of the runtime call, default 300 |
| `AWS_REGION` | default `us-east-1` |

**Demo mode and failures:** the header switch «Live-Runtime» decides per session. It starts on demo mode
with `PYTHIA_USE_MOCK=1` or without ARN; then the app answers with `mock_output.json` (demo case
GA Weissenstein, Praxisleitfaden S. 356–358) and shows an info alert on every page, so a pitch never
passes the mock off as a run. When a live call fails (timeout, `{"error": ...}`, incomplete answer,
missing ARN or credentials), the app shows a danger alert with the cause and the demo answer below it;
the traceback goes to the log.

## Files

| File | Holds |
|---|---|
| `app.py` | entry point, header with the switch «Live-Runtime», start page, page routing |
| `quickcheck.py` | questions from `content/quickcheck.json`, one page per dimension |
| `conversation.py` | chat, payload for the runtime, progress display |
| `backend.py` | `call_pythia(payload, use_mock)`: the only place that talks to AWS, with the demo fallback |
| `results.py` | radar, matrix, roadmap and business case cards |
| `pdf_export.py` | communication sheets (Methodenkatalog 1.2.4 and 1.3.3.6) |
| `style.py` | FHNW tokens, CSS, Plotly theme, WCAG contrast helper |
| `demo_case.py`, `mock_output.json` | demo case GA Weissenstein |

**PDF font:** put `Inter-Regular.ttf` and `Inter-Bold.ttf` (OFL, https://fonts.google.com/specimen/Inter)
into `app/assets/fonts/` to embed Inter; without them the PDF uses Helvetica.

## Test

From the repo root: `python -m pytest app -q` (needs `pydantic` for the schema check) and `ruff check app`.
The flow tests click through the app with Streamlit's `AppTest` in demo mode.
