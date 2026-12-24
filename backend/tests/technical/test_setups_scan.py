"""The setups scan and its API: what is stored, who is left out, and what the address may change."""
from datetime import date

import pandas as pd
import pytest
from sqlalchemy import text
from starlette.testclient import TestClient

from app.prices import breaks
from app.prices.breaks import Break
from app.technical.setups import scan


@pytest.fixture()
def table(db):
    if db.execute(text("select to_regclass('setup_scan')")).scalar() is None:
        pytest.skip("migration 0091 not applied here")
    return db


def some_bars(db, n=6):
    """A few real, current stocks with a full window of bars."""
    day = scan.last_day(db)
    ids = [r[0] for r in db.execute(text("select stock_id from price_bars_daily where bar_date = :d and stock_id like 'NSE:%' and volume > 0 "
                                         "and stock_id = any(select stock_id from index_constituents where index_id = 'nifty-50' and effective_to is null) limit :n"), {"d": day, "n": n})]
    df = pd.read_sql(text("select stock_id, bar_date, open, high, low, close, volume from price_bars_daily where stock_id = any(:i) and bar_date <= :d "
                          "and bar_date > cast(:d as date) - 420 order by stock_id, bar_date"), db.connection(), params={"i": ids, "d": day}, coerce_float=True)
    return {sid: g for sid, g in df.groupby("stock_id")}, day


def broken(sid, day):
    return Break(sid, day, day, 600.0, 100.0, 101.0, None)


def test_a_recent_break_leaves_the_stock_out_with_its_reason(db, monkeypatch):
    bars, day = some_bars(db)
    sid = next(iter(bars))
    monkeypatch.setattr(breaks, "latest", lambda db: {sid: broken(sid, bars[sid]["bar_date"].iloc[-20])})
    bars[sid] = bars[sid].tail(20)
    got, counts = scan.readings(db, "qullamaggie", bars=bars)
    assert got[sid]["status"] == scan.LEFT_OUT and not got[sid]["eligible"] and "cannot be compared" in got[sid]["reason"]
    assert counts["left_out"] == 1 and counts["read"] == len(bars) - 1


def test_with_enough_sessions_after_the_break_it_is_read_again(db, monkeypatch):
    bars, day = some_bars(db)
    sid = next(iter(bars))
    bars[sid] = bars[sid].tail(120)
    monkeypatch.setattr(breaks, "latest", lambda db: {sid: broken(sid, bars[sid]["bar_date"].iloc[0])})
    got, counts = scan.readings(db, "qullamaggie", bars=bars)
    assert got[sid]["status"] != scan.LEFT_OUT and got[sid]["break_day"] and counts["left_out"] == 0


def test_a_stock_that_did_not_trade_on_the_last_day_is_not_listed(db):
    bars, _ = some_bars(db)
    sid = next(iter(bars))
    bars[sid] = bars[sid].iloc[:-1]
    got, counts = scan.readings(db, "qullamaggie", bars=bars)
    assert sid not in got and counts["not_traded"] == 1


def test_the_scan_replaces_what_was_stored(table, monkeypatch):
    bars, day = some_bars(table)
    monkeypatch.setattr(scan, "load", lambda db, since: bars)
    scan.scan(table, log=lambda m: None)
    scan.scan(table, log=lambda m: None)
    assert table.execute(text("select count(*) from setup_scan")).scalar() == len(bars) and scan.stored_day(table) == day


def test_nothing_readable_keeps_what_is_stored(table, monkeypatch):
    bars, _ = some_bars(table)
    monkeypatch.setattr(scan, "load", lambda db, since: bars)
    scan.scan(table, log=lambda m: None)
    monkeypatch.setattr(scan, "load", lambda db, since: {})
    scan.scan(table, log=lambda m: None)
    assert table.execute(text("select count(*) from setup_scan")).scalar() == len(bars)


@pytest.fixture()
def client(table):
    from app.main import app
    return TestClient(app)


def test_api_lists_eligible_stocks_only(client):
    r = client.get("/api/technical/setups/qullamaggie").json()
    assert r["limits"]["min_move_pct"] == 30 and r["changed"] == [] and sum(r["counts"].values()) == r["eligible"]
    assert all(x["eligible"] and x["status"] not in ("NONE", scan.LEFT_OUT) for x in r["rows"])


def test_api_with_a_changed_limit(client):
    own = client.get("/api/technical/setups/qullamaggie").json()
    r = client.get("/api/technical/setups/qullamaggie?min_value_cr=50").json()
    assert r["changed"] == ["min_value_cr"] and r["eligible"] < own["eligible"] and all(x["value_cr"] >= 50 for x in r["rows"])


@pytest.mark.parametrize("path, code", [("nothing", 404), ("qullamaggie?min_move_pct=5000", 400), ("qullamaggie?banana=1", 400), ("qullamaggie?min_move_pct=x", 400),
                                        ("qullamaggie?min_move_pct=nan", 400), ("qullamaggie/NOSUCHSTOCK", 404)])
def test_api_refuses_what_it_does_not_know(client, path, code):
    assert client.get(f"/api/technical/setups/{path}").status_code == code


def test_api_one_stock_agrees_with_the_list(client):
    rows = client.get("/api/technical/setups/qullamaggie").json()["rows"]
    if not rows:
        pytest.skip("nothing listed today")
    r = client.get(f"/api/technical/setups/qullamaggie/{rows[0]['symbol']}").json()
    assert r["reading"]["status"] == rows[0]["status"] and r["reading"]["level"] == rows[0]["level"] and len(r["bars"]) <= 130


def test_api_lists_the_price_breaks(client):
    r = client.get("/api/prices/breaks?days=365").json()
    assert all(date.fromisoformat(b["day"]) >= date.fromisoformat(r["since"]) and b["text"] for b in r["breaks"])


def test_api_past_results(client, monkeypatch, tmp_path):
    from app.technical.setups import history
    monkeypatch.setattr(history, "_file", lambda setup: tmp_path / f"{setup}.json")
    assert client.get("/api/technical/setups/qullamaggie/past-results").json() == {"available": False}
    history.save("qullamaggie", {"all": {"the screen's breakouts": {"n": 3}}}, [{"stock_id": "A", "screen": True}, {"stock_id": "B", "screen": False}], "2026-12-24")
    r = client.get("/api/technical/setups/qullamaggie/past-results").json()
    assert r["available"] and r["stocks"] == 1 and r["groups"]["all"]["the screen's breakouts"]["n"] == 3
