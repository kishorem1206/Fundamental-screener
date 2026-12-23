"""Fixes from the TANLA report review (2026-12-06): payable days vs the cash conversion cycle, net debt across
dates, revenue per employee's unit, the deleveraging catalyst, conviction vs wording."""
from app.fundamental.calculations.balance_sheet_intelligence import snapshot
from app.fundamental.calculations.balance_sheet_intelligence.working_capital import compute_working_capital_blend
from app.llm.ai_schema import check_conviction
from app.fundamental.pipeline import risks_catalysts
from app.fundamental.sectors.it_services import ITServicesSector

SCREENER = {"debtor_days": {"2025-03-31": 76.0, "2026-03-31": 82.0},
            "cash_conversion_cycle": {"2025-03-31": 76.0, "2026-03-31": 82.0}}   # no days_payable: cycle = debtor days
YAHOO = {"receivable_days_series": {"FY2026": 81.6}, "payable_days_series": {"FY2025": 81.2, "FY2026": 88.3}}


def test_filed_payable_days_are_netted_from_screener_cycle():
    wc = compute_working_capital_blend(YAHOO, SCREENER, nse_payable_days={"2026-03-31": 56.1})
    lp = wc["latest_period"]
    assert wc["dpo_series"][lp] == 56.1                      # 678.76 / 4,417.71 × 365, not Yahoo's 88.3
    assert wc["ccc_latest"] == 25.9                          # 82 − 56.1
    assert wc["ccc_payables_basis"] == "filed_payables"
    assert wc["dpo_source_latest"] == "NSE XBRL trade payables"


def test_yahoo_payable_days_not_shown_beside_a_cycle_that_leaves_them_out():
    wc = compute_working_capital_blend(YAHOO, SCREENER, nse_payable_days={"2026-03-31": 56.1})
    assert not any(k.endswith("2025") or k.startswith("2025") for k in wc["dpo_series"])   # FY25 had only Yahoo's 81.2
    assert any(v == 76.0 for k, v in wc["ccc_series"].items() if "2025" in k)               # Screener's cycle kept


def test_screener_payable_days_keep_screener_cycle():
    screener = {**SCREENER, "days_payable": {"2026-03-31": 40.0}, "cash_conversion_cycle": {"2026-03-31": 42.0}}
    wc = compute_working_capital_blend(YAHOO, screener, nse_payable_days={"2026-03-31": 56.1})
    assert wc["dpo_series"][wc["latest_period"]] == 40.0 and wc["ccc_latest"] == 42.0
    assert wc["ccc_payables_basis"] == "screener"


def test_half_year_column_is_not_a_fiscal_year_end():
    series = {"total_assets": {"2025-03-31": 1, "2026-03-31": 1, "2026-09-30": 1}}
    assert snapshot.is_fiscal_year_end(series, "2026-03-31")
    assert not snapshot.is_fiscal_year_end(series, "2026-09-30")
    dec = {"total_assets": {"2024-12-31": 1, "2025-12-31": 1, "2026-06-30": 1}}
    assert snapshot.is_fiscal_year_end(dec, "2025-12-31") and not snapshot.is_fiscal_year_end(dec, "2026-06-30")


def test_revenue_per_employee_not_made_from_rupees():
    data = {"company_info": {"employees": 1043}, "income": {"revenue": {"FY2026": 4.41771e10}}}
    assert ITServicesSector()._compute_special_metric("revenue_per_employee", {}, data) is None


def test_it_debt_metric_labelled_gross():
    m = next(m for m in ITServicesSector().key_metrics() if m.name == "debt_to_equity")
    assert "Net" not in m.label and "gross" in m.label


def _statements(borrowings: tuple[float, float]) -> dict:
    """Two fiscal years of Screener's statements, as `screener_statements.load` gives them (₹ Cr)."""
    row = {"sales": 1000.0, "ebitda": 200.0, "equity_capital": 10.0, "reserves": 500.0, "total_assets": 2000.0}
    return {"basis": "CONSOLIDATED", "years": ["2025-03-31", "2026-03-31"], "ttm": {}, "balance_date": "2026-03-31",
            "rows": {"2025-03-31": {**row, "borrowings": borrowings[0]}, "2026-03-31": {**row, "borrowings": borrowings[1]}}}


def test_falling_debt_needs_borrowings_that_fell():
    """TANLA had next to no debt, and Cholamandalam's debt/equity fell only because it issued shares (23 Dec 2026): neither is a catalyst."""
    def given(borrowings):
        return any(c["title"] == "Falling Debt" for c in risks_catalysts.catalysts({"debt_trend": "IMPROVING"}, "Information Technology", _statements(borrowings)))
    assert given((300.0, 200.0))
    assert not given((200.0, 300.0))        # borrowings rose
    assert not given((60.0, 20.0))          # under 5% of the assets to begin with
    assert not risks_catalysts.catalysts({"debt_trend": "IMPROVING"}, "Information Technology", None)      # no statements: no claim


def test_hedged_summary_lowers_high_conviction():
    out = check_conviction({"conviction": "HIGH", "executive_summary": "It is a cautiously attractive investment."})
    assert out["conviction"] == "MEDIUM" and out["_checks"][-1]["check"] == "conviction"
    same = {"conviction": "HIGH", "executive_summary": "Strong franchise at a fair price."}
    assert check_conviction(same) is same
