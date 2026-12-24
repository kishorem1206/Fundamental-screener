"""Bollinger screener, phase 5: entry refinement (brief §10C, §10D)."""
from datetime import date, timedelta

from app.technical.bollinger.candles import Candle
from app.technical.bollinger.refine import refine


def cell(signal="NEUTRAL", direction="neutral", detail=None, **m):
    base = {"middle_direction": "Rising", "percent_b": 0.7, "price": 105.0, "middle": 100.0, "upper": 110.0, "lower": 90.0,
            "dist_middle_pct": 5.0, "position": "Above middle", "bandwidth_percentile": 50.0, "bandwidth_status": "Stable", "extended": False}
    base.update(m)
    return {"signal": signal, "direction": direction, "detail": detail, "metrics": base}


def stack(**over):
    cells = {"1M": cell(), "1W": cell(), "1D": cell("MIDDLE_BAND_PULLBACK", "bullish", "approaching the middle band", percent_b=0.55),
             "4H": cell(), "2H": cell(), "1H": cell(middle=104.0), "30M": cell(), "15M": cell(), "10M": cell(), "5M": cell()}
    cells.update(over)
    return cells


def daily_candles(n=25):
    return [Candle(date(2026, 10, 1) + timedelta(days=i), 100, 100 + i * 0.5, 95 - i * 0.1, 100, 1000.0) for i in range(n)]


def test_a_pullback_names_its_trigger_and_invalidation_at_real_band_levels():
    r = refine(stack(), daily_candles())
    assert r["bias"] == "Bullish" and not r["confirmed"]
    assert "1H middle band (₹104.00)" in r["trigger"] and "daily middle band (₹100.00)" in r["trigger"]
    assert any("below the daily middle band (₹100.00)" in x for x in r["invalidation"])
    names = {lv["name"] for lv in r["levels"]}
    assert {"Daily upper band", "Daily middle band", "Daily lower band", "20-day swing high", "20-day swing low"} <= names
    assert "not entry, target or stop-loss" in r["note"]


def test_a_lower_timeframe_trigger_is_reported_as_confirmed():
    r = refine(stack(**{"15M": cell("BULLISH_BREAKOUT", "bullish", "confirmed; volume strong", price=106.0, upper=105.5)}))
    assert r["confirmed"] and r["trigger"].startswith("Confirmed on 15M")


def test_an_extended_stock_gets_no_trigger():
    r = refine(stack(**{"1D": cell("BULLISH_BREAKOUT", "bullish", "extended; volume strong", price=118.0, percent_b=1.4, extended=True)}))
    assert r["extension"] == "High" and r["trigger"].startswith("None described")


def test_a_bearish_structure_gets_no_trigger():
    bear = cell(middle_direction="Falling", percent_b=0.2)
    r = refine(stack(**{"1M": bear, "1W": bear, "1D": cell("LOWER_BAND_PRESSURE", "bearish", middle_direction="Falling", percent_b=0.1)}), status="BEARISH")
    assert r["bias"] == "Bearish" and r["trigger"].startswith("None described")


def test_the_summary_is_built_from_the_measured_values():
    r = refine(stack(**{"1W": cell("SQUEEZE", bandwidth_percentile=3.0)}))
    assert "Weekly: squeeze" in r["summary"] and "narrowest of its range" in r["summary"] and "no trigger confirmed yet" in r["summary"]
    assert "rising on 3 of 3 (4H, 2H, 1H)" in r["summary"]


def test_no_intraday_candles_is_said_plainly():
    r = refine({"1M": cell(), "1W": cell(), "1D": cell("SQUEEZE", bandwidth_percentile=10.0)})
    assert "No intraday candles" in r["summary"] and "daily close above the upper band (₹110.00)" in r["trigger"]


def test_a_first_close_above_the_band_is_not_called_confirmed():
    r = refine(stack(**{"15M": cell("BULLISH_BREAKOUT", "bullish", "developing; volume normal", price=106.0, upper=105.5)}))
    assert not r["confirmed"] and r["trigger"].startswith("Started on 15M, not confirmed yet: bullish breakout, close")
