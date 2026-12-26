"""Core profit share: how much of profit before tax the business itself earned (post-implementation audit, finding 1).

Until 26 Dec 2026 this was revenue ÷ (revenue + other income), which rated any company with large sales "high quality" whatever its
profit was made of."""
import pytest

from app.fundamental.calculations.pl_intelligence.earnings_quality import compute_eqi, compute_non_core_income_ratios
from app.fundamental.calculations.pl_intelligence.scoring import score_m4_eqi


def year(revenue=1717.0, ebitda=321.0, depreciation=52.0, finance_cost=15.0, other_income=11.0, pbt=265.0, pat=193.0, exceptional_items=None):
    return dict(revenue=revenue, ebitda=ebitda, depreciation=depreciation, finance_cost=finance_cost, other_income=other_income, pbt=pbt, pat=pat, exceptional_items=exceptional_items)


def test_the_lohia_year_from_its_own_lines():
    r = compute_eqi(year(exceptional_items=-5.0))
    assert r["core_profit"] == 254.0 and r["eqi"] == pytest.approx(254 / 265, abs=1e-4)
    assert r["classification"] == "HIGH_QUALITY" and r["exceptional_after_tax"] == -5.0
    assert r["sales_share_of_income"] == pytest.approx(1717 / 1728, abs=1e-4)      # the old figure, kept under its own name


def test_large_sales_do_not_hide_a_profit_made_of_other_income():
    # Pine Labs FY26: ₹133 crore of the ₹137 crore profit before tax is other income; the old index said 95%
    r = compute_eqi(year(revenue=2700.0, ebitda=330.0, depreciation=290.0, finance_cost=36.0, other_income=133.0, pbt=137.0, pat=100.0))
    assert r["eqi"] < 0.05 and r["classification"] == "LOW_QUALITY_NON_CORE_DEPENDENT"
    assert score_m4_eqi(r["eqi"], r["classification"]) == 20.0


def test_a_third_of_profit_from_other_income_is_not_high_quality():
    r = compute_eqi(year(ebitda=250.0, depreciation=50.0, finance_cost=0.0, other_income=100.0, pbt=300.0))
    assert r["eqi"] == pytest.approx(0.6667, abs=1e-4) and r["classification"] == "LOW_QUALITY_NON_CORE_DEPENDENT"


def test_a_one_off_gain_keeps_the_year_out_of_the_top_class():
    r = compute_eqi(year(ebitda=400.0, depreciation=50.0, finance_cost=20.0, other_income=30.0, pbt=360.0, pat=270.0, exceptional_items=40.0))
    assert r["eqi"] > 0.90 and r["classification"] == "MODERATE_QUALITY" and "one-off gain" in r["reason"]
    assert score_m4_eqi(r["eqi"], r["classification"]) == 60.0


def test_a_business_that_loses_money_has_no_core_share_even_with_a_profit():
    r = compute_eqi(year(revenue=100.0, ebitda=-20.0, depreciation=5.0, finance_cost=5.0, other_income=900.0, pbt=870.0, pat=800.0))
    assert r["eqi"] == 0.0 and r["core_profit"] == -30.0 and r["classification"] == "LOW_QUALITY_NON_CORE_DEPENDENT"
    assert "business itself made no profit" in r["reason"]


@pytest.mark.parametrize("missing", ["ebitda", "depreciation", "finance_cost", "pbt"])
def test_a_missing_line_is_unavailable_and_never_zero(missing):
    r = compute_eqi(year(**{missing: None}))
    assert r["eqi"] is None and r["confidence"] == "UNAVAILABLE" and r["classification"] is None and "not on file" in r["reason"]
    assert score_m4_eqi(r["eqi"], r["classification"]) is None


def test_missing_sales_or_other_income_only_blanks_what_needs_them():
    r = compute_eqi(year(revenue=None))
    assert r["eqi"] is not None and r["sales_share_of_income"] is None


def test_a_loss_year_has_no_share():
    r = compute_eqi(year(pbt=-40.0, pat=-45.0))
    assert r["eqi"] is None and "no profit before tax" in r["reason"]


def test_one_off_losses_do_not_push_the_share_past_the_whole():
    assert compute_eqi(year(other_income=-60.0, pbt=194.0))["eqi"] == 1.0


def test_other_income_against_a_loss_is_not_a_percentage():
    ratios = compute_non_core_income_ratios(year(pat=-5.0, pbt=-6.0))["aggregate_ratios"]
    assert ratios["other_income_to_pat_pct"] is None and ratios["other_income_to_pbt_pct"] is None
    assert ratios["other_income_to_ebitda_pct"] == pytest.approx(3.43, abs=0.01)
