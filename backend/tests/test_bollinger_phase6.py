"""Bollinger screener, phase 6: incremental scans, split adjustment of intraday candles, lean reads."""
from datetime import date, datetime, timedelta

from app.technical.bollinger import scan as sc
from app.technical.bollinger.candles import Candle, _adjust
from app.technical.bollinger.engine import bands
from app.technical.bollinger.sessions import IST


class _DB:
    """Answers the two queries these helpers make: corporate actions, and the newest final daily bar."""
    def __init__(self, actions=(), day_final=date(2026, 11, 19)):
        self.actions, self.day_final = list(actions), day_final

    def execute(self, sql, params=None):
        db = self

        class R:
            def all(self_inner):
                return db.actions

            def scalar(self_inner):
                return db.day_final
        return R()


def test_a_split_scales_intraday_candles_before_its_ex_date():
    t = lambda d: datetime(2026, 11, d, 9, 15, tzinfo=IST)
    cands = [Candle(t(17), 1000, 1010, 990, 1000, 500.0), Candle(t(18), 1000, 1010, 990, 1005, 400.0), Candle(t(19), 500, 505, 495, 502, 900.0)]
    out = _adjust(_DB(actions=[(date(2026, 11, 19), 0.5)]), "NSE:X", cands)
    assert [c.close for c in out] == [500, 502.5, 502] and out[0].volume == 1000 and out[2].volume == 900


def test_the_live_scan_knows_which_timeframes_completed_a_candle():
    db = _DB()
    at = lambda h, m: datetime(2026, 11, 20, h, m, tzinfo=IST)
    c = sc.last_completed_starts(db, at(10, 7))
    assert c["5M"].endswith("10:00:00+05:30") and c["30M"].endswith("09:15:00+05:30") and c["1H"].startswith("2026-11-19T15:15")
    assert c["1D"] == "2026-11-19"
    later = sc.last_completed_starts(db, at(10, 11))
    changed = {tf for tf in c if c[tf] != later[tf]}
    assert changed == {"5M"}            # four minutes on: only the 5-minute candle closed (10:05–10:15 is still open)
    weekend = sc.last_completed_starts(db, datetime(2026, 11, 22, 12, 0, tzinfo=IST))
    assert weekend["5M"].startswith("2026-11-20T15:25") and weekend["4H"].startswith("2026-11-20T13:15")


def test_due_timeframes_compares_with_the_last_scan(tmp_path, monkeypatch):
    monkeypatch.setattr(sc, "_STATE", tmp_path / "state.json")
    db, now = _DB(), datetime(2026, 11, 20, 10, 7, tzinfo=IST)
    due, current = sc.due_timeframes(db, now)
    assert due == set(current)            # never scanned: everything is due
    sc._remember(current)
    assert sc.due_timeframes(db, now)[0] == set()
    # ten minutes on (10:17): the 5M and 10M candles closed, and at 10:15 so did 15M, 30M (09:45–10:15) and 1H (09:15–10:15)
    assert sc.due_timeframes(db, now + timedelta(minutes=10))[0] == {"5M", "10M", "15M", "30M", "1H"}


def test_bands_from_a_start_position_match_the_full_calculation():
    closes = [100 + (i * 7 % 13) for i in range(400)]
    full, part = bands(closes), bands(closes, start=250)
    assert part[:250] == [None] * 250 and part[250:] == full[250:]


def test_backfill_reads_a_one_symbol_batch(monkeypatch):
    """yf.download with group_by="ticker" returns ticker-level columns even for one symbol; reading it as flat columns
    failed silently, so opening a single stock with no intraday history backfilled nothing (fixed 20 Nov 2026)."""
    import sys
    import types

    import pandas as pd

    from app.technical.bollinger import backfill

    idx = pd.DatetimeIndex([pd.Timestamp("2026-11-20 09:15", tz="Asia/Kolkata")])
    frame = pd.DataFrame({("MARUTI.NS", k): [v] for k, v in {"Open": 1.0, "High": 2.0, "Low": 0.5, "Close": 1.5, "Volume": 10}.items()}, index=idx)
    frame.columns = pd.MultiIndex.from_tuples(frame.columns)
    monkeypatch.setitem(sys.modules, "yfinance", types.SimpleNamespace(download=lambda *a, **k: frame))
    got = list(backfill._frames(["MARUTI"], "5m"))
    assert len(got) == 1 and got[0][0] == "MARUTI" and float(got[0][1]["Close"].iloc[0]) == 1.5
