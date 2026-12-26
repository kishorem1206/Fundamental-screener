"""The three readings checked another way on 26 Dec 2026 (relative strength, CANSLIM, Combined): what that check found."""
from datetime import date, datetime, timedelta, timezone

from app import glance
from app.canslim import runner as canslim
from app.convergence import runner as convergence, score, settings
from app.fundamental.framework import price_stats, relative_strength
from app.infrastructure.database.models import CanslimScore, ConvergenceScore, FrameworkScore, Stock
from app.reporting import research_more as more

END = date(2026, 12, 24)
CFG = settings.defaults()
NOW = datetime(2026, 12, 25, tzinfo=timezone.utc)


def test_a_price_ten_days_old_is_not_todays():
    assert price_stats.still_trades(END - timedelta(days=9), END) and not price_stats.still_trades(END - timedelta(days=10), END) and not price_stats.still_trades(None, END)


def test_a_stock_that_stopped_trading_has_no_strength(db, monkeypatch):
    db.add(Stock(id="NSE:STOPPED", symbol="STOPPED", exchange="NSE", company_name="Stopped", created_at=NOW, updated_at=NOW))
    db.flush()
    days = [(END - timedelta(days=400 - i), 100.0 + i) for i in range(330)]        # last trade 71 days ago
    monkeypatch.setattr(price_stats, "stock_year", lambda *a: days)
    out = relative_strength.compute_relative_strength(db, "NSE:STOPPED", END)
    assert out["score"] is None and out["reason"].startswith("no trade since 14 Oct 2026")


def test_a_stock_that_stopped_trading_has_no_combined_number():
    fw = {"quality": 80.0, "technical": 70.0, "relative_strength": 60.0, "valuation": 60.0, "valuation_view": "FAIR", "quality_direction": "STABLE", "detail": {}}
    out = score.build(fw, {"stage": None, "reason": "No trade since 2026-10-22"}, {"ratio": None, "score": None}, {}, False, CFG)
    assert out["combined"] is None and out["classification"] == "Not Rated" and out["why"] == "No trade since 2026-10-22"


def _scored(db, valuation, at):
    db.merge(FrameworkScore(stock_id="NSE:READ", as_of=END, basis="FULL", quality=80, technical=50, relative_strength=20, valuation=valuation, detail={}, reconstructed=False, computed_at=at))
    db.flush()


def test_the_combined_score_follows_a_new_analysis(db, monkeypatch):
    monkeypatch.setattr(price_stats, "as_of", lambda db: END)
    for name in ("stock_year", "index_year"):
        monkeypatch.setattr(price_stats, name, lambda *a: [])
    stock = Stock(id="NSE:READ", symbol="READ", exchange="NSE", company_name="Read", created_at=NOW, updated_at=NOW)
    db.add(stock)
    db.flush()
    then = datetime(2026, 12, 25, tzinfo=timezone.utc)
    _scored(db, None, then)
    before = convergence.refresh_one(db, stock.id)
    assert before["combined"] == round((80 * 35 + 50 * 25 + 20 * 15) / 75, 1)
    db.query(ConvergenceScore).filter_by(stock_id=stock.id).update({"computed_at": then + timedelta(hours=1)})
    _scored(db, 60, then + timedelta(hours=2))                                      # the analysis scored its valuation
    db.expire_all()
    shown = glance._framework(db, stock)
    assert shown["combined"] == round((80 * 35 + 50 * 25 + 20 * 15 + 60 * 15) / 90, 1) and shown["combined_missing"] == ["risk_reward"]
    assert float(db.get(ConvergenceScore, stock.id).combined) == before["combined"]     # reading a page writes nothing


def test_new_results_change_c_and_a_only(db, monkeypatch):
    db.add(Stock(id="NSE:READ", symbol="READ", exchange="NSE", company_name="Read", created_at=NOW, updated_at=NOW))
    db.flush()
    letters = {k: {"score": 60.0, "text": k} for k in "canslim"}
    db.add(CanslimScore(stock_id="NSE:READ", as_of=END, letters=7, canslim=60, combined=60, detail=letters, computed_at=datetime.now(timezone.utc), **{k: 60 for k in "canslim"}))
    db.flush()
    monkeypatch.setattr(canslim, "quarterly", lambda *a: {"quarters": ["2025-09-30", "2026-09-30"], "rows": {"2025-09-30": {"net_profit": 10.0}, "2026-09-30": {"net_profit": 16.0}}})
    monkeypatch.setattr(canslim, "annual", lambda *a: {"years": [], "rows": {}})
    canslim.refresh_results(db, "NSE:READ")
    row = db.get(CanslimScore, "NSE:READ")
    assert (row.c, row.a, row.n, row.letters) == (100, None, 60, 6) and row.canslim == round((100 + 5 * 60) / 6, 1)


def test_the_report_names_what_was_not_measured():
    assert more._canslim_detail({"letters": {"c": 100, "a": None, "n": 25, "s": 30, "l": None, "i": 100, "m": 100}}) == "letters CIM at 70+; not measured: A, L"
    assert more._combined_detail({"research_class": "Watchlist", "confidence": "Low", "combined_missing": ["risk_reward"]}) == "Watchlist, low confidence; not measured: reward against risk"
    assert more._strength_detail({}) == "0–100, against the market, its sector and its peers"


def test_the_reports_kept_cards_are_named_by_the_latest_scores(db):
    from app.reporting.research_context import scored_at

    db.add(Stock(id="NSE:READ", symbol="READ", exchange="NSE", company_name="Read", created_at=NOW, updated_at=NOW))
    db.flush()
    assert scored_at(db, "NSE:READ") == "0"
    _scored(db, 60, NOW)
    first = scored_at(db, "NSE:READ")
    _scored(db, 60, NOW + timedelta(hours=2))
    assert first != "0" and scored_at(db, "NSE:READ") != first
