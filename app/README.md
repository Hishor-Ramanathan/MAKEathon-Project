# Pythia frontend (Streamlit)

«Pythia – KI-Adoptions-Copilot für KMU»: Quick-Check, conversation with the Pythia runtime, results
(key figures, Reifegrad radar, Auswirkung × Machbarkeit matrix, roadmap with «Warum diese Empfehlung?»,
business case, decision, sources) and the PDF (summary, then the communication sheets KI-Strategie and
KI-Ideen). Design: [FHNW Designsystem Webdienste](https://web.fhnw.ch/designsystem-webdienste/) v1.71.0,
colours in `theme/tokens.py`, rules in `theme/fhnw.css` (decisions: `.claude/mrs/26-fhnw-redesign/spec.md`).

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
| `results.py` | key figures, tabs Reifegrad · Roadmap · Business Case · Entscheid, sources |
| `pdf_export.py` | summary page, communication sheets (Methodenkatalog 1.2.4 and 1.3.3.6) |
| `style.py` | tools header and footer, icons, badges, progress segments, spinner, tiles, Plotly theme, WCAG helper |
| `theme/tokens.py` | the only place with colour values (FHNW palettes, roles, quadrant and decision styles, icons) |
| `theme/fhnw.css` | FHNW components mapped onto Streamlit selectors, colours only via `var(--fhnw-…)` |
| `.streamlit/config.toml` | theme colours Streamlit needs before any CSS (kept equal to the tokens by a test) |
| `static/` | Inter (OFL, Fontsource 5.2.5), FHNW icon fonts and logo from the design system, chat avatars |
| `demo_case.py`, `mock_output.json` | demo case GA Weissenstein |

## Test

From the repo root: `python -m pytest app -q` (needs `pydantic` for the schema check) and `ruff check app`.
The flow tests click through the app with Streamlit's `AppTest` in demo mode; `tests/test_theme.py` checks
the design rules (no hex outside the tokens, square corners, FHNW icons only).

**Screenshots for a PR:** with the app running, `python app/tests/compare_axians.py --label after` saves
Pythia and the «Axians AI Maturity Check» at 1440 × 900 and 390 × 844 into `app/tests/screenshots/`
(git-ignored). Needs `pip install playwright` and `playwright install chromium`; at Axians it stops on the
contact form and types nothing.
