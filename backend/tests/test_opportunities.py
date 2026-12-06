"""Daily Technical Opportunity Dashboard (app/technical/opportunities): touch freshness, each category's qualification, settings."""
from datetime import date, timedelta

import pytest

from app.technical.bollinger.candles import Candle
from app.technical.bollinger.engine import _touches, bands
from app.technical.opportunities import categories as cat
from app.technical.opportunities.rules import DEFAULT, from_query


def _candles(closes, highs=None, lows=None):
    return [Candle(date(2025, 1, 1) + timedelta(days=i), c, (highs or {}).get(i, c), (lows or {}).get(i, c), c, 1000.0) for i, c in enumerate(closes)]


def test_a_fresh_upper_touch_is_the_first_in_its_run():
    closes = [100.0 + (i % 2) * 0.5 for i in range(40)]
    done = _candles(closes + [110.0])                  # one close far above the band on the last candle
    t = _touches(done, bands([c.close for c in done]))
    assert t["upper_touch"] == "close_above" and t["upper_touch_run"] == 1 and t["upper_touch_last_ago"] == 0
    done = _candles(closes + [110.0, 112.0, 114.0])    # three in a row: the run began two candles ago
    t = _touches(done, bands([c.close for c in done]))
    assert t["upper_touch_run"] == 3


def test_an_intraday_touch_is_told_apart_from_a_close_above():
    closes = [100.0 + (i % 2) * 0.5 for i in range(40)]
    done = _candles(closes + [100.4], highs={40: 115.0})
    t = _touches(done, bands([c.close for c in done]))
    assert t["upper_touch"] == "intraday" and t["lower_touch"] is None


def _cell(signal="NEUTRAL", cdir="neutral", detail=None, **m):
    return {"signal": signal, "direction": cdir, "detail": detail, "metrics": {"status": "OK", **m}}


def _stock(bb=None, rsi=None, macd=None, conf=None):
    daily = {"price": 100.0, "volume": 1_000_000, "change_pct": 1.0, "middle": 95.0, "upper": 101.0, "lower": 89.0, "percent_b": 0.92,
             "middle_direction": "Rising", "relative_volume": 1.0}
    cells = {"1D": _cell(**daily), "1W": _cell(price=100.0, middle=90.0, upper=110.0, lower=70.0, percent_b=0.75, middle_direction="Rising"),
             "1M": _cell(price=100.0, middle=80.0, upper=120.0, lower=40.0, percent_b=0.75, middle_direction="Rising")}
    for tf, c in (bb or {}).items():
        cells[tf] = c
    return {"id": "NSE:TEST", "sym": "TEST", "name": "Test", "sector": None, "mcap_cat": None, "idx": [], "bb": cells, "rsi": rsi or {}, "macd": macd or {},
            "conf": conf or {"score": 70.0, "status": "SETUP_DEVELOPING", "status_label": "Setup developing", "intraday": False, "limited": False, "reasons": []},
            "rsi_conf": None, "macd_conf": None}


def test_upper_touch_takes_fresh_runs_and_leaves_out_rides_and_illiquid_stocks():
    fresh = _cell("BULLISH_BREAKOUT", "bullish", "confirmed", price=100.0, volume=1_000_000, middle=95.0, upper=99.0, lower=91.0, percent_b=1.1,
                  upper_touch="close_above", upper_touch_run=1, upper_touches_before_run_10=0, relative_volume=1.8)
    got = cat.upper_touch(_stock({"1D": fresh}), DEFAULT)
    assert got and got["label"] == "Strong volume breakout" and got["cols"]["run"] == 1
    ride = dict(fresh, metrics={**fresh["metrics"], "upper_touches_before_run_10": 6})
    assert cat.upper_touch(_stock({"1D": ride}), DEFAULT) is None
    old = dict(fresh, metrics={**fresh["metrics"], "upper_touch_run": 5})
    assert cat.upper_touch(_stock({"1D": old}), DEFAULT) is None
    thin = dict(fresh, metrics={**fresh["metrics"], "volume": 100})       # ₹10,000 traded
    assert cat.upper_touch(_stock({"1D": thin}), DEFAULT) is None


def test_monthly_lower_needs_the_price_near_the_band_now():
    near = _cell(price=105.0, middle=150.0, upper=200.0, lower=102.0, percent_b=0.03, lower_touch="intraday", lower_touch_last_ago=0, middle_direction="Falling")
    st = _stock({"1M": near})
    st["bb"]["1D"]["metrics"]["price"] = 104.0
    got = cat.monthly_lower(st, DEFAULT)
    assert got and got["label"] == "Monthly lower band touch" and got["reversal"] == "No reversal confirmation"
    st["bb"]["1D"]["metrics"]["price"] = 125.0                             # bounced 22% away since the touch
    assert cat.monthly_lower(st, DEFAULT) is None


def _div(age=3):
    return {"type": "REGULAR_BULLISH", "status": "CONFIRMED", "age": age, "strength": 6.0,
            "p1": {"date": "2026-10-01", "price": 90.0, "rsi": 25.0}, "p2": {"date": "2026-11-10", "price": 85.0, "rsi": 31.0}}


def test_divergence_and_macd_cross_below_zero_must_both_be_there():
    rsi = {"1D": _cell("BULLISH_DIVERGENCE", "bullish", rsi=38.0, direction="Rising", divergences=[_div()])}
    cross = {"1D": _cell("BULLISH_CROSS", "bullish", "below zero", macd=-1.2, signal_line=-1.4, histogram=0.2, histogram_direction="Rising",
                         last_cross="BULLISH below zero", last_cross_ago=1, histogram_rising_candles=3, histogram_change_since_cross=0.1)}
    assert cat.div_macd(_stock(rsi=rsi, macd=cross), DEFAULT)["group"] == "both"
    assert cat.div_macd(_stock(rsi=rsi), DEFAULT)["group"] == "rsi_only"
    above = {"1D": _cell("BULLISH_CROSS", "bullish", "above zero", **{**cross["1D"]["metrics"], "last_cross": "BULLISH above zero"})}
    assert cat.div_macd(_stock(rsi=rsi, macd=above), DEFAULT)["group"] == "rsi_only"    # a cross above zero is not this setup
    stale = {"1D": _cell("NEUTRAL", **{**cross["1D"]["metrics"], "last_cross_ago": 9})}
    assert cat.div_macd(_stock(rsi=rsi, macd=stale), DEFAULT)["group"] == "rsi_only"


def test_high_confluence_leaves_out_weak_alignment():
    assert cat.confluence(_stock(conf={"score": 80.0, "status": "STRONG_CONFLUENCE", "status_label": "Strong", "intraday": True, "limited": False}), DEFAULT)
    assert cat.confluence(_stock(conf={"score": 80.0, "status": "WEAK_ALIGNMENT", "status_label": "Weak", "intraday": True, "limited": False}), DEFAULT) is None
    assert cat.confluence(_stock(conf={"score": 60.0, "status": "STRONG_CONFLUENCE", "status_label": "Strong", "intraday": True, "limited": False}), DEFAULT) is None


def test_reward_risk_reads_the_bands():
    rr = cat.reward_risk(_stock())          # price 100, upper 101, middle 95: reward 1 to the upper band, risk 5
    assert rr["ratio"] == 0.2 and rr["risk_level"] == 95.0


def test_settings_from_the_query():
    cfg = from_query({"upper_tf": "1W", "fresh_window": "2", "hidden_divergence": "true", "unknown": "x"})
    assert cfg.upper_tf == "1W" and cfg.fresh_window == 2 and cfg.hidden_divergence is True
    with pytest.raises(ValueError):
        from_query({"div_tf": "3D"})
