"""NSE "Software Products" companies are scored by the IT framework, but services-only red flags (the 12-16% EBIT
"Below-Par" band, attrition) and the billed-headcount driver are not shown for them (user decision, 6 Dec 2026).
Scores, weights and thresholds are unchanged; red flags feed no score."""
from __future__ import annotations

from app.fundamental.bie.sector import DEFAULT_DRIVER, DRIVERS
from app.fundamental.sectors.it_services import ITServicesSector

FW = ITServicesSector()
PRODUCTS, SERVICES = "Software Products", "Computers - Software & Consulting"


def _titles(metrics: dict, basic_industry: str | None) -> set[str]:
    return {r["title"] for r in FW.identify_risks(metrics, {}, basic_industry=basic_industry)}


def test_tanla_ebit_margin_has_no_services_flag():
    assert "Below-Par EBIT Margin" not in _titles({"ebit_margin": 13.67}, PRODUCTS)


def test_services_company_still_gets_it():
    assert "Below-Par EBIT Margin" in _titles({"ebit_margin": 14.0}, SERVICES)


def test_basic_industry_match_ignores_case_and_spaces():
    assert "Below-Par EBIT Margin" not in _titles({"ebit_margin": 14.0}, "  software products ")


def test_attrition_flags_are_services_only():
    assert "Very High Attrition" in _titles({"attrition_rate": 25.0}, SERVICES)
    assert "Very High Attrition" not in _titles({"attrition_rate": 25.0}, PRODUCTS)
    assert "Elevated Attrition" not in _titles({"attrition_rate": 20.0}, PRODUCTS)


def test_other_rules_still_apply_to_software_products():
    t = _titles({"ebit_margin": 10.0, "fcf_to_pat": 40.0, "revenue_cagr_3y": 3.0, "debt_to_equity": 0.8}, PRODUCTS)
    assert {"Very Low EBIT Margin", "Low Cash Conversion for IT", "Weak Revenue Growth", "Unusual Leverage for IT"} <= t


def test_unknown_basic_industry_keeps_every_rule():
    assert FW.red_flag_rules_for(None) == FW.red_flag_rules()
    assert len(FW.red_flag_rules_for(SERVICES)) == len(FW.red_flag_rules()) == 8
    assert len(FW.red_flag_rules_for(PRODUCTS)) == 5


def test_identify_risks_default_is_unchanged():
    """Callers that pass no basic industry (other frameworks, other code paths) see every rule, as before."""
    assert "Below-Par EBIT Margin" in {r["title"] for r in FW.identify_risks({"ebit_margin": 14.0}, {})}


def _driver(basic_industry: str | None, sector: str | None):
    """Same lookup as reporting/research_more.py and fundamental/bie/report/builder.py: basic industry first, then sector."""
    key = basic_industry if basic_industry in DRIVERS else sector if sector in DRIVERS else None
    return DRIVERS.get(key, DEFAULT_DRIVER) if key else DEFAULT_DRIVER


def test_software_products_driver_is_not_billed_headcount():
    formula, drivers = _driver(PRODUCTS, "Information Technology")
    assert "headcount" not in formula and formula.startswith("Revenue = customers × usage or licences")
    assert "Net revenue retention" in drivers


def test_it_services_driver_unchanged():
    assert _driver(SERVICES, "Information Technology")[0] == "Revenue = billed headcount × utilisation × realisation per person"
