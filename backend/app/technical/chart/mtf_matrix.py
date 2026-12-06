"""The multi-timeframe matrix beside the chart (roadmap Phase 7): one row per timeframe, computed on request from the
same candles and the same study functions as the chart's indicators (app/technical/chart/studies.py). Signals use
completed candles only, as the screeners do; the forming candle is reported separately. Nothing is stored.

Rules (provisional, open decision D9 in docs/specs/tradingview/TRADINGVIEW_OPEN_DECISIONS.md):
  trend      up when close > EMA 20 > EMA 50; down when close < EMA 20 < EMA 50; otherwise mixed
  momentum   up when RSI 14 > 50 and the MACD histogram rose on the last candle; down when RSI < 50 and it fell
  volume     confirms when the last candle's volume ≥ 1.2 × its 20-candle average (direction = that candle's colour)
  breakout   close above the highest high of the 20 candles before it; breakdown below the lowest low
  levels     nearest swing high above and swing low below the close (a swing = the extreme of 3 candles each side,
             within the last 120 candles)
"""
from __future__ import annotations

import math
from datetime import datetime

import numpy as np

from app.technical.bollinger.sessions import IST
from app.technical.chart import candles as ch
from app.technical.chart.studies import Bars, compute

ROWS = ("1M", "1W", "1D", "4H", "1H", "15M", "5M")


def _last(arr: np.ndarray) -> float | None:
    v = float(arr[-1]) if len(arr) else math.nan
    return None if math.isnan(v) else round(v, 4)


def _swings(h: np.ndarray, l: np.ndarray, k: int = 3, window: int = 120) -> tuple[list[float], list[float]]:
    n = len(h)
    hi, lo = [], []
    for i in range(max(k, n - window), n - k):
        if h[i] == max(h[i - k:i + k + 1]):
            hi.append(float(h[i]))
        if l[i] == min(l[i - k:i + k + 1]):
            lo.append(float(l[i]))
    return hi, lo


def row(db, stock_id: str, tf: str, now: datetime) -> dict:
    series = ch.series(db, stock_id, tf, now)
    done = [c for c in series if c.complete]
    forming = next((c for c in reversed(series) if not c.complete), None)
    out: dict = {"tf": tf, "candles": len(done), "as_of": ch.epoch(done[-1].start) if done else None,
                 "forming": ch.to_json(forming) if forming else None}
    if len(done) < 30:
        out["status"] = "not enough candles"
        return out
    b = Bars(np.array([ch.epoch(c.start) for c in done], float), np.array([c.open for c in done]), np.array([c.high for c in done]),
             np.array([c.low for c in done]), np.array([c.close for c in done]),
             np.array([math.nan if c.volume is None else c.volume for c in done], float), tf in ch.INTRADAY)
    close = float(b.c[-1])
    e20, e50 = compute("ema", b, {"length": 20})["lines"]["ema"], compute("ema", b, {"length": 50})["lines"]["ema"]
    s200 = compute("sma", b, {"length": 200})["lines"]["sma"]
    rsi = compute("rsi", b)["lines"]["rsi"]
    macd = compute("macd", b)
    hist = macd["histogram"]["hist"]
    bb = compute("bollinger", b)["lines"]
    st = compute("supertrend", b)["lines"]
    adx = compute("adx", b)["lines"]
    vol_avg = compute("sma", Bars(b.t, b.v, b.v, b.v, b.v, b.v, b.intraday), {"length": 20, "source": "close"})["lines"]["sma"]
    don = compute("donchian", b, {"length": 20})["lines"]

    ema20, ema50 = _last(e20), _last(e50)
    trend = "mixed"
    if ema20 and ema50:
        trend = "up" if close > ema20 > ema50 else "down" if close < ema20 < ema50 else "mixed"
    r = _last(rsi)
    h_now, h_prev = (_last(hist), float(hist[-2]) if len(hist) > 1 and not math.isnan(hist[-2]) else None)
    momentum = "neutral"
    if r is not None and h_now is not None and h_prev is not None:
        momentum = "up" if r > 50 and h_now > h_prev else "down" if r < 50 and h_now < h_prev else "neutral"
    up, lo, mid = _last(bb["upper"]), _last(bb["lower"]), _last(bb["middle"])
    pct_b = round((close - lo) / (up - lo), 3) if up is not None and lo is not None and up != lo else None
    st_dir = "up" if not math.isnan(st["up"][-1]) else "down" if not math.isnan(st["down"][-1]) else None
    a, pdi, mdi = _last(adx["adx"]), _last(adx["plus_di"]), _last(adx["minus_di"])
    v, va = (None if math.isnan(b.v[-1]) else float(b.v[-1])), _last(vol_avg)
    rel = round(v / va, 2) if v is not None and va else None
    prior_hi = float(don["upper"][-2]) if len(don["upper"]) > 1 and not math.isnan(don["upper"][-2]) else None
    prior_lo = float(don["lower"][-2]) if len(don["lower"]) > 1 and not math.isnan(don["lower"][-2]) else None
    swings_hi, swings_lo = _swings(b.h, b.l)
    out.update({
        "status": "ok", "close": close,
        "ema20": ema20, "ema50": ema50, "sma200": _last(s200),
        "above_ema20": ema20 is not None and close > ema20, "above_ema50": ema50 is not None and close > ema50,
        "above_sma200": _last(s200) is not None and close > _last(s200),
        "trend": trend, "rsi": r, "momentum": momentum,
        "macd": _last(macd["lines"]["macd"]), "macd_signal": _last(macd["lines"]["signal"]), "macd_hist": h_now,
        "macd_bull": (_last(macd["lines"]["macd"]) or 0) > (_last(macd["lines"]["signal"]) or 0),
        "bb_pct_b": pct_b, "bb_mid": mid, "supertrend": st_dir,
        "adx": a, "di": ("+DI" if (pdi or 0) > (mdi or 0) else "−DI") if pdi is not None and mdi is not None else None,
        "rel_volume": rel, "volume_confirms": rel is not None and rel >= 1.2, "candle_dir": "up" if close >= float(b.o[-1]) else "down",
        "breakout": prior_hi is not None and close > prior_hi, "breakdown": prior_lo is not None and close < prior_lo,
        "resistance": min((x for x in swings_hi if x > close), default=None), "support": max((x for x in swings_lo if x < close), default=None),
    })
    return out


def matrix(db, stock_id: str, now: datetime | None = None, rows=ROWS) -> dict:
    now = now or datetime.now(IST)
    out = [row(db, stock_id, tf, now) for tf in rows]
    ok = [r for r in out if r.get("status") == "ok"]
    return {"rows": out, "agreement": {"trend_up": sum(r["trend"] == "up" for r in ok), "trend_down": sum(r["trend"] == "down" for r in ok),
                                       "mixed": sum(r["trend"] == "mixed" for r in ok), "timeframes": len(ok)},
            "rules": __doc__.split("Rules", 1)[1].strip() if "Rules" in (__doc__ or "") else ""}
