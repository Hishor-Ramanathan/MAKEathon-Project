"""Savings, payback and 3-year ROI of one AI option (Pythia extension refining matrix 1.3.3.4).

Must match the ROI calculator in the sheet tab «Build-Plan 24.10.» exactly.
"""
from tools.common import ToolInputError, lambda_handler_for, require_number, round_half_up

DEFAULT_WORK_WEEKS = 46
ROI_YEARS = 3


def roi_calc(
    stunden_pro_woche: float,
    zeitersparnis: float,
    stundensatz: float,
    einmalkosten: float,
    laufende_kosten: float,
    wochen: float = DEFAULT_WORK_WEEKS,
) -> dict:
    """Payback is None when the option never earns back its running costs; ROI is None without a one-off cost."""
    savings_per_year = stunden_pro_woche * zeitersparnis * stundensatz * wochen
    net_per_year = savings_per_year - laufende_kosten
    payback_months = round_half_up(einmalkosten / (net_per_year / 12), 1) if net_per_year > 0 else None
    roi = round_half_up((ROI_YEARS * net_per_year - einmalkosten) / einmalkosten, 3) if einmalkosten else None
    return {
        "ersparnis_jahr": int(round_half_up(savings_per_year, 0)),
        "netto_jahr": int(round_half_up(net_per_year, 0)),
        "amortisation_monate": payback_months,
        "roi_3j": roi,
    }


def _compute(payload: dict) -> dict:
    return roi_calc(
        stunden_pro_woche=require_number("stunden_pro_woche", payload.get("stunden_pro_woche"), 0),
        zeitersparnis=require_number("zeitersparnis", payload.get("zeitersparnis"), 0, 1),
        stundensatz=require_number("stundensatz", payload.get("stundensatz"), 0),
        einmalkosten=require_number("einmalkosten", payload.get("einmalkosten"), 0),
        laufende_kosten=require_number("laufende_kosten", payload.get("laufende_kosten"), 0),
        wochen=require_number("wochen", payload.get("wochen", DEFAULT_WORK_WEEKS), 1, 52),
    )


handler = lambda_handler_for(_compute)
