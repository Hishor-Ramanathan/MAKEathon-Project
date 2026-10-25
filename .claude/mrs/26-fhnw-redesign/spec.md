# #26 FHNW redesign — spec

Source: Jack's prompt «Pythia – Prompt Jessey: Frontend, FHNW-Redesign, besser als Axians» (25.10.2026),
sections 2.1–2.10. Every value below was checked against
<https://web.fhnw.ch/designsystem-webdienste/fhnw.css> and the stories on 25.10.2026, 00:40.

## Decisions

| Decision | Rejected alternative | Why |
|---|---|---|
| Hex values live only in `app/theme/tokens.py`; `fhnw.css` uses `var(--fhnw-…)` that `tokens.css_custom_properties()` generates | Hex in `fhnw.css` as the prompt's file layout suggests | Two copies of every colour drift; one source keeps checklist item 1 testable |
| `app/.streamlit/config.toml` repeats the few theme colours Streamlit reads before any CSS | CSS only | Native widgets (radio, toggle, tabs, alerts) take their colours from the theme; a test asserts the copies equal the tokens |
| Load our own rules, not the full `fhnw.css` | Full stylesheet | It ships Bootstrap reboot and grid and breaks Streamlit's layout (prompt 2.7) |
| Tools header as in story `navigation-tools-header--mit-projekttitel`: fixed, 77 px, logo 40 px high | Logo 30 px from Jack's earlier project (prompt 2.8) | The design system is the reference; the story renders the logo at 40 px |
| Links: underline, hover `#535353` | Yellow hover background | It is what `fhnw.css` does (`a:hover`) |
| Alerts: 100-level background, 400-level left border, text `#141414` | Signal colour as text (`.alert-info { color: #217ce6 }`) | Blue `#217CE6` on `#E0F0FC` is 3.9:1, below AA for body text |
| Input focus: border `#FDE52E`, no shadow | Border `rgb(254,242,150)` + shadow (prompt 2.5) | `fhnw.css` overrides the Bootstrap rule later with exactly this |
| Toggle on: track `#FFEC38`, knob `#141414` | `#FDE52E` | `.form-switch .form-check-input:checked` in `fhnw.css` |
| Badge: `#FFEC38`, text `#141414`, square | `#FDE52E` | `.badge` in `fhnw.css` |
| Quadrants are categories, so the matrix uses yellow and greys (Quick Win yellow, Big Bet `#141414`, Maybe `#BCBCBC`, Time Sink `#F2F2F2` with border) | Signal colours (today: green, blue, grey, red) | Prompt 2.7: signal colours only for status |
| Decision Go / Iterate / No-Go: green `#3D8720`, orange `#F7942A`, red `#991915`, always with icon and text | Red `#E62C20` for No-Go | White on `#E62C20` is 4.3:1; on `#991915` 8.5:1 |
| Type scaled for a dense app with `clamp()`, ratios and weights as in the design system | Website sizes (H1 101 px, body 22 px) | Prompt 2.3 allows it; two-column results need it |
| Progress: segments (done `#141414`, current yellow, open `#E1E1E1`) for the six dimensions and the four pipeline steps; FHNW spinner (three squares) | `st.progress` and `st.status` with Streamlit's own spinner | Prompt 2.8; Streamlit icons are not FHNW icons |
| Native `st.info` / `st.error`, styled by theme and CSS | Own HTML alerts | Keeps semantics for screen readers and `AppTest` |
| Entry options on the start page are one component (`render_entry_paths`) | Buttons inline in the start page | Prompt 3.2: voice and upload must fit next to the Quick-Check later without a rebuild |

## Shape

`app/theme/tokens.py` — the only place with hex values
- `GRAY`, `YELLOW`, `RED`, `BLUE`, `GREEN`, `ORANGE`: dicts step → hex, exact FHNW values.
- `COLORS`: semantic roles (`text`, `text_secondary`, `background`, `surface`, `line`, `disabled`, `accent`, `accent_hover`, `badge`, `link_hover`, `info`, `success`, `warning`, `danger`, …).
- `QUADRANT_STYLES: dict[str, QuadrantStyle]`, `DECISION_STYLES: dict[str, DecisionStyle]` — fill, text colour, icon, label.
- `ICONS: dict[str, Icon]` — FHNW icon name → font (`essentials` / `additional`) and codepoint, only the icons the app uses.
- `FONT_STACK`, `SPACING`, `MOTION`.
- `css_custom_properties() -> str` — `:root { --fhnw-…: … }`.
- `icon_rules() -> str` — `@font-face` for both icon fonts and one `.icn-<name>::before` per used icon.

`app/theme/fhnw.css` — rules only, each block names its FHNW story and Streamlit selector.

`app/style.py` — builds markup, holds no colour values
- `inject_css()` — custom properties, icon rules and `fhnw.css`, once per run.
- `header()` / `footer()` — tools header and tools footer.
- `icon(name, label=None) -> str` — `aria-hidden` unless it carries a label.
- `eyebrow(text) -> str`, `badge(label) -> str`, `decision_pill(decision) -> str`.
- `step_segments(labels, current) -> str` — the segmented progress.
- `spinner(label) -> str` — FHNW spinner.
- `kpi_tiles(tiles) -> str` — numbers in 900 weight, tabular figures, highlighted tile on yellow.
- `apply_plotly_theme(figure)`, `contrast_ratio(...)`, `hex_to_rgb(...)`.

Views
- `app.py::render_start_page` — H1 «Ihr Navi für die KI-Einführung», lead, `render_entry_paths()`, «So geht's» in three steps, the six dimensions, session note.
- `quickcheck.py::render_quickcheck_page` — segments «Dimension x von 6 · y % abgeschlossen», unchanged questions.
- `conversation.py::_call_with_progress` — spinner, four segments, «Schritt x von 4 · Name · s».
- `results.py::render_results` — eyebrow + company, lead, KPI tiles («berechnet, nicht geschätzt»), tabs Reifegrad · Roadmap · Business Case · Entscheid, «Warum diese Empfehlung?» per roadmap entry, sources.
- `pdf_export.py` — page 1 summary, then the two sheets; logo, Inter from `app/static/fonts/`.

## Not in the schema

`agents/schema.py::RoadmapEintrag` has no source per recommendation. «Warum diese Empfehlung?» shows
the step ID, the implementation type, impact and feasibility with the quadrant rule, and the sources of
the whole answer. To be said in the pitch if asked.

## Tests

- No hex value in `app/**/*.py` and `app/theme/fhnw.css` outside `tokens.py`; no Bootstrap defaults.
- `config.toml` theme colours equal the tokens.
- WCAG pairs from the tokens: text on yellow, on grey, white on `#141414`, decision pills, alert text.
- Every `icon("…")` used in the app exists in `ICONS`.
- Results: tab labels, company shown, one «Warum diese Empfehlung?» per roadmap entry.
- PDF: three pages, page 1 «Zusammenfassung».
