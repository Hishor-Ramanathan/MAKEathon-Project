"""Result as PDF. A run of the Unternehmensebene (no business case): a summary, one page per part of the
workshop canvas (Kapitel und Canvas S. 30: 1.1 Situation, 1.2 Portfolio, 1.3 Fähigkeiten, 1.4 Priorisierung),
the Reifegrad, and the Methodenblätter as appendix. A run with a business case (pipeline «klassisch»): summary,
communication sheets KI-Strategie (1.2.4) and KI-Ideen (1.3.3.6), then the Methodenblätter.
Same tokens as the app: Inter, FHNW logo, yellow rule under the title. The app's Plotly charts (Reifegrad radar,
Auswirkung x Machbarkeit, Methodenblatt matrices) go in as PNG via kaleido, which needs Chrome."""
import io
import json
import logging
import warnings
from contextlib import contextmanager
from pathlib import Path

import plotly.graph_objects as go
from fpdf import FPDF

import blatt_view  # plain module imports: both import results, which imports this module
import results
import style
from formatting import chf, company_name, months, roi_percent
from theme import tokens

STATIC_DIR = Path(__file__).resolve().parent / "static"
FONT_DIR = STATIC_DIR / "fonts"
LOGO_PATH = STATIC_DIR / "img" / "fhnw-logo.svg"
VORLAGEN_PATH = Path(__file__).resolve().parent.parent / "content" / "vorlagen.json"
# These two steps already have a page computed from the tool output; a second, model-written one would repeat it.
COMPUTED_STEPS = {"1.2.4", "1.3.3.6"}
INTER_FILES = {"": "Inter-Regular.ttf", "B": "Inter-Bold.ttf"}
TITLE_FONT_FILE = "Inter-Black.ttf"  # H1 weight 900, a family of its own in fpdf2
FALLBACK_FAMILY = "Helvetica"
# Helvetica is a core PDF font limited to Latin-1; these characters would make fpdf2 raise.
LATIN1_REPLACEMENTS = {"–": "-", "—": "-", "‘": "'", "’": "'", "“": '"', "”": '"', "…": "...",
                       "≥": ">=", "≤": "<=", "→": "->", "×": "x", "•": "-", " ": " "}
STILL_OPEN = "Noch offen."
PAGE_MARGIN_MM = 18
YELLOW_RULE_MM = (21, 1.1)  # the 80 x 4 px H1 rule of the app
LINE_HEIGHT_MM = 5
LOGO_HEIGHT_MM = 8
SUMMARY_SOURCE = "Zusammenfassung"
SUMMARY_STEPS = 3
CANVAS_SOURCE = "Workshop-Canvas Unternehmensebene, Kapitel und Canvas S. 30"
# The 8 criteria of canvas part 1.4, short; the options name them by number.
CANVAS_KRITERIEN = {1: "verbessert eine heute schwache Fähigkeit", 2: "Beitrag zum Marktpotenzial",
                    3: "braucht hohe Kompetenz oder Erfahrung", 4: "nutzt oder erzeugt Daten",
                    5: "viele Systembrüche", 6: "langwierig, zeitkritisch, fehleranfällig oder teuer",
                    7: "viele Beteiligte", 8: "wird häufig ausgeführt"}
NO_GOALS = "In der Beschreibung nicht genannt: Thema für das Einstiegsgespräch mit der Geschäftsleitung (1.1.1)."
OPEN_QUADRANT = ("«offen» heisst: Marktanteil und Wachstum stehen nicht in der Beschreibung. Pythia rät hier nicht, "
                 "das klärt der Workshop.")

CHART_PX = (1000, 540)  # width, height of an exported chart, printed at text width: two fit on one page
CHART_MISSING = "Grafik nicht verfügbar: der Export braucht Google Chrome (siehe README)."
logging.getLogger("fpdf.svg").setLevel(logging.ERROR)  # the logo's <desc> tag is harmless but logged
logger = logging.getLogger(__name__)


def communication_sheets_pdf(antwort: dict, steckbrief: str) -> bytes:
    company = company_name(steckbrief)
    pdf = CommunicationSheets()
    with _chart_browser():
        if antwort.get("business_case"):
            pdf.sheet("Zusammenfassung", SUMMARY_SOURCE, company, summary_sections(antwort))
            if charts := chart_sections(antwort):
                pdf.sheet("Reifegrad und Prioritäten", SUMMARY_SOURCE, company, charts)
            _sheets_after_summary(pdf, antwort, steckbrief, company)
        else:
            for title, source, sections in unternehmensebene_pages(antwort):
                pdf.sheet(title, source, company, sections)
            for schritt_id, vorlage, blatt in blatt_pages(antwort):
                pdf.sheet(f"Anhang: {vorlage['titel']}", f"{vorlage['quelle']} ({schritt_id})", company,
                          blatt_sections(blatt, vorlage))
    return bytes(pdf.output())


def unternehmensebene_pages(antwort: dict) -> list[tuple[str, str, list]]:
    """(title, source, sections) per page, in the order of the canvas; empty parts are said, not left out."""
    profil = _details(antwort, "moderator_ausgangslage").get("firmenprofil", {})
    return [
        ("Zusammenfassung", SUMMARY_SOURCE, unternehmensebene_summary(antwort)),
        ("1.1 Situation und Erwartungen", f"{CANVAS_SOURCE} (1.1.1)", situation_sections(profil)),
        ("1.2 Portfolio", f"{CANVAS_SOURCE} (1.1.2)", portfolio_sections(profil)),
        ("1.3 Fähigkeiten", f"{CANVAS_SOURCE} (1.1.4)", capability_sections(profil)),
        ("1.4 Priorisierung", f"{CANVAS_SOURCE} (1.1.5, 1.1.6)", priority_sections(antwort)),
        ("KI-Reifegrad", "Pythia-Erweiterung, Scores aus dem Tool maturity_score", maturity_sections(antwort)),
    ]


def unternehmensebene_summary(antwort: dict) -> list[tuple[str, str]]:
    beste = best_ai_option(antwort.get("roadmap", []))
    empfehlung = STILL_OPEN
    if beste:
        empfehlung = (f"{beste['name']}\n{beste['quadrant']} · {beste['umsetzungstyp']} · Auswirkung "
                      f"{beste['auswirkung']:g} · Machbarkeit {beste['machbarkeit']:g} (je 1 bis 5)")
    fragen = antwort.get("naechste_schritte", [])
    return [
        ("Ergebnis", antwort.get("ergebnis") or STILL_OPEN),
        ("Empfehlung: Rang 1", empfehlung),
        ("KI-Reifegrad", _maturity_line(antwort.get("reifegrad", {}))),
        ("Fragen für den nächsten Workshop (Prozessebene)",
         "\n".join(f"{i}. {frage}" for i, frage in enumerate(fragen, 1)) or STILL_OPEN),
        ("Offen beim KMU", _bullets(antwort.get("offene_fragen", []))),
        ("Was dieses Dokument nicht enthält",
         f"{NO_BUSINESS_CASE}. Einen Entscheid Go/No-Go gibt es erst nach Prozess- und Aufgabenebene."),
    ]


def situation_sections(profil: dict) -> list[tuple[str, str]]:
    belege = [f"- {b['aussage']}: «{b['zitat']}»" for b in profil.get("pain_points_belegt", [])]
    ziele = profil.get("ziele_und_erwartungen", [])
    return [
        ("Unternehmen", ", ".join(x for x in (profil.get("branche"), profil.get("groesse")) if x) or STILL_OPEN),
        ("Bisherige Erfahrung mit KI", profil.get("ki_erfahrung") or STILL_OPEN),
        ("Herausforderungen, belegt mit Ihren eigenen Worten", "\n".join(belege) or STILL_OPEN),
        ("Ziele und Erwartungen", _bullets(ziele) if ziele else NO_GOALS),
    ]


def portfolio_sections(profil: dict) -> list[tuple[str, str]]:
    produkte = profil.get("produkte", [])
    sections = [(p["name"], f"Heute: {p.get('bcg_quadrant', 'offen')} · Ziel: {p.get('soll_quadrant', 'offen')}\n"
                            f"Leitfrage: {p.get('ki_frage') or STILL_OPEN}") for p in produkte]
    if any("offen" in (p.get("bcg_quadrant"), p.get("soll_quadrant")) for p in produkte):
        sections.append(("Hinweis", OPEN_QUADRANT))
    return sections or [("Produkte", STILL_OPEN)]


def capability_sections(profil: dict) -> list[tuple[str, str]]:
    return [(f["name"], f["einschaetzung"] + (f"\nEngpass: {f['engpass']}" if f.get("engpass") else ""))
            for f in profil.get("faehigkeiten", [])] or [("Fähigkeiten", STILL_OPEN)]


def priority_sections(antwort: dict) -> list[tuple[str, str | go.Figure]]:
    roadmap = antwort.get("roadmap", [])
    optionen = {o["name"]: o for o in _details(antwort, "ki_expertin_optionen").get("optionen", [])}
    auswirkungen = {a["name"].strip().casefold(): a
                    for a in _details(antwort, "managerin_prioritaet").get("auswirkungen", [])}
    sections: list[tuple[str, str | go.Figure]] = []
    if roadmap:
        sections.append(("Auswirkung × Machbarkeit", results.priority_matrix(roadmap)))
    for rang, eintrag in enumerate(roadmap, 1):
        option = optionen.get(eintrag["name"], {})
        auswirkung = auswirkungen.get(eintrag["name"].strip().casefold(), {})
        m = option.get("machbarkeit", {})
        zeilen = [f"{eintrag['quadrant']} · {eintrag['umsetzungstyp']} · Auswirkung {eintrag['auswirkung']:g} · "
                  f"Machbarkeit {eintrag['machbarkeit']:g}"]
        if option.get("beschreibung"):
            zeilen.append(option["beschreibung"])
        if auswirkung.get("begruendung"):
            zeilen.append(f"Auswirkung: {auswirkung['begruendung']}")
        if m:
            zeilen.append(f"Machbarkeit: Daten {m['daten']}, Ressourcen {m['ressourcen']}, Aufwand {m['aufwand']}, "
                          f"Risiko {m['risiko']}. {option.get('machbarkeit_begruendung', '')}".strip())
        if option.get("kriterien"):
            zeilen.append("Kriterien: " + ", ".join(CANVAS_KRITERIEN.get(k, str(k)) for k in option["kriterien"]))
        sections.append((f"{rang}. {eintrag['name']}", "\n".join(zeilen)))
    return sections or [("Optionen", STILL_OPEN)]


def maturity_sections(antwort: dict) -> list[tuple[str, str | go.Figure]]:
    reifegrad = antwort.get("reifegrad", {})
    if not reifegrad:
        return [("Reifegrad", STILL_OPEN)]
    return [("Gesamt", _maturity_line(reifegrad)), ("Reifegrad je Dimension", results.maturity_radar(reifegrad)),
            *[(d, f"{v['score']:.1f} ({v['stufe']}): {v.get('begruendung', '')}") for d, v in reifegrad.items()]]


def _maturity_line(reifegrad: dict) -> str:
    if not reifegrad:
        return STILL_OPEN
    scores = {d: v["score"] for d, v in reifegrad.items()}
    blocker = min(reversed(list(scores)), key=scores.get)  # ties: the later dimension, like maturity_score
    return f"Ø {sum(scores.values()) / len(scores):.1f} von 5 · schwächste Dimension {blocker} {scores[blocker]:.1f}"


def _details(antwort: dict, aufgabe: str) -> dict:
    """The structured output of one team task, as the team card stores it."""
    return next((t["details"][aufgabe] for t in antwort.get("team", []) if aufgabe in t.get("details", {})), {})


def _sheets_after_summary(pdf: "CommunicationSheets", antwort: dict, steckbrief: str, company: str) -> None:
    pdf.sheet("Kommunikationsblatt KI-Strategie", "Methodenkatalog S. 17 (1.2.4)", company,
              strategy_sections(antwort, steckbrief))
    pdf.sheet("Kommunikationsblatt KI-Ideen", "Methodenkatalog S. 33 (1.3.3.6)", company, idea_sections(antwort))
    for schritt_id, vorlage, blatt in blatt_pages(antwort):
        pdf.sheet(vorlage["titel"], f"{vorlage['quelle']} ({schritt_id})", company, blatt_sections(blatt, vorlage))


def chart_sections(antwort: dict) -> list[tuple[str, go.Figure]]:
    """The two charts of the result page, where the answer has their data."""
    sections = []
    if antwort.get("reifegrad"):
        sections.append(("Reifegrad je Dimension", results.maturity_radar(antwort["reifegrad"])))
    if antwort.get("roadmap"):
        sections.append(("Auswirkung × Machbarkeit", results.priority_matrix(antwort["roadmap"])))
    return sections


def figure_png(figure: go.Figure) -> bytes | None:
    """PNG of a Plotly chart; None when kaleido or Chrome is missing, the page then says so in one line."""
    try:
        with warnings.catch_warnings():  # plotly warns that the shared Chrome ignores its per-call options
            warnings.simplefilter("ignore", UserWarning)
            return figure.to_image(format="png", width=CHART_PX[0], height=CHART_PX[1], scale=2)
    except Exception:  # kaleido raises its own errors for a missing Chrome; the PDF must still download
        logger.warning("chart export failed, PDF without chart", exc_info=True)
        return None


@contextmanager
def _chart_browser():
    """One Chrome for every chart of the PDF instead of one start per chart (about 5 s each)."""
    try:
        import kaleido
        kaleido.start_sync_server(silence_warnings=True)
    except Exception:  # no kaleido: figure_png fails per chart and the PDF stays text only
        yield
        return
    try:
        yield
    finally:
        kaleido.stop_sync_server(silence_warnings=True)


def blatt_pages(antwort: dict) -> list[tuple[str, dict, dict]]:
    """(schritt_id, Vorlage, Methodenblatt) for every sheet in the answer, in the order of content/vorlagen.json."""
    blaetter = antwort.get("methodenblaetter", {})
    if not blaetter:
        return []
    vorlagen = json.loads(VORLAGEN_PATH.read_text(encoding="utf-8"))
    return [(schritt_id, vorlage, blaetter[schritt_id]) for schritt_id, vorlage in vorlagen.items()
            if schritt_id in blaetter and schritt_id not in COMPUTED_STEPS]


def blatt_sections(blatt: dict, vorlage: dict) -> list[tuple[str, str]]:
    """Every template type as text sections; a matrix also as its chart.
    ponytail: graph and abfolge print as text (the app draws them with Graphviz and HTML, not Plotly)."""
    inhalt = blatt["inhalt"]
    match inhalt["typ"]:
        case "raster":
            eintraege = {feld["titel"]: feld["eintraege"] for feld in inhalt["felder"]}
            sections = [(titel, _bullets(eintraege.get(titel, []))) for titel in vorlage["felder"]]
        case "tabelle":
            erste, *weitere = vorlage["spalten"]
            sections = [(f"{erste}: {zeile[0]}",
                         " · ".join(f"{spalte}: {wert}" for spalte, wert in zip(weitere, zeile[1:]) if wert)
                         or STILL_OPEN) for zeile in inhalt["zeilen"]]
        case "matrix":
            sections = [("Matrix", blatt_view.matrix_figure(blatt, vorlage))]
            sections += [(punkt["name"], _matrix_values(punkt, vorlage["achsen"])) for punkt in inhalt["punkte"]]
        case "graph":
            labels = {knoten["id"]: knoten["label"] for knoten in inhalt["knoten"]}
            sections = [(gruppe, _bullets([k["label"] for k in inhalt["knoten"] if k["gruppe"] == gruppe]))
                        for gruppe in vorlage["gruppen"]]
            sections.append(("Verbindungen", _bullets([_edge(kante, labels) for kante in inhalt["kanten"]])))
        case "abfolge":
            sections = [(f"{nummer}. {karte['titel']}" + (f" ({karte['spalte']})" if karte.get("spalte") else ""),
                         karte["text"] or STILL_OPEN) for nummer, karte in enumerate(inhalt["karten"], 1)]
    if blatt.get("annahmen"):
        sections.append(("Annahmen", _bullets(blatt["annahmen"])))
    return sections


def summary_sections(antwort: dict) -> list[tuple[str, str]]:
    """Page 1: what a manager reads first (prompt 2.10, «eine Seite Zusammenfassung zuerst»)."""
    business_case = antwort.get("business_case") or {}
    reifegrad = antwort.get("reifegrad", {})
    maturity = "\n".join(f"{d}: {v['score']:.1f} ({v['stufe']})" for d, v in reifegrad.items())
    roadmap = [f"{rank}. {e['name']} ({e['quadrant']}, Schritt {e['schritt_id']}, {e['umsetzungstyp']})"
               for rank, e in enumerate(antwort.get("roadmap", []), 1)]
    next_steps = antwort.get("naechste_schritte", [])[:SUMMARY_STEPS]
    return [
        ("Ergebnis", antwort.get("ergebnis") or STILL_OPEN),
        ("Reifegrad (berechnet)", maturity or STILL_OPEN),
        ("Roadmap, Quick Wins zuerst", "\n".join(roadmap) or STILL_OPEN),
        ("Business Case (berechnet)", f"{_value_summary(business_case)}."),
        ("Entscheid", business_case.get("entscheid") or "Erst nach Prozess- und Aufgabenebene"),
        ("Nächste Schritte", "\n".join(f"{i}. {step}" for i, step in enumerate(next_steps, 1)) or STILL_OPEN),
    ]


def strategy_sections(antwort: dict, steckbrief: str) -> list[tuple[str, str]]:
    business_case = antwort.get("business_case") or {}
    reifegrad = antwort.get("reifegrad", {})
    maturity = " · ".join(f"{d} {v['score']:.1f} ({v['stufe']})" for d, v in reifegrad.items())
    potentials = [f"{e['name']} ({e['quadrant']}, Schritt {e['schritt_id']}, {e['umsetzungstyp']})"
                  for e in antwort.get("roadmap", [])]
    top_idea = best_ai_option(antwort.get("roadmap", []))
    next_steps = antwort.get("naechste_schritte", [])
    decision = (f"{business_case.get('entscheid', '–')} für «{top_idea['name'] if top_idea else '–'}»: "
                f"{_value_summary(business_case)}.")
    if next_steps:
        decision += f"\nNächster Schritt: {next_steps[0]}"
    return [
        ("Strategic Objectives", antwort.get("ergebnis") or STILL_OPEN),
        ("Scope", "\n".join(part for part in (steckbrief, f"Reifegrad: {maturity}" if maturity else "") if part)
         or STILL_OPEN),
        ("AI Potentials", _bullets(potentials)),
        ("KPIs & Success Measures", _bullets(business_case.get("kpis", []))),
        ("Strategic Measures", _bullets(next_steps)),
        ("Cause-Effect", antwort.get("begruendung") or STILL_OPEN),
        ("Decision / Next Steps", decision),
    ]


def idea_sections(antwort: dict) -> list[tuple[str, str]]:
    """The output has no field for the human-AI pattern; the sheet names the method step that settles it."""
    business_case = antwort.get("business_case") or {}
    reifegrad = antwort.get("reifegrad", {})
    top_idea = best_ai_option(antwort.get("roadmap", []))
    problem = f"{top_idea['name']}: {antwort.get('begruendung', '')}" if top_idea else STILL_OPEN
    pattern = STILL_OPEN
    if top_idea:
        pattern = (f"{top_idea['umsetzungstyp']}. Rollen von Mensch und KI noch offen, zu klären in der "
                   "Mensch-KI-Rollenwerkstatt (Methodenkatalog S. 30, 1.3.3.3).")
    kpis = business_case.get("kpis", [])
    return [
        ("Problem", problem),
        ("Human-AI-Pattern", pattern),
        ("Data", _dimension_text("Daten", reifegrad)),
        ("Knowledge", _dimension_text("Skills", reifegrad)),
        ("Benefit / Value", f"{_value_summary(business_case)}." + (f"\nKPI: {kpis[0]}" if kpis else "")),
        ("Risks", _bullets(business_case.get("risiken", []))),
        ("Mitigation", _bullets(business_case.get("mitigation", []))),
    ]


def best_ai_option(roadmap: list[dict]) -> dict | None:
    """First roadmap entry that is an AI option, not an accompanying measure (same rule as agents/pythia.py)."""
    ai_options = [entry for entry in roadmap if entry.get("umsetzungstyp", "").lower() != "massnahme"]
    return (ai_options or roadmap or [None])[0]


class CommunicationSheets(FPDF):
    def __init__(self):
        super().__init__(format="A4")
        self.set_margins(PAGE_MARGIN_MM, 16, PAGE_MARGIN_MM)
        self.set_auto_page_break(auto=True, margin=PAGE_MARGIN_MM)
        self.typeface = self._register_fonts()
        self.title_typeface = self._register_title_font()
        self.template_source = ""

    def sheet(self, title: str, template_source: str, company: str,
              sections: list[tuple[str, str | go.Figure]]) -> None:
        self.add_page()  # draws the previous page's footer, so the new source is set only afterwards
        self.template_source = template_source
        self._color("text")
        self.set_font(self.title_typeface, "" if self.title_typeface != self.typeface else "B", 20)
        self.cell(0, 10, self.clean(title), new_x="LMARGIN", new_y="NEXT")
        self._fill("accent")
        self.rect(self.l_margin, self.get_y() + 1, *YELLOW_RULE_MM, style="F")
        self.ln(5)
        if company:
            self._color("text_secondary")
            self.set_font(self.typeface, "", 10)
            self.cell(0, 6, self.clean(company), new_x="LMARGIN", new_y="NEXT")
        self.ln(2)
        for heading, body in sections:
            self._section(heading, body)

    def header(self) -> None:
        """Logo left, project title right, as in the app's tools header."""
        top = self.get_y()
        self.image(str(LOGO_PATH), x=self.l_margin, y=top, h=LOGO_HEIGHT_MM)
        self.set_xy(self.l_margin, top + 1)
        self._color("text")
        self.set_font(self.typeface, "B", 11)
        self.cell(0, 6, "Pythia", align="R", new_x="LMARGIN", new_y="NEXT")
        self._color("text_secondary")
        self.set_font(self.typeface, "", 8)
        self.cell(0, 4, self.clean("KI-Berater für KMU"), align="R", new_x="LMARGIN", new_y="NEXT")
        self.set_y(top + LOGO_HEIGHT_MM + 1.5)
        self._draw("line")
        self.line(self.l_margin, self.get_y(), self.w - self.r_margin, self.get_y())
        self.ln(5)

    def footer(self) -> None:
        self.set_y(-12)
        self._color("text_secondary")
        self.set_font(self.typeface, "", 8)
        label = self.template_source if self.template_source == SUMMARY_SOURCE else f"Vorlage: {self.template_source}"
        self.cell(0, 5, self.clean(f"{label} · erstellt mit Pythia"), align="L")
        self.cell(0, 5, f"{self.page_no()}", align="R")

    def clean(self, text: str) -> str:
        if self.typeface != FALLBACK_FAMILY:
            return text
        for character, replacement in LATIN1_REPLACEMENTS.items():
            text = text.replace(character, replacement)
        return text.encode("latin-1", errors="replace").decode("latin-1")

    def _section(self, heading: str, body: str | go.Figure) -> None:
        png = figure_png(body) if isinstance(body, go.Figure) else None
        height = self.epw * CHART_PX[1] / CHART_PX[0]
        if png and self.get_y() + 6 + height > self.page_break_trigger:
            self.add_page()  # heading and chart on one page
        self._color("text")
        self.set_font(self.typeface, "B", 10.5)
        self.cell(0, 6, self.clean(heading), new_x="LMARGIN", new_y="NEXT")
        self.set_font(self.typeface, "", 9.5)
        if png:
            self.image(io.BytesIO(png), x=self.l_margin, w=self.epw, h=height)
        else:
            text = CHART_MISSING if isinstance(body, go.Figure) else body
            self.multi_cell(0, LINE_HEIGHT_MM, self.clean(text), align="L", new_x="LMARGIN", new_y="NEXT")
        self._draw("line")
        self.line(self.l_margin, self.get_y() + 2, self.w - self.r_margin, self.get_y() + 2)
        self.ln(4)

    def _register_fonts(self) -> str:
        """Inter when its TTF files are in app/static/fonts, otherwise Helvetica."""
        paths = {style_code: FONT_DIR / name for style_code, name in INTER_FILES.items()}
        if not all(path.is_file() for path in paths.values()):
            return FALLBACK_FAMILY
        for style_code, path in paths.items():
            self.add_font("Inter", style_code, str(path))
        return "Inter"

    def _register_title_font(self) -> str:
        path = FONT_DIR / TITLE_FONT_FILE
        if self.typeface == FALLBACK_FAMILY or not path.is_file():
            return self.typeface
        self.add_font("InterBlack", "", str(path))
        return "InterBlack"

    def _color(self, token: str) -> None:
        self.set_text_color(*style.hex_to_rgb(tokens.COLORS[token]))

    def _fill(self, token: str) -> None:
        self.set_fill_color(*style.hex_to_rgb(tokens.COLORS[token]))

    def _draw(self, token: str) -> None:
        self.set_draw_color(*style.hex_to_rgb(tokens.COLORS[token]))


def _bullets(items: list[str]) -> str:
    return "\n".join(f"- {item}" for item in items) or STILL_OPEN


def _matrix_values(punkt: dict, achsen: dict) -> str:
    werte = [f"{achsen['x']} {punkt['x']:g}", f"{achsen['y']} {punkt['y']:g}"]
    if punkt.get("groesse") is not None:
        werte.append(f"{achsen['groesse']} {punkt['groesse']:g}")
    return " · ".join(werte) + f" (Skala 1-5)\n{punkt['begruendung']}"


def _edge(kante: dict, labels: dict[str, str]) -> str:
    text = f"{labels.get(kante['von'], kante['von'])} -> {labels.get(kante['nach'], kante['nach'])}"
    return f"{text} ({kante['label']})" if kante.get("label") else text


NO_BUSINESS_CASE = "Noch kein Business Case: die Mengen dafür liefert der Workshop der Prozessebene"


def _value_summary(business_case: dict) -> str:
    if not business_case:  # run stopped at the Unternehmensebene
        return NO_BUSINESS_CASE
    return (f"Ersparnis {chf(business_case.get('ersparnis_jahr'))} pro Jahr, "
            f"Amortisation {months(business_case.get('amortisation_monate'))}, "
            f"ROI nach 3 Jahren {roi_percent(business_case.get('roi_3j'))}")


def _dimension_text(dimension: str, reifegrad: dict) -> str:
    value = reifegrad.get(dimension)
    if not value:
        return STILL_OPEN
    return f"{dimension} {value['score']:.1f} ({value['stufe']}): {value.get('begruendung', '')}"
