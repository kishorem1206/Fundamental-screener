"""W8: replay as of a moment. The last candle of a longer timeframe is rebuilt from 5-minute candles up to the replay
moment, for candles and indicators alike, so nothing after it is seen."""
import json
from datetime import datetime

import pytest
from fastapi.testclient import TestClient

from app.technical.bollinger.sessions import IST
from app.technical.chart import candles as ch


@pytest.fixture(scope="module")
def client():
    from app.main import app
    return TestClient(app)


def test_daily_candle_rebuilt_mid_session(db):
    day = ch.series(db, "NSE:RELIANCE", "1D", datetime.now(IST))
    fives = ch.series(db, "NSE:RELIANCE", "5m", datetime.now(IST))
    t = ch.epoch(fives[-40].start)                           # mid-session of a recent day
    cut = ch.as_of(db, "NSE:RELIANCE", "1D", day, t)
    last = cut[-1]
    t0 = ch.epoch(last.start)
    inside = [c for c in fives if t0 <= ch.epoch(c.start) <= t]
    assert inside and last.close == inside[-1].close and last.high == max(c.high for c in inside) and last.open == inside[0].open
    assert not last.complete and all(ch.epoch(c.start) <= t for c in cut)
    # stepping by days (the day's own start) leaves the candle whole
    whole = ch.as_of(db, "NSE:RELIANCE", "1D", day, ch.epoch(day[-2].start))
    assert whole[-1] == day[-2]


def test_routes_take_upto(client, db):
    fives = ch.series(db, "NSE:RELIANCE", "5m", datetime.now(IST))
    t = ch.epoch(fives[-40].start)
    r = client.get("/api/technical/chart/RELIANCE/candles", params={"tf": "1D", "upto": t, "limit": 5}).json()
    assert r["candles"][-1]["c"] == fives[-40].close and r["candles"][-1]["done"] is False
    specs = json.dumps([{"key": "s", "id": "sma", "params": {"length": 1}}])
    ind = client.get("/api/technical/chart/RELIANCE/indicators", params={"tf": "1D", "upto": t, "limit": 5, "specs": specs}).json()
    assert ind["series"]["s"]["lines"]["sma"][-1]["v"] == pytest.approx(fives[-40].close)
    hour = client.get("/api/technical/chart/RELIANCE/candles", params={"tf": "1H", "upto": t, "limit": 3}).json()["candles"]
    assert hour[-1]["t"] <= t and hour[-1]["c"] == fives[-40].close
