"""Five faults of the Lohia Corp report (26 Dec 2026), each a rule for every company: a growth rate needs its years, ROCE is the
group's, guidance keeps its year and its scope, a filed order book is used, and net debt counts investments and leaves leases out."""
from __future__ import annotations

import uuid
from datetime import date, datetime, timezone

import pytest

from app.fundamental.calculations import engine, screener_roce, screener_statements as ss
from app.fundamental.calculations.scoring import compute_scores, recompute_overall
from app.fundamental.interpretation.guidance_sense import excerpt, period_for, scope_for
from app.fundamental.sectors.ledger_bridge import _orders_to_sales
from app.infrastructure.database import metric_store
from app.infrastructure.database.models import BieFact, Stock


@pytest.fixture
def company(db) -> str:
    now = datetime.now(timezone.utc)
    sid = f"TEST:{uuid.uuid4().hex[:10].upper()}"
    db.add(Stock(id=sid, symbol=sid[5:], exchange="TEST", company_name="Test Ltd", is_active=True, created_at=now, updated_at=now))
    db.flush()
    return sid


def put(db, sid, key, values: dict, basis="CONSOLIDATED"):
    for period, value in values.items():
        metric_store.insert_metric_value(db, company_id=sid, metric_key=key, period=period, value=value, unit="cr", source="SCREENER", source_tier=2,
                                         reported_or_calculated="REPORTED", confidence="MEDIUM", statement_type=basis)
    db.flush()


def fact(db, sid, kind, key, end, value, unit, basis=None, period_type="INSTANT", **attributes):
    db.add(BieFact(id=str(uuid.uuid4()), scope="COMPANY", company_id=sid, fact_type=kind, key=key, dimension=attributes.pop("dimension", ""), statement_type=basis,
                   period_type=period_type, period_end=end, value_num=value, unit=unit, attributes=attributes, verification_status="VERIFIED",
                   nature="REPORTED", locator_type="NONE", extraction_method="PDF_TEXT", source_tier=1, confidence="HIGH", created_at=datetime.now(timezone.utc)))
    db.flush()


# ── growth ────────────────────────────────────────────────────────────────────
def test_a_three_year_rate_needs_four_years():
    two = {"FY2025": 1377.0, "FY2026": 1717.0}
    assert engine._cagr_from_series(two, 3) is None
    assert engine._cagr_from_series({"FY2023": 1000.0, "FY2024": 1100.0} | two, 3) == pytest.approx(19.7, abs=0.1)
    said = engine.growth_on_record(two, {"FY2025": 100.0, "FY2026": 150.0})
    assert (said["from"], said["to"], said["years"]) == ("FY2025", "FY2026", 1)
    assert said["revenue"] == pytest.approx(24.7, abs=0.05) and said["pat"] == pytest.approx(50.0, abs=0.05)


def test_the_parents_earlier_years_count_only_where_it_was_the_whole_company(db, company):
    from app.fundamental.calculations.pnl_engine import compute_pnl_analysis

    own = {"2022-03-31": 1000, "2023-03-31": 1100, "2024-03-31": 1210}
    put(db, company, "pnl_sales", own | {"2025-03-31": 1331, "2026-03-31": 1464}, "STANDALONE")
    put(db, company, "pnl_sales", {"2025-03-31": 1340, "2026-03-31": 1600})
    growth = compute_pnl_analysis(db, company)["growth"]
    assert growth["sales_cagr"]["3y"] == pytest.approx(13.3, abs=0.1) and growth["group_accounts_from"] == "2025-03-31"      # 1,100 to 1,600
    put(db, company, "pnl_sales", {"2025-03-31": 2600, "2026-03-31": 2900})          # a group twice the parent's size
    growth = compute_pnl_analysis(db, company)["growth"]
    assert growth["sales_cagr"]["3y"] is None and growth["group_accounts_from"] is None


def test_growth_that_cannot_be_measured_is_left_out_of_the_score():
    weights = {"growth": 0.25, "profitability": 0.75}
    assert recompute_overall({"growth": None, "profitability": 80.0}, weights) == pytest.approx(80.0)
    scores = compute_scores({"roce": 30.0, "roe": 25.0, "ebitda_margin": 18.0}, "Capital Goods")
    assert scores["growth"] is None and scores["overall"] is not None
    assert "growth" in scores["component_notes"]


# ── ROCE ──────────────────────────────────────────────────────────────────────
def test_one_current_group_year_is_shown_when_the_parent_differs(db, company):
    put(db, company, "bs_ratio_roce_percent", {"2025-03-31": 59, "2026-03-31": 48}, "STANDALONE")
    put(db, company, "bs_ratio_roce_percent", {"2026-03-31": 44})
    put(db, company, "sr_roce_percent", {"2026-12-25": 43.8})
    metrics: dict = {}
    assert screener_roce.apply_to_metrics(metrics, {}, db, company)
    assert metrics["roce"] == 43.8 and metrics["roce_basis"] == "CONSOLIDATED" and metrics["roce_trend"] == "INSUFFICIENT_DATA"


def test_the_parents_history_stays_where_the_group_is_the_same(db, company):
    put(db, company, "bs_ratio_roce_percent", {"2024-03-31": 30, "2025-03-31": 33, "2026-03-31": 35}, "STANDALONE")
    put(db, company, "bs_ratio_roce_percent", {"2026-03-31": 35})
    assert len(screener_roce.series(db, company)["values"]) == 3


def test_an_old_group_year_does_not_replace_current_accounts(db, company):
    put(db, company, "bs_ratio_roce_percent", {"2025-03-31": 10, "2026-03-31": 8}, "STANDALONE")
    put(db, company, "bs_ratio_roce_percent", {"2016-03-31": 27})
    assert screener_roce.series(db, company)["basis"] == "STANDALONE"


# ── guidance ──────────────────────────────────────────────────────────────────
NEXT = "So, next year we are looking at a 10% to 15% growth from this year's growth, '27, because '27 the base would already be very high this year."


@pytest.mark.parametrize("said, figures, stored, call, metric, expected", [
    (NEXT, [10, 15], "FY27", "Q2 FY27", "revenue_growth", "FY28"),
    ("A top-line growth of, let's say, 30%, 35% this year approximately.", [30, 35], None, "Q2 FY27", "revenue_growth", "FY27"),
    ("We expect revenue growth of 20% in FY27 and 22% in FY28.", [20], "FY27", "Q1 FY27", "revenue_growth", "FY27"),       # not contradicted
    ("We will grow revenue 20% this year.", [20], None, "Q4 FY26", "revenue_growth", None),                                 # held in May: which year?
    ("Revenue should grow around 20% going forward.", [20], "FY27", "Q2 FY27", "revenue_growth", "FY27"),                   # no year in the words
    ("We have opened 50% capacity of the tower. Occupancy there was 50% in Q1 FY27.", [50], None, "Q1 FY27", "capacity", None),    # another hospital's year
    ("Capex will be around INR25,000 crores and this will start from financial year '27, '28.", [25000], "FY27", "Q1 FY27", "capex", "FY27"),
])
def test_the_year_comes_from_the_words(said, figures, stored, call, metric, expected):
    assert period_for(said, [float(x) for x in figures], stored, call, metric) == expected


def test_a_figure_for_one_product_line_is_not_the_companys():
    book = "So, the order book will be between INR30 crores to INR35 crores would be recycling machines."
    assert scope_for("order_book", book, [30.0, 35.0], "INR crores", 1993.6)
    assert scope_for("order_book", "Our order book is INR1,900 crores.", [1900.0], "INR crores", 1993.6) is None
    assert scope_for("order_book", book, [30.0, 35.0], "INR crores", None) is None        # nothing to measure it against
    assert "capacity" in scope_for("revenue", "INR2,500 crores is the maximum revenue that we can do with the current capacities.", [2500.0], "INR crore", 1717.0)


def test_the_sentence_quoted_names_the_measure():
    said = "Around INR30 crores, INR35 crores is spare business, which is not in the order book. The order book will be INR30 crores to INR35 crores for recycling."
    assert excerpt(said, [30.0, 35.0], metric="order_book").startswith("The order book")


# ── order book ────────────────────────────────────────────────────────────────
def test_a_filed_order_book_is_set_against_the_years_sales(db, company):
    put(db, company, "pnl_sales", {"2025-03-31": 1377, "2026-03-31": 1717})
    put(db, company, "qtr_sales", {"2025-06-30": 315, "2025-09-30": 418, "2026-03-31": 511, "2026-06-30": 503, "2026-09-30": 594})   # Dec 2025 never published
    fact(db, company, "sector_kpi", "order_book", date(2026, 11, 5), 1993.6, "INR crore", dimension="release", filing_kind="press release")
    fact(db, company, "sector_kpi", "order_book", date(2026, 11, 9), 2000.0, "INR crore", dimension="call", filing_kind="transcript")
    ratio, note = _orders_to_sales(db, company)
    assert ratio == pytest.approx(1993.6 / 2081, abs=0.01) and "1,993.6" in note and "press release" in note


def test_one_segments_order_book_is_not_the_companys(db, company):
    put(db, company, "qtr_sales", {"2025-12-31": 300, "2026-03-31": 300, "2026-06-30": 300, "2026-09-30": 300})
    fact(db, company, "sector_kpi", "order_book", date(2026, 11, 5), 600.0, "INR crore", dimension="release", filing_kind="press release", scope="Segment B")
    fact(db, company, "sector_kpi", "order_book", date(2026, 11, 9), 600.0, "INR crore", dimension="call", filing_kind="transcript")
    assert _orders_to_sales(db, company) is None


# ── net debt ──────────────────────────────────────────────────────────────────
FILED = {"filed_debt_short": 85.9, "filed_debt_long": 29.4, "filed_cash": 28.7, "filed_bank": 0.0, "current_investments": 210.1, "filed_other_short": 36.1, "filed_other_long": 12.6}


def test_net_debt_counts_investments_and_leaves_leases_out():
    parts = ss.net_debt_parts({"borrowings": 135.0, "cash": 29.0} | FILED)
    assert parts["net_debt"] == pytest.approx(-123.5, abs=0.1) and parts["leases"] == pytest.approx(19.7, abs=0.1)


def test_without_the_filing_it_is_borrowings_less_cash_and_says_so():
    parts = ss.net_debt_parts({"borrowings": 135.0, "cash": 29.0})
    assert parts["net_debt"] == 106.0 and parts["current_investments"] is None and parts["leases"] is None
    assert ss.net_debt_parts({"borrowings": 135.0}) is None


def test_an_airlines_leases_are_its_debt():
    assert ss.net_debt_parts({"borrowings": 135.0, "cash": 29.0} | FILED, leases_are_debt=True)["borrowings"] == 135.0


def test_a_gap_the_filed_liabilities_cannot_hold_stays_debt():
    parts = ss.net_debt_parts({"borrowings": 500.0, "cash": 29.0} | FILED)
    assert parts["leases"] is None and parts["borrowings"] == 500.0


def test_the_filed_lines_reach_the_statements(db, company):
    put(db, company, "pnl_sales", {"2025-03-31": 1377, "2026-03-31": 1717})
    for key, value in (("reserves", 700), ("equity_capital", 20), ("borrowings", 135), ("bs_sched_cash_equivalents", 29)):
        put(db, company, key, {"2026-09-30": value})
    for key, value in (("BorrowingsCurrent", 85.9e7), ("BorrowingsNoncurrent", 29.4e7), ("CashAndCashEquivalents", 28.7e7), ("BankBalanceOtherThanCashAndCashEquivalents", 0.0),
                       ("CurrentInvestments", 210.1e7), ("OtherCurrentFinancialLiabilities", 36.1e7)):
        fact(db, company, "financial", key, date(2026, 9, 30), value, "INR", basis="CONSOLIDATED")
    stmts = ss.load(db, company)
    row = stmts["rows"][stmts["balance_date"]]
    assert ss.net_debt(row) == pytest.approx(-123.5, abs=0.1)
    market = ss.market_ratios({"market_cap": 5000e7}, stmts)
    assert market["enterprise_value"] / 1e7 == pytest.approx(5000 + 135 - 29 - 210.1, abs=0.1)


def test_a_comparison_joins_two_figures_of_the_same_thing():
    from app.llm.ai_schema import check_facts
    kept = ["EBITDA margin is 18.7% and FCF 152% of PAT, but its order book remains below 1.5x revenue.",
            "ROE is 44.6% while the debt-to-equity is below 0.5.", "ROCE of 43.8% is above 20%."]
    dropped = ["ROCE of 43.8% is below 20%.", "The P/E of 22.2x is above 81.7x."]
    for text in kept:
        assert check_facts({"executive_summary": text}, {})["executive_summary"] == text
    for text in dropped:
        assert not check_facts({"executive_summary": text}, {})["executive_summary"]


def test_the_model_is_told_that_growth_was_not_measured():
    from app.fundamental.pipeline import orchestrator as o
    assert o._growth_unmeasured({"growth": None, "component_notes": {"growth": {"note": "x"}}})
    assert not o._growth_unmeasured({"growth": 70.0, "component_notes": {}})
    said = o._growth_said({"growth_on_record": {"from": "FY2025", "to": "FY2026", "years": 1, "revenue": 24.69, "pat": 63.56}})
    assert said.endswith("From FY2025 to FY2026: sales +24.7%, net profit +63.6%, one year only.")
    assert "From" not in o._growth_said({})


def test_the_companys_own_growth_target_comes_before_a_product_lines():
    from types import SimpleNamespace as N
    from app.fundamental.interpretation.concall_report_data import _weight
    g = lambda metric, scope=None, low=1.0, period="FY27": N(metric=metric, scope=scope, target_low=low, target_high=low, target_value=None, period=period)
    rows = [g("capacity", low=None), g("order_book", "one part of the business, not the company"), g("ebitda_margin"), g("other"), g("revenue_growth", period="FY28"), g("revenue_growth")]
    assert [(r.metric, r.period) for r in sorted(rows, key=_weight)][:3] == [("revenue_growth", "FY27"), ("revenue_growth", "FY28"), ("ebitda_margin", "FY27")]
    assert sorted(rows, key=_weight)[3].metric == "order_book"


def test_the_apps_labels_are_written_as_words():
    from app.llm.ai_schema import in_words
    ai = in_words({"rating": "STRONG", "valuation_view": "VERY_EXPENSIVE", "executive_summary": "A debt trend of NET_CASH; ROCE is 44%.", "key_risks": ["STRONGLY_DETERIORATING margins"]})
    assert ai == {"rating": "STRONG", "valuation_view": "VERY_EXPENSIVE", "executive_summary": "A debt trend of net cash; ROCE is 44%.", "key_risks": ["strongly deteriorating margins"]}
