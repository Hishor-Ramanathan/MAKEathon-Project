from tools.roi_calc import handler, roi_calc

REFERENCE_CASE = {  # Präzision AG, ROI calculator in sheet tab «Build-Plan 24.10.»
    "stunden_pro_woche": 20, "zeitersparnis": 0.4, "stundensatz": 80,
    "wochen": 46, "einmalkosten": 15000, "laufende_kosten": 3000,
}


def test_reference_case_matches_sheet_calculator():
    assert handler(REFERENCE_CASE, None) == {
        "ersparnis_jahr": 29440, "netto_jahr": 26440, "amortisation_monate": 6.8, "roi_3j": 4.288,
    }


def test_weeks_default_to_46():
    without_weeks = {k: v for k, v in REFERENCE_CASE.items() if k != "wochen"}
    assert handler(without_weeks, None)["ersparnis_jahr"] == 29440


def test_no_payback_when_running_costs_eat_the_savings():
    result = roi_calc(stunden_pro_woche=1, zeitersparnis=0.1, stundensatz=50,
                      einmalkosten=5000, laufende_kosten=3000)
    assert result["amortisation_monate"] is None


def test_no_roi_without_one_off_cost():
    result = roi_calc(stunden_pro_woche=20, zeitersparnis=0.4, stundensatz=80,
                      einmalkosten=0, laufende_kosten=3000)
    assert result["roi_3j"] is None


def test_time_saving_above_one_is_rejected():
    assert "zeitersparnis" in handler({**REFERENCE_CASE, "zeitersparnis": 40}, None)["error"]


def test_missing_field_is_rejected():
    assert "stundensatz" in handler({**REFERENCE_CASE, "stundensatz": None}, None)["error"]


def test_non_finite_number_is_rejected():
    assert "endliche Zahl" in handler({**REFERENCE_CASE, "stundensatz": float("nan")}, None)["error"]
    assert "endliche Zahl" in handler({**REFERENCE_CASE, "stundensatz": 10**400}, None)["error"]
