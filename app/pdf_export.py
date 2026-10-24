"""Two communication sheets as PDF: KI-Strategie (method step 1.2.4) and KI-Ideen (1.3.3.6)."""
from pathlib import Path

from fpdf import FPDF

import style
from formatting import chf, months, roi_percent

FONT_DIR = Path(__file__).resolve().parent / "assets" / "fonts"
INTER_FILES = {"": "Inter-Regular.ttf", "B": "Inter-Bold.ttf"}
FALLBACK_FAMILY = "Helvetica"
# Helvetica is a core PDF font limited to Latin-1; these characters would make fpdf2 raise.
LATIN1_REPLACEMENTS = {"–": "-", "—": "-", "‘": "'", "’": "'", "“": '"', "”": '"', "…": "...",
                       "≥": ">=", "≤": "<=", "→": "->", "×": "x", "•": "-", " ": " "}
STILL_OPEN = "Noch offen."
PAGE_MARGIN_MM = 18
YELLOW_RULE_MM = (21, 1.1)  # the 80 x 4 px H1 rule of the app
LINE_HEIGHT_MM = 5


def communication_sheets_pdf(antwort: dict, steckbrief: str) -> bytes:
    pdf = CommunicationSheets()
    pdf.sheet("Kommunikationsblatt KI-Strategie", "Methodenkatalog S. 17 (1.2.4)", company_name(steckbrief),
              strategy_sections(antwort, steckbrief))
    pdf.sheet("Kommunikationsblatt KI-Ideen", "Methodenkatalog S. 33 (1.3.3.6)", company_name(steckbrief),
              idea_sections(antwort))
    return bytes(pdf.output())


def strategy_sections(antwort: dict, steckbrief: str) -> list[tuple[str, str]]:
    business_case = antwort.get("business_case", {})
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
    business_case = antwort.get("business_case", {})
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


def company_name(steckbrief: str) -> str:
    """The Steckbrief opens with "<Firma>, <Ort>." by convention (demo case, eval/testcases.csv)."""
    return steckbrief.split(". ")[0][:90] if steckbrief else ""


class CommunicationSheets(FPDF):
    def __init__(self):
        super().__init__(format="A4")
        self.set_margins(PAGE_MARGIN_MM, 16, PAGE_MARGIN_MM)
        self.set_auto_page_break(auto=True, margin=PAGE_MARGIN_MM)
        self.typeface = self._register_fonts()
        self.template_source = ""

    def sheet(self, title: str, template_source: str, company: str, sections: list[tuple[str, str]]) -> None:
        self.add_page()  # draws the previous page's footer, so the new source is set only afterwards
        self.template_source = template_source
        self._color("text")
        self.set_font(self.typeface, "B", 20)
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
        self._color("text")
        self.set_font(self.typeface, "B", 11)
        self.cell(self.get_string_width("Pythia") + 2, 6, "Pythia")
        self._color("text_secondary")
        self.set_font(self.typeface, "", 9)
        self.cell(0, 6, self.clean("KI-Adoptions-Copilot für KMU"), new_x="LMARGIN", new_y="NEXT")
        self._draw("line")
        self.line(self.l_margin, self.get_y() + 1, self.w - self.r_margin, self.get_y() + 1)
        self.ln(5)

    def footer(self) -> None:
        self.set_y(-12)
        self._color("text_secondary")
        self.set_font(self.typeface, "", 8)
        self.cell(0, 5, self.clean(f"Vorlage: {self.template_source} · erstellt mit Pythia"), align="L")
        self.cell(0, 5, f"{self.page_no()}", align="R")

    def clean(self, text: str) -> str:
        if self.typeface != FALLBACK_FAMILY:
            return text
        for character, replacement in LATIN1_REPLACEMENTS.items():
            text = text.replace(character, replacement)
        return text.encode("latin-1", errors="replace").decode("latin-1")

    def _section(self, heading: str, body: str) -> None:
        self._color("text")
        self.set_font(self.typeface, "B", 10.5)
        self.cell(0, 6, self.clean(heading), new_x="LMARGIN", new_y="NEXT")
        self.set_font(self.typeface, "", 9.5)
        self.multi_cell(0, LINE_HEIGHT_MM, self.clean(body), align="L", new_x="LMARGIN", new_y="NEXT")
        self._draw("line")
        self.line(self.l_margin, self.get_y() + 2, self.w - self.r_margin, self.get_y() + 2)
        self.ln(4)

    def _register_fonts(self) -> str:
        """Inter when its TTF files are in app/assets/fonts, otherwise Helvetica."""
        paths = {style_code: FONT_DIR / name for style_code, name in INTER_FILES.items()}
        if not all(path.is_file() for path in paths.values()):
            return FALLBACK_FAMILY
        for style_code, path in paths.items():
            self.add_font("Inter", style_code, str(path))
        return "Inter"

    def _color(self, token: str) -> None:
        self.set_text_color(*style.hex_to_rgb(style.COLORS[token]))

    def _fill(self, token: str) -> None:
        self.set_fill_color(*style.hex_to_rgb(style.COLORS[token]))

    def _draw(self, token: str) -> None:
        self.set_draw_color(*style.hex_to_rgb(style.COLORS[token]))


def _bullets(items: list[str]) -> str:
    return "\n".join(f"- {item}" for item in items) or STILL_OPEN


def _value_summary(business_case: dict) -> str:
    return (f"Ersparnis {chf(business_case.get('ersparnis_jahr'))} pro Jahr, "
            f"Amortisation {months(business_case.get('amortisation_monate'))}, "
            f"ROI nach 3 Jahren {roi_percent(business_case.get('roi_3j'))}")


def _dimension_text(dimension: str, reifegrad: dict) -> str:
    value = reifegrad.get(dimension)
    if not value:
        return STILL_OPEN
    return f"{dimension} {value['score']:.1f} ({value['stufe']}): {value.get('begruendung', '')}"
