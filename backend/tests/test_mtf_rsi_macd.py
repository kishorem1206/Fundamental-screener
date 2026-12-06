"""Multi-timeframe RSI and MACD screeners (app/technical/mtf), phase 1: readings, classes, score and readiness."""
import math
from datetime import date, timedelta

from app.technical.bollinger.candles import Candle
from app.technical.mtf import confluence, macd, rsi


def candles(closes, complete_last=True):
    out = [Candle(date(2025, 1, 1) + timedelta(days=i), c, c * 1.01, c * 0.99, c, 1000.0) for i, c in enumerate(closes)]
    if not complete_last:
        out[-1].complete = False
    return out


def test_rsi_matches_wilders_formula_on_a_hand_case():
    closes = [44.34, 44.09, 44.15, 43.61, 44.33, 44.83, 45.10, 45.42, 45.84, 46.08, 45.89, 46.03, 45.61, 46.28, 46.28]
    assert round(rsi.rsi_series(closes)[-1], 2) == 70.46     # Wilder's textbook example (first RSI after 14 changes)


def test_rsi_uses_completed_candles_only():
    closes = [100 + math.sin(i / 3) * 5 for i in range(80)]
    a = rsi.analyse(candles(closes))
    b = rsi.analyse(candles(closes + [200.0], complete_last=False))   # a spike still forming
    assert a["rsi"] == b["rsi"] and b["live"]["rsi"] > a["rsi"]


def test_rsi_classes():
    rising = [100 + i * 0.3 + math.sin(i) for i in range(120)]
    assert rsi.analyse(candles(rising))["signal"]["class"] in ("STRONG", "EXTENDED")
    falling = [200 - i * 0.8 for i in range(120)]
    assert rsi.analyse(candles(falling))["signal"]["class"] in ("OVERSOLD", "WEAK")
    assert rsi.analyse(candles([100.0] * 30))["signal"]["class"] == "INSUFFICIENT_DATA"


def test_a_bullish_rsi_divergence_is_a_trigger_only_when_confirmed():
    cell = {"signal": {"class": "BULLISH_DIVERGENCE", "detail": "developing"}}
    assert not rsi.is_trigger(cell)
    cell["signal"]["detail"] = "confirmed"
    assert rsi.is_trigger(cell) and not rsi.is_trigger({"signal": {"class": "APPROACHING_AGAIN", "detail": None}})


def test_macd_cross_and_states():
    base = [100 - i * 0.5 for i in range(70)]                       # a long fall, then a turn up
    turn = base + [base[-1] + i * 1.5 for i in range(1, 6)]
    m = macd.analyse(candles(turn))
    assert m["signal"]["class"] in ("BULLISH_CROSS", "STRONG_BULLISH", "BEARISH_FADING")
    if m["signal"]["class"] == "BULLISH_CROSS":
        assert m["signal"]["detail"] == "below zero"                  # an early cross, from below zero
    assert macd.analyse(candles([100.0] * 40))["signal"]["class"] == "INSUFFICIENT_DATA"


def _rsi_cell(r, cls="NEUTRAL", direction="Rising", detail=None):
    d = rsi.DIRECTION.get(cls, "neutral")
    return {"status": "OK", "rsi": r, "direction": direction, "signal": {"class": cls, "label": rsi.LABELS[cls], "direction": d, "detail": detail, "reasons": []}}


def test_rsi_score_and_readiness():
    cells = {"1M": _rsi_cell(58), "1W": _rsi_cell(61, "STRONG"), "1D": _rsi_cell(57, "APPROACHING_AGAIN"),
             "4H": _rsi_cell(62, "STRONG"), "2H": _rsi_cell(60, "STRONG"), "1H": _rsi_cell(59),
             "30M": _rsi_cell(55), "15M": _rsi_cell(61, "FRESH_BREAKOUT"), "10M": _rsi_cell(58), "5M": _rsi_cell(56)}
    out = confluence.score(rsi, cells)
    assert out["status"] == "ENTRY_TRIGGER_CONFIRMED" and out["score"] >= 75
    assert sum(p["max"] for p in out["parts"].values()) == 100
    stretched = {**cells, "1D": _rsi_cell(84, "EXTENDED", detail="very extended (≥ 80)")}
    assert confluence.score(rsi, stretched)["status"] == "EXTENDED"
    bearish = {**cells, "1D": _rsi_cell(38, "WEAK", "Falling"), "1W": _rsi_cell(45, "BEARISH_DIVERGENCE", "Falling", "confirmed")}
    b = confluence.score(rsi, bearish)
    assert b["status"] == "BEARISH" and {p["kind"] for p in b["penalties"]} == {"bearish", "against_trend"}


def test_missing_timeframes_are_left_out():
    out = confluence.score(rsi, {"1M": _rsi_cell(58), "1W": _rsi_cell(61, "STRONG"), "1D": _rsi_cell(57)})
    assert not out["intraday"] and set(out["parts"]) == {"htf", "setup", "risk"}
