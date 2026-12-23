"""P/E, ROCE, ROE and promoter holding are the ones Screener prints, everywhere (user, 23 Dec 2026)."""
from __future__ import annotations

import uuid
from datetime import date, datetime, timedelta, timezone

import pytest

from app.fundamental.calculations import promoter_holding, screener_pe, screener_roce, screener_statements as ss
from app.infrastructure.database import metric_store
from app.infrastructure.database.models import ShareholdingScreener, Stock

TODAY = date.today()


@pytest.fixture
def company(db) -> str:
    now = datetime.now(timezone.utc)
    sid = f"TEST:{uuid.uuid4().hex[:10].upper()}"
    db.add(Stock(id=sid, symbol=sid[5:], exchange="TEST", company_name="Test Ltd", is_active=True, created_at=now, updated_at=now,
                 market_cap=1000.0 * 1e7, shares_outstanding=1e8))
    db.flush()
    return sid


def put(db, sid, key, period, value, basis="CONSOLIDATED"):
    metric_store.insert_metric_value(db, company_id=sid, metric_key=key, period=period, value=value, unit="cr", source="SCREENER", source_tier=2,
                                     reported_or_calculated="REPORTED", confidence="MEDIUM", statement_type=basis)


def bar(db, sid, day, close):
    from sqlalchemy import text
    db.execute(text("insert into price_bars_daily (stock_id, bar_date, open, high, low, close, adj_close, volume, source) values (:s, :d, :c, :c, :c, :c, :c, 1000, 'nse_bhavcopy')"),
               {"s": sid, "d": day, "c": close})


# ── P/E ───────────────────────────────────────────────────────────────────────
def test_pe_is_the_printed_one_on_the_day_and_moves_with_the_market_value_after(db, company):
    put(db, company, "sr_market_cap", TODAY.isoformat(), 1000.0)
    put(db, company, "sr_pe_ratio", TODAY.isoformat(), 23.3)
    assert screener_pe.current(db, company, market_cap_cr=1200.0)["pe"] == 23.3      # printed today
    old = screener_pe.snapshots(db, [company])[company] | {"as_of": (TODAY - timedelta(days=5)).isoformat()}
    assert screener_pe.current(db, company, 1200.0, old)["pe"] == pytest.approx(23.3 * 1.2, abs=0.01)


def test_a_loss_has_no_pe_and_says_so(db, company):
    put(db, company, "sr_market_cap", TODAY.isoformat(), 1000.0)
    out = screener_pe.current(db, company, 1000.0)
    assert out["pe"] is None and "loss" in out["reason"]


def test_an_old_share_count_does_not_halve_the_pe(db, company):
    """Tech Mahindra after its bonus: the market cap on file was half of what it is worth."""
    read = (TODAY - timedelta(days=4)).isoformat()
    put(db, company, "sr_market_cap", read, 2000.0)
    put(db, company, "sr_pe_ratio", read, 30.0)
    bar(db, company, TODAY - timedelta(days=4), 100.0)
    bar(db, company, TODAY - timedelta(days=1), 105.0)
    assert screener_pe.for_stock(db, company)["pe"] == pytest.approx(31.5, abs=0.01)     # 2,000 moved by the price, not the 1,000 on file


# ── ROCE ──────────────────────────────────────────────────────────────────────
def test_roce_is_the_headline_with_its_decimals(db, company):
    for y, v in (("2024-03-31", 12.0), ("2025-03-31", 10.0), ("2026-03-31", 8.0)):
        put(db, company, "bs_ratio_roce_percent", y, v)
    put(db, company, "sr_roce_percent", TODAY.isoformat(), 8.17)
    assert screener_roce.latest(db, company) == 8.17
    assert screener_roce.series(db, company)["values"] == {"2024-03-31": 12.0, "2025-03-31": 10.0, "2026-03-31": 8.17}


def test_no_roce_on_screener_is_no_roce(db, company):
    assert screener_roce.latest(db, company) is None


# ── promoter holding ──────────────────────────────────────────────────────────
def holding(db, sid, quarters):
    for period, pct in quarters.items():
        db.add(ShareholdingScreener(id=str(uuid.uuid4()), company_id=sid, frequency="quarterly", period_end=period, promoter_pct=pct, retrieved_at=datetime.now(timezone.utc)))
    db.flush()


def test_a_fall_is_flagged_only_between_two_quarters_side_by_side(db, company):
    holding(db, company, {"2025-09-30": 55.0, "2026-03-31": 52.0, "2026-06-30": 51.5, "2026-09-30": 48.0})
    (fall,) = promoter_holding.declines(promoter_holding.quarters(db, company))
    assert fall["event_date"] == "2026-09-30" and fall["severity"] == "HIGH"      # 3.5 points; the 3 points over six months are not one quarter's
    assert "Jun 2026" in fall["description"] and "Sep 2026" in fall["description"]


# ── the statements behind P/B, EV and book value ──────────────────────────────
def test_group_with_outside_shareholders(db, company):
    """Godrej Industries: book value a share was ₹184 because the whole group's profit was divided by the owners' EPS."""
    for key, v in {"pnl_sales": 1000.0, "pnl_net_profit": 100.0, "pnl_eps": 5.0, "pnl_sched_profit_for_eps": 50.0, "equity_capital": 10.0, "reserves": 490.0,
                   "borrowings": 300.0, "bs_sched_cash_equivalents": 80.0, "total_assets": 1200.0, "pnl_operating_profit": 200.0}.items():
        put(db, company, key, "2026-03-31", v)
        put(db, company, key, "2025-03-31", v)
    stmts = ss.load(db, company)
    assert ss.per_share(stmts)[-1] == ("2026-03-31", 5.0, 50.0)        # 500 ÷ (50 ÷ 5) crore shares
    assert ss.net_debt(stmts["rows"]["2026-03-31"]) == 220.0
    m = ss.market_ratios({"market_cap": 1000.0 * 1e7}, stmts)
    assert m["price_to_book"] == 2.0 and m["ev_to_ebitda"] == round(1220 / 200, 2)
    assert "enterprise_value" in m and ss.market_ratios({"market_cap": 1000.0 * 1e7}, stmts, financial_company=True)["ev_to_ebitda"] is None


def test_dollars_are_turned_into_rupees_or_left_out(db, company):
    """Infosys: Yahoo's statements are in US dollars and were read as rupees (revenue ₹2,016 Cr)."""
    stmts = {"years": ["2026-03-31"], "rows": {"2026-03-31": {"total_assets": 850.0}}}
    data = {"company_info": {"financial_currency": "USD"}, "balance": {"total_assets": {"FY2026": 1e8}}}
    assert ss.currency_factor(data, stmts) == pytest.approx(85.0)
    assert ss.currency_factor({**data, "balance": {}}, stmts) is None
    assert ss.currency_factor({"company_info": {}}, stmts) == 1.0


def test_a_standalone_year_inside_the_consolidated_table_is_not_read(db, company):
    """IndiGo's debt/equity of 1.19x was March 2016: "Mar 2016 (S)" sorts after "2026-09-30" as text."""
    from app.ingestion.screener_client import _fmt_period
    assert _fmt_period("Mar 2016 (S)") is None and _fmt_period("Sep 2026") == "2026-09-30"
    put(db, company, "borrowings", "Mar 2016 (S)", 9.0)
    put(db, company, "borrowings", "2026-09-30", 70.0)
    assert metric_store.get_latest_period_value(db, company, "borrowings").period == "2026-09-30"


def test_a_cost_ratio_that_counts_bad_loan_provisions_is_not_read(db, company):
    metric_store.insert_metric_value(db, company_id=company, metric_key="cost_to_income_ratio", period="2026-09-30", value=55.0, unit="%", source="CALCULATED",
                                     source_tier=2, reported_or_calculated="CALCULATED", confidence="MEDIUM",
                                     calculation_formula="expenses / ((revenue - interest) + other_income) * 100, from Screener.in's latest-quarter P&L")
    assert metric_store.get_latest_period_value(db, company, "cost_to_income_ratio") is None


@pytest.mark.parametrize("consolidated_to, page", [("Jun 2025", "standalone"), ("Sep 2026", "consolidated")])
def test_headline_figures_come_from_the_page_that_is_kept_up(db, company, monkeypatch, consolidated_to, page):
    """Cera stopped filing consolidated accounts: that page is frozen, with a P/E on a year-old profit."""
    from app.ingestion import screener_client, screener_pages

    class Page:
        def __init__(self, consolidated):
            self.consolidated = consolidated

        def summary(self):
            return {"ratios": {"market_cap": 5946, "stock_p_e": 24.0 if self.consolidated else 28.9, "roce_percent": 22.4 if self.consolidated else 19.2}}

        def quarterly_results(self):
            return [{"date": consolidated_to if self.consolidated else "Sep 2026"}, {"date": "TTM"}]

    monkeypatch.setattr(screener_pages, "screener_stock", lambda symbol, consolidated: Page(consolidated))
    screener_client.ingest_top_ratios(db, company, "TEST")
    assert screener_pe.current(db, company)["pe"] == (28.9 if page == "standalone" else 24.0)
