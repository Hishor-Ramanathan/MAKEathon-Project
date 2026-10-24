# #26 Audit before the redesign (25.10.2026, 01:10)

Screenshots: `python app/tests/compare_axians.py --label before --only pythia` (1440 × 900 and 390 × 844,
start, first Quick-Check page, result), stored in `app/tests/screenshots/before/` and posted in the PR.
FHNW reference: `fhnw.css` v1.71.0 and the stories named in the last column.

| Element | Today | FHNW | Deviation | Fix |
|---|---|---|---|---|
| Primary button | red `#991915`, white text, radius 4 px | yellow `#FDE52E`, text `#141414`, hover `#FFF16E`, square (`komponenten-button--*`) | colour, hover, corners | theme `primaryColor`, CSS for text and hover, `buttonRadius = "none"` |
| Secondary button | white with grey border | `#F2F2F2`, hover `#E1E1E1`, no border | colour, border | CSS on `[data-testid="stBaseButton-secondary"]` |
| Plain / in-page link | – | underlined 2 px, offset 4 px | missing | tertiary buttons styled as plain |
| Focus ring | Streamlit default | hover background + `0 0 0 .2rem rgba(215,195,39,.5)` | missing | `:focus-visible` with `#141414` outline plus the yellow shadow |
| Disabled | Streamlit grey | opacity .65 | different | CSS |
| Font | Inter from Google Fonts, 400/700/900 | Inter 300–900, self-hosted recommended | network dependency | variable Inter in `app/static/fonts/`, `[[theme.fontFaces]]` |
| H1 | 40 px, 900, yellow rule | 900, clamp, yellow 80 × 4 px rule | OK, size fixed | clamp() |
| Header | text «Pythia» + subtitle, line only over the left column | tools header: logo 40 px, project title, 77 px (`navigation-tools-header--mit-projekttitel`) | no logo, not fixed | fixed tools header, toggle in its right corner |
| Footer | none | black tools footer, white links (`components-footer--tools-footer`) | missing | tools footer |
| Info alert | Streamlit blue `#1c83e1`-ish, blue text | `#E0F0FC` background, blue accent (`komponenten-alert--info`) | Streamlit default colours | theme `blue*` keys + left border; text `#141414` for AA |
| Danger alert | Streamlit red | `#FFE5E6`, accent `#E62C20` | Streamlit default | theme `red*` keys + left border |
| Toggle | Streamlit grey/red | on: `#FFEC38`, knob `#141414` | colour | CSS |
| Radio (Quick-Check) | red dot, plain list | checked `#FDE52E` | colour; options hard to scan on mobile | answers as square option rows with border, yellow when checked |
| Progress (Quick-Check) | red `st.progress` bar | segments: done `#141414`, current yellow, open grey | colour, form | `step_segments` |
| Waiting view | `st.status` with Streamlit spinner and Material icons | FHNW spinner (three squares), segments | not FHNW | spinner + four segments |
| Tabs | red underline and red active text | yellow 2 px underline, active text `#141414` (`komponenten-navigation-tabs--*`) | colour | theme + CSS; active tab bold so the state does not rely on yellow |
| Result header | «Ergebnis» | eyebrow + heading | no company | eyebrow «Ergebnis für» + company |
| Key figures | three numbers inside the business case card | KPI tiles, number 900, tabular figures, yellow surface for the key number | missing | `kpi_tiles` above the tabs |
| Cards | grey, radius 4 px | square, badge on top, title 700 (`komponenten-card--mit-badges`) | corners, badge | square card, yellow badge |
| Badges | white pill with coloured dot | `#FFEC38`, text `#141414`, square (`komponenten-badge--default`) | form, colour | `badge()` |
| Matrix colours | Quick Win green, Big Bet blue, Maybe grey, Time Sink red | signal colours only for status | categories in signal colours | yellow and greys |
| Radar | red line and fill | yellow main series, greys | colour | yellow fill, `#141414` line |
| Decision | coloured pill without icon | Go green, Iterate orange, No-Go red, with icon and text | no icon | `decision_pill` with FHNW icon |
| Explanation per recommendation | – | accordion (`komponenten-accordion--*`) | missing | `st.expander` «Warum diese Empfehlung?» |
| Icons | Material (`check_circle`, `pending`, `download`), Streamlit chat avatars | FHNW icon fonts only | not FHNW | `style.icon()`, own avatars |
| Links | blue `#217CE6` | `#141414`, underlined, hover `#535353` | colour | theme `linkColor`, CSS |
| PDF | Inter only if fonts were added by hand, no logo, two sheets | same tokens, Inter, logo, yellow rule | no logo, no summary | logo, Inter from `app/static/fonts/`, summary page first |
| Mobile 390 px | no horizontal scroll; toggle below the title | – | OK | keep |
