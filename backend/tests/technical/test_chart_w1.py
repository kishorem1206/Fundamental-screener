"""W1 backend: your own intervals, the dividend view (ADJ), time-axis events, screener signals, compare with any
symbol, chart settings."""
from datetime import datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.technical.bollinger.sessions import IST
from app.technical.chart import candles as ch
from app.technical.chart import context, store

NOW = datetime(2026, 12, 4, 16, 0, tzinfo=IST)


def test_interval_parsing():
    """Small m = minutes, capital M = months (user, 7 Dec); the earlier 15M (minutes) and 3MO forms still read."""
    ok = {"5m": ("min", 5), "45m": ("min", 45), "375m": ("min", 375), "3H": ("min", 180), "2D": ("day", 2), "2W": ("week", 2),
          "1M": ("month", 1), "3M": ("month", 3), "6M": ("month", 6), "12M": ("month", 12),
          "15M": ("min", 15), "45M": ("min", 45), "3MO": ("month", 3), "12MO": ("month", 12)}
    for tf, want in ok.items():
        assert ch.parse_tf(tf) == want, tf
    for bad in ("7M", "7m", "380m", "0D", "5MO", "1S", "", "H", "1Y", "1m"):
        assert ch.parse_tf(bad) is None, bad
    assert ch.is_intraday("50m") and not ch.is_intraday("2D") and not ch.is_intraday("3M")
    assert [ch.canonical(x) for x in ("15M", "3MO", "1H", "12M", "2W")] == ["15m", "3M", "1H", "12M", "2W"]


def _same(a, b):
    return (a.start, round(a.open, 4), round(a.high, 4), round(a.low, 4), round(a.close, 4)) == \
           (b.start, round(b.open, 4), round(b.high, 4), round(b.low, 4), round(b.close, 4))


def test_standard_timeframes_unchanged(db):
    for tf in ("15M", "1D", "1W", "1M"):
        got = ch.series(db, "NSE:RELIANCE", tf, NOW)
        assert got and all(_same(a, b) for a, b in zip(got, ch._standard(db, "NSE:RELIANCE", tf, NOW)))


def test_n_day_week_month_candles_combine_the_base_ones(db):
    d1 = ch.series(db, "NSE:RELIANCE", "1D", NOW)
    d2 = ch.series(db, "NSE:RELIANCE", "2D", NOW)
    assert len(d2) == (len(d1) + 1) // 2
    for k in (0, 5, len(d2) - 2):
        a, b = d1[2 * k], d1[2 * k + 1]
        c = d2[k]
        assert c.start == a.start and c.open == a.open and c.close == b.close and c.high == max(a.high, b.high) and c.low == min(a.low, b.low)
    w = ch.series(db, "NSE:RELIANCE", "1W", NOW)
    w2 = ch.series(db, "NSE:RELIANCE", "2W", NOW)
    assert all(abs(x.high - max(y.high for y in w if 0 <= (y.start - x.start).days < 14)) < 1e-9 for x in w2[-10:])
    m = ch.series(db, "NSE:RELIANCE", "1M", NOW)
    q = ch.series(db, "NSE:RELIANCE", "3M", NOW)
    assert [c.start for c in q] == [c.start for c in ch.series(db, "NSE:RELIANCE", "3MO", NOW)]
    assert all(x.start.month in (1, 4, 7, 10) or x is q[0] for x in q)
    last_q = [y for y in m if y.start >= q[-1].start]
    assert q[-1].close == last_q[-1].close and q[-1].high == max(y.high for y in last_q)
    assert not q[-1].complete                         # December 2026 is still open on 4 Dec


def test_custom_minutes_aggregate_five_minute_bars(db):
    c50 = ch.series(db, "NSE:RELIANCE", "50m", NOW)
    five = ch.series(db, "NSE:RELIANCE", "5m", NOW)
    assert c50 and five
    last = c50[-1]
    parts = [c for c in five if last.start <= c.start < last.start + timedelta(minutes=50)]
    assert parts and last.open == parts[0].open and last.close == parts[-1].close
    assert last.high == max(c.high for c in parts) and last.low == min(c.low for c in parts)


def test_dividend_view_scales_prices_before_each_ex_date(db):
    plain = {c.start: c for c in ch.series(db, "NSE:ITC", "1D", NOW)}
    adj = {c.start: c for c in ch.series(db, "NSE:ITC", "1D", NOW, adj=True)}
    factors = ch.dividend_factors(db, "NSE:ITC", {d: c.close for d, c in plain.items()})
    assert factors, "ITC has NSE dividends"
    ex, f = factors[-1]
    before = max(d for d in plain if d < ex)
    after = min(d for d in plain if d >= ex)
    assert abs(adj[before].close - plain[before].close * ch._multiplier(before, factors)) < 1e-6
    assert ch._multiplier(before, factors) < 1 and abs(adj[after].close - plain[after].close * ch._multiplier(after, factors)) < 1e-6
    assert adj[max(plain)].close == plain[max(plain)].close            # the latest close never moves
    assert adj[before].volume == plain[before].volume                  # volume unchanged by a dividend
    # the factor is (previous close - dividend) / previous close
    amount = float(db.execute(text("select sum(dividend_per_share) from nse_corporate_actions where stock_id = 'NSE:ITC' "
                                   "and action_type = 'DIVIDEND' and ex_date = :d"), {"d": ex}).scalar())
    assert abs(f - (plain[before].close - amount) / plain[before].close) < 1e-9
    w_adj = ch.series(db, "NSE:ITC", "1W", NOW, adj=True)
    w = ch.series(db, "NSE:ITC", "1W", NOW)
    assert len(w_adj) == len(w) and w_adj[-1].close == w[-1].close and w_adj[-60].close < w[-60].close


def test_index_has_no_dividend_view_and_no_intraday(db):
    assert ch.series(db, "IDX:Nifty 50", "1D", NOW, adj=True) == ch.series(db, "IDX:Nifty 50", "1D", NOW)
    assert ch.series(db, "IDX:Nifty 50", "50m", NOW) == []
    assert len(ch.series(db, "IDX:Nifty 50", "2W", NOW)) > 10


def test_events_and_signals(db):
    ev = context.events(db, "NSE:ITC")
    assert ev["dividends"] and all(e["amount"] for e in ev["dividends"])
    assert all(set(e) >= {"date", "purpose", "upcoming"} for e in ev["earnings"])
    sig = context.signals(db, "NSE:RELIANCE")
    assert sig["bollinger"] and sig["mtf"]
    for ln in sig["trendlines"]:
        assert ln["tf"] in ("1D", "1W") and ln["start"]["t"] <= ln["end"]["t"]
    tfs = [ln["tf"] for ln in sig["trendlines"]]
    assert len(tfs) == len(set(tfs))                     # the most recent line only, one per timeframe
    newest = db.execute(text("select number from trendline_lines where stock_id = 'NSE:RELIANCE' and timeframe = '1D' "
                             "and (lead or state in ('ACTIVE', 'CANDIDATE')) order by seq desc limit 1")).scalar()
    assert newest is None or [ln["number"] for ln in sig["trendlines"] if ln["tf"] == "1D"] == [newest]
    assert context.events(db, "IDX:Nifty 50")["dividends"] == []


def test_trendline_drawn_where_the_engine_put_it(db):
    """The chart's line value at its second point equals the stored second price (same bar counting)."""
    row = db.execute(text("select start_date, start_price, second_date, second_price, slope from trendline_lines "
                          "where stock_id = 'NSE:RELIANCE' and timeframe = '1D' order by seq desc limit 1")).first()
    days = [c.start for c in ch.series(db, "NSE:RELIANCE", "1D", NOW)]
    a, b = days.index(row.start_date), days.index(row.second_date)
    assert abs(float(row.start_price) + row.slope * (b - a) - float(row.second_price)) < 0.05


def _users(db):
    return [r[0] for r in db.execute(text("select id from auth_users order by id limit 1")).all()]


def test_settings_round_trip_and_validation(db):
    (u,) = _users(db)
    store.save_settings(db, u, {"canvas": {"background": "#101010", "grid": False}, "events": {"dividends": True}})
    assert store.get_settings(db, u)["settings"]["canvas"]["grid"] is False
    for bad in ({"nope": {}}, {"canvas": {"x": [1]}}, {"canvas": "x"}, "x"):
        with pytest.raises(ValueError):
            store.save_settings(db, u, bad)


def test_drawing_prefs_are_their_own_section(db):
    """Templates, last looks and favourites (23 Dec 2026): checked, and never lost when the chart settings are saved,
    reset, or sent back by a page that still holds an old copy of them."""
    (u,) = _users(db)
    look = {"color": "#2962ff", "width": 2, "levels": [{"v": 0.5, "on": True}]}
    prefs = {"templates": {"trendline": {"Thick": look}}, "last": {"rect": {"color": "#111111"}}, "favorites": ["trendline", "rect", "trendline"], "favBar": False}
    saved = store.save_drawing_prefs(db, u, prefs)
    assert saved["favorites"] == ["trendline", "rect"]
    store.save_settings(db, u, {"canvas": {"gridVert": False}, "drawing": {"templates": {}}, "ratios": {"r": "cfo / pat"}})
    got = store.get_settings(db, u)["settings"]
    assert got["drawing"] == saved and got["canvas"] == {"gridVert": False}
    store.save_settings(db, u, {})                                       # "Reset to defaults"
    got = store.get_settings(db, u)["settings"]
    assert got["drawing"] == saved and got["ratios"] == {"r": "cfo / pat"} and "canvas" not in got
    for bad in ("x", {"nope": {}}, {"templates": {"unknown_tool": {}}}, {"favorites": ["unknown_tool"]}, {"templates": {"rect": {"": look}}},
                {"templates": {"rect": {"A": 3}}}, {"last": {"rect": 3}}, {"templates": {"rect": {str(i): {"x": "y" * 900} for i in range(120)}}}):
        with pytest.raises(ValueError):
            store.save_drawing_prefs(db, u, bad)
    assert store.get_settings(db, u)["settings"]["drawing"] == saved


def test_layout_accepts_custom_intervals_and_overlays(db):
    lay = {"grid": 1, "sync": {"symbol": False, "tf": False, "crosshair": True}, "active": 0,
           "charts": [{"symbol": "RELIANCE", "tf": "3M", "type": "candles", "specs": [], "compare": "INFY", "overlays": ["TCS"], "adj": True}]}
    store.check_layout(lay)
    with pytest.raises(ValueError):
        store.check_layout({**lay, "charts": [{**lay["charts"][0], "overlays": ["a"] * 6}]})
    with pytest.raises(ValueError):
        store.check_layout({**lay, "charts": [{**lay["charts"][0], "tf": "7M"}]})


def test_endpoints():
    from app.main import app
    c = TestClient(app)
    r = c.get("/api/technical/chart/RELIANCE/candles", params={"tf": "2W", "limit": 20}).json()
    assert len(r["candles"]) == 20
    assert c.get("/api/technical/chart/RELIANCE/candles", params={"tf": "7M"}).status_code == 400
    m15 = c.get("/api/technical/chart/RELIANCE/candles", params={"tf": "15m", "limit": 30}).json()["candles"]
    assert m15 == c.get("/api/technical/chart/RELIANCE/candles", params={"tf": "15M", "limit": 30}).json()["candles"]
    a = c.get("/api/technical/chart/ITC/candles", params={"tf": "1D", "limit": 300, "adj": True}).json()
    assert a["adjusted"] == "split_bonus_dividend"
    assert c.get("/api/technical/chart/ITC/events").json()["dividends"]
    assert "stage" in c.get("/api/technical/chart/RELIANCE/signals").json()
    cmp = c.get("/api/technical/chart/RELIANCE/compare", params={"against": "INFY", "tf": "1D"}).json()
    assert cmp["against_id"] == "NSE:INFY" and not cmp["against_is_index"] and cmp["points"]
    idx = c.get("/api/technical/chart/RELIANCE/compare", params={"against": "Nifty 50", "tf": "1W"}).json()
    assert idx["against_is_index"] and idx["points"]
    ind = c.get("/api/technical/chart/RELIANCE/indicators", params={"tf": "3M", "specs": '[{"key":"a","id":"ema","params":{"length":5}}]'}).json()
    assert ind["series"]["a"]["lines"]["ema"]
