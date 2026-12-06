"""Bollinger screener, phase 1: calculation engine, NSE session alignment, completed vs in-progress candles,
and the NSE minute recorder (brief: docs/specs/Bollinger band.md §3, §2, §14)."""
import math
from datetime import date, datetime, timedelta

import pytest

from app.technical.bollinger.candles import Candle, aggregate
from app.technical.bollinger.engine import bands, metrics
from app.technical.bollinger.recorder import Recorder
from app.technical.bollinger.sessions import IST, bucket


def _c(i, close, vol=100.0, complete=True, start=None):
    return Candle(start or date(2026, 1, 1) + timedelta(days=i), close, close + 1, close - 1, close, vol, complete=complete)


def test_bands_match_a_hand_calculation():
    closes = [float(x) for x in range(1, 21)]          # 1 … 20
    m, up, lo = bands(closes)[-1]
    sd = math.sqrt(sum((x - 10.5) ** 2 for x in closes) / 20)   # population σ, as TradingView
    assert m == pytest.approx(10.5) and up == pytest.approx(10.5 + 2 * sd) and lo == pytest.approx(10.5 - 2 * sd)
    assert bands(closes[:19])[-1] is None


def test_metrics_follow_the_brief_formulas():
    closes = [100 + (i % 5) for i in range(60)] + [110.0]
    out = metrics([_c(i, c) for i, c in enumerate(closes)], intraday=False)
    m, up, lo = bands(closes)[-1]
    assert out["status"] == "OK" and out["middle"] == pytest.approx(m, abs=1e-4)
    assert out["bandwidth_pct"] == pytest.approx((up - lo) / m * 100, abs=1e-3)
    assert out["percent_b"] == pytest.approx((110 - lo) / (up - lo), abs=1e-3)
    assert out["closed_outside"] == "above" and out["position"] == "Above upper"
    assert out["percentile_window"] == 42 and out["bandwidth_percentile"] is not None   # 61 closes → 42 bandwidths


def test_an_in_progress_candle_never_makes_a_completed_signal():
    closes = [100.0 + (i % 3) for i in range(40)]
    cands = [_c(i, c) for i, c in enumerate(closes)] + [_c(40, 150.0, complete=False)]   # a spike still forming
    out = metrics(cands, intraday=False)
    assert out["price"] == closes[-1] and out["closed_outside"] is None
    assert out["live"]["price"] == 150.0 and out["live"]["outside"] == "above"


def test_too_few_completed_candles_is_reported_not_guessed():
    out = metrics([_c(i, 100.0) for i in range(19)] + [_c(19, 101.0, complete=False)], intraday=False)
    assert out["status"] == "INSUFFICIENT_DATA" and "19 completed" in out["reason"]


def test_intraday_candles_sit_inside_the_nse_session():
    t = lambda h, m: datetime(2026, 11, 19, h, m, tzinfo=IST)
    assert bucket(t(9, 14), 5) is None and bucket(t(15, 30), 5) is None
    assert bucket(t(15, 20), 60) == (t(15, 15), t(15, 30))          # last hourly candle is 15 minutes
    assert bucket(t(12, 0), 120)[0] == t(11, 15) and bucket(t(15, 25), 120) == (t(15, 15), t(15, 30))
    assert bucket(t(13, 14), 240) == (t(9, 15), t(13, 15)) and bucket(t(13, 15), 240) == (t(13, 15), t(15, 30))
    assert bucket(t(15, 27), 10) == (t(15, 25), t(15, 30))


def test_4h_candles_never_cross_into_the_next_day():
    hours = []
    for day in (19, 20):
        for h in range(7):
            start = datetime(2026, 11, day, 9, 15, tzinfo=IST) + timedelta(hours=h)
            hours.append(Candle(start, 100 + h, 101 + h, 99 + h, 100.5 + h, 10.0, sources={"YAHOO"}))
    four = aggregate(hours, 240, 60, now=datetime(2026, 11, 21, tzinfo=IST))
    assert [c.start.strftime("%d %H:%M") for c in four] == ["19 09:15", "19 13:15", "20 09:15", "20 13:15"]
    assert four[0].open == 100 and four[0].close == 103.5 and four[0].high == 104 and four[0].volume == 40
    assert four[1].parts == 3 and not four[1].partial           # 13:15, 14:15 and the short 15:15 hour


def test_a_combined_candle_with_a_forming_part_is_in_progress():
    t0 = datetime(2026, 11, 19, 9, 15, tzinfo=IST)
    fives = [Candle(t0 + timedelta(minutes=5 * k), 100, 101, 99, 100, 5.0) for k in range(3)]
    fives[-1].complete = False
    fifteen = aggregate(fives, 15, 5, now=t0 + timedelta(minutes=40))
    assert len(fifteen) == 1 and not fifteen[0].complete


class _DB:
    def __init__(self):
        self.rows = []

    def execute(self, sql, params=None):
        if isinstance(params, list):
            self.rows = params
        class R:
            def first(self_inner):
                return None
            def all(self_inner):
                return []
        return R()

    def commit(self):
        pass


def test_the_recorder_builds_5_minute_candles_with_volume_from_the_running_total():
    rec = Recorder()
    rec.universe, rec.universe_day = {"NSE:ABC"}, date(2026, 11, 19)
    db = _DB()
    at = lambda m, s=30: datetime(2026, 11, 19, 9, 15, s, tzinfo=IST) + timedelta(minutes=m)
    rec.record(db, {"ABC": {"last": 100.0, "volume": 1000}}, None, at(0))
    rec.record(db, {"ABC": {"last": 103.0, "volume": 1500}}, None, at(1))
    rec.record(db, {"ABC": {"last": 101.0, "volume": 1800}}, {"ABC": {"high": 104.0, "low": 99.0}}, at(4))
    first = db.rows[0]
    assert (first["o"], first["h"], first["l"], first["c"], first["v"], first["n"]) == (100.0, 103.0, 100.0, 101.0, 1800, 3)
    rec.record(db, {"ABC": {"last": 102.0, "volume": 2100}}, {"ABC": {"high": 106.0, "low": 99.0}}, at(5))   # new day high
    second = db.rows[0]
    assert second["t"] == datetime(2026, 11, 19, 9, 20, tzinfo=IST) and second["v"] == 300 and second["h"] == 106.0 and not second["p"]


def test_recording_that_starts_mid_session_marks_the_candle_partial():
    rec = Recorder()
    rec.universe, rec.universe_day = {"NSE:ABC"}, date(2026, 11, 19)
    db = _DB()
    rec.record(db, {"ABC": {"last": 100.0, "volume": 50000}}, None, datetime(2026, 11, 19, 11, 2, tzinfo=IST))
    assert db.rows[0]["v"] is None and db.rows[0]["p"] is True
