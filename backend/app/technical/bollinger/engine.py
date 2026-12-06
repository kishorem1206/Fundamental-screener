"""Bollinger Bands and the brief's §4 metrics for one series of candles.

Settings (configurable, defaults from the brief): period 20, simple moving average of the close, 2 standard
deviations. σ is the population standard deviation (ddof=0), the way TradingView and the app's existing
Bollinger plugin compute it.

Everything is computed on COMPLETED candles only, so an in-progress candle can never produce a completed-candle
reading (no look-ahead). The in-progress candle, if any, is reported on its own under `live`, measured against the
bands of the last completed candle.

Rules that need a threshold use the series' own volatility, so a flat 5-minute chart and a flat monthly chart
are judged alike:
  middle band direction  the 5-candle change of the middle band, as % of it; Flat when smaller than a tenth of
                         the current bandwidth %, otherwise Rising or Falling.
  bandwidth status       5-candle change of bandwidth: Expanding above +10%, Contracting below −10%, else Stable.
  bandwidth percentile   share of the last `lookback` completed bandwidths (about 120) at or below today's;
                         needs 40 at least, otherwise not reported.
  relative volume        daily/weekly/monthly: volume ÷ the 20 completed candles before it. Intraday: ÷ the
                         average of the same time-of-day candle over the previous 20 sessions, so a 09:15 candle
                         is compared with other 09:15 candles, not with the quiet afternoon.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

from app.technical.bollinger.candles import Candle


@dataclass(frozen=True)
class Settings:
    period: int = 20
    mult: float = 2.0
    lookback: int = 120          # candles for the bandwidth percentile
    min_lookback: int = 40
    slope_bars: int = 5
    flat_share: float = 0.1      # middle band flat if its 5-candle move is under this share of the bandwidth %
    expand_pct: float = 10.0     # bandwidth change over 5 candles that counts as expanding / contracting


DEFAULT = Settings()


def _r(v, d=4):
    return None if v is None or (isinstance(v, float) and math.isnan(v)) else round(float(v), d)


def bands(closes: list[float], period: int = 20, mult: float = 2.0, start: int = 0) -> list[tuple[float, float, float] | None]:
    """(middle, upper, lower) for every position; None until `period` closes exist. `start`: positions before it are
    left None (each band uses only the `period` closes up to it, so the values from `start` on are unchanged)."""
    out: list[tuple[float, float, float] | None] = []
    for i in range(len(closes)):
        if i + 1 < period or i < start:
            out.append(None)
            continue
        w = closes[i + 1 - period:i + 1]
        m = sum(w) / period
        sd = math.sqrt(sum((x - m) ** 2 for x in w) / period)
        out.append((m, m + mult * sd, m - mult * sd))
    return out


def _time_of_day_volume(done: list[Candle], i: int, sessions: int = 20) -> float | None:
    """Average volume of the same time-of-day candle over the previous `sessions` days."""
    me = done[i]
    if not hasattr(me.start, "hour"):
        return None
    key = (me.start.hour, me.start.minute)
    vols = [c.volume for c in done[:i] if (c.start.hour, c.start.minute) == key and c.volume is not None and c.start.date() < me.start.date()]
    vols = vols[-sessions:]
    return sum(vols) / len(vols) if len(vols) >= 5 else None


def metrics(cands: list[Candle], intraday: bool, s: Settings = DEFAULT) -> dict:
    done = [c for c in cands if c.complete]
    live = next((c for c in reversed(cands) if not c.complete), None)
    base = {"settings": {"period": s.period, "mult": s.mult, "ma": "SMA", "source": "close"}, "completed_candles": len(done),
            "last_completed": _when(done[-1]) if done else None, "in_progress": _when(live) if live else None}
    if len(done) < s.period:
        return {**base, "status": "INSUFFICIENT_DATA", "reason": f"{len(done)} completed candles; {s.period} needed"}

    closes = [c.close for c in done]
    # only the positions read below: the percentile window, the 5- and 10-candle changes and the recent path
    b = bands(closes, s.period, s.mult, start=max(0, len(closes) - (s.lookback + 2 * s.slope_bars + 20)))
    bw = [None if x is None or x[0] == 0 else (x[1] - x[2]) / x[0] * 100 for x in b]
    mid, up, lo = b[-1]
    price = closes[-1]
    width = up - lo
    pct_b = (price - lo) / width if width else 0.5

    def back(series, n):
        return series[-1 - n] if len(series) > n and series[-1 - n] is not None else None

    # volatility
    hist = [x for x in bw[-s.lookback:] if x is not None]
    percentile = (sum(1 for x in hist if x <= bw[-1]) / len(hist) * 100) if len(hist) >= s.min_lookback else None
    bw5, bw10 = back(bw, 5), back(bw, 10)
    ch5 = (bw[-1] / bw5 - 1) * 100 if bw5 else None
    ch10 = (bw[-1] / bw10 - 1) * 100 if bw10 else None
    bw_status = None if ch5 is None else "Expanding" if ch5 > s.expand_pct else "Contracting" if ch5 < -s.expand_pct else "Stable"

    # trend
    mids = [x[0] if x else None for x in b]
    m_then = back(mids, s.slope_bars)
    mid_move = (mid / m_then - 1) * 100 if m_then else None
    direction = None if mid_move is None else ("Flat" if abs(mid_move) < s.flat_share * bw[-1] else "Rising" if mid_move > 0 else "Falling")
    recent = [(c.close, x[0]) for c, x in zip(done[-10:], b[-10:]) if x]
    persistence = sum(1 for c, m in recent if c > m) - sum(1 for c, m in recent if c < m)   # −10 … +10

    # volume
    vol = done[-1].volume
    if intraday:
        ref = _time_of_day_volume(done, len(done) - 1)
    else:
        prev = [c.volume for c in done[-1 - s.period:-1] if c.volume is not None]
        ref = sum(prev) / len(prev) if len(prev) >= s.period // 2 else None
    vol_sma = [c.volume for c in done[-s.period:] if c.volume is not None]

    def mom(n):
        return (price / closes[-1 - n] - 1) * 100 if len(closes) > n and closes[-1 - n] else None

    touches = _touches(done, b)
    top = [c.high for c in done[-12:]]
    high12 = max(top) if top else None

    out = {
        **base, "status": "OK",
        "price": _r(price), "prev_close": _r(closes[-2]) if len(closes) > 1 else None,
        "change_pct": _r((price / closes[-2] - 1) * 100, 2) if len(closes) > 1 and closes[-2] else None,
        "middle": _r(mid), "upper": _r(up), "lower": _r(lo),
        "bandwidth_pct": _r(bw[-1], 3), "percent_b": _r(pct_b, 3),
        "dist_middle_pct": _r((price / mid - 1) * 100, 2), "dist_upper_pct": _r((price / up - 1) * 100, 2), "dist_lower_pct": _r((price / lo - 1) * 100, 2) if lo > 0 else None,
        "bandwidth_percentile": _r(percentile, 1), "percentile_window": len(hist),
        "bandwidth_change_5_pct": _r(ch5, 1), "bandwidth_change_10_pct": _r(ch10, 1), "bandwidth_status": bw_status,
        "bandwidth_slope": _r((bw[-1] - bw5) / 5, 4) if bw5 else None,
        "squeeze_intensity": _r(100 - percentile, 1) if percentile is not None else None,
        "middle_slope_pct": _r(mid_move, 3), "middle_direction": direction,
        "position": "Above upper" if price > up else "Below lower" if price < lo else "Above middle" if price > mid else "Below middle" if price < mid else "At middle",
        "trend_persistence": persistence,
        "volume": vol, "volume_sma20": _r(sum(vol_sma) / len(vol_sma), 0) if vol_sma else None,
        "relative_volume": _r(vol / ref, 2) if vol is not None and ref else None,
        "volume_basis": "same time of day, previous 20 sessions" if intraday else "previous 20 candles",
        "momentum_5_pct": _r(mom(5), 2), "momentum_10_pct": _r(mom(10), 2),
        "closed_outside": "above" if price > up else "below" if price < lo else None,
        **touches,
        "high_12": _r(high12), "drawdown_12_pct": _r((price / high12 - 1) * 100, 2) if high12 else None,
        "partial_candles": sum(1 for c in done[-s.period:] if c.partial),
        "sources": sorted({src for c in done[-s.period:] for src in (c.sources or {c.source})}),
    }
    # the recent path the classification rules read (classify.py): last 10 completed candles, oldest first
    n = min(10, len(done))
    pct_hist = []
    for j in range(len(bw) - n, len(bw)):
        window = [x for x in bw[max(0, j + 1 - s.lookback):j + 1] if x is not None]
        pct_hist.append(_r(sum(1 for x in window if x <= bw[j]) / len(window) * 100, 1) if len(window) >= s.min_lookback and bw[j] is not None else None)
    rsi = _rsi(closes)
    out["recent"] = {
        "percent_b": [_r((c.close - x[2]) / (x[1] - x[2]), 3) if x and x[1] != x[2] else None for c, x in zip(done[-n:], b[-n:])],
        "bandwidth_percentile": pct_hist,
        "close": [_r(c.close) for c in done[-n:]], "open": [_r(c.open) for c in done[-n:]],
        "high": [_r(c.high) for c in done[-n:]], "low": [_r(c.low) for c in done[-n:]],
        "lower": [_r(x[2]) if x else None for x in b[-n:]], "middle": [_r(x[0]) if x else None for x in b[-n:]],
        "rsi14": [_r(v, 1) for v in rsi[-n:]],
    }
    out["rsi14"] = _r(rsi[-1], 1) if rsi else None
    if live is not None:
        lp = live.close
        out["live"] = {"price": _r(lp), "percent_b_vs_last_bands": _r((lp - lo) / width, 3) if width else None,
                       "outside": "above" if lp > up else "below" if lp < lo else None, "source": live.source,
                       "note": "In-progress candle against the last completed candle's bands; not a completed signal."}
    return out


def _touches(done: list[Candle], b: list, window: int = 20) -> dict:
    """Band touches on completed candles, each candle against its own bands (no look-ahead). A candle touches the upper
    band when its high reaches it ("intraday" if the close stays inside, "close_above" if the close is beyond it); the
    lower band mirrors that with the low. `*_run` counts the consecutive touching candles ending at the last one (0: the
    last candle did not touch), so run 1 is a fresh touch: the candle before it did not. `*_last_ago` is candles since
    the most recent touch within `window` (0 = the last candle), `*_10` the touches among the last 10 candles."""
    pairs = [(c, x) for c, x in zip(done[-window:], b[-window:])]

    def kind(c, x, side):
        if x is None:
            return None
        if side == "up":
            return "close_above" if c.close > x[1] else "intraday" if c.high >= x[1] else None
        return "close_below" if c.close < x[2] else "intraday" if c.low <= x[2] else None

    out = {}
    for side, name in (("up", "upper"), ("lo", "lower")):
        kinds = [kind(c, x, side) for c, x in pairs]
        run = 0
        for k in reversed(kinds):
            if k is None:
                break
            run += 1
        last_ago = next((i for i, k in enumerate(reversed(kinds)) if k is not None), None)
        out.update({f"{name}_touch": kinds[-1] if kinds else None, f"{name}_touch_run": run, f"{name}_touch_last_ago": last_ago,
                    f"{name}_touches_10": sum(1 for k in kinds[-10:] if k is not None),
                    f"{name}_touches_before_run_10": sum(1 for k in kinds[-10 - run:len(kinds) - run] if k is not None)})
    return out


def _rsi(closes: list[float], period: int = 14) -> list[float | None]:
    """Wilder's RSI (the same smoothing as the app's RSI plugin and TradingView); None until it can be computed."""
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
