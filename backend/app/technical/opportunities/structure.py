"""Daily price structure for one stock: the readings the opportunity dashboard needs that no other engine stores.

Pure functions over one stock's COMPLETED, split-adjusted daily bars (the provisional live candle is never passed in),
so a reading for a date uses only the bars up to it. Reused, not rewritten: the EMA is the MACD engine's
(technical/macd/engine.py), the ATR the trendline engine's (technical/trendlines/engine.py). Everything else here is new:

  averages        EMA 20/50 and SMA 50/150/200, their slopes, price against each; reclaims (a close back above an
                  average after at least 10 of the 20 sessions before were below it) and EMA 20/50 and SMA 50/200
                  crosses with their age; a golden cross "approaching" when the 50 is below the 200, within 2% and
                  closing the gap while rising
  atr             ATR 14 as % of price, its percentile among the last 252 sessions, its change over 20 sessions, and
                  how many sessions in a row it has been in the lowest quarter of its range (compression duration)
  highs           52-week high and low, distance, a new 52-week high (close above the prior 252 sessions' high) and
                  how long ago the last one was, the 20-session range when within 10% of the high (a base)
  returns         1W/1M/3M/6M (5/21/63/126 sessions) for the stock and each benchmark, and the excess over it; the RS
                  line (stock ÷ Nifty 500) against its own 52-week high; behaviour during the Nifty 500's last fall
  pivots          swing highs and lows confirmed by 5 sessions either side (known only 5 sessions later)
  resistance      horizontal zones: 2+ swing highs within 1.5% of each other, the latest in the last 120 sessions;
                  the zone just above the close (approaching) or the one broken in the last 25 sessions, with its
                  state: approaching / breakout developing / confirmed / retest / failed
  volume          relative volume, the last 10 sessions against the 20 before, up-day vs down-day volume (20), and
                  pullback volume against the advance before it
  pullback        the 20-session closing high, how far price has come off it (% and in ATRs), with volume
  structure       higher highs / higher lows from the last two swing points; the last candle's close location
  reward_risk     a structural reference: invalidation at the latest swing low below the close, the target at the
                  next resistance above (a horizontal zone or the 52-week high). No resistance above means no
                  target: the ratio is left empty rather than invented.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from app.technical.macd.engine import _ema_series

PIVOT = 5
ZONE_TOL = 1.5          # % between swing highs in one resistance zone
ZONE_RECENT = 120       # the zone's latest touch within this many sessions
RETEST_WINDOW = 25


@dataclass
class Daily:
    dates: list[str]
    open: np.ndarray
    high: np.ndarray
    low: np.ndarray
    close: np.ndarray
    volume: np.ndarray

    def __len__(self) -> int:
        return len(self.close)


def _r(v, d=2):
    return None if v is None or (isinstance(v, float) and not np.isfinite(v)) else round(float(v), d)


def sma(a: np.ndarray, n: int) -> np.ndarray:
    out = np.full(len(a), np.nan)
    if len(a) >= n:
        c = np.cumsum(np.insert(a, 0, 0.0))
        out[n - 1:] = (c[n:] - c[:-n]) / n
    return out


def ema(a: np.ndarray, n: int) -> np.ndarray:
    s = _ema_series(list(map(float, a)), n)
    out = np.full(len(a), np.nan)
    if s:
        out[len(a) - len(s):] = s
    return out


def atr(d: Daily, n: int = 14) -> np.ndarray:
    from app.technical.trendlines.engine import Bars, atr as trend_atr
    return trend_atr(Bars(d.dates, d.open, d.high, d.low, d.close, d.volume), n)


def pivots(d: Daily, w: int = PIVOT) -> tuple[list[tuple[int, float]], list[tuple[int, float]]]:
    """Confirmed swing highs and lows: higher (lower) than the `w` sessions on each side. The last `w` sessions can
    hold no pivot yet, which keeps this free of look-ahead."""
    hi, lo = [], []
    for i in range(w, len(d) - w):
        if d.high[i] >= d.high[i - w:i].max() and d.high[i] > d.high[i + 1:i + w + 1].max():
            hi.append((i, float(d.high[i])))
        if d.low[i] <= d.low[i - w:i].min() and d.low[i] < d.low[i + 1:i + w + 1].min():
            lo.append((i, float(d.low[i])))
    return hi, lo


def _pct(a, b):
    return (a / b - 1) * 100 if a is not None and b else None


def _ret(a: np.ndarray, n: int):
    return _pct(a[-1], a[-1 - n]) if len(a) > n and a[-1 - n] else None


def _excess(s, b):
    return ((1 + s / 100) / (1 + b / 100) - 1) * 100 if s is not None and b is not None else None


def _cross_above(a: np.ndarray, b: np.ndarray, within: int) -> int | None:
    """Sessions since `a` last crossed above `b` (0 = the last session), if within `within` and still above."""
    n = len(a)
    if n < 2 or not (a[-1] > b[-1]):
        return None
    for k in range(0, min(within, n - 1)):
        i = n - 1 - k
        if np.isnan(a[i - 1]) or np.isnan(b[i - 1]):
            return None
        if a[i] > b[i] and a[i - 1] <= b[i - 1]:
            return k
    return None


def averages(d: Daily) -> dict:
    c = d.close
    e20, e50, s50, s150, s200 = ema(c, 20), ema(c, 50), sma(c, 50), sma(c, 150), sma(c, 200)
    out: dict = {}
    for name, a, back in (("ema20", e20, 5), ("ema50", e50, 10), ("sma50", s50, 10), ("sma150", s150, 20), ("sma200", s200, 20)):
        v = a[-1] if len(a) else np.nan
        out[name] = _r(v)
        out[f"{name}_slope_pct"] = _r(_pct(a[-1], a[-1 - back])) if len(a) > back and np.isfinite(a[-1 - back]) and np.isfinite(v) else None
        out[f"above_{name}"] = bool(np.isfinite(v) and c[-1] > v) if np.isfinite(v) else None
        out[f"dist_{name}_pct"] = _r(_pct(c[-1], v)) if np.isfinite(v) else None

    def reclaim(a):
        k = _cross_above(c, a, 10)
        if k is None:
            return None
        i = len(c) - 1 - k
        before = [c[j] < a[j] for j in range(max(0, i - 20), i) if np.isfinite(a[j])]
        return k if len(before) >= 15 and sum(before) >= 10 else None
    out["reclaim_ema20_ago"], out["reclaim_ema50_ago"], out["reclaim_sma200_ago"] = reclaim(e20), reclaim(e50), reclaim(s200)
    out["ema20_50_cross_ago"] = _cross_above(e20, e50, 10)
    out["golden_cross_ago"] = _cross_above(s50, s200, 20)
    gap = _pct(s50[-1], s200[-1]) if np.isfinite(s50[-1]) and np.isfinite(s200[-1]) else None
    gap10 = _pct(s50[-11], s200[-11]) if len(c) > 11 and np.isfinite(s50[-11]) and np.isfinite(s200[-11]) else None
    out["sma50_200_gap_pct"] = _r(gap)
    out["golden_cross_approaching"] = bool(gap is not None and gap10 is not None and -2 <= gap < 0 and gap > gap10 and (out["sma50_slope_pct"] or 0) > 0)
    out["stacked"] = bool(all(np.isfinite(x) for x in (e20[-1], e50[-1], s200[-1])) and c[-1] > e20[-1] > e50[-1] > s200[-1])
    return out


def volatility(d: Daily, a: np.ndarray) -> dict:
    pct = a / d.close * 100
    if len(pct) < 60 or not np.isfinite(pct[-1]):
        return {"atr": None}
    hist = pct[-252:]
    hist = hist[np.isfinite(hist)]

    def rank(j):
        w = pct[max(0, j - 251):j + 1]
        w = w[np.isfinite(w)]
        return float((w <= pct[j]).mean() * 100) if len(w) >= 60 else None
    run = 0
    for j in range(len(pct) - 1, max(len(pct) - 120, 0), -1):
        r = rank(j)
        if r is None or r > 25:
            break
        run += 1
    return {"atr": _r(a[-1]), "atr_pct": _r(pct[-1], 3), "atr_percentile": _r(float((hist <= pct[-1]).mean() * 100), 1),
            "atr_change_20_pct": _r(_pct(a[-1], a[-21])) if len(a) > 21 and np.isfinite(a[-21]) else None, "atr_compressed_sessions": run}


def highs(d: Daily) -> dict:
    n = min(252, len(d) - 1)
    if n < 60:
        return {"high_52w": None}
    prior = d.high[-1 - n:-1]
    hi = float(max(prior.max(), d.high[-1]))
    lo = float(d.low[-n - 1:].min())
    new_high = bool(d.close[-1] > prior.max())
    last_new = None
    for k in range(0, min(60, len(d) - n - 1)):
        i = len(d) - 1 - k
        if d.close[i] > d.high[i - n:i].max():
            last_new = k
            break
    rng20 = _pct(d.high[-20:].max(), d.low[-20:].min())
    return {"high_52w": _r(hi), "low_52w": _r(lo), "dist_52w_high_pct": _r(_pct(d.close[-1], hi)), "new_52w_high": new_high,
            "new_high_ago": last_new, "range20_pct": _r(rng20), "base_near_high": bool(_pct(d.close[-1], hi) >= -10 and (rng20 or 99) <= 12)}


def returns(d: Daily, bench: dict[str, dict[str, float]]) -> dict:
    """Returns over 5/21/63/126 sessions, and the excess over each benchmark on the same dates."""
    out: dict = {}
    spans = {"1w": 5, "1m": 21, "3m": 63, "6m": 126}
    for k, n in spans.items():
        out[f"ret_{k}"] = _r(_ret(d.close, n))
    for name, series in bench.items():
        vals = np.array([series.get(x, np.nan) for x in d.dates], float)
        for k, n in spans.items():
            b = _ret(vals, n) if len(vals) > n and np.isfinite(vals[-1]) and np.isfinite(vals[-1 - n]) else None
            out[f"{name}_{k}"] = _r(b)
            out[f"rs_{name}_{k}"] = _r(_excess(out[f"ret_{k}"], b))
        if name == "n500":
            ok = np.isfinite(vals)
            if ok.sum() >= 120:
                line = np.where(ok, d.close / np.where(ok, vals, 1), np.nan)
                tail = line[-252:]
                tail = tail[np.isfinite(tail)]
                out["rs_line_at_high"] = bool(len(tail) and line[-1] >= tail.max() * 0.995)
                out["rs_line_slope_21"] = _r(_pct(line[-1], line[-22])) if np.isfinite(line[-22]) else None
                # behaviour in the index's deepest fall of the last 63 sessions (only when it fell 5% or more)
                w = vals[-63:]
                if np.isfinite(w).all():
                    peak = int(np.argmax(w))
                    trough = peak + int(np.argmin(w[peak:]))
                    fall = _pct(w[trough], w[peak])
                    if fall is not None and fall <= -5 and trough > peak:
                        s = d.close[-63:]
                        out["correction"] = {"index_pct": _r(fall), "stock_pct": _r(_pct(s[trough], s[peak])), "from": d.dates[-63 + peak], "to": d.dates[-63 + trough]}
    return out


def resistance(d: Daily, hi: list[tuple[int, float]], a: np.ndarray) -> dict | None:
    """The horizontal zone that matters now: broken in the last RETEST_WINDOW sessions, else the nearest above."""
    n, close = len(d), float(d.close[-1])
    recent = [(i, h) for i, h in hi if i >= n - 250]
    zones = []
    used = set()
    for idx, (i, h) in enumerate(sorted(recent, key=lambda x: -x[1])):
        if i in used:
            continue
        members = [(j, x) for j, x in recent if j not in used and abs(x / h - 1) * 100 <= ZONE_TOL]
        if len(members) < 2:
            continue
        for j, _ in members:
            used.add(j)
        last = max(j for j, _ in members)
        if last < n - ZONE_RECENT:
            continue
        zones.append({"level": float(np.median([x for _, x in members])), "top": float(max(x for _, x in members)), "touches": len(members),
                      "first": min(j for j, _ in members), "last": last})
    if not zones:
        return None
    avg20 = float(d.volume[-21:-1].mean()) if n > 21 else None

    def first_close_above(z):
        for i in range(z["last"] + 1, n):
            if d.close[i] > z["top"] * 1.005:
                return i
        return None
    broken = []
    for z in zones:
        b = first_close_above(z)
        if b is not None and b >= n - RETEST_WINDOW:
            broken.append((b, z))
    if broken:
        b, z = max(broken, key=lambda x: x[0])
        since = n - 1 - b
        closes_above = int((d.close[b:] > z["top"]).sum())
        bvol = float(d.volume[b] / d.volume[max(0, b - 20):b].mean()) if b > 20 and d.volume[max(0, b - 20):b].mean() else None
        dist = _pct(close, z["top"])
        low5 = float(d.low[-5:].min())
        if close < z["top"] * 0.99:
            state = "failed"
        elif since >= 3 and abs(_pct(low5, z["top"])) <= 2.0:
            state = "retest"
        elif closes_above >= 2 or (bvol or 0) >= 1.5:
            state = "confirmed"
        else:
            state = "developing"
        pull = d.volume[b + 1:]
        retest_vol = float(pull.mean() / d.volume[max(0, b - 20):b].mean()) if len(pull) and b > 20 and d.volume[max(0, b - 20):b].mean() else None
        return {**{k: (_r(v) if isinstance(v, float) else v) for k, v in z.items() if k in ("level", "top", "touches")}, "state": state,
                "broken_ago": since, "break_date": d.dates[b], "break_volume": _r(bvol), "closes_above": closes_above, "dist_pct": _r(dist),
                "retest_low_dist_pct": _r(_pct(low5, z["top"])), "post_break_volume": _r(retest_vol),
                "age_sessions": n - 1 - z["first"], "first_touch": d.dates[z["first"]], "last_touch": d.dates[z["last"]]}
    above = [z for z in zones if z["top"] >= close]
    if not above:
        return None
    z = min(above, key=lambda x: x["top"])
    return {"level": _r(z["level"]), "top": _r(z["top"]), "touches": z["touches"], "state": "approaching" if _pct(z["top"], close) <= 5 else "below",
            "dist_pct": _r(_pct(close, z["top"])), "age_sessions": n - 1 - z["first"], "first_touch": d.dates[z["first"]], "last_touch": d.dates[z["last"]],
            "broken_ago": None, "volume_vs_20": _r(float(d.volume[-5:].mean() / avg20)) if avg20 else None}


def volume(d: Daily) -> dict:
    v, c = d.volume, d.close
    if len(v) < 40 or not v[-40:].sum():
        return {"rvol": None}
    avg20 = v[-21:-1].mean()
    prev = c[-21:-1]
    up = v[-20:][c[-20:] > prev]
    down = v[-20:][c[-20:] < prev]
    return {"rvol": _r(v[-1] / avg20) if avg20 else None, "avg_volume_20": _r(avg20, 0),
            "volume_trend_10_20": _r(v[-10:].mean() / v[-30:-10].mean()) if v[-30:-10].mean() else None,
            "up_down_volume_20": _r(up.mean() / down.mean()) if len(up) >= 3 and len(down) >= 3 and down.mean() else None,
            "last5_vs_50": _r(v[-5:].mean() / v[-55:-5].mean()) if len(v) >= 55 and v[-55:-5].mean() else None}


def pullback(d: Daily, a: np.ndarray) -> dict:
    c = d.close
    if len(c) < 40:
        return {}
    k = int(np.argmax(c[-20:]))
    hi_i = len(c) - 20 + k
    depth = _pct(c[-1], c[hi_i])
    since = len(c) - 1 - hi_i
    before = d.volume[max(0, hi_i - 20):hi_i + 1]
    during = d.volume[hi_i + 1:]
    return {"swing_high_close": _r(c[hi_i]), "pullback_sessions": since, "pullback_pct": _r(depth),
            "pullback_atrs": _r((c[hi_i] - c[-1]) / a[-1]) if np.isfinite(a[-1]) and a[-1] else None,
            "pullback_volume_ratio": _r(during.mean() / before.mean()) if len(during) and before.mean() else None}


def trend_structure(hi: list, lo: list, d: Daily) -> dict:
    last_c = d.close[-1]
    span = d.high[-1] - d.low[-1]
    out = {"higher_highs": bool(len(hi) >= 2 and hi[-1][1] > hi[-2][1]), "higher_lows": bool(len(lo) >= 2 and lo[-1][1] > lo[-2][1]),
           "close_location": _r((last_c - d.low[-1]) / span) if span else None,
           "last_swing_low": _r(lo[-1][1]) if lo else None, "last_swing_low_date": d.dates[lo[-1][0]] if lo else None,
           "last_swing_high": _r(hi[-1][1]) if hi else None, "last_swing_high_date": d.dates[hi[-1][0]] if hi else None}
    prev_hi = [h for i, h in hi if i < len(d) - 1]
    out["above_last_swing_high"] = bool(prev_hi and last_c > prev_hi[-1])
    return out


def breaks(d: Daily, hi: list[tuple[int, float]]) -> dict:
    """Fresh breaks in the last 10 sessions, each the first close above its level (the session before closed at or
    below it) and still above it now: the 20-session range high, and the last swing high confirmed by then."""
    n, out = len(d), {"range_break_ago": None, "swing_break_ago": None}

    def vol(i):
        base = d.volume[max(0, i - 20):i]
        return _r(d.volume[i] / base.mean()) if len(base) and base.mean() else None
    for k in range(min(10, n - 22)):
        i = n - 1 - k
        lvl, prev = d.high[i - 20:i].max(), d.high[i - 21:i - 1].max()
        if d.close[i] > lvl and d.close[i - 1] <= prev and d.close[-1] > lvl:
            out.update(range_break_ago=k, range_level=_r(lvl), range_break_volume=vol(i))
            break
    for k in range(min(10, n - 2)):
        i = n - 1 - k
        known = [h for j, h in hi if j <= i - 1 - PIVOT]
        if known and d.close[i] > known[-1] >= d.close[i - 1] and d.close[-1] > known[-1]:
            out.update(swing_break_ago=k, swing_level=_r(known[-1]), swing_break_volume=vol(i))
            break
    return out


def reward_risk(d: Daily, lo: list, res: dict | None, hw: dict) -> dict:
    """Structural reference levels. Invalidation: a close back below a zone broken in the last few weeks (it should now
    hold as support), else the latest swing low below the close. Target: the next resistance above (the horizontal zone
    just overhead, else the 52-week high). Nothing overhead means no target, so no ratio: none is invented."""
    close = float(d.close[-1])
    stop, stop_basis = None, None
    if res and res.get("state") in ("developing", "confirmed", "retest") and res.get("top") and res["top"] < close:
        stop, stop_basis = float(res["top"]) * 0.99, "back below the broken resistance zone"
    else:
        stops = [x for _, x in lo if x < close]
        if stops:
            stop, stop_basis = stops[-1], "the latest swing low"
    target, basis = None, None
    if res and res.get("state") in ("approaching", "below") and res.get("top") and res["top"] > close * 1.01:
        target, basis = float(res["top"]), "horizontal resistance"
    elif hw.get("high_52w") and hw["high_52w"] > close * 1.01:
        target, basis = float(hw["high_52w"]), "52-week high"
    risk = (close - stop) / close * 100 if stop else None
    reward = (target / close - 1) * 100 if target else None
    return {"entry_ref": _r(close), "invalidation_ref": _r(stop), "invalidation_basis": stop_basis, "target_ref": _r(target), "target_basis": basis,
            "risk_pct": _r(risk), "reward_pct": _r(reward), "ratio": _r(reward / risk) if reward is not None and risk else None}


def read(d: Daily, bench: dict[str, dict[str, float]]) -> dict | None:
    """Every reading for the last completed session, or None with too little history (fewer than 60 sessions)."""
    if len(d) < 60:
        return None
    a = atr(d)
    hi, lo = pivots(d)
    hw = highs(d)
    res = resistance(d, hi, a)
    return {"as_of": d.dates[-1], "close": _r(d.close[-1]), "sessions": len(d), **averages(d), **volatility(d, a), **hw, **returns(d, bench),
            **volume(d), **pullback(d, a), **trend_structure(hi, lo, d), **breaks(d, hi), "resistance": res, "rr": reward_risk(d, lo, res, hw)}
