"""Bollinger screener, phase 4: confluence score and entry readiness (brief §7, §8, §12)."""
from app.technical.bollinger.confluence import score


def cell(signal="NEUTRAL", direction="neutral", detail=None, **m):
    base = {"middle_direction": "Rising", "percent_b": 0.7, "momentum_5_pct": 1.0, "rsi14": 60.0, "relative_volume": 1.2,
            "bandwidth_percentile": 50.0, "volume_flag": "normal", "extended": False}
    base.update(m)
    return {"signal": signal, "direction": direction, "detail": detail, "metrics": base}


def bullish_stack(**over):
    cells = {"1M": cell(), "1W": cell(), "1D": cell("MIDDLE_BAND_PULLBACK", "bullish", "recovering"),
             "4H": cell(), "2H": cell(), "1H": cell(), "30M": cell(), "15M": cell("BULLISH_BREAKOUT", "bullish", "confirmed; volume strong"),
             "10M": cell(), "5M": cell()}
    cells.update(over)
    return cells


def test_a_fully_aligned_stock_with_a_lower_timeframe_trigger():
    out = score(bullish_stack())
    assert out["status"] == "ENTRY_TRIGGER_CONFIRMED" and out["stage"] == "Entry trigger confirmed"
    assert out["score"] >= 80 and set(out["parts"]) == {"htf", "setup", "momentum", "volume", "entry"}
    assert sum(p["max"] for p in out["parts"].values()) == 100   # the brief's 30/25/20/15/10


def test_the_same_setup_without_a_trigger_is_still_developing():
    out = score(bullish_stack(**{"15M": cell("SQUEEZE")}))
    assert out["status"] == "ENTRY_TRIGGER_DEVELOPING"


def test_an_extended_breakout_is_chase_risk_not_an_entry():
    out = score(bullish_stack(**{"1D": cell("BULLISH_BREAKOUT", "bullish", "extended; volume strong", percent_b=1.3, extended=True)}))
    assert out["status"] == "EXTENDED" and any(p["kind"] == "extension" for p in out["penalties"])


def test_lower_timeframes_bullish_against_a_bearish_daily_are_penalised():
    cells = bullish_stack(**{"1D": cell("LOWER_BAND_PRESSURE", "bearish", middle_direction="Falling", percent_b=0.05),
                             "1W": cell(middle_direction="Falling", percent_b=0.3),
                             "15M": cell("BULLISH_BREAKOUT", "bullish", "confirmed; volume strong"), "10M": cell("SQUEEZE_RELEASE", "bullish")})
    out = score(cells)
    assert any(p["kind"] == "against_trend" for p in out["penalties"]) and out["status"] == "BEARISH"


def test_missing_timeframes_are_left_out_not_counted():
    daily_only = {"1M": cell(), "1W": cell(), "1D": cell("UPPER_BAND_RIDE", "bullish")}
    out = score(daily_only)
    assert out["intraday"] is False and "entry" not in out["parts"] and out["coverage"] == ["htf", "setup", "momentum", "volume"]
    new_listing = {"1M": cell("INSUFFICIENT_DATA"), "1W": cell("INSUFFICIENT_DATA"), "1D": cell("UPPER_BAND_RIDE", "bullish")}
    short = score(new_listing)
    assert short["limited_history"] and "1 of 1 readable" in " ".join(short["status_reasons"]) and short["status"] != "STRONG_CONFLUENCE"


def test_a_squeeze_needs_a_rising_band_to_earn_setup_points():
    flat = {"1M": cell(middle_direction="Flat"), "1W": cell(middle_direction="Flat", percent_b=0.4),
            "1D": cell("SQUEEZE", middle_direction="Flat", percent_b=0.5, bandwidth_percentile=5.0)}
    rising = {**flat, "1W": cell(), "1D": cell("SQUEEZE", bandwidth_percentile=5.0)}
    assert score(flat)["parts"]["setup"]["points"] < score(rising)["parts"]["setup"]["points"]


def test_every_point_comes_with_a_reason():
    out = score(bullish_stack())
    text = " ".join(out["reasons"])
    for word in ("1M:", "1W:", "1D:", "setup:", "momentum:", "volume:", "entry:"):
        assert word in text
