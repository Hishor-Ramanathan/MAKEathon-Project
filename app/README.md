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
«Echte KI-Analyse» in the header. One consultation takes about 110 s with the guardrail.

## Local run with a Google API key (no AWS)

The workshop AWS account is gone, and the AgentCore runtime with it. With a [Google AI Studio](https://aistudio.google.com/)
key the app runs the same Pythia-Team in its own process on Gemini:

```bash
pip install -r app/requirements.txt -r agents/requirements.txt   # from the repo root
cd app && cp .env.example .env                                    # then set GOOGLE_API_KEY and PYTHIA_USE_MOCK=0
streamlit run app.py
```

With `GOOGLE_API_KEY` set and `PYTHIA_RUNTIME_ARN` empty, `backend.py` calls `agents/pythia.py::invoke` directly
and `agents/models.py` builds Gemini models (`PYTHIA_GEMINI_MODEL_ID`, default `gemini-3.8-flash`;
`PYTHIA_GEMINI_FAST_MODEL_ID`, default `gemini-3.5-flash-lite`). One consultation takes about 100 s. The tools
compute locally; there is no Knowledge Base (fewer cited sources), no guardrail, no dictation and no company
login (Fragebogen answers stay in `app/.fragebogen/`). When the Flash models answer 503 «high demand», set both
IDs to a Flash-Lite model. The prompts were written for Claude on Bedrock; output quality on Gemini is less tested.

## Dictation (issue #50)

With «Echte KI-Analyse» on, the chat input has a microphone (`st.chat_input(accept_audio=True)`, 16 kHz WAV).
`voice.py` sends the recording to Amazon Transcribe Streaming (`de-CH`) and shows the text above the input for a
check; «An Pythia senden» sends it like a typed message, «Verwerfen» drops it. No audio is stored. Demo mode and
`PYTHIA_DICTATION=0` hide the microphone. Needs `transcribe:StartStreamTranscription` (workshop role locally,
instance role on AWS via `deploy_aws.py`). The browser only allows the microphone on `localhost` or HTTPS, so the
deployed site needs HTTPS (#48) for dictation. `de-CH` is standard German with Swiss accent; dialect is untested.

## Company login (Methoden-Fragebogen)

The Methoden-Fragebogen asks for a sign-in first; Quick-Check and chat stay without login. One Cognito account
is one company: «Konto erstellen» asks for email, company name (`custom:company`) and a password of 8 characters
or more, and signs the company in right away. No email code: the app confirms the account itself
(`AdminConfirmSignUp`), so the email is not checked.
`auth.py` turns the account's `sub` into the Fall ID, so `answer_store.py` keeps the answers per company and the
next sign-in continues where the company stopped. With login on, a `?fall=` link opens nothing. A reload signs
out (the account lives in the Streamlit session only); the answers stay saved.

`deploy_aws.py` creates the user pool and app client `pythia-frontend` (no secret, `USER_PASSWORD_AUTH`), lets the
instance role call `AdminConfirmSignUp` on that pool and passes `PYTHIA_USER_POOL_ID` and
`PYTHIA_USER_POOL_CLIENT_ID` to the container. Without them (local runs, tests) there is no login and the
`?fall=` link works as before. To try the login locally, put both IDs from the Cognito console into `.env`
(the workshop credentials cover the admin call).

**Demo login:** a fixed company account for pitches, in the Cognito group `admin` (the app does not branch on
the group yet). Create it, or reset its password, without a redeploy:
`PYTHIA_DEMO_PASSWORD=... python app/deploy_aws.py --demo-login`. A full deploy with `PYTHIA_DEMO_PASSWORD` set
does the same. The password lives only in the shell, never in the repo.

### Durchgänge (earlier runs)

Signed in, every check is kept: `durchgaenge.py` saves Pythia's answer as a Durchgang (Quick-Check or Vertiefte
Variante) when it arrives; a follow-up question updates the same Durchgang, «Auswertung starten» or «An Pythia
übergeben» starts a new one. The left column (`st.sidebar`) on Quick-Check, Vertiefte Variante and conversation
lists them newest first (date, Reifegrad Ø, Entscheid) and «Öffnen» shows an old result with its chat. Storage
uses the same table as the Fragebogen: one index item per account and one item per Durchgang (chat and full
result), so the instance role needs nothing new. A failed live call (demo answer as fallback) is not saved; not
signed in, nothing is saved, and with login configured the column offers «Anmelden» (it returns to the check).

## Deploy to AWS

On `main`, with Docker running, the workshop credentials and `PYTHIA_RUNTIME_ARN` exported:

```bash
python app/deploy_aws.py      # prints https://….cloudfront.net (origin http://ec2-….compute-1.amazonaws.com)
```

`app/deploy_aws.py` builds `app/Dockerfile` (context: repo root, allow-list in `app/Dockerfile.dockerignore`),
pushes it to ECR `pythia-frontend` and runs it on one EC2 instance `pythia-frontend` (t3.small, port 80, plain
HTTP, open to everyone). A CloudFront distribution (comment `pythia-frontend`, no caching, WebSockets pass through)
adds HTTPS, because Chrome upgrades to HTTPS and does not show the HTTP-only URL; share the https URL.
The instance role may only pull the image and call the runtime, so no workshop keys live on the server and the app keeps working after they expire. A re-run pushes the new image and reboots the
instance (its systemd unit pulls `:latest` on every boot); the URL stays. A changed `PYTHIA_RUNTIME_ARN` or
`PYTHIA_USE_MOCK` replaces the instance and its http URL; the script then points CloudFront at it, so the https URL
stays (a few minutes until CloudFront has rolled out). App Runner is blocked in the workshop account.

The site opens in demo mode (`PYTHIA_USE_MOCK` defaults to `1`; `export PYTHIA_USE_MOCK=0` before deploying starts it
live). Anyone with the URL can switch on «Echte KI-Analyse» and start paid Bedrock runs: accepted for the demo,
terminate the instance after the event.

## Configuration (`.env`)

| Variable | Meaning |
|---|---|
| `PYTHIA_RUNTIME_ARN` | ARN of the AgentCore Runtime `pythia_agent` (Tim) |
| `PYTHIA_USE_MOCK` | start value of the header switch: `1` demo mode (`mock_output.json`, no AWS call), `0` live runtime |
| `PYTHIA_TIMEOUT_S` | read timeout of the runtime call, default 300 |
| `PYTHIA_USER_POOL_ID`, `PYTHIA_USER_POOL_CLIENT_ID` | Cognito user pool and app client of the company login; empty = Fragebogen without login |
| `PYTHIA_DEMO_EMAIL`, `PYTHIA_DEMO_COMPANY`, `PYTHIA_DEMO_PASSWORD` | demo login for `deploy_aws.py` (defaults `demo@pythia.ch`, `Demo AG`; no password = no demo login) |
| `AWS_REGION` | default `us-east-1` |

**Demo mode and failures:** the header switch «Echte KI-Analyse» decides per session. It starts on demo mode
with `PYTHIA_USE_MOCK=1` or without ARN; then the app answers with `mock_output.json` (demo case
GA Weissenstein, Praxisleitfaden S. 356–358) and shows an info alert on every page, so a pitch never
passes the mock off as a run. When a live call fails (timeout, `{"error": ...}`, incomplete answer,
missing ARN or credentials), the app shows a danger alert with the cause and the demo answer below it;
the traceback goes to the log.

## Files

| File | Holds |
|---|---|
| `app.py` | entry point, header with the switch «Echte KI-Analyse», start page, page routing |
| `quickcheck.py` | questions from `content/quickcheck.json`, one per dimension, all on one page |
| `conversation.py` | chat, payload for the runtime, progress display |
| `backend.py` | `call_pythia(payload, use_mock)`: calls the Pythia runtime, with the demo fallback |
| `voice.py` | `transcribe(wav)`: dictation with Amazon Transcribe |
| `auth.py` | company accounts with Amazon Cognito: sign-up, sign-in, login page |
| `durchgaenge.py` | earlier runs of a signed-in company: save, list and reopen them in the left column |
| `results.py` | key figures, tabs Reifegrad · Roadmap · Business Case · Entscheid, sources |
| `blatt_view.py` | Methodenblätter (tab «Bericht»): matrix, raster, tabelle, graph, abfolge drawn from `content/vorlagen.json`; how agents fill them: `agents/README.md` «Methodenblätter» |
| `pdf_export.py` | summary page, chart page (radar, matrix), communication sheets (Methodenkatalog 1.2.4 and 1.3.3.6), Methodenblätter; charts as PNG via kaleido (needs Chrome) |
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
