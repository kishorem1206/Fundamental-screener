"""Free cash flow, return on capital and working capital: each figure keeps its own name, formula and period, and a missing line is
never nil (audit of report FA-2026-000145, 26 Dec 2026). The figures are Lohia Corp's own, FY26, in ₹ Cr."""
from __future__ import annotations

import pytest

from app.fundamental.calculations.balance_sheet_intelligence.roce import roce_bridge
from app.fundamental.calculations.balance_sheet_intelligence.working_capital import compare_measures, filed_cycle, whole_measure_reading
from app.fundamental.calculations.balance_sheet_intelligence.red_flags import rule_8_contingent_liabilities
from app.fundamental.calculations.cash_flow_intelligence.fcf import cash_ratios, classify_fcf_quality, compute_fcf, other_dues_in_cash


# ── free cash flow
def test_the_printed_figure_stands_and_the_other_is_kept_beside_it():
    r = compute_fcf(294.0, 325.0, -33.0, 1.0, "2026-03-31", "CONSOLIDATED")
    assert (r["reported_fcf"], r["computed_fcf"], r["rebuilt_fcf"]) == (294.0, 292.0, 293.0)
    assert r["status"] == "RECONCILED" and r["difference"] == 2.0 and r["rounding"] == 1.0
    assert r["definition"] != r["simple_definition"] and r["source"] == "Screener"


def test_no_capital_spending_on_file_is_not_nil():
    r = compute_fcf(294.0, 325.0, None)
    assert r["computed_fcf"] is None and r["assets_bought"] is None and r["difference"] is None and r["status"] == "NOT_CHECKED"


def test_no_printed_figure_gets_none_put_in_its_place():
    r = compute_fcf(None, 325.0, -33.0)
    assert r["reported_fcf"] is None and r["status"] == "NOT_REPORTED" and r["source"] is None and r["computed_fcf"] == 292.0


def test_lines_that_do_not_give_the_printed_figure_are_said_to_differ():
    assert compute_fcf(200.0, 325.0, -33.0, 1.0)["status"] == "DIFFERENT"


def test_cash_ratios_use_the_printed_figure_and_say_what_they_are_made_of():
    r = cash_ratios(294.0, 325.0, 193.0, "2026-03-31")
    assert r["fcf_to_pat"]["value_pct"] == 152.3 and r["cfo_to_pat"]["value_pct"] == 168.4
    assert (r["fcf_to_pat"]["numerator"], r["fcf_to_pat"]["denominator"]) == (294.0, 193.0)


@pytest.mark.parametrize("fcf, pat, why", [(None, 193.0, "not on file"), (294.0, None, "not on file"), (294.0, 0.0, "not above zero"), (294.0, -20.0, "not above zero")])
def test_a_ratio_that_cannot_be_worked_out_says_why(fcf, pat, why):
    r = cash_ratios(fcf, 325.0, pat, None)["fcf_to_pat"]
    assert r["value_pct"] is None and why in r["reason"]


def test_two_years_are_too_few_to_call_and_a_blank_year_is_not_counted():
    assert classify_fcf_quality({"2025-03-31": 100.0, "2026-03-31": 294.0})["classification"] == "INSUFFICIENT_DATA"
    assert classify_fcf_quality({"2024-03-31": None, "2025-03-31": 100.0, "2026-03-31": 294.0})["periods_available"] == 2


def test_cash_that_came_from_other_dues_is_named_from_a_quarter_of_it():
    assert other_dues_in_cash(156.0, 325.0) == {"amount": 156.0, "share_of_cfo_pct": 48.0}
    assert other_dues_in_cash(80.0, 325.0) is None
    for other, cfo in ((None, 325.0), (156.0, None), (156.0, -5.0), (-156.0, 325.0)):
        assert other_dues_in_cash(other, cfo) is None


# ── return on capital
def _bridge(**over):
    given = dict(published=40.0, period="2026-03-31", split_sheet="2026-09-30", pbt=100.0, interest=10.0, one_off=None, opening={"net_worth": 200.0, "borrowings": 50.0},
                 closing={"net_worth": 250.0, "borrowings": 50.0}, operating_profit_after_depreciation=96.0, capital_employed=400.0)
    return roce_bridge(**{**given, **over})


def test_the_two_returns_are_kept_apart_and_never_made_equal():
    r = _bridge()
    assert (r["published"], r["split"], r["gap"], r["rebuilt"], r["status"]) == (40.0, 24.0, 16.0, 40.0, "REPRODUCED")
    assert r["split_sheet"] == "2026-09-30" and r["published_formula"] != r["split_formula"]


def test_the_printed_return_stands_when_its_lines_do_not_give_it():
    r = _bridge(published=55.0)
    assert r["published"] == 55.0 and r["rebuilt"] == 40.0 and r["status"] == "NOT_REPRODUCED"


def test_a_missing_line_leaves_the_return_unchecked():
    assert _bridge(opening={"net_worth": None, "borrowings": 50.0})["status"] == "NOT_CHECKED"
    assert _bridge(pbt=None)["rebuilt"] is None
    assert _bridge(published=None) is None and _bridge(capital_employed=0.0) is None


# ── working capital
_SHEET = {"inventory": 420.0, "receivables": 130.0, "payables": 200.0, "short_loans": 40.0, "other_liabilities": 500.0, "other_assets": 200.0, "loans_given": None}
_DAYS = {"working_capital_days": 3.0, "cash_conversion_cycle": 126.0, "debtor_days": 28.0, "inventory_days": 200.0, "days_payable": 102.0}


def test_three_days_is_said_to_rest_on_other_peoples_money():
    m = compare_measures(_DAYS, _SHEET, 1717.0)
    assert (m["working_capital_days"], m["cash_conversion_cycle"], m["adds_up"]) == (3.0, 126.0, True)
    assert "loans_given" not in m["other"]
    assert whole_measure_reading(m) == {"funded_by_others": True, "gap_days": 123, "borrowed_from": "other_liabilities"}


def test_measures_that_are_close_have_nothing_to_explain():
    m = compare_measures({**_DAYS, "working_capital_days": 110.0}, _SHEET, 1717.0)
    assert whole_measure_reading(m)["funded_by_others"] is False
    assert whole_measure_reading(None) is None


def test_one_of_the_two_alone_is_not_compared():
    assert compare_measures({**_DAYS, "working_capital_days": None}, _SHEET, 1717.0) is None


def test_supplier_days_from_the_filing_give_one_cycle_everywhere():
    """TANLA showed 25.9 and 82 days until 26 Dec 2026: the card took the filed payables off, the comparison did not."""
    blend = {"ccc_payables_basis": "filed_payables", "latest_period": "FY2026", "ccc_latest": 25.9, "dpo_series": {"FY2026": 56.1}}
    filed = filed_cycle(blend, "2026-03-31")
    assert filed == {"cycle": 25.9, "payable_days": 56.1}
    m = compare_measures({**_DAYS, "cash_conversion_cycle": 82.0, "days_payable": None, "debtor_days": 82.0, "inventory_days": 0.0}, _SHEET, 1717.0, filed)
    assert m["cash_conversion_cycle"] == 25.9 and m["payables_from"] == "the company's own filing"
    assert filed_cycle(blend, "2025-03-31") is None and filed_cycle({**blend, "ccc_payables_basis": "screener"}, "2026-03-31") is None


def test_screeners_own_supplier_days_are_never_replaced():
    assert compare_measures(_DAYS, _SHEET, 1717.0, {"cycle": 50.0, "payable_days": 178.0})["cash_conversion_cycle"] == 126.0


# ── contingent liabilities
def test_the_flag_needs_the_note_and_does_not_read_a_missing_one_as_nil():
    assert rule_8_contingent_liabilities()["status"] == "SOURCE_REQUIRED"
    assert rule_8_contingent_liabilities(50.0, 0.0)["status"] == "SOURCE_REQUIRED"
    assert rule_8_contingent_liabilities(5.0, 500.0, "2026-03-31")["status"] == "NOT_TRIGGERED"
    assert rule_8_contingent_liabilities(400.0, 500.0, "2026-03-31")["status"] == "TRIGGERED"
