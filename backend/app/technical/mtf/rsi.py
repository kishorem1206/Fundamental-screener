"""RSI on one timeframe: value, zone, direction, momentum signal and divergences, then one class (standard settings).

  RSI            Wilder's RSI 14 on completed closes (the same smoothing as the app's RSI engines and TradingView).
  momentum       the RSI Momentum engine (indicators/plugins/rsi_momentum.py) with 60 as the line and a 20-candle
                 lookback: FRESH_BREAKOUT (crossed 60 on the last completed candle, first time in 20), APPROACHING_AGAIN
                 (in 55–60 after being above; RSI can still be falling), APPROACHING (rising into 55–60), EXTENDED (≥ 70), ALREADY_STRONG
                 (60–70), NEUTRAL.
  divergences    the RSI Divergence engine (divergence/engine.py) with its defaults (3/3 pivots, second pivot within 10
                 candles, 5–60 candles apart); bullish regular pivots at RSI ≤ 40, bearish regular at RSI ≥ 60.
  direction      RSI over the last 3 completed candles: Rising / Falling / Flat (a move under 1 point is flat).

CLASS, first that applies:
  INSUFFICIENT_DATA   fewer than 40 completed candles
  FRESH_BREAKOUT      momentum FRESH_BREAKOUT
  BULLISH_DIVERGENCE  a regular bullish divergence (price lower low, RSI higher low); detail confirmed / developing
  BEARISH_DIVERGENCE  a regular bearish divergence (price higher high, RSI lower high)
  APPROACHING_AGAIN / APPROACHING / EXTENDED (≥ 70; "very" at ≥ 80) / STRONG (60–70)
  HIDDEN_BULLISH      hidden bullish divergence (trend continuation: price higher low, RSI lower low)
  HIDDEN_BEARISH      never given today: the divergence engine does not look for it
  OVERSOLD            RSI ≤ 30 (a level, not a buy signal)
  WEAK                RSI below 40 and falling
  NEUTRAL
"""
from __future__ import annotations

from app.technical.bollinger.candles import Candle
from app.technical.indicators.plugin import OHLCVBar

PERIOD, LINE, LOOKBACK, WINDOW = 14, 60.0, 20, 300

LABELS = {
    "INSUFFICIENT_DATA": "Insufficient data", "FRESH_BREAKOUT": "Fresh breakout above 60", "BULLISH_DIVERGENCE": "Bullish divergence",
    "BEARISH_DIVERGENCE": "Bearish divergence", "APPROACHING_AGAIN": "Back near 60", "APPROACHING": "Approaching 60",
    "EXTENDED": "Extended (RSI ≥ 70)", "STRONG": "Strong (60–70)", "HIDDEN_BULLISH": "Hidden bullish divergence",
    "HIDDEN_BEARISH": "Hidden bearish divergence", "OVERSOLD": "Oversold (≤ 30)", "WEAK": "Weak (< 40, falling)", "NEUTRAL": "Neutral",
}
DIRECTION = {"FRESH_BREAKOUT": "bullish", "BULLISH_DIVERGENCE": "bullish", "APPROACHING_AGAIN": "bullish", "APPROACHING": "bullish",
             "STRONG": "bullish", "HIDDEN_BULLISH": "bullish", "BEARISH_DIVERGENCE": "bearish", "HIDDEN_BEARISH": "bearish", "WEAK": "bearish"}


def _bars(cands: list[Candle]) -> list[OHLCVBar]:
    return [OHLCVBar(str(c.start), c.open, c.high, c.low, c.close, c.volume or 0.0) for c in cands]


def rsi_series(closes: list[float], period: int = PERIOD) -> list[float | None]:
    out: list[float | None] = [None] * len(closes)
    if len(closes) <= period:
        return out
    gains = [max(closes[i] - closes[i - 1], 0) for i in range(1, len(closes))]
    losses = [max(closes[i - 1] - closes[i], 0) for i in range(1, len(closes))]
    ag, al = sum(gains[:period]) / period, sum(losses[:period]) / period
    for i in range(period, len(closes)):
        if i > period:
            ag = (ag * (period - 1) + gains[i - 1]) / period
            al = (al * (period - 1) + losses[i - 1]) / period
        out[i] = 100.0 if al == 0 else 100 - 100 / (1 + ag / al)
    return out


def _when(c: Candle) -> str:
    return c.start.isoformat() if hasattr(c.start, "isoformat") else str(c.start)


def analyse(cands: list[Candle]) -> dict:
    """Metrics and class for one timeframe, completed candles only; the forming candle under `live`."""
    from app.technical.divergence.engine import DivergenceConfig, detect_rsi_divergence
    from app.technical.indicators.plugins.rsi_momentum import rsi_momentum_plugin

    done = [c for c in cands if c.complete][-WINDOW:]
    live = next((c for c in reversed(cands) if not c.complete), None)
    base = {"completed_candles": len(done), "last_completed": _when(done[-1]) if done else None, "in_progress": _when(live) if live else None,
            "settings": {"period": PERIOD, "line": LINE, "lookback": LOOKBACK}}
    if len(done) < 40:
        return {**base, "status": "INSUFFICIENT_DATA", "reason": f"{len(done)} completed candles; 40 needed", **_cls("INSUFFICIENT_DATA", None, [f"{len(done)} completed candles; 40 needed"])}
    closes = [c.close for c in done]
    rs = rsi_series(closes)
    now, prev, back3 = rs[-1], rs[-2], rs[-4]
    direction = "Flat" if abs(now - back3) < 1 else "Rising" if now > back3 else "Falling"
    mom = rsi_momentum_plugin.calculate(_bars(done), {"period": PERIOD, "lookback_days": LOOKBACK, "threshold": LINE})
    bars = _bars(done)
    divs = []
    for types, cfg in ((["REGULAR_BULLISH", "HIDDEN_BULLISH"], DivergenceConfig(max_pivot_rsi=40.0)),
                       (["REGULAR_BEARISH", "HIDDEN_BEARISH"], DivergenceConfig(max_pivot_rsi=None, min_pivot_rsi=60.0))):
        try:
            for d in detect_rsi_divergence(bars, cfg, types):   # type: ignore[arg-type]
                divs.append({"type": d.div_type, "status": d.status, "age": d.divergence_age, "strength": round(d.strength_score, 1),
                             "p1": {"date": d.pivot1.date, "price": round(d.pivot1.price, 2), "rsi": round(d.pivot1.rsi, 1)},
                             "p2": {"date": d.pivot2.date, "price": round(d.pivot2.price, 2), "rsi": round(d.pivot2.rsi, 1)}})
        except Exception:  # noqa: BLE001 — a divergence read failing leaves the rest of the reading
            pass
    divs.sort(key=lambda d: (d["age"], -d["strength"]))
    m = {**base, "status": "OK", "price": round(closes[-1], 2), "rsi": round(now, 2), "rsi_prev": round(prev, 2), "rsi_change": round(now - prev, 2),
         "rsi_3_ago": round(back3, 2), "direction": direction, "zone": _zone(now), "momentum": mom.signal,
         "days_since_above_line": int(mom.values.get("days_since_above_60", 999)), "divergences": divs[:4],
         "rsi_max_20": round(max(x for x in rs[-20:] if x is not None), 1), "rsi_min_20": round(min(x for x in rs[-20:] if x is not None), 1)}
    if live is not None:
        live_rs = rsi_series(closes + [live.close])[-1]
        m["live"] = {"price": round(live.close, 2), "rsi": round(live_rs, 2) if live_rs is not None else None, "source": live.source,
                     "note": "Forming candle; not a completed reading."}
    return {**m, **classify(m)}


def _zone(r: float) -> str:
    return "Overbought" if r >= 70 else "Strong" if r >= 60 else "Neutral" if r >= 40 else "Weak" if r > 30 else "Oversold"


def classify(m: dict) -> dict:
    r, mom, direction = m["rsi"], m["momentum"], m["direction"]
    divs = {d["type"]: d for d in m["divergences"]}
    why = [f"RSI {r} ({m['zone'].lower()}), {direction.lower()} over 3 candles (from {m['rsi_3_ago']})"]

    def div(t):
        d = divs[t]
        return (f"{d['status'].replace('_', ' ').lower()}: price {d['p1']['price']} → {d['p2']['price']}, RSI {d['p1']['rsi']} → {d['p2']['rsi']}, "
                f"{d['age']} candles ago")

    if mom == "FRESH_BREAKOUT":
        return _cls("FRESH_BREAKOUT", "first close above 60 in 20 candles", [*why, f"crossed 60 from {m['rsi_prev']}"])
    if "REGULAR_BULLISH" in divs:
        d = divs["REGULAR_BULLISH"]
        return _cls("BULLISH_DIVERGENCE", "confirmed" if "CONFIRMED" in d["status"] else "developing",
                    [*why, f"regular bullish divergence {div('REGULAR_BULLISH')}", "price made a lower low while RSI made a higher low"])
    if "REGULAR_BEARISH" in divs:
        d = divs["REGULAR_BEARISH"]
        return _cls("BEARISH_DIVERGENCE", "confirmed" if "CONFIRMED" in d["status"] else "developing",
                    [*why, f"regular bearish divergence {div('REGULAR_BEARISH')}", "price made a higher high while RSI made a lower high"])
    if mom == "APPROACHING_AGAIN":
        return _cls("APPROACHING_AGAIN", f"was above 60 {m['days_since_above_line']} candles ago", [*why, "in the 55–60 zone after being above 60" + {"Falling": ", and still falling", "Rising": ", and rising again"}.get(direction, "")])
    if mom == "APPROACHING":
        return _cls("APPROACHING", "rising into 55–60", [*why, "rising toward 60, not above it in 20 candles"])
    if r >= 70:
        return _cls("EXTENDED", "very extended (≥ 80)" if r >= 80 else None, [*why, "RSI 70 or more: strong but stretched; chase risk"])
    if r >= 60:
        return _cls("STRONG", None, [*why, "RSI between 60 and 70"])
    if "HIDDEN_BULLISH" in divs:
        return _cls("HIDDEN_BULLISH", None, [*why, f"hidden bullish divergence {div('HIDDEN_BULLISH')}", "a continuation pattern inside an uptrend"])
    if "HIDDEN_BEARISH" in divs:
        return _cls("HIDDEN_BEARISH", None, [*why, f"hidden bearish divergence {div('HIDDEN_BEARISH')}", "a continuation pattern inside a downtrend"])
    if r <= 30:
        return _cls("OVERSOLD", None, [*why, "RSI 30 or less: a level, not a buy signal"])
    if r < 40 and direction == "Falling":
        return _cls("WEAK", None, [*why, "below 40 and falling"])
    return _cls("NEUTRAL", None, why)


def _cls(sig: str, detail: str | None, reasons: list[str]) -> dict:
    return {"signal": {"class": sig, "label": LABELS[sig], "direction": DIRECTION.get(sig, "neutral"), "detail": detail, "reasons": reasons}}


# ── scoring rules (shared shape in confluence.py) ──────────────────────────────────────────────────────────────
SETUP_POINTS = {"FRESH_BREAKOUT": 1.0, "BULLISH_DIVERGENCE:confirmed": 1.0, "APPROACHING_AGAIN": 0.85, "APPROACHING": 0.75,
                "BULLISH_DIVERGENCE:developing": 0.7, "STRONG": 0.7, "HIDDEN_BULLISH": 0.7, "EXTENDED": 0.3, "NEUTRAL": 0.2, "OVERSOLD": 0.2}
TRIGGERS = {"FRESH_BREAKOUT", "BULLISH_DIVERGENCE"}
PREPARING = {"APPROACHING", "APPROACHING_AGAIN", "HIDDEN_BULLISH", "STRONG"}


def is_trigger(cell: dict) -> bool:
    """A fresh breakout above 60, or a CONFIRMED regular bullish divergence. Approaching 60 (again) and developing
    divergences are setups, not triggers (they made 315 daily "triggers" on 20 Nov 2026)."""
    s = cell["signal"]
    return s["class"] == "FRESH_BREAKOUT" or (s["class"] == "BULLISH_DIVERGENCE" and s["detail"] == "confirmed")
BEARISH = {"BEARISH_DIVERGENCE", "HIDDEN_BEARISH", "WEAK"}


def bullish_tf(cell: dict | None) -> bool:
    """RSI at or above 50 and not falling, with no bearish class."""
    if not cell or cell["signal"]["class"] == "INSUFFICIENT_DATA":
        return False
    return cell["signal"]["class"] not in BEARISH and cell["rsi"] >= 50 and cell["direction"] != "Falling"


def tf_points(cell: dict) -> tuple[float, str]:
    """Share of a higher/intermediate timeframe's points: RSI ≥ 50 (50%), not falling (30%), no bearish class (20%)."""
    if cell["signal"]["class"] in BEARISH:
        return 0.0, f"RSI {cell['rsi']}, {cell['signal']['label'].lower()}"
    share = (0.5 if cell["rsi"] >= 50 else 0) + (0.3 if cell["direction"] != "Falling" else 0) + 0.2
    return share, f"RSI {cell['rsi']} {cell['direction'].lower()}"


def setup_key(cell: dict) -> str:
    s = cell["signal"]
    return f"{s['class']}:{s['detail']}" if s["class"] == "BULLISH_DIVERGENCE" else s["class"]


def extended(cell: dict | None) -> bool:
    return bool(cell) and cell.get("status") == "OK" and cell["rsi"] >= 80


def risk_share(cell: dict | None) -> tuple[float, str] | None:
    if not cell or cell.get("status") != "OK":
        return None
    r = cell["rsi"]
    return (1.0 if r <= 70 else 0.5 if r <= 80 else 0.0), f"daily RSI {r}" + (" (stretched)" if r > 70 else "")


def bearish_htf(cell: dict | None) -> bool:
    return bool(cell) and cell["signal"]["class"] in ("BEARISH_DIVERGENCE", "WEAK")
