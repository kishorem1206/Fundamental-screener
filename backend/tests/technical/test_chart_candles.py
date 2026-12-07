"""Chart workspace candles (app/technical/chart/candles.py, /api/technical/chart/{symbol}/candles)."""
from datetime import date, datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.technical.bollinger import candles as cd
from app.technical.bollinger.sessions import IST
from app.technical.chart import candles as ch

NOW = datetime(2026, 12, 4, 16, 0, tzinfo=IST)


def _key(c):
    return (c.start, round(c.open, 6), round(c.high, 6), round(c.low, 6), round(c.close, 6), c.volume, c.complete, c.partial, c.source)


def _stocks(db, n=3):
    rows = db.execute(text("select stock_id from intraday_bars where interval = '5m' and source = 'NSE' "
                           "group by stock_id order by count(*) desc limit :n"), {"n": n}).all()
    return [r[0] for r in rows]


def test_epoch_is_ist_wall_clock_as_utc():
    assert ch.epoch(datetime(2026, 12, 4, 9, 15, tzinfo=IST)) == int(datetime(2026, 12, 4, 9, 15, tzinfo=timezone.utc).timestamp())
    assert ch.epoch(date(2026, 12, 4)) == int(datetime(2026, 12, 4, tzinfo=timezone.utc).timestamp())


@pytest.mark.parametrize("tf", ["5M", "10M", "15M", "30M", "1H", "2H", "4H", "1W", "1M"])
def test_chart_candles_equal_the_screener_candles(db, tf):
    stocks = _stocks(db)
    if not stocks:
        pytest.skip("no NSE intraday bars in this database")
    for sid in stocks:
        assert [_key(c) for c in ch.series(db, sid, tf, NOW)] == [_key(c) for c in cd.candles(db, sid, tf, NOW)], (sid, tf)


def test_chart_1d_equals_the_screener_on_its_800_days_and_reaches_further(db):
    for sid in _stocks(db):
        mine = ch.series(db, sid, "1D", NOW)
        theirs = cd.candles(db, sid, "1D", NOW)
        first = theirs[0].start
        assert [_key(c) for c in mine if c.start >= first] == [_key(c) for c in theirs], sid
        assert len(mine) >= len(theirs)


def _five(day: date) -> list:
    out, t = [], datetime.combine(day, datetime.min.time(), IST).replace(hour=9, minute=15)
    while t.hour < 15 or (t.hour == 15 and t.minute < 30):
        out.append(cd.Candle(t, 100, 101, 99, 100.5, 10.0, sources={"NSE"}))
        t += timedelta(minutes=5)
    return out


def test_45m_buckets_follow_the_session():
    day = date(2026, 12, 3)
    got = cd.aggregate(_five(day), 45, 5, NOW)
    starts = [c.start.strftime("%H:%M") for c in got]
    assert starts == ["09:15", "10:00", "10:45", "11:30", "12:15", "13:00", "13:45", "14:30", "15:15"]
    assert got[-1].parts == 3 and not got[-1].partial          # 15:15–15:30 is short, and complete
    assert all(c.volume == 90.0 for c in got[:-1]) and got[-1].volume == 30.0
    assert all(c.complete for c in got)


def test_window_since_to_and_limit():
    cands = _five(date(2026, 12, 3))
    last, more = ch.window(cands, 10, None, None)
    assert len(last) == 10 and more and last[-1] is cands[-1]
    before, _ = ch.window(cands, 5, ch.epoch(cands[20].start), None)
    assert before[-1] is cands[19] and len(before) == 5
    since, more = ch.window(cands, 5, None, ch.epoch(cands[-2].start))
    assert since == cands[-2:] and not more


def test_endpoint_daily_window_and_contract():
    from app.main import app
    client = TestClient(app)
    r = client.get("/api/technical/chart/RELIANCE/candles", params={"tf": "1D", "limit": 30})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["stock_id"] == "NSE:RELIANCE" and body["adjusted"] == "split_bonus" and len(body["candles"]) == 30
    assert {"t", "o", "h", "l", "c", "v", "done", "partial", "src"} <= set(body["candles"][0])
    assert [c["t"] for c in body["candles"]] == sorted(c["t"] for c in body["candles"])
    assert client.get("/api/technical/chart/RELIANCE/candles", params={"tf": "7M"}).status_code == 400


def test_forming_candle_is_returned_by_since_on_every_timeframe(db):
    """Phase 3: the live feed writes the forming 5M bar (recorder upsert) and today's live daily row; the chart's
    `since` read returns them as still forming (done = false) on 5M, 15M, 1H and 1D. Planted in a rolled-back
    transaction."""
    sid = (_stocks(db, 1) or [None])[0]
    if sid is None:
        pytest.skip("no NSE intraday bars in this database")
    # a Monday well after the stored history (a fixed date became "today" once the calendar reached it)
    last = db.execute(text("select max(bar_start) from intraday_bars where stock_id = :s"), {"s": sid}).scalar().astimezone(IST).date()
    monday = last + timedelta(days=14 - last.weekday())
    bar = datetime(monday.year, monday.month, monday.day, 10, 0, tzinfo=IST)
    now = bar + timedelta(minutes=2)
    db.execute(text("insert into intraday_bars (stock_id, interval, bar_start, open, high, low, close, volume, source, samples, cum_volume, partial, updated_at) "
                    "values (:s, '5m', :t, 100, 101, 99, 100.5, 1000, 'NSE', 2, 5000, false, now())"), {"s": sid, "t": bar})
    db.execute(text("insert into price_bars_daily (stock_id, bar_date, open, high, low, close, adj_close, volume, source) "
                    "values (:s, :d, 100, 101, 99, 100.5, 100.5, 5000, 'live_nse') on conflict do nothing"), {"s": sid, "d": bar.date()})
    since = ch.epoch(bar)
    five, _ = ch.window(ch.series(db, sid, "5M", now), 1500, None, since)
    assert [(c.start, c.complete) for c in five] == [(bar, False)]
    fifteen = ch.series(db, sid, "15M", now)[-1]
    assert fifteen.start == bar and not fifteen.complete
    hour = ch.series(db, sid, "1H", now)[-1]
    assert hour.start == bar.replace(hour=9, minute=15) and not hour.complete
    day = ch.series(db, sid, "1D", now)[-1]
    assert day.start == bar.date() and not day.complete and day.source == "NSE (live)"
