# Pythia frontend (Streamlit)

«Pythia – KI-Adoptions-Copilot für KMU»: Quick-Check, conversation with the Pythia runtime, results
(Reifegrad radar, Auswirkung × Machbarkeit matrix, roadmap, business case, sources) and the two
communication sheets (KI-Strategie, KI-Ideen) as PDF. Design: FHNW design system, tokens in `style.py`.

## Start

```bash
cd app
pip install -r requirements.txt          # Python 3.11+
cp .env.example .env                     # PYTHIA_USE_MOCK=1 = demo mode without AWS
streamlit run app.py
```

Run it from `app/`: Streamlit reads the theme from `.streamlit/config.toml` in the working directory.

For the real runtime set `PYTHIA_USE_MOCK=0` and `PYTHIA_RUNTIME_ARN` in `.env`, and export the AWS
credentials from the workshop dashboard in the same shell. One consultation takes 1–2 minutes.

## Configuration (`.env`)

| Variable | Meaning |
|---|---|
| `PYTHIA_RUNTIME_ARN` | ARN of the AgentCore Runtime `pythia_agent` (Tim) |
| `PYTHIA_USE_MOCK` | `1` answers with `mock_output.json`, no AWS call |
| `PYTHIA_TIMEOUT_S` | read timeout of the runtime call, default 180 |
| `AWS_REGION` | default `us-east-1` |

**Demo mode:** with `PYTHIA_USE_MOCK=1`, without ARN, or whenever the runtime call fails (timeout,
`{"error": ...}`, incomplete answer), the app shows `mock_output.json` (demo case GA Weissenstein,
Praxisleitfaden S. 356–358) and the notice «Demo-Modus». The real error goes to the log.

## Files

| File | Holds |
|---|---|
| `app.py` | entry point, start page, page routing |
| `quickcheck.py` | questions from `content/quickcheck.json`, one page per dimension |
| `conversation.py` | chat, payload for the runtime, progress display |
| `backend.py` | `call_pythia(payload)`: the only place that talks to AWS, with the demo fallback |
| `results.py` | radar, matrix, roadmap and business case cards |
| `pdf_export.py` | communication sheets (Methodenkatalog 1.2.4 and 1.3.3.6) |
| `style.py` | FHNW tokens, CSS, Plotly theme, WCAG contrast helper |
| `demo_case.py`, `mock_output.json` | demo case GA Weissenstein |

**PDF font:** put `Inter-Regular.ttf` and `Inter-Bold.ttf` (OFL, https://fonts.google.com/specimen/Inter)
into `app/assets/fonts/` to embed Inter; without them the PDF uses Helvetica.

## Test

From the repo root: `python -m pytest app -q` (needs `pydantic` for the schema check) and `ruff check app`.
The flow tests click through the app with Streamlit's `AppTest` in demo mode.
