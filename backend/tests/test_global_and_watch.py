"""US shares and crypto (app/portfolio/global_assets.py), the market watch (app/markets/macro/watch.py) and the
assistant's portfolio insights tool. Offline: Yahoo and NSE are replaced with fixed quotes."""
import pytest

from app.agents.assistant import chat, tools
from app.auth import core
from app.infrastructure.database.models import AuthUser, PortfolioHolding
from app.markets.macro import watch
from app.portfolio import global_assets

QUOTES = {"AAPL": {"value": 200.0, "previous": 196.0, "change_pct": 2.0408, "as_of": "2026-11-05"},
          "BTC-USD": {"value": 70000.0, "previous": 70000.0, "change_pct": 0.0, "as_of": "2026-11-06"},
          "USDINR=X": {"value": 88.0, "previous": 87.5, "change_pct": 0.57, "as_of": "2026-11-06"}}


@pytest.fixture
def yahoo(monkeypatch):
    monkeypatch.setattr(global_assets, "cache_get_json", lambda k: None)
    monkeypatch.setattr(global_assets, "cache_set_json", lambda *a, **k: None)
    monkeypatch.setattr(watch, "daily_quotes", lambda tickers: {t: QUOTES[t] for t in tickers if t in QUOTES})


def person(db) -> int:
    u = AuthUser(email="global-test@example.com", name="Test", role="member", status="active", can_use_ai=True, signup_method="admin", created_at=core.now())
    db.add(u)
    db.flush()
    return u.id


def test_tickers_are_spelt_the_way_yahoo_spells_them():
    assert global_assets.yahoo_ticker("US", " brk.b ") == "BRK-B" and global_assets.yahoo_ticker("US", "AAPL") == "AAPL"
    assert global_assets.yahoo_ticker("CRYPTO", "btc") == "BTC-USD" and global_assets.yahoo_ticker("CRYPTO", "ETH-INR") == "ETH-USD"
    with pytest.raises(ValueError):
        global_assets.yahoo_ticker("US", "not a ticker")


def test_a_us_share_is_valued_in_dollars_and_rupees(db, yahoo):
    uid = person(db)
    h = global_assets.add(db, uid, "US", "aapl", 4, 150.0)
    assert h.asset_class == "INTERNATIONAL" and h.source == "GLOBAL"
    assert float(h.value) == pytest.approx(4 * 200 * 88) and float(h.avg_price) == pytest.approx(150 * 88)
    row = global_assets.view(db, uid)["holdings"][0]
    assert row["value_usd"] == pytest.approx(800) and row["pnl_usd"] == pytest.approx(200)
    assert row["pnl"] == pytest.approx(200 * 88) and row["pnl_pct"] == pytest.approx(33.333, rel=1e-3)


def test_a_rupee_cost_keeps_the_currency_move_and_a_second_save_replaces(db, yahoo):
    uid = person(db)
    global_assets.add(db, uid, "CRYPTO", "BTC", 0.01, 5_000_000, "INR")
    global_assets.add(db, uid, "CRYPTO", "BTC", 0.02, 5_000_000, "INR")
    rows = db.query(PortfolioHolding).filter(PortfolioHolding.user_id == uid).all()
    assert len(rows) == 1 and rows[0].asset_class == "CRYPTO"
    view = global_assets.view(db, uid)
    assert view["totals"]["CRYPTO"]["invested"] == pytest.approx(100_000)
    assert view["totals"]["CRYPTO"]["value"] == pytest.approx(0.02 * 70000 * 88)
    assert view["holdings"][0]["pnl_usd"] is None   # paid in rupees: no dollar cost to compare


def test_unknown_tickers_and_bad_rows_are_refused(db, yahoo):
    uid = person(db)
    with pytest.raises(ValueError, match="no price"):
        global_assets.add(db, uid, "US", "ZZZZ", 1, 10)
    with pytest.raises(ValueError):
        global_assets.add(db, uid, "STOCK", "AAPL", 1, 10)
    out = global_assets.from_csv(db, uid, "kind,ticker,quantity,avg_cost,cost_currency,name\nUS,AAPL,2,180,USD,Apple\nUS,ZZZZ,1,1,,\nCRYPTO,BTC,0,1,INR,\n")
    assert out["added"] == ["AAPL"] and len(out["problems"]) == 2
    with pytest.raises(ValueError):
        global_assets.from_csv(db, uid, "symbol,qty\nAAPL,1\n")


def test_market_watch_groups_and_adr_rupee_value(monkeypatch):
    monkeypatch.setattr(watch, "cache_get_json", lambda k: None)
    monkeypatch.setattr(watch, "cache_set_json", lambda *a, **k: None)
    monkeypatch.setattr(watch, "daily_quotes", lambda tickers: {"^NSEI": {"value": 24800.0, "previous": 24700.0, "change_pct": 0.4, "as_of": "2026-11-06"},
                                                                "INFY": {"value": 18.0, "previous": 18.0, "change_pct": 0.0, "as_of": "2026-11-05"}, **{"USDINR=X": QUOTES["USDINR=X"]}})
    monkeypatch.setattr(watch, "_gift_nifty", lambda: {"symbol": "GIFT", "label": "GIFT Nifty", "value": 24870.0, "change_pct": 1.59, "as_of": "06-Nov-2026 09:00"})
    out = {g["group"]: g["items"] for g in watch.watch()["groups"]}
    assert [i["symbol"] for i in out["India"]] == ["^NSEI", "GIFT"]
    assert out["Indian ADRs"][0]["inr_value"] == pytest.approx(18 * 88) and out["World"] == []


def test_the_assistant_reads_only_the_signed_in_persons_trades(monkeypatch):
    from app.portfolio import trade_reports

    seen = []
    monkeypatch.setattr(trade_reports, "insights", lambda db, uid: seen.append(uid) or {"insights": [{"title": "Your win rate is 60.0%", "description": "6 of 10."}],
                                                                                          "warnings": [], "opportunities": [], "recommendations": []})
    turn = {"actions": [], "analyses": 0, "blocks": [], "user_id": 7}
    assert tools.call(None, turn, "portfolio_insights", {})["shown_to_user"] and seen == [7]
    assert "win rate is 60.0%" in turn["blocks"][0] and "not advice" in turn["blocks"][0]
    assert "error" in tools.call(None, {"actions": [], "blocks": []}, "portfolio_insights", {})
    assert tools.call(None, turn, "portfolio_insights", {"user_id": 1})["error"]   # the model cannot pick whose trades
    assert any(s["function"]["name"] == "portfolio_insights" for s in tools.SCHEMAS) and "portfolio_insights" in chat._SYSTEM
