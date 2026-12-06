"""Bollinger screener, phase 2: signal classes (brief §5) and the false-signal rules (§12)."""
import json

from app.technical.bollinger.classify import classify
from app.technical.bollinger.scan import shortlisted


def m(**kw):
    """A completed-candle reading: price inside the bands, nothing happening, unless overridden."""
    base = {"status": "OK", "price": 100.0, "middle": 100.0, "upper": 104.0, "lower": 96.0, "percent_b": 0.5, "bandwidth_pct": 8.0,
            "bandwidth_percentile": 50.0, "percentile_window": 120, "bandwidth_change_5_pct": 0.0, "bandwidth_change_10_pct": 0.0,
            "bandwidth_status": "Stable", "squeeze_intensity": 50.0, "middle_slope_pct": 0.0, "middle_direction": "Flat",
            "position": "At middle", "momentum_5_pct": 0.0, "relative_volume": 1.0, "closed_outside": None,
            "dist_upper_pct": -3.8, "dist_lower_pct": 4.2, "dist_middle_pct": 0.0,
            "recent": {"percent_b": [0.5] * 10, "bandwidth_percentile": [50.0] * 10, "close": [100.0] * 10, "open": [100.0] * 10,
                       "high": [101.0] * 10, "low": [99.0] * 10, "lower": [96.0] * 10, "middle": [100.0] * 10, "rsi14": [50.0] * 10}}
    rec = kw.pop("recent", {})
    base.update(kw)
    base["recent"] = {**base["recent"], **rec}
    return base


def test_too_few_candles():
    assert classify({"status": "INSUFFICIENT_DATA", "reason": "12 completed candles; 20 needed"})["class"] == "INSUFFICIENT_DATA"


def test_a_squeeze_has_no_direction():
    out = classify(m(bandwidth_percentile=8.0, recent={"bandwidth_percentile": [15.0] * 9 + [8.0]}))
    assert out["class"] == "SQUEEZE" and out["direction"] == "neutral"


def test_squeeze_building_is_separate_from_an_established_squeeze():
    out = classify(m(bandwidth_percentile=33.0, bandwidth_change_10_pct=-25.0, bandwidth_change_5_pct=-8.0))
    assert out["class"] == "SQUEEZE_BUILDING"


def test_an_upper_band_touch_without_expansion_or_squeeze_is_not_a_breakout():
    out = classify(m(price=104.5, percent_b=1.05, closed_outside="above", dist_upper_pct=0.5))
    assert out["class"] != "BULLISH_BREAKOUT"


def test_breakout_detail_extended_confirmed_developing():
    after_squeeze = {"bandwidth_percentile": [12.0, 10.0, 9.0] + [30.0] * 7}
    extended = classify(m(price=106.0, percent_b=1.25, closed_outside="above", dist_upper_pct=1.9, bandwidth_change_5_pct=25.0, recent=after_squeeze))
    assert extended["class"] == "BULLISH_BREAKOUT" and extended["extended"] and extended["detail"].startswith("extended")
    strong = classify(m(price=104.6, percent_b=1.08, closed_outside="above", dist_upper_pct=0.6, bandwidth_change_5_pct=25.0, relative_volume=1.8, recent=after_squeeze))
    assert strong["detail"] == "confirmed; volume strong"
    weak = classify(m(price=104.6, percent_b=1.08, closed_outside="above", dist_upper_pct=0.6, bandwidth_change_5_pct=25.0, relative_volume=0.7, recent=after_squeeze))
    assert weak["detail"] == "developing; volume unconfirmed" and any("without volume confirmation" in r for r in weak["reasons"])


def test_a_lower_band_touch_alone_is_never_bullish():
    touch = m(price=96.2, percent_b=0.02, recent={"low": [99.0] * 9 + [95.5], "percent_b": [0.5] * 9 + [0.02]})
    out = classify(touch)
    assert out["class"] == "LOWER_BAND_PRESSURE" and out["direction"] == "bearish"


def test_lower_band_reversal_watch_needs_two_signs_of_recovery():
    recovering = m(price=97.5, percent_b=0.19, relative_volume=1.4,
                   recent={"low": [99.0] * 8 + [95.0, 96.5], "percent_b": [0.4] * 8 + [-0.05, 0.19], "close": [100.0] * 8 + [95.8, 97.5],
                           "open": [100.0] * 8 + [97.0, 96.0], "high": [101.0] * 8 + [97.2, 97.8], "rsi14": [45.0] * 6 + [31.0, 30.0, 32.0, 38.0]})
    out = classify(recovering)
    assert out["class"] == "LOWER_BAND_REVERSAL_WATCH" and out["direction"] == "neutral"   # a watch, not a buy


def test_riding_the_upper_band_is_a_trend_not_overbought():
    out = classify(m(price=103.5, percent_b=0.92, middle_direction="Rising", middle_slope_pct=1.2,
                     recent={"percent_b": [0.85, 0.9, 0.95, 0.82, 0.7, 0.88, 0.93, 1.02, 0.9, 0.92]}))
    assert out["class"] == "UPPER_BAND_RIDE" and out["direction"] == "bullish"


def test_middle_band_pullback_recovering_vs_approaching():
    trend = {"percent_b": [0.85, 0.9, 0.88, 0.82, 0.7, 0.6, 0.5, 0.45, 0.4, 0.55]}
    rec = classify(m(price=100.8, percent_b=0.55, middle_direction="Rising", middle_slope_pct=0.8, recent={**trend, "close": [100.0] * 9 + [100.8]}))
    assert rec["class"] == "MIDDLE_BAND_PULLBACK" and rec["detail"] == "recovering"
    app = classify(m(price=99.6, percent_b=0.45, middle_direction="Rising", middle_slope_pct=0.8,
                     recent={**trend, "percent_b": trend["percent_b"][:-1] + [0.45], "close": [100.0] * 9 + [99.6]}))
    assert app["detail"] == "approaching the middle band"


def test_bearish_breakdown():
    out = classify(m(price=95.0, percent_b=-0.1, closed_outside="below", dist_lower_pct=-1.0, bandwidth_change_5_pct=30.0, momentum_5_pct=-4.0))
    assert out["class"] == "BEARISH_BREAKDOWN" and out["direction"] == "bearish"


def test_squeeze_release_takes_its_direction_from_price():
    out = classify(m(price=102.0, percent_b=0.75, bandwidth_percentile=35.0, bandwidth_change_5_pct=18.0, momentum_5_pct=2.0,
                     recent={"bandwidth_percentile": [10.0, 9.0, 12.0] + [25.0] * 7}))
    assert out["class"] == "SQUEEZE_RELEASE" and out["direction"] == "bullish"


def test_the_intraday_shortlist_rule():
    row = lambda sig, d, ext=False: {"sig": sig, "dir": d, "m": json.dumps({"extended": ext})}
    assert shortlisted(row("UPPER_BAND_RIDE", "bullish"), row("NEUTRAL", "neutral"))
    assert not shortlisted(row("BULLISH_BREAKOUT", "bullish", ext=True), row("NEUTRAL", "neutral"))   # extended: not a fresh setup
    assert not shortlisted(row("SQUEEZE_RELEASE", "bearish"), None)
    assert not shortlisted(row("MIDDLE_BAND_PULLBACK", "bullish"), row("BEARISH_BREAKDOWN", "bearish"))
    assert shortlisted(row("SQUEEZE", "neutral"), row("UPPER_BAND_RIDE", "bullish")) and not shortlisted(row("SQUEEZE", "neutral"), None)
