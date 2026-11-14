"""The holdings through the day (app/portfolio/intraday_curve.py). Offline: Yahoo and Redis are fakes."""
import uuid

import pandas as pd
import pytest

from app.auth import core
from app.infrastructure.database.models import AuthUser, PortfolioHolding
from app.portfolio import intraday_curve


def _frames():
    idx = pd.DatetimeIndex(["2026-11-12 09:15", "2026-11-12 09:20", "2026-11-12 15:25"]).tz_localize("Asia/Kolkata")
    bars = pd.concat({
        "AAA.NS": pd.DataFrame({"Open": [101.0, 102, 103], "Close": [102.0, 103, 104]}, index=idx),
        "^NSEI": pd.DataFrame({"Open": [1000.0, 1001, 1002], "Close": [1001.0, 1002, 1010]}, index=idx),
    }, axis=1)
    didx = pd.DatetimeIndex(["2026-11-11", "2026-11-12"])
    daily = pd.concat({"AAA.NS": pd.DataFrame({"Close": [100.0, 104]}, index=didx), "^NSEI": pd.DataFrame({"Close": [1000.0, 1010]}, index=didx)}, axis=1)
    return bars, daily


def test_the_day_is_valued_against_the_previous_close_and_the_open(db, monkeypatch):
    u = AuthUser(email=f"curve-{uuid.uuid4().hex[:6]}@example.com", name="T", role="member", status="active", can_use_ai=True, signup_method="admin", created_at=core.now())
    db.add(u)
    db.flush()
    db.add(PortfolioHolding(id=str(uuid.uuid4()), user_id=u.id, source="KITE", symbol="AAA", name="AAA", asset_class="EQUITY", quantity=10, value=1040, as_of=core.now()))
    db.add(PortfolioHolding(id=str(uuid.uuid4()), user_id=u.id, source="KITE_MF", symbol="FUND", name="F", asset_class="EQUITY_FUND", quantity=5, value=500, as_of=core.now()))
    db.flush()
    monkeypatch.setattr(intraday_curve, "_download", lambda tickers: (_frames() if "FUND.NS" not in tickers else pytest.fail("a fund was priced")))
    monkeypatch.setattr(intraday_curve, "cache_get_json", lambda k: None)
    monkeypatch.setattr(intraday_curve, "cache_set_json", lambda *a, **k: None)
    out = intraday_curve.curve(db, u.id)
    assert out["available"] and out["day"] == "2026-11-12" and out["holdings"] == 1 and out["base_value"] == 1000.0 and out["open_value"] == 1010.0
    first, last = out["points"][0], out["points"][-1]
    assert first["t"] == "09:15" and first["pnl"] == 10.0 and first["pnl_open"] == 0.0
    assert last["t"] == "15:30" and last["pnl"] == 40.0 and last["pct"] == pytest.approx(4.0) and last["pnl_open"] == 30.0 and last["pct_open"] == pytest.approx(30 / 1010 * 100, abs=1e-3)
    assert last["nifty_pct"] == pytest.approx(1.0) and out["points"][1]["t"] == "09:20"


def test_no_listed_holdings_says_so(db):
    u = AuthUser(email=f"curve-{uuid.uuid4().hex[:6]}@example.com", name="T", role="member", status="active", can_use_ai=True, signup_method="admin", created_at=core.now())
    db.add(u)
    db.flush()
    assert intraday_curve.curve(db, u.id)["available"] is False


def test_the_broker_quantity_is_what_is_held_when_the_tradebook_misses_sells(db):
    """53 bought in the tradebook, 19 at the broker: the broker's quantity and cost are what is held."""
    from datetime import date

    from app.infrastructure.database.models import PortfolioTrade
    from app.portfolio import trade_analytics as ta

    u = AuthUser(email=f"curve-{uuid.uuid4().hex[:6]}@example.com", name="T", role="member", status="active", can_use_ai=True, signup_method="admin", created_at=core.now())
    db.add(u)
    db.flush()
    db.add(PortfolioTrade(user_id=u.id, symbol="ZZQTY", trade_date=date(2025, 1, 2), trade_type="BUY", quantity=53, price=100, source="TRADEBOOK_CSV", imported_at=core.now()))
    db.add(PortfolioHolding(id=str(uuid.uuid4()), user_id=u.id, source="KITE", symbol="ZZQTY", name="ZZQTY", asset_class="EQUITY", quantity=19,
                            avg_price=120, last_price=150, value=19 * 150, as_of=core.now()))
    db.flush()
    row = next(r for r in ta.holdings(db, u.id)["holdings"] if r["symbol"] == "ZZQTY")
    assert row["quantity"] == 19 and row["avg_cost"] == pytest.approx(120.0)        # the broker's quantity and average cost
    db.query(PortfolioHolding).filter(PortfolioHolding.user_id == u.id).update({"avg_price": None})
    db.flush()
    row = next(r for r in ta.holdings(db, u.id)["holdings"] if r["symbol"] == "ZZQTY")
    assert row["quantity"] == 19 and row["avg_cost"] == pytest.approx(100.0)        # no broker cost: the tradebook's


def _console_xlsx(rows):
    import io

    import openpyxl

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append(["Holdings Statement as on 2026-11-12"])
    ws.append(["Client ID", "AB1234"])
    ws.append([])
    ws.append(["Symbol", "ISIN", "Sector", "Quantity Available", "Quantity Discrepant", "Quantity Long Term", "Quantity Pledged (Margin)",
               "Quantity Pledged (Loan)", "Average Price", "Previous Closing Price", "Unrealized P&L", "Unrealized P&L Pct."])
    for r in rows:
        ws.append(r)
    out = io.BytesIO()
    wb.save(out)
    return out.getvalue()


def test_the_secondary_demat_from_console_is_added_and_marked(db):
    from app.portfolio import importers, trade_analytics as ta

    u = AuthUser(email=f"curve-{uuid.uuid4().hex[:6]}@example.com", name="T", role="member", status="active", can_use_ai=True, signup_method="admin", created_at=core.now())
    db.add(u)
    db.flush()
    db.add(PortfolioHolding(id=str(uuid.uuid4()), user_id=u.id, source="KITE", symbol="ZZSEC", name="ZZSEC", asset_class="EQUITY", quantity=19,
                            avg_price=100, last_price=150, value=2850, as_of=core.now()))
    db.flush()
    raw = _console_xlsx([["ZZSEC", "", "IT", 10, 0, 10, 0, 0, 120, 150, 300, 25], ["ZZONLY", "", "IT", 5, 0, 5, 0, 0, 50, 60, 50, 20]])
    text = importers.table_text(raw)
    out = importers.from_csv(db, u.id, text, source=importers.SECONDARY)
    assert out["rows"] == 2
    rows = {r["symbol"]: r for r in ta.holdings(db, u.id)["holdings"]}
    assert rows["ZZSEC"]["quantity"] == 29 and rows["ZZSEC"]["accounts"] == {"KITE": 19.0, importers.SECONDARY: 10.0}
    assert rows["ZZONLY"]["quantity"] == 5 and rows["ZZONLY"]["accounts"] == {importers.SECONDARY: 5.0}
    importers.from_csv(db, u.id, importers.table_text(_console_xlsx([["ZZSEC", "", "IT", 4, 0, 4, 0, 0, 120, 150, 120, 25]])), source=importers.SECONDARY)
    rows = {r["symbol"]: r for r in ta.holdings(db, u.id)["holdings"]}
    assert rows["ZZSEC"]["quantity"] == 23 and "ZZONLY" not in rows      # a newer upload replaces the older one
