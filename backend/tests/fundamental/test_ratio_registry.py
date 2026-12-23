"""I1: ratio definitions and the calculator. Definitions cover every label of the reference page; a figure is never
made from a mixed basis, a shorter window, a trailing-12-month row or a meaningless denominator."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from app.fundamental.ratios import registry
from app.fundamental.ratios.calculator import CONSOLIDATED, ENTITY, FORMULAS, STANDALONE, Series, compute, load, valuation, years_before

FY = "2026-03-31"
APPENDIX = Path(__file__).resolve().parents[3] / "docs" / "audits" / "industry-ratios" / "appendix"


def series(**kw) -> Series:
    """Values newest first, one per fiscal year ending 31 March 2026, 2025, ..."""
    return Series(CONSOLIDATED, {k: {years_before(FY, i): float(x) for i, x in enumerate(v) if x is not None} for k, v in kw.items()})


# ── registry ──────────────────────────────────────────────────────────────────
def test_every_page_label_has_one_definition():
    labels = set(json.loads((APPENDIX / "ratio_dictionary.json").read_text()))
    assert len(labels) == 66
    assert {x for x in labels if registry.id_for_page_label(x) is None} == set()


def test_every_calculated_ratio_has_a_formula_and_nothing_else_does():
    assert set(FORMULAS) == {r.id for r in registry.ratios().values() if r.kind == "calculated"}
    assert set(ENTITY) == {r.id for r in registry.ratios().values() if r.kind == "entity"}


def test_house_rules_hold():
    r = registry.ratios()
    assert (r["roce_reported"].kind, r["roce_reported"].key) == ("provider", "bs_ratio_roce_percent")   # ROCE from Screener only
    assert not [x for x in r if "credit" in x or "rating" in x.split("_")]                                                          # credit ratings: never
    for x in ("working_capital_days", "receivable_days", "cash_conversion_cycle", "pe", "pb", "ev_to_ebitda"):
        assert r[x].direction == "context"                                                              # never ranked
    assert r["ebitda_margin"].provider == "NSE" and r["opm_reported"].provider == "SCREENER"            # OPM never stands in for it


def test_source_classes_match_the_register():
    register = (APPENDIX.parent / "SOURCE_VERIFICATION_REGISTER.md").read_text()
    missing = {r.ref for r in registry.ratios().values() if f"| {r.ref} |" not in register}
    assert missing == set()


# ── calculator ────────────────────────────────────────────────────────────────
@pytest.mark.parametrize("ratio, kw, want", [
    ("ebit_margin", dict(pnl_operating_profit=[30], pnl_depreciation=[10], pnl_sales=[200]), 10.0),
    ("ocf_to_operating_profit", dict(cf_operating_cash_flow=[24], pnl_operating_profit=[30]), 0.8),
    ("revenue_growth_yoy", dict(pnl_sales=[120, 100]), 20.0),
    ("revenue_cagr_5y", dict(pnl_sales=[161.051, 1, 1, 1, 1, 100]), 10.0),
    ("asset_turnover_avg", dict(pnl_sales=[300], total_assets=[200, 100]), 2.0),
    ("roe_avg", dict(pnl_net_profit=[15], equity_capital=[10, 10], reserves=[110, 70]), 15.0),
    ("debt_to_equity", dict(borrowings=[50], equity_capital=[10], reserves=[90]), 0.5),
    ("interest_coverage", dict(pnl_operating_profit=[30], pnl_other_income=[5], pnl_depreciation=[15], pnl_interest=[4]), 5.0),
    ("equity_to_assets", dict(equity_capital=[10], reserves=[90], total_assets=[1000]), 10.0),
    ("fcf_to_pat_5y", dict(cf_free_cash_flow=[8, 8, 8, 8, 8], pnl_net_profit=[10, 10, 10, 10, 10]), 0.8),
    ("roce_avg_5y", dict(bs_ratio_roce_percent=[10, 20, 30, 40, 50]), 30.0),
    ("margin_stability", dict(pnl_opm=[10, 10, 10, 10, 10]), 0.0),
    ("roa_5y", dict(pnl_net_profit=[2, 2, 2, 2, 2], total_assets=[100, 100, 100, 100, 100]), 2.0),
])
def test_formulas(ratio, kw, want):
    v = compute(ratio, series(**kw), FY)
    assert v.value == pytest.approx(want) and v.reason is None


@pytest.mark.parametrize("ratio, kw, reason", [
    ("ocf_to_operating_profit", dict(cf_operating_cash_flow=[24], pnl_operating_profit=[-30]), "zero or negative"),
    ("roe_avg", dict(pnl_net_profit=[15], equity_capital=[10, 10], reserves=[-110, 70]), "zero or negative"),
    ("debt_to_equity", dict(borrowings=[50], equity_capital=[10], reserves=[-90]), "zero or negative"),
    ("interest_coverage", dict(pnl_operating_profit=[30], pnl_other_income=[5], pnl_depreciation=[15], pnl_interest=[0]), "No interest"),
    ("pat_cagr_5y", dict(pnl_net_profit=[50, 1, 1, 1, 1, -10]), "zero or negative"),
    ("revenue_cagr_5y", dict(pnl_sales=[150, 140, 130, 120]), "5 fiscal years"),          # short history: no shorter window
    ("opm_avg_5y", dict(pnl_opm=[10, None, 10, 10, 10]), "in a row"),                      # a gap year
    ("asset_turnover_avg", dict(pnl_sales=[300], total_assets=[200]), "previous year"),
    ("ebitda_margin", dict(pnl_operating_profit=[30], pnl_sales=[200]), "Not in the results filing"),    # OPM is no substitute
    ("roce_avg_capital", dict(x_pbt=[1], x_finance_costs=[1], x_depreciation=[1], x_other_income=[0], x_assets=[9], x_current_liabilities=[1]), "previous year"),
    ("net_debt_to_ebitda", dict(x_pbt=[-9], x_finance_costs=[1], x_depreciation=[1], x_other_income=[0], x_debt_short=[1], x_debt_long=[1],
                                x_cash=[0], x_bank=[0], x_current_investments=[0]), "zero or negative"),
    ("rd_to_revenue", {}, "not stored"),
])
def test_no_figure_and_the_reason(ratio, kw, reason):
    v = compute(ratio, series(**kw), FY)
    assert v.value is None and reason in v.reason


FILED = dict(x_pbt=[100], x_finance_costs=[20], x_depreciation=[30], x_other_income=[10])      # EBITDA 140, operating income 110


@pytest.mark.parametrize("ratio, extra, want", [
    ("ebitda_margin", dict(x_revenue=[1000]), 14.0),
    ("roce_avg_capital", dict(x_assets=[900, 700], x_current_liabilities=[300, 200]), 20.0),
    ("ocf_to_ebitda", dict(x_ocf=[70]), 0.5),
    ("net_debt_to_ebitda", dict(x_debt_short=[50], x_debt_long=[250], x_cash=[10], x_bank=[5], x_current_investments=[5]), 2.0),
])
def test_formulas_from_the_nse_filing(ratio, extra, want):
    assert compute(ratio, series(**FILED, **extra), FY).value == pytest.approx(want)


def test_regulatory_figures_are_the_companys_own_and_a_zero_is_not_a_reading():
    alone = Series(STANDALONE, {"x_gnpa": {FY: 0.0115}, "x_nnpa": {FY: 0.0}, "x_solvency": {FY: 2.67}})
    assert compute("gross_npa", alone, FY).value == pytest.approx(1.15) and compute("solvency_ratio", alone, FY).value == 2.67
    assert compute("net_npa", alone, FY).value is None
    with pytest.raises(ValueError):
        compute("gross_npa", Series(CONSOLIDATED, {"x_gnpa": {FY: 0.0}}), FY)


def test_a_changed_year_end_is_not_compared_with_the_old_one():
    s = Series(CONSOLIDATED, {"pnl_sales": {"2026-03-31": 120.0, "2024-12-31": 100.0}})
    assert compute("revenue_growth_yoy", s, FY).value is None


def test_reported_figures_are_not_annual_statement_ratios():
    with pytest.raises(ValueError):
        compute("nim", series(), FY)


# ── stored data ───────────────────────────────────────────────────────────────
def test_load_keeps_bases_apart_and_leaves_ttm_out(db):
    got = load(db, ["NSE:MARUTI", "NSE:PTCIL"])
    assert set(got["NSE:MARUTI"]) == {CONSOLIDATED, STANDALONE}
    for s in got["NSE:MARUTI"].values():
        assert all(len(fy) == 10 and fy[4] == "-" for years in s.data.values() for fy in years)
    c, a = got["NSE:MARUTI"][CONSOLIDATED], got["NSE:MARUTI"][STANDALONE]
    assert c.at("pnl_sales", FY) != a.at("pnl_sales", FY)


def test_valuation_on_one_closing_price():
    s = series(**FILED, x_debt_short=[50e7], x_debt_long=[250e7], x_cash=[10e7], x_bank=[5e7], x_current_investments=[5e7],
               equity_capital=[10], reserves=[90])
    s.data |= {k: {FY: v[FY] * 1e7} for k, v in s.data.items() if k in FILED}          # filings are in rupees, market value in crore
    m = {"mcap": 1120.0, "pe": 22.5}
    assert [valuation(r, s, FY, m).value for r in ("pe", "pb", "ev_to_ebitda")] == [22.5, 11.2, 10.0]
    assert valuation("pe", s, FY, {"mcap": 1120.0, "pe": None}).value is None and valuation("pb", s, FY, None).value is None
