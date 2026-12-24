"""Bollinger screener, phase 6: incremental scans, split adjustment of intraday candles, lean reads."""
from datetime import date, datetime, timedelta
from types import SimpleNamespace

from app.technical.bollinger import scan as sc
from app.technical.bollinger.candles import Candle, _adjust, basis
from app.technical.bollinger.engine import bands
from app.technical.bollinger.sessions import IST


class _DB:
    """Answers the queries these helpers make: daily prices, corporate actions, and the newest final daily bar."""
    def __init__(self, actions=(), day_final=date(2026, 11, 19), daily=()):
        self.actions, self.day_final = list(actions), day_final
        self.daily = [SimpleNamespace(bar_date=d, close=c, high=c * 1.02, low=c * 0.98) for d, c in daily]

    def execute(self, sql, params=None):
        rows = self.daily if "price_bars_daily" in str(sql) else self.actions
        return SimpleNamespace(all=lambda: rows, scalar=lambda: self.day_final)


def _t(d, h=9):
    return datetime(2026, 11, d, h, 15, tzinfo=IST)


def _c(d, price, volume=100.0, h=9):
    return Candle(_t(d, h), price, price * 1.01, price * 0.99, price, volume)


SPLIT = [(date(2026, 11, 19), 0.5)]
DAILY = [(date(2026, 11, 17), 500), (date(2026, 11, 18), 502.5), (date(2026, 11, 19), 502)]


def test_candles_saved_before_a_split_move_to_the_daily_prices():
    out = _adjust(_DB(SPLIT, daily=DAILY), "NSE:X", [_c(17, 1000, 500.0), _c(18, 1005, 400.0), _c(19, 502, 900.0)])
    assert [c.close for c in out] == [500, 502.5, 502] and out[0].volume == 1000 and out[2].volume == 900


def test_candles_yahoo_already_adjusted_are_not_adjusted_twice():
    """KMEW, 24 Dec 2026: the 4H chart showed 125 before the split and 620 after it."""
    out = _adjust(_DB(SPLIT, daily=DAILY), "NSE:X", [_c(17, 500, 500.0), _c(18, 502.5, 400.0), _c(19, 502, 900.0)])
    assert [c.close for c in out] == [500, 502.5, 502] and out[0].volume == 1000 and out[2].volume == 900


def test_old_and_new_prices_in_one_history_and_a_demerger_without_a_factor():
    daily = [(date(2026, 11, d), 100) for d in range(9, 20)]
    mixed = [_c(d, 265 if d < 14 else 100) for d in range(9, 20)]
    out = _adjust(_DB(daily=daily), "NSE:X", mixed)
    assert all(abs(c.close - 100) < 1e-9 for c in out) and all(c.volume == 100 for c in out)


def test_an_ordinary_gap_to_the_closing_price_moves_nothing():
    assert basis([1.0, 0.96, 1.05, 1.0]) == [1.0] * 4
    assert basis([1.0, 1.0, 1.35, 1.0, 1.0]) == [1.0] * 5          # one odd day between two that agree
    assert basis([5.0, 5.1, 4.9, 5.0, 1.0]) == [5.0] * 4 + [1.0]   # the newest day is the ex-date


def test_a_price_far_outside_the_days_range_is_left_out():
    out = _adjust(_DB(daily=DAILY), "NSE:X", [_c(17, 500), _c(18, 0.05, h=11), _c(18, 502.5, h=12), _c(19, 502)])
    assert [c.close for c in out] == [500, 502.5, 502]


def test_a_day_without_a_daily_price_takes_the_level_of_the_day_before():
    out = _adjust(_DB(SPLIT, daily=[DAILY[0], DAILY[2]]), "NSE:X", [_c(17, 1000), _c(18, 1005), _c(19, 502)])
    assert [c.close for c in out] == [500, 502.5, 502]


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
    got = list(backfill.frames(["MARUTI"], "5m"))
    assert len(got) == 1 and got[0][0] == "MARUTI" and float(got[0][1]["Close"].iloc[0]) == 1.5
