"""MACD on one timeframe (standard settings 12/26/9, EMA, close) from the MACD engine (technical/macd/engine.py), then one
class. Completed candles only; the forming candle is reported under `live`.

  MACD, signal, histogram     the engine's aligned series; histogram direction against the previous candle
  crossovers                  the most recent MACD/signal cross within 20 candles, with which side of zero it happened
  zero cross                  the MACD line crossing zero within 3 candles
  MACD as % of price          so stocks at different prices compare

CLASS, first that applies (a "recent" cross is within the last 3 completed candles):
  INSUFFICIENT_DATA   fewer than 60 completed candles (26 + 9 to warm up, plus room)
  BULLISH_CROSS       MACD crossed above its signal line recently; detail below zero (early) / above zero
  BEARISH_CROSS       MACD crossed below its signal line recently; detail above zero / below zero
  ZERO_CROSS_UP       MACD crossed above zero recently
  ZERO_CROSS_DOWN     MACD crossed below zero recently
  STRONG_BULLISH      histogram above zero and rising
  BULLISH_FADING      histogram above zero and falling (momentum easing)
  BEARISH_FADING      histogram below zero and rising (selling easing)
  STRONG_BEARISH      histogram below zero and falling
  NEUTRAL
"""
from __future__ import annotations

from app.technical.bollinger.candles import Candle
from app.technical.indicators.plugin import OHLCVBar

FAST, SLOW, SIGNAL, WINDOW, RECENT = 12, 26, 9, 300, 3

LABELS = {
    "INSUFFICIENT_DATA": "Insufficient data", "BULLISH_CROSS": "Bullish crossover", "BEARISH_CROSS": "Bearish crossover",
    "ZERO_CROSS_UP": "Crossed above zero", "ZERO_CROSS_DOWN": "Crossed below zero", "STRONG_BULLISH": "Strong bullish",
    "BULLISH_FADING": "Bullish, fading", "BEARISH_FADING": "Bearish, fading", "STRONG_BEARISH": "Strong bearish", "NEUTRAL": "Neutral",
}
DIRECTION = {"BULLISH_CROSS": "bullish", "ZERO_CROSS_UP": "bullish", "STRONG_BULLISH": "bullish", "BULLISH_FADING": "bullish",
             "BEARISH_CROSS": "bearish", "ZERO_CROSS_DOWN": "bearish", "STRONG_BEARISH": "bearish", "BEARISH_FADING": "bearish"}


def _when(c: Candle) -> str:
    return c.start.isoformat() if hasattr(c.start, "isoformat") else str(c.start)


def series(cands: list[Candle]) -> tuple[list[float], list[float], list[float]] | None:
    """(macd, signal, histogram) aligned to the last len(...) candles, from the MACD engine."""
    from app.technical.macd.engine import _build_aligned_series

    bars = [OHLCVBar(str(c.start), c.open, c.high, c.low, c.close, c.volume or 0.0) for c in cands]
    got = _build_aligned_series(bars, "Close", FAST, SLOW, SIGNAL, "EMA", "EMA")
    if got is None:
        return None
    _, _, m, s, h = got
    return list(m), list(s), list(h)


def analyse(cands: list[Candle]) -> dict:
    done = [c for c in cands if c.complete][-WINDOW:]
    live = next((c for c in reversed(cands) if not c.complete), None)
    base = {"completed_candles": len(done), "last_completed": _when(done[-1]) if done else None, "in_progress": _when(live) if live else None,
            "settings": {"fast": FAST, "slow": SLOW, "signal": SIGNAL, "ma": "EMA", "source": "close"}}
    got = series(done) if len(done) >= 60 else None
    if got is None or len(got[0]) < 25:
        why = f"{len(done)} completed candles; 60 needed"
        return {**base, "status": "INSUFFICIENT_DATA", "reason": why, **_cls("INSUFFICIENT_DATA", None, [why])}
    m, s, h = got
    price = done[-1].close
    last_cross, cross_ago, cross_at = None, None, None
    for i in range(1, min(20, len(m) - 1) + 1):
        a, b = len(m) - i, len(m) - i - 1
        if m[b] <= s[b] and m[a] > s[a]:
            last_cross, cross_ago, cross_at = ("BULLISH", "below zero" if m[a] < 0 else "above zero"), i - 1, a
            break
        if m[b] >= s[b] and m[a] < s[a]:
            last_cross, cross_ago, cross_at = ("BEARISH", "above zero" if m[a] > 0 else "below zero"), i - 1, a
            break
    # the series is aligned to the last len(m) completed candles
    cross_candle = done[len(done) - len(m) + cross_at] if cross_at is not None else None
    zero_cross, zero_ago = None, None
    for i in range(1, min(RECENT, len(m) - 1) + 1):
        a, b = len(m) - i, len(m) - i - 1
        if m[b] <= 0 < m[a]:
            zero_cross, zero_ago = "UP", i - 1
            break
        if m[b] >= 0 > m[a]:
            zero_cross, zero_ago = "DOWN", i - 1
            break
    hist_dir = "Rising" if h[-1] > h[-2] else "Falling" if h[-1] < h[-2] else "Flat"
    out = {**base, "status": "OK", "price": round(price, 2), "macd": round(m[-1], 4), "signal_line": round(s[-1], 4), "histogram": round(h[-1], 4),
           "histogram_prev": round(h[-2], 4), "histogram_direction": hist_dir, "above_signal": m[-1] > s[-1], "above_zero": m[-1] > 0,
           "macd_pct_of_price": round(m[-1] / price * 100, 3) if price else None,
           "last_cross": f"{last_cross[0]} {last_cross[1]}" if last_cross else None, "last_cross_ago": cross_ago,
           "last_cross_date": _when(cross_candle) if cross_candle else None,
           "macd_at_cross": round(m[cross_at], 4) if cross_at is not None else None,
           "histogram_change_since_cross": round(h[-1] - h[cross_at], 4) if cross_at is not None else None,
           "zero_cross": zero_cross, "zero_cross_ago": zero_ago,
           "histogram_rising_candles": _streak(h)}
    if live is not None:
        lg = series(done + [live])
        if lg:
            out["live"] = {"price": round(live.close, 2), "macd": round(lg[0][-1], 4), "histogram": round(lg[2][-1], 4), "source": live.source,
                           "note": "Forming candle; not a completed reading."}
    return {**out, **classify(out)}


def _streak(h: list[float]) -> int:
    """Consecutive candles the histogram has risen (positive) or fallen (negative)."""
    n, up = 0, h[-1] >= h[-2]
    for i in range(len(h) - 1, 0, -1):
        if (h[i] >= h[i - 1]) == up:
            n += 1
        else:
            break
    return n if up else -n


def classify(m: dict) -> dict:
    hist, hdir = m["histogram"], m["histogram_direction"]
    why = [f"MACD {m['macd']} vs signal {m['signal_line']} ({'above' if m['above_signal'] else 'below'}), {'above' if m['above_zero'] else 'below'} zero",
           f"histogram {hist} ({hdir.lower()}, {abs(m['histogram_rising_candles'])} candles {'up' if m['histogram_rising_candles'] >= 0 else 'down'})"]
    if m["last_cross"] and m["last_cross_ago"] is not None and m["last_cross_ago"] < RECENT:
        kind, side = m["last_cross"].split(" ", 1)
        ago = "on the last candle" if m["last_cross_ago"] == 0 else f"{m['last_cross_ago']} candles ago"
        if kind == "BULLISH":
            return _cls("BULLISH_CROSS", side, [*why, f"crossed above the signal line {ago}, {side}" + (" (an early cross, from below zero)" if side == "below zero" else "")])
        return _cls("BEARISH_CROSS", side, [*why, f"crossed below the signal line {ago}, {side}"])
    if m["zero_cross"] == "UP":
        return _cls("ZERO_CROSS_UP", None, [*why, "MACD line crossed above zero within 3 candles"])
    if m["zero_cross"] == "DOWN":
        return _cls("ZERO_CROSS_DOWN", None, [*why, "MACD line crossed below zero within 3 candles"])
    if hist > 0:
        return _cls("STRONG_BULLISH" if hdir != "Falling" else "BULLISH_FADING", None, why)
    if hist < 0:
        return _cls("STRONG_BEARISH" if hdir != "Rising" else "BEARISH_FADING", None, why)
    return _cls("NEUTRAL", None, why)


def _cls(sig: str, detail: str | None, reasons: list[str]) -> dict:
    return {"signal": {"class": sig, "label": LABELS[sig], "direction": DIRECTION.get(sig, "neutral"), "detail": detail, "reasons": reasons}}


# ── scoring rules (shared shape in confluence.py) ──────────────────────────────────────────────────────────────
SETUP_POINTS = {"BULLISH_CROSS:below zero": 1.0, "BULLISH_CROSS:above zero": 0.9, "ZERO_CROSS_UP": 0.9, "STRONG_BULLISH": 0.75,
                "BULLISH_FADING": 0.4, "BEARISH_FADING": 0.35, "NEUTRAL": 0.2}
TRIGGERS = {"BULLISH_CROSS", "ZERO_CROSS_UP"}


def is_trigger(cell: dict) -> bool:
    """A recent bullish crossover of the signal line, or the MACD line crossing above zero."""
    return cell["signal"]["class"] in TRIGGERS
PREPARING = {"BEARISH_FADING", "STRONG_BULLISH"}
BEARISH = {"BEARISH_CROSS", "ZERO_CROSS_DOWN", "STRONG_BEARISH"}


def bullish_tf(cell: dict | None) -> bool:
    """MACD above its signal line with no bearish class. Above zero is not required: a cross from below zero is the
    early turn (it earns its own points in tf_points); requiring it marked MARUTI weak at a score of 82 (20 Nov 2026)."""
    if not cell or cell["signal"]["class"] == "INSUFFICIENT_DATA":
        return False
    return cell["signal"]["class"] not in BEARISH and cell["above_signal"]


def tf_points(cell: dict) -> tuple[float, str]:
    """Share of a timeframe's points: MACD above signal (50%), above zero (30%), histogram not falling (20%)."""
    if cell["signal"]["class"] in BEARISH:
        return 0.0, cell["signal"]["label"].lower()
    share = (0.5 if cell["above_signal"] else 0) + (0.3 if cell["above_zero"] else 0) + (0.2 if cell["histogram_direction"] != "Falling" else 0)
    return share, f"MACD {'above' if cell['above_signal'] else 'below'} signal, {'above' if cell['above_zero'] else 'below'} zero, histogram {cell['histogram_direction'].lower()}"


def setup_key(cell: dict) -> str:
    s = cell["signal"]
    return f"{s['class']}:{s['detail']}" if s["class"] == "BULLISH_CROSS" else s["class"]


def extended(cell: dict | None) -> bool:
    """A long stretch of a rising positive histogram far above zero: the 20-candle-high MACD % of price is not tracked,
    so extension here is a positive histogram rising for 8+ candles (an old move)."""
    return bool(cell) and cell.get("status") == "OK" and cell["histogram"] > 0 and cell["histogram_rising_candles"] >= 8


def risk_share(cell: dict | None) -> tuple[float, str] | None:
    if not cell or cell.get("status") != "OK":
        return None
    if cell["histogram"] > 0 and cell["histogram_direction"] == "Falling":
        return 0.5, "daily histogram positive but falling (momentum easing)"
    if cell["histogram"] < 0 and cell["histogram_direction"] != "Rising":
        return 0.0, "daily histogram negative and not rising"
    return 1.0, f"daily histogram {cell['histogram_direction'].lower()}"


def bearish_htf(cell: dict | None) -> bool:
    return bool(cell) and cell["signal"]["class"] in ("BEARISH_CROSS", "ZERO_CROSS_DOWN", "STRONG_BEARISH")
