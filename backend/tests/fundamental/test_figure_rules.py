"""Rules every report's figures keep (26 Dec 2026): an average or trend is made only from the years its name promises, days figures come
from one set, net debt is on one method through the years, a quarter is compared with the one right before it."""
from types import SimpleNamespace

from app.fundamental.calculations import screener_metrics_override as smo
from app.fundamental.calculations.balance_sheet_intelligence.working_capital import compare_measures
from app.fundamental.calculations.engine import average_of_last, trend_direction
from app.fundamental.calculations.historical_valuation import past_years
from app.fundamental.calculations.quarterly_intelligence.growth import qoq_growth, unbroken
from app.fundamental.calculations.screener_statements import net_debt_unknown
from app.fundamental.pipeline.full_analysis_service import _full_windows_only


def test_an_average_needs_every_year_in_its_name():
    assert average_of_last([10.0, 20.0], 3) is None
    assert average_of_last([10.0, 20.0, 30.0], 3) == 20.0
    assert average_of_last([99.0, 10.0, 20.0, 30.0], 3) == 20.0


def test_two_years_are_not_a_trend():
    assert trend_direction([10.0, 20.0]) == "INSUFFICIENT_DATA"
    assert trend_direction([10.0, 11.0, 12.0]) != "INSUFFICIENT_DATA"


def test_an_old_report_loses_its_short_averages_and_trends_when_opened():
    stored = {"roe_3y_avg": 20.0, "roe_series": {"FY2025": 19.0, "FY2026": 21.0}, "roe_trend": "IMPROVING",
              "roce_3y_avg": 18.0, "roce_series": {"FY2024": 17.0, "FY2025": 18.0, "FY2026": 19.0}, "roce_trend": "IMPROVING"}
    out = _full_windows_only(stored)
    assert out["roe_3y_avg"] is None and out["roe_trend"] == "INSUFFICIENT_DATA"
    assert out["roce_3y_avg"] == 18.0 and out["roce_trend"] == "IMPROVING"
    assert stored["roe_3y_avg"] == 20.0      # the stored report itself is left as it was


def test_days_figures_come_from_one_set():
    wc = {"latest_period": "2026-03-31", "latest_cross_check": {"dio": {"screener_latest": 150.0}},
          "dso_series": {"2026-03-31": 29.0}, "dio_series": {"2025-03-31": 140.0, "2026-03-31": 150.0},
          "dpo_series": {"2026-03-31": 53.0}, "ccc_series": {"2026-03-31": 126.0}}
    metrics, sources = {"payable_days": 30.0, "cash_conversion_cycle": 83.5, "inventory_days_3y_avg": 111.0}, {}
    smo._apply_days(metrics, sources, wc)
    assert [metrics[k] for k in ("receivable_days", "inventory_days", "payable_days", "cash_conversion_cycle")] == [29.0, 150.0, 53.0, 126.0]
    assert metrics["inventory_days_3y_avg"] is None and metrics["inventory_days_trend"] == "INSUFFICIENT_DATA"
    assert sources["inventory_days"] == "SCREENER"


def test_nothing_of_screeners_leaves_the_calculators_own_set_whole():
    metrics = {"payable_days": 30.0, "cash_conversion_cycle": 83.5}
    smo._apply_days(metrics, {}, {"latest_period": "2026-03-31", "latest_cross_check": {"dio": {"screener_latest": None}}, "dio_series": {"2026-03-31": 9.0}})
    assert metrics == {"payable_days": 30.0, "cash_conversion_cycle": 83.5}


def test_net_debt_of_a_year_with_uncounted_investments_is_not_set_beside_the_others():
    september = {"borrowings": 135.0, "cash": 29.0, "current_investments": 210.0, "investments": 230.0,
                 "filed_debt_short": 100.0, "filed_debt_long": 35.0, "filed_cash": 20.0, "filed_bank": 9.0}
    rows = {"2025-03-31": {"borrowings": 50.0, "cash": 10.0, "investments": 0.0},
            "2026-03-31": {"borrowings": 153.0, "cash": 29.0, "investments": 157.0}, "2026-09-30": september}
    stmts = {"rows": rows, "years": ["2025-03-31", "2026-03-31"], "balance_date": "2026-09-30"}
    assert net_debt_unknown(stmts) == {"2026-03-31"}      # March 2025 had no investments at all: known to be zero


def test_a_quarter_is_compared_only_with_the_one_right_before_it():
    growth = qoq_growth({"2025-09-30": 100.0, "2026-03-31": 122.0, "2026-06-30": 134.2})
    assert set(growth) == {"2026-06-30"} and round(growth["2026-06-30"], 1) == 10.0
    assert unbroken(["2025-06-30", "2025-09-30", "2026-03-31", "2026-06-30"]) == ["2026-03-31", "2026-06-30"]


def test_the_two_working_capital_figures_side_by_side():
    ratios = {"working_capital_days": 3.0, "cash_conversion_cycle": 126.0, "debtor_days": 29.0, "inventory_days": 150.0, "days_payable": 53.0}
    out = compare_measures(ratios, {"receivables": 100.0, "inventory": 300.0, "payables": 150.0, "other_liabilities": 240.0}, 3650.0)
    assert out["adds_up"] is True
    assert (out["trade_amount"], out["trade_days_of_sales"], out["whole_amount"], out["other_amount"]) == (250, 25, 30, -220)
    assert compare_measures({"working_capital_days": 3.0}, {}, 100.0) is None


def test_a_past_pe_is_never_made_from_a_later_price(monkeypatch):
    monkeypatch.setattr("app.fundamental.calculations.historical_valuation._book_values", lambda *_: None)   # no statements on file
    def row(end, day):
        return SimpleNamespace(period_end=end, price_date=day, price=100.0, pe=48.0, pb=5.0, eps=2.0, eps_source="x", book_value_per_share=20.0, bvps_source="x")
    query = SimpleNamespace(all=lambda: [row("2025-03-31", "2026-07-31"), row("2026-03-31", "2026-03-30")])
    query.filter_by = query.order_by = lambda *a, **k: query
    before, listed = past_years(SimpleNamespace(query=lambda *_: query), "NSE:X")
    assert before.pe is None and before.pb is None and before.price is None and before.eps == 2.0
    assert listed.pe == 48.0
