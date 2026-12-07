"""Completed 5-minute candles from Yahoo (user, 2026-12-07): Yahoo's candle replaces the one built from NSE's minute
readings, the live recorder never writes over it, and volume carries on after a replaced candle. Rolled back; Yahoo
is stubbed."""
from datetime import datetime, timedelta

import pandas as pd
from sqlalchemy import text

from app.technical.bollinger import yahoo_bars
from app.technical.bollinger.sessions import IST

SID = "NSE:RELIANCE"


def _day():
    return datetime(2031, 3, 3, tzinfo=IST)            # a Monday far from stored data


def test_yahoo_replaces_nse_and_recorder_keeps_off(db, monkeypatch):
    t0 = _day().replace(hour=9, minute=15)
    db.execute(text("insert into intraday_bars (stock_id, interval, bar_start, open, high, low, close, volume, source, samples, cum_volume, partial, updated_at) "
                    "values (:s, '5m', :t, 100, 100, 99.5, 99.5, 50, 'NSE', 2, 5000, true, now())"), {"s": SID, "t": t0})
    frame = pd.DataFrame({"Open": [100.2], "High": [101.5], "Low": [99.0], "Close": [101.0], "Volume": [1200]}, index=pd.DatetimeIndex([t0]))
    import app.technical.bollinger.backfill as bf
    monkeypatch.setattr(bf, "frames", lambda symbols, interval, period=None: iter([("RELIANCE", frame)]))
    monkeypatch.setattr(bf, "complete", lambda end, now=None: True)
    monkeypatch.setattr(db, "commit", db.flush)
    assert yahoo_bars.replace(db, [SID], "5d")["candles"] == 1
    row = db.execute(text("select open, high, low, close, volume, source, partial, cum_volume from intraday_bars where stock_id = :s and bar_start = :t"),
                     {"s": SID, "t": t0}).one()
    assert [float(x) for x in row[:4]] == [100.2, 101.5, 99.0, 101.0] and row[4] == 1200 and row[5] == "YAHOO" and row[6] is False
    assert row[7] == 5000                                # NSE's running volume stays with the candle

    from app.technical.bollinger.recorder import Recorder
    rec = Recorder()
    monkeypatch.setattr(rec, "_universe", lambda db_, day: {SID})
    # a late reading for the 09:15 candle must not write over Yahoo's
    rec.record(db, {"RELIANCE": {"last": 105.0, "volume": 5300}}, None, now=t0 + timedelta(minutes=4))
    assert db.execute(text("select close, source from intraday_bars where stock_id = :s and bar_start = :t"), {"s": SID, "t": t0}).one() == (101.0, "YAHOO")
    # after a restart, 09:20's volume carries on from the replaced 09:15 candle's running total
    rec2 = Recorder()
    monkeypatch.setattr(rec2, "_universe", lambda db_, day: {SID})
    t1 = t0 + timedelta(minutes=5)
    rec2.record(db, {"RELIANCE": {"last": 102.0, "volume": 5600}}, None, now=t1 + timedelta(minutes=1))
    v = db.execute(text("select volume, partial, source from intraday_bars where stock_id = :s and bar_start = :t"), {"s": SID, "t": t1}).one()
    assert v == (600, False, "NSE")


def test_refresh_is_throttled(db, monkeypatch):
    calls = []
    monkeypatch.setattr(yahoo_bars, "replace", lambda db_, ids, period="5d": calls.append(ids) or {"candles": 0})
    yahoo_bars._REFRESHED.pop("NSE:TCS", None)
    yahoo_bars.refresh_on_open(db, "NSE:TCS"); yahoo_bars.refresh_on_open(db, "NSE:TCS")
    assert calls == [["NSE:TCS"]]
    assert yahoo_bars.refresh_on_open(db, "IDX:Nifty 50") is None
