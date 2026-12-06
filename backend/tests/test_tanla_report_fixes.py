"""Fixes from the TANLA report review (2026-12-06): payable days vs the cash conversion cycle, net debt across
dates, revenue per employee's unit, the deleveraging catalyst, conviction vs wording."""
from app.fundamental.calculations.balance_sheet_intelligence import snapshot
from app.fundamental.calculations.balance_sheet_intelligence.working_capital import compute_working_capital_blend
from app.llm.ai_schema import check_conviction
from app.fundamental.pipeline.orchestrator import _has_net_cash, _identify_catalysts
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


def test_no_deleveraging_catalyst_with_net_cash():
    net_cash = {"debt_trend": "IMPROVING", "net_debt": -6.953e9}
    assert _has_net_cash(net_cash)
    assert not any(c["title"] == "Deleveraging" for c in _identify_catalysts(net_cash, {}))
    assert any(c["title"] == "Deleveraging" for c in _identify_catalysts({"debt_trend": "IMPROVING", "net_debt": 5e9}, {}))


def test_hedged_summary_lowers_high_conviction():
    out = check_conviction({"conviction": "HIGH", "executive_summary": "It is a cautiously attractive investment."})
    assert out["conviction"] == "MEDIUM" and out["_checks"][-1]["check"] == "conviction"
    same = {"conviction": "HIGH", "executive_summary": "Strong franchise at a fair price."}
    assert check_conviction(same) is same
