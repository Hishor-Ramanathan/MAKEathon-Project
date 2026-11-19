"""Swiss number formats and text snippets shared by the results panel and the PDF."""

MISSING = "–"


def chf(amount: float | None) -> str:
    """29440 -> "29'440 CHF" (Swiss thousands separator)."""
    return MISSING if amount is None else f"{amount:,.0f} CHF".replace(",", "'")


def months(value: float | None) -> str:
    """None means the investment never pays back (roi_calc: netto_jahr <= 0)."""
    return "keine Amortisation" if value is None else f"{value:.1f} Monate"


def roi_percent(factor: float | None) -> str:
    """roi_calc returns a factor: 4.288 -> "429 %"."""
    return MISSING if factor is None else f"{factor * 100:.0f} %"


def source(quelle: dict) -> str:
    """{"dokument": "Praxisleitfaden", "seite": "356–358"} -> "Praxisleitfaden, S. 356–358"."""
    page = str(quelle.get("seite", "")).strip()
    if page and not page.startswith("S."):
        page = f"S. {page}"
    return ", ".join(part for part in (quelle.get("dokument", ""), page) if part)


def company_name(steckbrief: str) -> str:
    """The Steckbrief opens with "<Firma>, <Ort>." by convention (demo case, eval/testcases.csv); the Fragebogen
    names the company in its line «- Unternehmensinformationen: …». A Quick-Check names none: empty, so the page
    says «Ihr Unternehmen»."""
    if not steckbrief or steckbrief.startswith("Ich habe den Quick-Check"):
        return ""
    if steckbrief.startswith("Angaben aus dem Methoden-Fragebogen"):
        line = next((line for line in steckbrief.splitlines() if line.startswith("- Unternehmensinformationen: ")), "")
        steckbrief = line.removeprefix("- Unternehmensinformationen: ")
    return steckbrief.split(". ")[0][:90]
