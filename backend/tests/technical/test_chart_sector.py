"""Sector and index analysis for the chart (app/technical/chart/sector.py): index candles are NSE's own bars, the
comparison uses the Market Structure page's functions and gives its values, breadth uses its rules, peers are like for
like."""
from datetime import datetime

import pandas as pd
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.markets.structure import breadth as br
from app.markets.structure import runner, structure
from app.markets.structure import settings as ms
from app.technical.bollinger.sessions import IST
from app.technical.chart import candles as ch
from app.technical.chart import sector as sc

NOW = datetime(2026, 12, 4, 16, 0, tzinfo=IST)


def test_index_symbol_resolves_any_case(db):
    s = sc.resolve(db, "idx:nifty bank")
    assert s and s.is_index and s.id == "IDX:Nifty Bank"
    assert sc.resolve(db, "IDX:No Such Index") is None
    assert not sc.resolve(db, "RELIANCE").is_index


def test_index_candles_are_nse_bars_never_averages(db):
    rows = db.execute(text("select bar_date, open, high, low, close from index_bars_daily where index_name = 'Nifty Bank' order by bar_date")).all()
    d1 = ch.series(db, "IDX:Nifty Bank", "1D", NOW)
    assert len(d1) == len(rows) and all(abs(c.close - float(r.close)) < 1e-9 and abs(c.high - float(r.high or r.close)) < 1e-9 for c, r in zip(d1, rows))
    weeks = ch.series(db, "IDX:Nifty Bank", "1W", NOW)
    by_week: dict = {}
    for r in rows:
        by_week.setdefault(r.bar_date.toordinal() - r.bar_date.weekday(), []).append(r)
    for w in weeks[-20:]:
        days = by_week[w.start.toordinal()]
        assert abs(w.close - float(days[-1].close)) < 1e-9 and abs(w.high - max(float(x.high or x.close) for x in days)) < 1e-9
    assert ch.series(db, "IDX:Nifty Bank", "1H", NOW) == []


def test_close_only_index_is_flagged_partial(db):
    name = db.execute(text("select index_name from index_bars_daily where open is null limit 1")).scalar()
    if name is None:
        return
    cands = ch.series(db, "IDX:" + name, "1D", NOW)
    assert any(c.partial for c in cands)


def test_compare_equals_market_structure_readings(db):
    cfg = ms.load(db)
    frames = runner.bars(db, ["Nifty Bank", "Nifty 50", "Nifty 500"])
    states = {"Nifty Bank": structure.states(frames["Nifty Bank"], cfg)}
    for bench, tf in (("Nifty 50", "1D"), ("Nifty 500", "1W"), ("Nifty 500", "1M")):
        want = runner.readings("Nifty Bank", frames, bench, tf, states, cfg)[-1]
        got = sc.compare(db, "IDX:Nifty Bank", bench, tf)["latest"]
        assert got["date"] == want["bar_date"].isoformat()
        assert abs(got["rs_ratio"] - want["rs_ratio"]) < 0.01 and abs(got["rs_momentum"] - want["rs_momentum"]) < 0.01
        assert got["quadrant"] == want["quadrant"]
        assert got["rel_1m"] == want["rel_1m"]


def test_ratio_line_is_stock_over_index(db):
    c = sc.compare(db, "NSE:RELIANCE", "Nifty 50", "1D")
    stock = dict(db.execute(text("select bar_date, close from price_bars_daily where stock_id = 'NSE:RELIANCE'")).all())
    idx = dict(db.execute(text("select bar_date, close from index_bars_daily where index_name = 'Nifty 50'")).all())
    for p in c["points"][-30:]:
        d = pd.Timestamp(p["date"]).date()
        assert abs(p["ratio"] - float(stock[d]) / float(idx[d])) < 1e-7


def test_sector_breadth_equals_market_structure_rules(db):
    sector = "Oil, Gas & Consumable Fuels"
    ids = [r[0] for r in db.execute(text("select id from stocks where is_active and sector = :s"), {"s": sector})]
    got = sc.sector_breadth(db, sector)["latest"]
    cal = sc._calendar(db)
    want = br.build(db, cal, {sector: ids})
    last = want[want["universe"] == sector].iloc[-1]
    assert got["date"] == last["bar_date"].isoformat()
    for k in ("advances", "declines", "above_20", "above_50", "above_200", "new_highs", "new_lows"):
        assert got[k] == float(last[k]), k


def test_peers_are_like_for_like(db):
    p = sc.leaders(db, "NSE:RELIANCE", "Nifty Oil & Gas")
    basic = db.execute(text("select basic_industry, industry from stocks where id = 'NSE:RELIANCE'")).one()
    assert p["level"] in ("basic industry", "industry")
    col = "basic_industry" if p["level"] == "basic industry" else "industry"
    group = {r[0] for r in db.execute(text(f"select id from stocks where {col} = :g"), {"g": p["group"]})}
    assert p["group"] == getattr(basic, col) and all(r["stock_id"] in group for r in p["rows"])
    assert [r["rank"] for r in p["rows"]] == list(range(1, len(p["rows"]) + 1))
    assert all(a["rel_3m"] >= b["rel_3m"] for a, b in zip(p["rows"], p["rows"][1:]))


def test_endpoints():
    from app.main import app
    c = TestClient(app)
    assert any(i["name"] == "Nifty Bank" for i in c.get("/api/technical/chart/sector/indices").json()["indices"])
    r = c.get("/api/technical/chart/IDX%3ANifty%20Bank/candles", params={"tf": "1D", "limit": 50}).json()
    assert r["is_index"] and len(r["candles"]) == 50 and set(r["sources"]) <= {"NSE index", "NSE index (live)"}
    slash = c.get("/api/technical/chart/IDX:Nifty Financial Services 25/50/candles", params={"tf": "1W", "limit": 5})
    assert slash.status_code == 200 and slash.json()["symbol"] == "Nifty Financial Services 25/50"
    s = c.get("/api/technical/chart/RELIANCE/sector").json()
    assert s["sector_index"] == "Nifty Oil & Gas" and s["breadth"]["latest"] and s["peers"]["rows"]
    assert c.get("/api/technical/chart/RELIANCE/compare", params={"against": "Nifty 500", "tf": "1W"}).json()["points"]
    assert c.get("/api/technical/chart/IDX:Nifty Bank/patterns", params={"tf": "1D"}).status_code == 200
    assert c.get("/api/technical/chart/IDX:Nifty Bank/indicators", params={"tf": "1D", "specs": '[{"key":"a","id":"rsi"}]'}).json()["series"]["a"]["lines"]["rsi"]
