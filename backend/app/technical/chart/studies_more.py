"""W5: the rest of the built-in indicator list (docs/specs/tradingview/WORKSPACE_PLAN_W1_W13.md, W5).

Same contract as studies.py: each function takes Bars and its inputs and returns named `lines` and `histogram`
arrays (one value per candle, NaN where there is none), and may also return
  segments: [{t0, p0, t1, p1, text?, dash?}]   straight pieces (zig-zag, auto trendlines, pivot levels, gaps)
  markers:  [{t, p, text, pos: "above"|"below", dir: "up"|"down"|""}]
  table:    [[label, value], ...]            a few figures for the legend (performance, ratings counts)
Formulas follow TradingView's published definitions unless a note says otherwise; where the app's screeners already
compute something (pivots, resistance zones, trendlines) their code is called. Nothing is stored. Indicators that
need another series (correlation, relative strength, breadth) read it from the database through `bars.ctx`.
"""
from __future__ import annotations

import math
from datetime import datetime, timezone

import numpy as np

from app.prices import breaks
from app.technical.chart.studies import (NaN, Bars, Study, _adx, _bollinger, atr_series, ema, rma, rolling, sma, source,
                                         true_range, wma)


# ── helpers ─────────────────────────────────────────────────────────────────────────────────────────────────────────
def _src(b: Bars, p: dict) -> np.ndarray:
    return source(b, p.get("source", "close"))


def _div(a, b):
    b = np.asarray(b, dtype=float)
    return np.asarray(a, dtype=float) / np.where(b == 0, NaN, b)


def _shift(x: np.ndarray, k: int) -> np.ndarray:
    """x[i - k] at i (k > 0: the value from k candles ago)."""
    out = np.full(len(x), NaN)
    if k <= 0:
        return x.copy() if k == 0 else out
    if k < len(x):
        out[k:] = x[:-k]
    return out


def _change(x: np.ndarray, k: int = 1) -> np.ndarray:
    return x - _shift(x, k)


def _sum(x: np.ndarray, n: int) -> np.ndarray:
    return rolling(x, n, np.sum)


def _hh(x, n):
    return rolling(x, n, np.max)


def _ll(x, n):
    return rolling(x, n, np.min)


def _stdev(x, n):
    return rolling(x, n, lambda w: float(np.std(w)))


def _linreg(x: np.ndarray, n: int, offset: int = 0) -> np.ndarray:
    """TradingView's linreg: the least-squares line over the last n values, read `offset` bars back from the end."""
    out = np.full(len(x), NaN)
    xs = np.arange(n, dtype=float)
    mx, sx = xs.mean(), ((xs - xs.mean()) ** 2).sum()
    for i in range(n - 1, len(x)):
        w = x[i - n + 1:i + 1]
        if np.isnan(w).any():
            continue
        slope = ((xs - mx) * (w - w.mean())).sum() / sx
        out[i] = w.mean() + slope * (n - 1 - offset - mx)
    return out


def _corr(a: np.ndarray, b: np.ndarray, n: int) -> np.ndarray:
    out = np.full(len(a), NaN)
    for i in range(n - 1, len(a)):
        x, y = a[i - n + 1:i + 1], b[i - n + 1:i + 1]
        if np.isnan(x).any() or np.isnan(y).any() or x.std() == 0 or y.std() == 0:
            continue
        out[i] = float(np.corrcoef(x, y)[0, 1])
    return out


def _rsi_of(x: np.ndarray, n: int) -> np.ndarray:
    d = _change(x)
    up, dn = rma(np.nan_to_num(np.where(d > 0, d, 0.0)), n), rma(np.nan_to_num(np.where(d < 0, -d, 0.0)), n)
    return np.where(dn == 0, 100.0, 100 - 100 / (1 + _div(up, dn)))


def _stoch_k(b: Bars, n: int) -> np.ndarray:
    hh, ll = _hh(b.h, n), _ll(b.l, n)
    return 100 * _div(b.c - ll, hh - ll)


def _day(t: float) -> str:
    return datetime.fromtimestamp(float(t), tz=timezone.utc).strftime("%Y-%m-%d")


def _period_key(t: float, period: str) -> str:
    d = datetime.fromtimestamp(float(t), tz=timezone.utc)
    if period == "D":
        return d.strftime("%Y-%m-%d")
    if period == "W":
        y, w, _ = d.isocalendar()
        return f"{y}-W{w:02d}"
    if period == "M":
        return d.strftime("%Y-%m")
    if period == "Q":
        return f"{d.year}-Q{(d.month - 1) // 3 + 1}"
    return str(d.year)


def _auto_period(b: Bars, choice: str) -> str:
    """Pivot / TWAP period: 'auto' = the day for intraday candles, the month for daily, the year for weekly and up."""
    if choice != "auto":
        return choice
    if b.intraday:
        return "D"
    step = float(np.median(np.diff(b.t[-30:]))) if len(b.t) > 2 else 86400
    return "M" if step < 3 * 86400 else "Y"


def _groups(b: Bars, period: str) -> list[list[int]]:
    out: dict[str, list[int]] = {}
    for i, t in enumerate(b.t):
        out.setdefault(_period_key(t, period), []).append(i)
    return [out[k] for k in sorted(out)]


def _pivots_hl(b: Bars, left: int, right: int) -> tuple[list[tuple[int, float]], list[tuple[int, float]]]:
    """Swing highs and lows: the extreme of `left` candles before and `right` after (known `right` candles later)."""
    hi, lo = [], []
    for i in range(left, len(b.c) - right):
        if b.h[i] >= b.h[i - left:i].max() and b.h[i] > b.h[i + 1:i + right + 1].max():
            hi.append((i, float(b.h[i])))
        if b.l[i] <= b.l[i - left:i].min() and b.l[i] < b.l[i + 1:i + right + 1].min():
            lo.append((i, float(b.l[i])))
    return hi, lo


def _zigzag(b: Bars, dev_pct: float, depth: int) -> list[tuple[int, float, str]]:
    """Pivots at least `depth` candles apart and `dev_pct` % from the previous pivot; the last leg moves with price."""
    piv: list[tuple[int, float, str]] = []
    hi, lo = _pivots_hl(b, depth // 2 or 1, depth // 2 or 1)
    cand = sorted([(i, p, "H") for i, p in hi] + [(i, p, "L") for i, p in lo])
    for i, p, k in cand:
        if not piv:
            piv.append((i, p, k)); continue
        j, q, kk = piv[-1]
        if k == kk:
            if (k == "H" and p > q) or (k == "L" and p < q):
                piv[-1] = (i, p, k)
            continue
        if abs(p / q - 1) * 100 >= dev_pct and i - j >= 1:
            piv.append((i, p, k))
    if piv and len(b.c):                       # the open leg to the latest extreme
        j, q, k = piv[-1]
        tail = range(j + 1, len(b.c))
        if tail:
            if k == "H":
                m = min(tail, key=lambda x: b.l[x])
                if abs(b.l[m] / q - 1) * 100 >= dev_pct:
                    piv.append((m, float(b.l[m]), "L"))
            else:
                m = max(tail, key=lambda x: b.h[x])
                if abs(b.h[m] / q - 1) * 100 >= dev_pct:
                    piv.append((m, float(b.h[m]), "H"))
    return piv


def _seg(b: Bars, i: int, p0: float, j: int, p1: float, **kw) -> dict:
    return {"t0": int(b.t[i]), "p0": round(float(p0), 4), "t1": int(b.t[j]), "p1": round(float(p1), 4), **kw}


def _ema_gaps(x: np.ndarray, n: int) -> np.ndarray:
    """EMA that starts at the first known value and treats a later unknown value (a partial NSE bar's volume, a
    warm-up hole) as 0 instead of letting it blank the rest of the line."""
    x = np.asarray(x, dtype=float).copy()
    f = np.where(~np.isnan(x))[0]
    if len(f):
        tail = x[f[0]:]
        tail[np.isnan(tail)] = 0.0
        x[f[0]:] = tail
    return ema(x, n)


def _cross(a: np.ndarray, c: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    pa, pc = _shift(a, 1), _shift(c, 1)
    return (a > c) & (pa <= pc), (a < c) & (pa >= pc)


# ── moving averages ─────────────────────────────────────────────────────────────────────────────────────────────────
def _alma(b, p):
    x, n, off, sig = _src(b, p), int(p["length"]), float(p["offset"]), float(p["sigma"])
    m, s = off * (n - 1), n / sig
    w = np.exp(-((np.arange(n) - m) ** 2) / (2 * s * s))
    out = np.full(len(x), NaN)
    for i in range(n - 1, len(x)):
        out[i] = float(np.dot(x[i - n + 1:i + 1], w) / w.sum())
    return {"lines": {"alma": out}}


def _hma(b, p):
    x, n = _src(b, p), int(p["length"])
    return {"lines": {"hma": wma(2 * wma(x, n // 2) - wma(x, n), int(math.sqrt(n)))}}


def _dema(b, p):
    e = ema(_src(b, p), int(p["length"]))
    return {"lines": {"dema": 2 * e - ema(e, int(p["length"]))}}


def _tema(b, p):
    n = int(p["length"])
    e1 = ema(_src(b, p), n); e2 = ema(e1, n); e3 = ema(e2, n)
    return {"lines": {"tema": 3 * e1 - 3 * e2 + e3}}


def _smma(b, p):
    return {"lines": {"smma": rma(_src(b, p), int(p["length"]))}}


def _vwma(b, p):
    n, x, v = int(p["length"]), _src(b, p), b.v
    return {"lines": {"vwma": _div(_sum(x * v, n), _sum(v, n))}}


def _lsma(b, p):
    return {"lines": {"lsma": _linreg(_src(b, p), int(p["length"]), int(p["offset"]))}}


def _mcginley(b, p):
    x, n = _src(b, p), int(p["length"])
    e = ema(x, n)
    out = np.full(len(x), NaN)
    for i in range(len(x)):
        prev = out[i - 1] if i else NaN
        out[i] = e[i] if math.isnan(prev) else prev + (x[i] - prev) / (n * (x[i] / prev) ** 4)
    return {"lines": {"mcginley": out}}


def _ma_ribbon(b, p):
    x = _src(b, p)
    return {"lines": {f"ema{n}": ema(x, n) for n in (int(p["ma1"]), int(p["ma2"]), int(p["ma3"]), int(p["ma4"]))}}


def _ema_cross(b, p):
    f, s = ema(b.c, int(p["fast"])), ema(b.c, int(p["slow"]))
    up, dn = _cross(f, s)
    marks = [{"t": int(b.t[i]), "p": float(b.l[i]), "text": "×", "pos": "below", "dir": "up"} for i in np.where(up)[0]] + \
            [{"t": int(b.t[i]), "p": float(b.h[i]), "text": "×", "pos": "above", "dir": "down"} for i in np.where(dn)[0]]
    return {"lines": {"fast": f, "slow": s}, "markers": marks}


def _envelope(b, p):
    n, pct = int(p["length"]), float(p["percent"]) / 100
    basis = ema(_src(b, p), n) if p.get("exponential") in (1, "1", True, "true") else sma(_src(b, p), n)
    return {"lines": {"upper": basis * (1 + pct), "basis": basis, "lower": basis * (1 - pct)}}


def _median(b, p):
    med = rolling(_src(b, p), int(p["length"]), np.median)
    a = atr_series(b, int(p["atr_length"]), "rma") * float(p["mult"])
    return {"lines": {"median": med, "median_ema": ema(med, int(p["length"])), "upper": med + a, "lower": med - a}}


def _mtp(b, p):
    """Multi-time-period: each higher period's high, low and open drawn across that period."""
    per = p.get("period", "auto")
    if per == "auto":                       # the next period up from the candles
        step = float(np.median(np.diff(b.t[-30:]))) if len(b.t) > 2 else 86400
        per = "D" if b.intraday else "W" if step < 3 * 86400 else "M" if step < 20 * 86400 else "Y"
    segs = []
    for g in _groups(b, per):
        i, j = g[0], g[-1]
        hi, lo, op, cl = float(b.h[g].max()), float(b.l[g].min()), float(b.o[i]), float(b.c[j])
        segs += [_seg(b, i, hi, j, hi), _seg(b, i, lo, j, lo), _seg(b, i, lo, i, hi), _seg(b, j, lo, j, hi),
                 _seg(b, i, op, j, cl, dash=True)]
    return {"segments": segs[-400:]}


# ── trend ───────────────────────────────────────────────────────────────────────────────────────────────────────────
def _since_extreme(x: np.ndarray, n: int, highest: bool) -> np.ndarray:
    out = np.full(len(x), NaN)
    for i in range(n, len(x)):
        w = x[i - n:i + 1]
        k = int(np.argmax(w[::-1]) if highest else np.argmin(w[::-1]))   # most recent extreme, as TradingView
        out[i] = k
    return out


def _aroon(b, p):
    n = int(p["length"])
    up = 100 * (n - _since_extreme(b.h, n, True)) / n
    dn = 100 * (n - _since_extreme(b.l, n, False)) / n
    return {"lines": {"up": up, "down": dn}}


def _aroon_osc(b, p):
    a = _aroon(b, p)["lines"]
    return {"lines": {"oscillator": a["up"] - a["down"]}}


def _vortex(b, p):
    n = int(p["length"])
    vmp, vmm = np.abs(b.h - _shift(b.l, 1)), np.abs(b.l - _shift(b.h, 1))
    tr = _sum(true_range(b), n)
    return {"lines": {"vi_plus": _div(_sum(vmp, n), tr), "vi_minus": _div(_sum(vmm, n), tr)}}


def _alligator(b, p):
    hl2 = (b.h + b.l) / 2
    return {"lines": {"jaw": _shift(rma(hl2, int(p["jaw"])), int(p["jaw_offset"])), "teeth": _shift(rma(hl2, int(p["teeth"])), int(p["teeth_offset"])),
                      "lips": _shift(rma(hl2, int(p["lips"])), int(p["lips_offset"]))}}


def _chande_kroll(b, p):
    pp, x, q = int(p["atr_length"]), float(p["mult"]), int(p["stop_length"])
    a = atr_series(b, pp, "rma")
    first_high, first_low = _hh(b.h, pp) - x * a, _ll(b.l, pp) + x * a
    return {"lines": {"stop_short": _hh(first_high, q), "stop_long": _ll(first_low, q)}}


def _vstop(b, p):
    n, mult = int(p["length"]), float(p["mult"])
    a = atr_series(b, n, "rma") * mult
    out = np.full(len(b.c), NaN)
    up, mx, mn, stop = True, NaN, NaN, NaN
    for i in range(len(b.c)):
        if math.isnan(a[i]):
            continue
        c = b.c[i]
        if math.isnan(mx):
            mx = mn = c
            stop = c - a[i]
        mx, mn = max(mx, c), min(mn, c)
        stop = max(stop, mx - a[i]) if up else min(stop, mn + a[i])
        if (up and c < stop) or (not up and c > stop):
            up = not up
            mx = mn = c
            stop = c - a[i] if up else c + a[i]
        out[i] = stop
    return {"lines": {"vstop": out}}


def _trend_strength(b, p):
    n = int(p["length"])
    return {"lines": {"tsi": _corr(b.c, np.arange(len(b.c), dtype=float), n)}}


def _zigzag_study(b, p):
    piv = _zigzag(b, float(p["deviation"]), int(p["depth"]))
    segs = [_seg(b, i, pi, j, pj) for (i, pi, _), (j, pj, _) in zip(piv, piv[1:])]
    marks = [{"t": int(b.t[i]), "p": pv, "text": f"{pv:,.2f}", "pos": "above" if k == "H" else "below", "dir": ""} for i, pv, k in piv[-30:]]
    return {"segments": segs, "markers": marks}


def _linreg_channel(b, p):
    n, dev = min(int(p["length"]), len(b.c)), float(p["deviations"])
    if n < 3:
        return {}
    y = b.c[-n:]
    xs = np.arange(n, dtype=float)
    slope, icpt = np.polyfit(xs, y, 1)
    sd = float(np.sqrt(((y - (icpt + slope * xs)) ** 2).mean()))
    i0, i1 = len(b.c) - n, len(b.c) - 1
    a, z = icpt, icpt + slope * (n - 1)
    return {"segments": [_seg(b, i0, a, i1, z), _seg(b, i0, a + dev * sd, i1, z + dev * sd, dash=True), _seg(b, i0, a - dev * sd, i1, z - dev * sd, dash=True)],
            "table": [["Pearson's r", f"{np.corrcoef(xs, y)[0, 1]:.3f}"]]}


def _chop_zone(b, p):
    """TradingView's Chop Zone: the angle of EMA(34) of hlc3 against its 30-bar range, as a coloured histogram."""
    hlc3 = (b.h + b.l + b.c) / 3
    hh, ll = _hh(b.h, 30), _ll(b.l, 30)
    span = 25 / _div(hh - ll, 1) * ll
    e = ema(b.c, 34)
    y2 = _div(_shift(e, 1) - e, hlc3) * span
    angle = np.degrees(np.arctan(y2))     # TradingView: positive = falling
    return {"histogram": {"angle": -np.round(angle, 4)}}


def _choppiness(b, p):
    n = int(p["length"])
    return {"lines": {"ci": 100 * np.log10(_div(_sum(true_range(b), n), _hh(b.h, n) - _ll(b.l, n))) / math.log10(n)}}


def _fractals(b, p):
    n = int(p["periods"])
    hi, lo = _pivots_hl(b, n, n)
    return {"markers": [{"t": int(b.t[i]), "p": v, "text": "▲", "pos": "above", "dir": "down"} for i, v in hi] +
                       [{"t": int(b.t[i]), "p": v, "text": "▼", "pos": "below", "dir": "up"} for i, v in lo]}


def _pivots_high_low(b, p):
    hi, lo = _pivots_hl(b, int(p["left"]), int(p["right"]))
    return {"markers": [{"t": int(b.t[i]), "p": v, "text": f"{v:,.2f}", "pos": "above", "dir": ""} for i, v in hi[-40:]] +
                       [{"t": int(b.t[i]), "p": v, "text": f"{v:,.2f}", "pos": "below", "dir": ""} for i, v in lo[-40:]]}


# ── pivot points standard ───────────────────────────────────────────────────────────────────────────────────────────
def pivot_levels(kind: str, h: float, l: float, c: float, o: float) -> dict[str, float]:
    """One period's levels from the previous period's high, low, close (and this period's open for Woodie and DM)."""
    r = h - l
    if kind == "fibonacci":
        pp = (h + l + c) / 3
        return {"P": pp, "R1": pp + 0.382 * r, "S1": pp - 0.382 * r, "R2": pp + 0.618 * r, "S2": pp - 0.618 * r, "R3": pp + r, "S3": pp - r}
    if kind == "woodie":
        pp = (h + l + 2 * o) / 4
        return {"P": pp, "R1": 2 * pp - l, "S1": 2 * pp - h, "R2": pp + r, "S2": pp - r, "R3": h + 2 * (pp - l), "S3": l - 2 * (h - pp)}
    if kind == "classic":
        pp = (h + l + c) / 3
        return {"P": pp, "R1": 2 * pp - l, "S1": 2 * pp - h, "R2": pp + r, "S2": pp - r, "R3": pp + 2 * r, "S3": pp - 2 * r}
    if kind == "dm":
        x = h + 2 * l + c if c < o else 2 * h + l + c if c > o else h + l + 2 * c
        return {"P": x / 4, "R1": x / 2 - l, "S1": x / 2 - h}
    if kind == "camarilla":
        return {"P": (h + l + c) / 3, "R1": c + r * 1.1 / 12, "S1": c - r * 1.1 / 12, "R2": c + r * 1.1 / 6, "S2": c - r * 1.1 / 6,
                "R3": c + r * 1.1 / 4, "S3": c - r * 1.1 / 4, "R4": c + r * 1.1 / 2, "S4": c - r * 1.1 / 2}
    pp = (h + l + c) / 3                    # traditional
    return {"P": pp, "R1": 2 * pp - l, "S1": 2 * pp - h, "R2": pp + r, "S2": pp - r, "R3": h + 2 * (pp - l), "S3": l - 2 * (h - pp)}


def _pivot_segments(b: Bars, kind: str, period: str, back: int = 12) -> list[dict]:
    gs = _groups(b, period)
    segs = []
    for prev, cur in list(zip(gs, gs[1:]))[-back:]:
        lv = pivot_levels(kind, float(b.h[prev].max()), float(b.l[prev].min()), float(b.c[prev[-1]]), float(b.o[cur[0]]))
        for name, v in lv.items():
            segs.append(_seg(b, cur[0], v, cur[-1], v, text=f"{name} {v:,.2f}"))
    return segs


def _pivots_standard(b, p):
    return {"segments": _pivot_segments(b, p["type"], _auto_period(b, p["period"]), int(p["back"]))}


# ── automatic drawings ──────────────────────────────────────────────────────────────────────────────────────────────
def _auto_trendlines(b, p):
    """Resistance lines from the Trendline Pressure engine (its daily or weekly settings), support lines through the
    last two rising swing lows. Lines run to where they ended, or to the last candle."""
    from app.technical.trendlines import engine as tl
    from app.technical.trendlines.settings import TIMEFRAMES
    n = len(b.c)
    segs = []
    if n >= 60 and not b.intraday:
        step = float(np.median(np.diff(b.t[-30:])))
        cfg = TIMEFRAMES["1W" if step > 3 * 86400 else "1D"]
        tb = tl.Bars([_day(t) for t in b.t], b.o, b.h, b.l, b.c, np.nan_to_num(b.v))
        try:
            st = tl.structure(tb, cfg)
            for v in st["versions"][-int(p["lines"]):]:
                ln = v["line"]
                end = min(n - 1, v["to"] if v["to"] is not None else n - 1)
                segs.append(_seg(b, ln["a"], ln["pa"], end, tl.line_value(ln, end), text=f"Line {v['number']}"))
        except Exception:  # noqa: BLE001 — too little history for the engine
            pass
    _, lo = _pivots_hl(b, 5, 5)
    rising = [(a, c) for a, c in zip(lo, lo[1:]) if c[1] > a[1]]
    for (i, pi), (j, pj) in rising[-int(p["lines"]):]:
        slope = (pj - pi) / (j - i)
        segs.append(_seg(b, i, pi, n - 1, pi + slope * (n - 1 - i), dash=True, text="support"))
    return {"segments": segs}


def _last_swing(b: Bars, p: dict, k: int):
    piv = _zigzag(b, float(p["deviation"]), int(p["depth"]))
    return piv[-k:] if len(piv) >= k else None


_FIB = [0, 0.236, 0.382, 0.5, 0.618, 0.786, 1]


def _auto_fib_ret(b, p):
    sw = _last_swing(b, p, 2)
    if not sw:
        return {}
    (i, a, _), (j, z, _) = sw
    n = len(b.c) - 1
    return {"segments": [_seg(b, i, z + (a - z) * f, n, z + (a - z) * f, text=f"{f} ({z + (a - z) * f:,.2f})") for f in _FIB]}


def _auto_fib_ext(b, p):
    sw = _last_swing(b, p, 3)
    if not sw:
        return {}
    (i, a, _), (j, z, _), (k, c, _) = sw
    n = len(b.c) - 1
    return {"segments": [_seg(b, k, c + (z - a) * f, n, c + (z - a) * f, text=f"{f} ({c + (z - a) * f:,.2f})") for f in (0, 0.618, 1, 1.272, 1.618, 2, 2.618)]}


def _auto_pitchfork(b, p):
    sw = _last_swing(b, p, 3)
    if not sw:
        return {}
    (i, a, _), (j, z, _), (k, c, _) = sw
    n = len(b.c) - 1
    mid_i, mid_p = (j + k) / 2, (z + c) / 2
    slope = (mid_p - a) / (mid_i - i) if mid_i != i else 0.0
    end = lambda i0, p0: _seg(b, i0, p0, n, p0 + slope * (n - i0))
    return {"segments": [end(i, a), end(j, z), end(k, c), _seg(b, j, z, k, c, dash=True)]}


def _auto_key_levels(b, p):
    """Horizontal zones where two or more swing highs (or lows) sit within 1.5 % of each other: the Opportunities
    screen's resistance-zone rule, applied to lows too."""
    from app.technical.opportunities.structure import PIVOT, ZONE_TOL
    hi, lo = _pivots_hl(b, PIVOT, PIVOT)
    n = len(b.c)
    segs = []
    for pts, name in ((hi, "resistance"), (lo, "support")):
        recent = [(i, v) for i, v in pts if i >= n - int(p["lookback"])]
        used: set[int] = set()
        for i, v in sorted(recent, key=lambda x: -x[1] if name == "resistance" else x[1]):
            if i in used:
                continue
            members = [(j, x) for j, x in recent if j not in used and abs(x / v - 1) * 100 <= ZONE_TOL]
            if len(members) < 2:
                continue
            used |= {j for j, _ in members}
            lvl = float(np.median([x for _, x in members]))
            segs.append(_seg(b, min(j for j, _ in members), lvl, n - 1, lvl, text=f"{name} {lvl:,.2f} · {len(members)} touches"))
    return {"segments": segs}


# ── momentum and oscillators ────────────────────────────────────────────────────────────────────────────────────────
def _momentum(b, p):
    return {"lines": {"mom": _change(_src(b, p), int(p["length"]))}}


def _ao(b, p):
    hl2 = (b.h + b.l) / 2
    return {"histogram": {"ao": sma(hl2, 5) - sma(hl2, 34)}}


def _ewo(b, p):
    """The Elliott Wave Oscillator, from the Elliott engine so the chart and the screener read the same numbers."""
    from app.technical.elliott.momentum import ewo
    return {"histogram": {"ewo": ewo(b.h, b.l, int(p["fast"]), int(p["slow"]))}}


def _uo(b, p):
    bp = b.c - np.minimum(b.l, _shift(b.c, 1))
    tr = np.maximum(b.h, _shift(b.c, 1)) - np.minimum(b.l, _shift(b.c, 1))
    avg = lambda n: _div(_sum(bp, n), _sum(tr, n))
    f, m, s = int(p["fast"]), int(p["middle"]), int(p["slow"])
    return {"lines": {"uo": 100 * (4 * avg(f) + 2 * avg(m) + avg(s)) / 7}}


def _tsi_of(x: np.ndarray, long: int, short: int) -> np.ndarray:
    pc = _change(x)
    return 100 * _div(ema(ema(pc, long), short), ema(ema(np.abs(pc), long), short))


def _tsi(b, p):
    t = _tsi_of(b.c, int(p["long"]), int(p["short"]))
    return {"lines": {"tsi": t, "signal": ema(t, int(p["signal"]))}}


def _trix(b, p):
    n = int(p["length"])
    e = ema(ema(ema(np.log(b.c), n), n), n)
    return {"lines": {"trix": 10000 * _change(e)}}


def _kst(b, p):
    roc = lambda n: 100 * _div(_change(b.c, n), _shift(b.c, n))
    k = sma(roc(10), 10) + 2 * sma(roc(15), 10) + 3 * sma(roc(20), 10) + 4 * sma(roc(30), 15)
    return {"lines": {"kst": k, "signal": sma(k, int(p["signal"]))}}


def _coppock(b, p):
    roc = lambda n: 100 * _div(_change(b.c, n), _shift(b.c, n))
    return {"lines": {"coppock": wma(roc(int(p["long_roc"])) + roc(int(p["short_roc"])), int(p["wma_length"]))}}


def _dpo(b, p):
    n = int(p["length"])
    return {"lines": {"dpo": b.c - _shift(sma(b.c, n), n // 2 + 1)}}


def _ppo(b, p):
    f = (ema if p.get("exponential") in (1, "1", True, "true") else sma)
    fast, slow = f(_src(b, p), int(p["fast"])), f(_src(b, p), int(p["slow"]))
    return {"lines": {"po": 100 * _div(fast - slow, slow)}}


def _cmo(b, p):
    n = int(p["length"])
    d = _change(_src(b, p))
    su, sd = _sum(np.where(d > 0, d, 0.0), n), _sum(np.where(d < 0, -d, 0.0), n)
    return {"lines": {"cmo": 100 * _div(su - sd, su + sd)}}


def _percentrank(x: np.ndarray, n: int) -> np.ndarray:
    out = np.full(len(x), NaN)
    for i in range(n, len(x)):
        w = x[i - n:i]
        if np.isnan(w).any() or math.isnan(x[i]):
            continue
        out[i] = 100 * (w < x[i]).sum() / n
    return out


def _connors(b, p):
    streak = np.zeros(len(b.c))
    for i in range(1, len(b.c)):
        if b.c[i] > b.c[i - 1]:
            streak[i] = streak[i - 1] + 1 if streak[i - 1] > 0 else 1
        elif b.c[i] < b.c[i - 1]:
            streak[i] = streak[i - 1] - 1 if streak[i - 1] < 0 else -1
    roc1 = 100 * _div(_change(b.c), _shift(b.c, 1))
    return {"lines": {"crsi": (_rsi_of(b.c, int(p["rsi_length"])) + _rsi_of(streak, int(p["updown_length"])) + _percentrank(roc1, int(p["roc_length"]))) / 3}}


def _fisher(b, p):
    n = int(p["length"])
    hl2 = (b.h + b.l) / 2
    hh, ll = _hh(hl2, n), _ll(hl2, n)
    val = np.zeros(len(hl2)); fish = np.full(len(hl2), NaN)
    for i in range(len(hl2)):
        if math.isnan(hh[i]):
            continue
        rng = hh[i] - ll[i]
        v = 0.66 * ((hl2[i] - ll[i]) / rng - 0.5 if rng else 0) + 0.67 * (val[i - 1] if i else 0)
        v = max(min(v, 0.999), -0.999)
        val[i] = v
        prev = fish[i - 1] if i and not math.isnan(fish[i - 1]) else 0
        fish[i] = 0.5 * math.log((1 + v) / (1 - v)) + 0.5 * prev
    return {"lines": {"fisher": fish, "trigger": _shift(fish, 1)}}


def _rvgi(b, p):
    n = int(p["length"])
    co, hl = b.c - b.o, b.h - b.l
    num = (co + 2 * _shift(co, 1) + 2 * _shift(co, 2) + _shift(co, 3)) / 6
    den = (hl + 2 * _shift(hl, 1) + 2 * _shift(hl, 2) + _shift(hl, 3)) / 6
    rv = _div(_sum(num, n), _sum(den, n))
    return {"lines": {"rvgi": rv, "signal": (rv + 2 * _shift(rv, 1) + 2 * _shift(rv, 2) + _shift(rv, 3)) / 6}}


def _rvi(b, p):
    n, m = int(p["stdev_length"]), int(p["length"])
    sd = _stdev(b.c, n)
    d = _change(b.c)
    valid = np.isnan(sd)
    u, dn = ema(np.where(valid, NaN, np.where(d > 0, sd, 0.0)), m), ema(np.where(valid, NaN, np.where(d <= 0, sd, 0.0)), m)
    return {"lines": {"rvi": 100 * _div(u, u + dn)}}


def _smi_ergodic(b, p):
    ind = _tsi_of(b.c, int(p["long"]), int(p["short"]))
    sig = ema(ind, int(p["signal"]))
    return {"lines": {"smi": ind, "signal": sig}, "histogram": {"oscillator": ind - sig}}


def _smi(b, p):
    k, d = int(p["k_length"]), int(p["d_length"])
    hh, ll = _hh(b.h, k), _ll(b.l, k)
    rel = b.c - (hh + ll) / 2
    smi = 200 * _div(ema(ema(rel, d), d), ema(ema(hh - ll, d), d))
    return {"lines": {"smi": smi, "signal": ema(smi, int(p["signal"]))}}


def _cci_of(b: Bars, n: int) -> np.ndarray:
    tp = (b.h + b.l + b.c) / 3
    m = sma(tp, n)
    md = rolling(tp, n, lambda w: float(np.abs(w - w.mean()).mean()))
    return _div(tp - m, 0.015 * md)


def _woodies_cci(b, p):
    return {"histogram": {"cci": _cci_of(b, int(p["cci_length"]))}, "lines": {"turbo": _cci_of(b, int(p["turbo_length"]))}}


def _bop(b, p):
    return {"lines": {"bop": sma(_div(b.c - b.o, b.h - b.l), int(p["length"]))}}


def _bbp(b, p):
    e = ema(b.c, int(p["length"]))
    return {"histogram": {"bbp": (b.h - e) + (b.l - e)}}


def _efi(b, p):
    return {"lines": {"efi": _ema_gaps(_change(b.c) * b.v, int(p["length"]))}}


def _rci_of(x: np.ndarray, n: int) -> np.ndarray:
    """Spearman's rank correlation between time and price over n candles, × 100."""
    out = np.full(len(x), NaN)
    t = np.arange(n, 0, -1, dtype=float)                 # newest first, as TradingView's ta.rci
    for i in range(n - 1, len(x)):
        w = x[i - n + 1:i + 1][::-1]
        if np.isnan(w).any():
            continue
        order = (-w).argsort(kind="stable")
        ranks = np.empty(n); ranks[order] = np.arange(1, n + 1)
        d = ((t[::-1] - ranks) ** 2).sum()
        out[i] = (1 - 6 * d / (n * (n * n - 1))) * 100
    return out


def _rci(b, p):
    return {"lines": {"rci": _rci_of(_src(b, p), int(p["length"]))}}


def _rci_ribbon(b, p):
    x = _src(b, p)
    return {"lines": {f"rci{n}": _rci_of(x, n) for n in (int(p["short"]), int(p["middle"]), int(p["long"]))}}


def _bbtrend(b, p):
    s = _bollinger(b, {"length": int(p["short"]), "mult": float(p["mult"])})["lines"]
    lng = _bollinger(b, {"length": int(p["long"]), "mult": float(p["mult"])})["lines"]
    return {"histogram": {"bbtrend": 100 * _div(np.abs(s["lower"] - lng["lower"]) - np.abs(s["upper"] - lng["upper"]), s["middle"])}}


def _mass(b, p):
    e = ema(b.h - b.l, 9)
    return {"lines": {"mass": _sum(_div(e, ema(e, 9)), int(p["length"]))}}


# ── volatility ──────────────────────────────────────────────────────────────────────────────────────────────────────
def _bb_pctb(b, p):
    l = _bollinger(b, p)["lines"]
    return {"lines": {"pctb": _div(b.c - l["lower"], l["upper"] - l["lower"])}}


def _bb_width(b, p):
    l = _bollinger(b, p)["lines"]
    return {"lines": {"bbw": _div(l["upper"] - l["lower"], l["middle"])}}


def _adr(b, p):
    return {"lines": {"adr": sma(b.h - b.l, int(p["length"]))}}


def _hv(b, p):
    n = int(p["length"])
    step = float(np.median(np.diff(b.t[-30:]))) if len(b.t) > 2 else 86400
    per = 1 if b.intraday or step < 3 * 86400 else 7
    return {"lines": {"hv": 100 * _stdev(np.log(_div(b.c, _shift(b.c, 1))), n) * math.sqrt(365 / per)}}


def _std_error(b, p):
    n = int(p["length"])
    out = np.full(len(b.c), NaN)
    xs = np.arange(n, dtype=float)
    for i in range(n - 1, len(b.c)):
        y = b.c[i - n + 1:i + 1]
        slope, icpt = np.polyfit(xs, y, 1)
        out[i] = math.sqrt(((y - (icpt + slope * xs)) ** 2).sum() / (n - 2)) if n > 2 else NaN
    return out


def _stderr(b, p):
    return {"lines": {"stderr": _std_error(b, p)}}


def _stderr_bands(b, p):
    mid = _linreg(b.c, int(p["length"]))
    se = _std_error(b, p) * float(p["mult"])
    return {"lines": {"upper": mid + se, "middle": mid, "lower": mid - se}}


# ── volume ──────────────────────────────────────────────────────────────────────────────────────────────────────────
def _ad_line(b):
    mfv = _div((b.c - b.l) - (b.h - b.c), b.h - b.l) * b.v
    return np.cumsum(np.nan_to_num(mfv))


def _chaikin_osc(b, p):
    ad = _ad_line(b)
    return {"histogram": {"chaikin": ema(ad, int(p["fast"])) - ema(ad, int(p["slow"]))}}


def _eom(b, p):
    hl2 = (b.h + b.l) / 2
    return {"lines": {"eom": sma(float(p["divisor"]) * _change(hl2) * _div(b.h - b.l, b.v), int(p["length"]))}}


def _klinger(b, p):
    hlc3 = (b.h + b.l + b.c) / 3
    sv = np.where(_change(hlc3) >= 0, b.v, -b.v)
    sv = np.nan_to_num(sv)
    kvo = ema(sv, int(p["fast"])) - ema(sv, int(p["slow"]))
    return {"lines": {"kvo": kvo, "signal": ema(kvo, int(p["signal"]))}}


def _net_volume(b, p):
    return {"histogram": {"net": np.sign(np.nan_to_num(_change(b.c))) * b.v}}


def _pvt(b, p):
    return {"lines": {"pvt": np.cumsum(np.nan_to_num(_div(_change(b.c), _shift(b.c, 1)) * b.v))}}


def _vol_osc(b, p):
    s, l = ema(np.nan_to_num(b.v), int(p["short"])), ema(np.nan_to_num(b.v), int(p["long"]))
    return {"lines": {"vo": 100 * _div(s - l, l)}}


def _twap(b, p):
    per = _auto_period(b, p["anchor"])
    x, out = (b.o + b.h + b.l + b.c) / 4, np.full(len(b.c), NaN)
    for g in _groups(b, per):
        out[g] = np.cumsum(x[g]) / np.arange(1, len(g) + 1)
    return {"lines": {"twap": out}}


def _vap(b, p):
    """Visible average price: the running mean of hlc3 (volume-weighted) from the first candle the chart shows."""
    s = max(0, int(b.first_shown))
    out = np.full(len(b.c), NaN)
    x, v = (b.h + b.l + b.c) / 3, np.nan_to_num(b.v)
    cv = np.cumsum(v[s:])
    out[s:] = np.where(cv > 0, np.cumsum(x[s:] * v[s:]) / np.where(cv == 0, NaN, cv), np.cumsum(x[s:]) / np.arange(1, len(x) - s + 1))
    return {"lines": {"vap": out}}


def _rvat(b, p):
    """Relative volume at time: this session's volume so far ÷ the average, at the same time of day, over the past N
    sessions (intraday only)."""
    n = int(p["length"])
    days = _groups(b, "D")
    cum_by_slot: list[dict[int, float]] = []
    out = np.full(len(b.c), NaN)
    for g in days:
        cum, here = 0.0, {}
        for i in g:
            cum += 0.0 if math.isnan(b.v[i]) else float(b.v[i])
            slot = int(b.t[i] % 86400)
            here[slot] = cum
            past = [d[slot] for d in cum_by_slot[-n:] if slot in d]
            if len(past) >= max(1, n // 2) and np.mean(past) > 0:
                out[i] = cum / float(np.mean(past))
        cum_by_slot.append(here)
    return {"histogram": {"rvat": out}}


def _hilo52(b, p):
    """Highest high and lowest low of the last 52 weeks (by date), drawn on every candle."""
    hi, lo = np.full(len(b.c), NaN), np.full(len(b.c), NaN)
    j = 0
    for i in range(len(b.c)):
        while b.t[i] - b.t[j] > 364 * 86400:
            j += 1
        hi[i], lo[i] = b.h[j:i + 1].max(), b.l[j:i + 1].min()
    return {"lines": {"high_52w": hi, "low_52w": lo}}


# ── breadth (index charts) ──────────────────────────────────────────────────────────────────────────────────────────
def _members_daily(b: Bars):
    """Daily closes and volumes of the index's current members, on the chart's dates (index charts only)."""
    from sqlalchemy import text
    ctx = b.ctx or {}
    db, stock = ctx.get("db"), ctx.get("stock")
    if db is None or stock is None or not getattr(stock, "is_index", False):
        raise ValueError("breadth indicators are for NSE index charts")
    if b.intraday:
        raise ValueError("breadth uses daily closes: open the index on 1D or higher")
    name = str(stock.id).removeprefix("IDX:")
    row = db.execute(text("select id from nifty_indices where lower(index_name) = lower(:n) limit 1"), {"n": name}).first()
    if row is None:
        raise ValueError(f"no member list for {name}")
    rows = db.execute(text("""
        select p.stock_id, p.bar_date, p.close, p.volume from price_bars_daily p
        join index_constituents m on m.stock_id = p.stock_id and m.index_id = :id and m.effective_to is null
        where p.bar_date >= :a order by p.bar_date"""), {"id": row[0], "a": datetime.fromtimestamp(float(b.t[0]), tz=timezone.utc).date()}).all()
    first = breaks.starts(db)
    return [r for r in rows if r.stock_id not in first or r.bar_date >= first[r.stock_id]]


def _breadth_series(b: Bars):
    rows = _members_daily(b)
    by_day: dict[str, dict[str, tuple[float, float]]] = {}
    for sid, d, c, v in rows:
        by_day.setdefault(d.isoformat(), {})[sid] = (float(c), float(v or 0))
    days = sorted(by_day)
    adv, dec, advv, decv = {}, {}, {}, {}
    for a, z in zip(days, days[1:]):
        up = dn = 0; uv = dv = 0.0
        for sid, (c, v) in by_day[z].items():
            if sid in by_day[a]:
                pc = by_day[a][sid][0]
                if c > pc:
                    up += 1; uv += v
                elif c < pc:
                    dn += 1; dv += v
        adv[z], dec[z], advv[z], decv[z] = up, dn, uv, dv
    # each chart candle (daily, weekly or monthly) sums the days inside it
    keys = [_day(t) for t in b.t]
    out = {k: np.zeros(len(b.t)) for k in ("adv", "dec", "advv", "decv")}
    j = 0
    for d in sorted(adv):
        while j + 1 < len(keys) and keys[j + 1] <= d:
            j += 1
        if keys[j] <= d:
            out["adv"][j] += adv[d]; out["dec"][j] += dec[d]; out["advv"][j] += advv[d]; out["decv"][j] += decv[d]
    return out


def _ad_line_breadth(b, p):
    s = _breadth_series(b)
    return {"lines": {"ad_line": np.cumsum(s["adv"] - s["dec"])}}


def _ad_ratio(b, p):
    s = _breadth_series(b)
    return {"lines": {"ad_ratio": _div(s["adv"], s["dec"])}}


def _ad_ratio_bars(b, p):
    s = _breadth_series(b)
    return {"histogram": {"advancers": s["adv"], "decliners": -s["dec"]}}


def _cvi(b, p):
    s = _breadth_series(b)
    return {"lines": {"cvi": np.cumsum(s["advv"] - s["decv"])}}


# ── other ───────────────────────────────────────────────────────────────────────────────────────────────────────────
def _other_closes(b: Bars, symbol: str) -> np.ndarray:
    """Another stock's or index's closes on this chart's candle times (daily and up: by date; intraday: by time)."""
    from app.technical.chart import candles as ch
    from app.technical.chart.sector import resolve
    from app.technical.bollinger.sessions import IST
    ctx = b.ctx or {}
    db, tf = ctx.get("db"), ctx.get("tf")
    if db is None or tf is None:
        raise ValueError("needs the chart's database context")
    other = resolve(db, symbol)
    if other is None:
        raise ValueError(f"{symbol} not found")
    if other.is_index and ch.is_intraday(tf):
        raise ValueError("an index has daily candles only: use 1D or higher")
    got = {ch.epoch(c.start): c.close for c in ch.series(db, other.id, tf, datetime.now(IST))}
    if b.intraday:
        return np.array([got.get(int(t), NaN) for t in b.t], dtype=float)
    by_day = {_day(t): v for t, v in got.items()}
    return np.array([by_day.get(_day(t), NaN) for t in b.t], dtype=float)


def _correlation(b, p):
    o = _other_closes(b, str(p["symbol"]))
    return {"lines": {"corr": _corr(b.c, o, int(p["length"]))}}


def _correlation_log(b, p):
    o = _other_closes(b, str(p["symbol"]))
    return {"lines": {"corr": _corr(np.log(_div(b.c, _shift(b.c, 1))), np.log(_div(o, _shift(o, 1))), int(p["length"]))}}


def _relative_strength(b, p):
    o = _other_closes(b, str(p["symbol"]))
    rs = _div(b.c, o)
    return {"lines": {"rs": rs, "rs_sma": sma(rs, int(p["length"]))}}


def _performance(b, p):
    last_t, last = b.t[-1], b.c[-1]
    out = []
    for name, days in (("1W", 7), ("1M", 30), ("3M", 91), ("6M", 182), ("1Y", 365), ("3Y", 1095), ("5Y", 1826)):
        k = np.searchsorted(b.t, last_t - days * 86400)
        if k < len(b.t) and b.t[k] <= last_t - days * 86400 + 5 * 86400 and k < len(b.c) - 1:
            out.append([name, f"{(last / b.c[k] - 1) * 100:+.2f}%"])
    y0 = np.searchsorted(b.t, datetime(datetime.fromtimestamp(float(last_t), tz=timezone.utc).year, 1, 1, tzinfo=timezone.utc).timestamp())
    if 0 < y0 < len(b.c):
        out.insert(4, ["YTD", f"{(last / b.c[y0 - 1] - 1) * 100:+.2f}%"])
    return {"table": out}


def _seasonality(b, p):
    """Average return per calendar month over the years on the chart, and the share of years it rose."""
    by: dict[tuple[int, int], tuple[float, float]] = {}
    for t, o, c in zip(b.t, b.o, b.c):
        d = datetime.fromtimestamp(float(t), tz=timezone.utc)
        k = (d.year, d.month)
        first = by.get(k, (o, c))[0]
        by[k] = (first, c)
    months: dict[int, list[float]] = {}
    keys = sorted(by)
    for prev, cur in zip(keys, keys[1:]):
        months.setdefault(cur[1], []).append(by[cur][1] / by[prev][1] - 1)
    names = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
    return {"table": [[names[m - 1], f"{np.mean(v) * 100:+.2f}% · up {sum(x > 0 for x in v)}/{len(v)}"] for m, v in sorted(months.items())]}


def _gaps(b, p):
    """Gaps between one candle's range and the next, drawn until a later candle fills them."""
    segs, n, min_pct = [], len(b.c), float(p["min_pct"])
    for i in range(1, n):
        up, dn = b.l[i] > b.h[i - 1], b.h[i] < b.l[i - 1]
        if not (up or dn):
            continue
        top, bot = (b.l[i], b.h[i - 1]) if up else (b.l[i - 1], b.h[i])
        if (top - bot) / bot * 100 < min_pct:
            continue
        end = n - 1
        for j in range(i + 1, n):
            if (up and b.l[j] <= bot) or (dn and b.h[j] >= top):
                end = j; break
        if end == n - 1 or p.get("show_filled") in (1, "1", True, "true"):
            segs += [_seg(b, i, top, end, top, text="gap" if up else ""), _seg(b, i, bot, end, bot)]
    return {"segments": segs[-200:]}


_SYNODIC = 29.530588853
_NEW_MOON_2000 = datetime(2000, 1, 6, 18, 14, tzinfo=timezone.utc).timestamp()


def _moon(b, p):
    marks = []
    if not len(b.t):
        return {}
    t0, t1 = float(b.t[0]), float(b.t[-1]) + 40 * 86400
    k = math.floor((t0 - _NEW_MOON_2000) / (_SYNODIC * 86400))
    while True:
        new = _NEW_MOON_2000 + k * _SYNODIC * 86400
        full = new + _SYNODIC * 86400 / 2
        for when, text in ((new, "●"), (full, "○")):
            if t0 <= when <= float(b.t[-1]):
                i = int(np.searchsorted(b.t, when))
                i = min(i, len(b.t) - 1)
                marks.append({"t": int(b.t[i]), "p": float(b.h[i]), "text": text, "pos": "above", "dir": ""})
        if new > t1:
            break
        k += 1
    return {"markers": marks}


def _sessions(b, p):
    """Intraday: each session's high and low as a box (NSE has one session, 09:15–15:30)."""
    if not b.intraday:
        raise ValueError("trading sessions need an intraday timeframe")
    segs = []
    for g in _groups(b, "D")[-60:]:
        i, j = g[0], g[-1]
        hi, lo = float(b.h[g].max()), float(b.l[g].min())
        segs += [_seg(b, i, hi, j, hi), _seg(b, i, lo, j, lo), _seg(b, i, lo, i, hi, dash=True), _seg(b, j, lo, j, hi, dash=True)]
    return {"segments": segs}


def _ratings(b, p):
    """Technical ratings as counts, never as buy or sell words: how many of 15 moving averages sit below the close
    (bullish) or above it, and how many of 11 oscillators read bullish or bearish, on each candle."""
    from app.technical.chart.studies import _macd, _rsi, _stoch, _stoch_rsi
    c = b.c
    mas = [sma(c, n) for n in (10, 20, 30, 50, 100, 200)] + [ema(c, n) for n in (10, 20, 30, 50, 100, 200)]
    hh, ll = _hh(b.h, 26), _ll(b.l, 26)
    mas += [(hh + ll) / 2, _div(_sum(c * b.v, 20), _sum(b.v, 20)), wma(2 * wma(c, 4) - wma(c, 9), 3)]
    ma_bull = sum(np.nan_to_num((c > m).astype(float) * ~np.isnan(m)) for m in mas)
    ma_bear = sum(np.nan_to_num((c < m).astype(float) * ~np.isnan(m)) for m in mas)
    rsi = _rsi(b, {"length": 14})["lines"]["rsi"]
    st = _stoch(b, {"k_length": 14, "k_smooth": 3, "d_length": 3})["lines"]
    cci = _cci_of(b, 20)
    adx = _adx(b, {"length": 14})["lines"]
    ao = sma((b.h + b.l) / 2, 5) - sma((b.h + b.l) / 2, 34)
    mom = _change(c, 10)
    macd = _macd(b, {"fast": 12, "slow": 26, "signal": 9})["lines"]
    srsi = _stoch_rsi(b, {"rsi_length": 14, "stoch_length": 14, "k_smooth": 3, "d_length": 3})["lines"]
    wr = -100 * _div(_hh(b.h, 14) - c, _hh(b.h, 14) - _ll(b.l, 14))
    e13 = ema(c, 13); bbp = (b.h - e13) + (b.l - e13)
    uo = _uo(b, {"fast": 7, "middle": 14, "slow": 28})["lines"]["uo"]
    k1, d1 = list(st.values())[0], list(st.values())[-1]
    sk, sd = list(srsi.values())[0], list(srsi.values())[-1]
    m1, s1 = list(macd.values())[0], list(macd.values())[1]
    bull = [(rsi < 30) & (_change(rsi) > 0), (k1 < 20) & (k1 > d1), (cci < -100) & (_change(cci) > 0),
            (adx["adx"] > 20) & (adx["plus_di"] > adx["minus_di"]) & (_change(adx["plus_di"]) > 0), (ao > 0) & (_change(ao) > 0), _change(mom) > 0, m1 > s1,
            (sk < 20) & (sk > sd), (wr < -80) & (_change(wr) > 0), (bbp > 0) & (_change(bbp) > 0), uo > 70]
    bear = [(rsi > 70) & (_change(rsi) < 0), (k1 > 80) & (k1 < d1), (cci > 100) & (_change(cci) < 0),
            (adx["adx"] > 20) & (adx["plus_di"] < adx["minus_di"]) & (_change(adx["minus_di"]) > 0), (ao < 0) & (_change(ao) < 0), _change(mom) < 0, m1 < s1,
            (sk > 80) & (sk < sd), (wr > -20) & (_change(wr) < 0), (bbp < 0) & (_change(bbp) < 0), uo < 30]
    osc_bull = sum(np.nan_to_num(x.astype(float)) for x in bull)
    osc_bear = sum(np.nan_to_num(x.astype(float)) for x in bear)
    last = -1
    return {"histogram": {"ma_net": ma_bull - ma_bear, "osc_net": osc_bull - osc_bear},
            "table": [["Moving averages", f"{int(ma_bull[last])} of 15 below the close, {int(ma_bear[last])} above"],
                      ["Oscillators", f"{int(osc_bull[last])} of 11 bullish, {int(osc_bear[last])} bearish, {11 - int(osc_bull[last]) - int(osc_bear[last])} neutral"]]}


# ── Rob Booker set ──────────────────────────────────────────────────────────────────────────────────────────────────
def _rb_intraday_pivots(b, p):
    if not b.intraday:
        raise ValueError("intraday pivot points need an intraday timeframe")
    return {"segments": _pivot_segments(b, "traditional", "D", int(p["back"]))}


def _rb_knoxville(b, p):
    """Knoxville divergence: price makes a new low (high) within the lookback while momentum does not, with the
    stochastic oversold (overbought)."""
    n, lb = int(p["momentum"]), int(p["lookback"])
    mom = _change(b.c, n)
    k = _stoch_k(b, 21)
    marks = []
    for i in range(lb, len(b.c)):
        w = slice(i - lb, i)
        j_lo = i - lb + int(np.argmin(b.l[w])); j_hi = i - lb + int(np.argmax(b.h[w]))
        if b.l[i] < b.l[j_lo] and mom[i] > mom[j_lo] and k[i] < 20:
            marks.append({"t": int(b.t[i]), "p": float(b.l[i]), "text": "+KD", "pos": "below", "dir": "up"})
        elif b.h[i] > b.h[j_hi] and mom[i] < mom[j_hi] and k[i] > 80:
            marks.append({"t": int(b.t[i]), "p": float(b.h[i]), "text": "−KD", "pos": "above", "dir": "down"})
    return {"markers": marks[-100:]}


def _rb_missed_pivots(b, p):
    """Daily pivot levels (traditional P) that price has not traded through since, drawn to the last candle."""
    per = "D" if b.intraday else "W"
    gs = _groups(b, per)
    n = len(b.c)
    segs = []
    for prev, cur in zip(gs, gs[1:]):
        pv = (b.h[prev].max() + b.l[prev].min() + b.c[prev[-1]]) / 3
        i0 = cur[0]
        if not any(b.l[j] <= pv <= b.h[j] for j in range(i0, n)):
            segs.append(_seg(b, i0, pv, n - 1, pv, text=f"missed {pv:,.2f}"))
    return {"segments": segs[-int(p["max_lines"]):]}


def _rb_reversal(b, p):
    """A bullish (bearish) marker where the MACD histogram turns positive (negative) with the stochastic below 30
    (above 70)."""
    from app.technical.chart.studies import _macd
    m = _macd(b, {"fast": 12, "slow": 26, "signal": 9})
    hist = list(m.get("histogram", {}).values())[0] if m.get("histogram") else list(m["lines"].values())[0] - list(m["lines"].values())[1]
    k = _stoch_k(b, int(p["stoch_length"]))
    prev = _shift(hist, 1)
    marks = [{"t": int(b.t[i]), "p": float(b.l[i]), "text": "R↑", "pos": "below", "dir": "up"} for i in np.where((hist > 0) & (prev <= 0) & (k < 30))[0]]
    marks += [{"t": int(b.t[i]), "p": float(b.h[i]), "text": "R↓", "pos": "above", "dir": "down"} for i in np.where((hist < 0) & (prev >= 0) & (k > 70))[0]]
    return {"markers": marks}


def _rb_ziv_ghost(b, p):
    """Ziv ghost pivots: the next period's pivot levels as they stand from the current period so far (they move until
    the period closes)."""
    per = "D" if b.intraday else "W"
    gs = _groups(b, per)
    if not gs:
        return {}
    g = gs[-1]
    lv = pivot_levels("traditional", float(b.h[g].max()), float(b.l[g].min()), float(b.c[g[-1]]), float(b.o[g[0]]))
    return {"segments": [_seg(b, g[0], v, g[-1], v, dash=True, text=f"ghost {k} {v:,.2f}") for k, v in lv.items() if k in ("P", "R1", "S1", "R2", "S2")]}


# ── the list ────────────────────────────────────────────────────────────────────────────────────────────────────────
SRC = {"source": "close"}
MORE: list[Study] = [
    # moving averages
    Study("alma", "Arnaud Legoux moving average", "Moving averages", "price", {"length": 9, "offset": 0.85, "sigma": 6, **SRC}, _alma),
    Study("hma", "Hull moving average", "Moving averages", "price", {"length": 9, **SRC}, _hma),
    Study("dema", "Double EMA", "Moving averages", "price", {"length": 9, **SRC}, _dema),
    Study("tema", "Triple EMA", "Moving averages", "price", {"length": 9, **SRC}, _tema),
    Study("smma", "Smoothed moving average", "Moving averages", "price", {"length": 7, **SRC}, _smma),
    Study("vwma", "Volume-weighted moving average", "Moving averages", "price", {"length": 20, **SRC}, _vwma),
    Study("lsma", "Least squares moving average", "Moving averages", "price", {"length": 25, "offset": 0, **SRC}, _lsma),
    Study("mcginley", "McGinley dynamic", "Moving averages", "price", {"length": 14, **SRC}, _mcginley),
    Study("ma_ribbon", "Moving average ribbon", "Moving averages", "price", {"ma1": 20, "ma2": 50, "ma3": 100, "ma4": 200, **SRC}, _ma_ribbon),
    Study("ema_cross", "EMA cross", "Moving averages", "price", {"fast": 9, "slow": 26}, _ema_cross, "× marks each cross."),
    Study("envelope", "Envelope", "Moving averages", "price", {"length": 20, "percent": 10.0, "exponential": 0, **SRC}, _envelope),
    Study("median", "Median", "Moving averages", "price", {"length": 3, "atr_length": 14, "mult": 2.0, "source": "hl2"}, _median),
    Study("mtp", "Multi-time period charts", "Moving averages", "price", {"period": "auto"}, _mtp, "Each higher period's range drawn over its candles: D, W, M or Y (auto picks the next one up)."),
    # trend
    Study("dmi", "Directional movement index", "Trend", "own", {"length": 14}, _adx, "ADX with +DI and −DI.", levels=[20, 25]),
    Study("aroon", "Aroon", "Trend", "own", {"length": 14}, _aroon, levels=[70, 30]),
    Study("aroon_osc", "Aroon oscillator", "Trend", "own", {"length": 14}, _aroon_osc, levels=[0]),
    Study("vortex", "Vortex indicator", "Trend", "own", {"length": 14}, _vortex, levels=[1]),
    Study("alligator", "Williams Alligator", "Trend", "price", {"jaw": 13, "jaw_offset": 8, "teeth": 8, "teeth_offset": 5, "lips": 5, "lips_offset": 3}, _alligator,
          "Offsets move each line right by that many candles (into the future past the last candle, which is not drawn)."),
    Study("chande_kroll", "Chande Kroll stop", "Trend", "price", {"atr_length": 10, "mult": 1.0, "stop_length": 9}, _chande_kroll),
    Study("vstop", "Volatility stop", "Trend", "price", {"length": 20, "mult": 2.0}, _vstop),
    Study("trend_strength", "Trend strength index", "Trend", "own", {"length": 14}, _trend_strength, "Correlation of the close with time.", levels=[0]),
    Study("zigzag", "Zig Zag", "Trend", "price", {"deviation": 5.0, "depth": 10}, _zigzag_study, "The last leg moves with price until the next pivot is set."),
    Study("linreg_channel", "Linear regression channel", "Trend", "price", {"length": 100, "deviations": 2.0}, _linreg_channel),
    Study("chop_zone", "Chop zone", "Trend", "own", {}, _chop_zone),
    Study("choppiness", "Choppiness index", "Trend", "own", {"length": 14}, _choppiness, levels=[61.8, 38.2]),
    Study("fractals", "Williams fractals", "Trend", "price", {"periods": 2}, _fractals, "A fractal is known two candles after it."),
    Study("pivots_hl", "Pivot points high low", "Trend", "price", {"left": 10, "right": 10}, _pivots_high_low),
    # pivots standard
    Study("pivots_std", "Pivot points standard", "Pivots", "price", {"type": "traditional", "period": "auto", "back": 12}, _pivots_standard,
          "type: traditional, fibonacci, woodie, classic, dm or camarilla; period: auto, D, W, M, Q or Y."),
    # automatic drawings
    Study("auto_trendlines", "Auto trendlines", "Auto drawings", "price", {"lines": 3}, _auto_trendlines,
          "Resistance lines from the Trendline Pressure engine (daily and weekly charts); support lines through rising swing lows."),
    Study("auto_fib_ret", "Auto fib retracement", "Auto drawings", "price", {"deviation": 5.0, "depth": 10}, _auto_fib_ret, "The last Zig Zag swing."),
    Study("auto_fib_ext", "Auto fib extension", "Auto drawings", "price", {"deviation": 5.0, "depth": 10}, _auto_fib_ext, "The last three Zig Zag pivots."),
    Study("auto_pitchfork", "Auto pitchfork", "Auto drawings", "price", {"deviation": 5.0, "depth": 10}, _auto_pitchfork, "The last three Zig Zag pivots."),
    Study("auto_key_levels", "Auto key levels", "Auto drawings", "price", {"lookback": 250}, _auto_key_levels, "The Opportunities screen's resistance-zone rule, for highs and lows."),
    # momentum
    Study("momentum", "Momentum", "Momentum", "own", {"length": 10, **SRC}, _momentum, levels=[0]),
    Study("ao", "Awesome oscillator", "Momentum", "own", {}, _ao),
    Study("ewo", "Elliott wave oscillator", "Momentum", "own", {"fast": 5, "slow": 35}, _ewo,
          "SMA 5 − SMA 35 of the median price (high + low) / 2; the Elliott Wave screener reads the same numbers.", levels=[0]),
    Study("uo", "Ultimate oscillator", "Momentum", "own", {"fast": 7, "middle": 14, "slow": 28}, _uo, levels=[70, 30]),
    Study("tsi", "True strength index", "Momentum", "own", {"long": 25, "short": 13, "signal": 13}, _tsi, levels=[0]),
    Study("trix", "TRIX", "Momentum", "own", {"length": 18}, _trix, levels=[0]),
    Study("kst", "Know sure thing", "Momentum", "own", {"signal": 9}, _kst, levels=[0]),
    Study("coppock", "Coppock curve", "Momentum", "own", {"wma_length": 10, "long_roc": 14, "short_roc": 11}, _coppock, levels=[0]),
    Study("dpo", "Detrended price oscillator", "Momentum", "own", {"length": 21}, _dpo, levels=[0]),
    Study("ppo", "Price oscillator", "Momentum", "own", {"fast": 10, "slow": 21, "exponential": 0, **SRC}, _ppo, levels=[0]),
    Study("cmo", "Chande momentum oscillator", "Momentum", "own", {"length": 9, **SRC}, _cmo, levels=[50, -50]),
    Study("connors_rsi", "Connors RSI", "Momentum", "own", {"rsi_length": 3, "updown_length": 2, "roc_length": 100}, _connors, levels=[70, 30]),
    Study("fisher", "Fisher transform", "Momentum", "own", {"length": 9}, _fisher, levels=[1.5, 0.75, 0, -0.75, -1.5]),
    Study("rvgi", "Relative vigor index", "Momentum", "own", {"length": 10}, _rvgi, levels=[0]),
    Study("rvi", "Relative volatility index", "Momentum", "own", {"stdev_length": 10, "length": 14}, _rvi, levels=[80, 20]),
    Study("smi_ergodic", "SMI ergodic indicator and oscillator", "Momentum", "own", {"long": 20, "short": 5, "signal": 5}, _smi_ergodic, levels=[0]),
    Study("smi", "Stochastic momentum index", "Momentum", "own", {"k_length": 10, "d_length": 3, "signal": 10}, _smi, levels=[40, -40]),
    Study("woodies_cci", "Woodies CCI", "Momentum", "own", {"cci_length": 14, "turbo_length": 6}, _woodies_cci, levels=[100, 0, -100]),
    Study("bop", "Balance of power", "Momentum", "own", {"length": 14}, _bop, levels=[0]),
    Study("bbp", "Bull bear power", "Momentum", "own", {"length": 13}, _bbp),
    Study("efi", "Elder force index", "Momentum", "own", {"length": 13}, _efi, levels=[0]),
    Study("rci", "Rank correlation index", "Momentum", "own", {"length": 10, **SRC}, _rci, levels=[80, -80]),
    Study("rci_ribbon", "RCI ribbon", "Momentum", "own", {"short": 10, "middle": 30, "long": 50, **SRC}, _rci_ribbon, levels=[80, -80]),
    Study("bbtrend", "BBTrend", "Momentum", "own", {"short": 20, "long": 50, "mult": 2.0}, _bbtrend, levels=[0]),
    Study("mass", "Mass index", "Momentum", "own", {"length": 25}, _mass, levels=[27, 26.5]),
    # volatility
    Study("bb_pctb", "Bollinger Bands %B", "Volatility", "own", {"length": 20, "mult": 2.0}, _bb_pctb, "Same bands as the Bollinger screener.", levels=[1, 0.5, 0]),
    Study("bb_width", "Bollinger BandWidth", "Volatility", "own", {"length": 20, "mult": 2.0}, _bb_width, "Same bands as the Bollinger screener."),
    Study("adr", "Average daily range", "Volatility", "own", {"length": 14}, _adr, "Mean high − low per candle; on daily candles this is the average daily range."),
    Study("hv", "Historical volatility", "Volatility", "own", {"length": 10}, _hv, "Annualised standard deviation of log returns (365 days, as TradingView)."),
    Study("stderr", "Standard error", "Volatility", "own", {"length": 21}, _stderr),
    Study("stderr_bands", "Standard error bands", "Volatility", "price", {"length": 21, "mult": 2.0}, _stderr_bands),
    # volume
    Study("chaikin_osc", "Chaikin oscillator", "Volume", "own", {"fast": 3, "slow": 10}, _chaikin_osc),
    Study("eom", "Ease of movement", "Volume", "own", {"length": 14, "divisor": 10000}, _eom, levels=[0]),
    Study("klinger", "Klinger oscillator", "Volume", "own", {"fast": 34, "slow": 55, "signal": 13}, _klinger, levels=[0]),
    Study("net_volume", "Net volume", "Volume", "own", {}, _net_volume),
    Study("pvt", "Price volume trend", "Volume", "own", {}, _pvt),
    Study("vol_osc", "Volume oscillator", "Volume", "own", {"short": 5, "long": 10}, _vol_osc, levels=[0]),
    Study("twap", "TWAP", "Volume", "price", {"anchor": "auto"}, _twap, "Resets each session on intraday candles, each month on daily (anchor: auto, D, W, M, Q or Y)."),
    Study("vap", "Visible average price", "Volume", "price", {}, _vap, "Volume-weighted average of hlc3 from the first candle the chart shows."),
    Study("rvat", "Relative volume at time", "Volume", "own", {"length": 10}, _rvat, "Today's volume so far ÷ the usual volume by this time of day.", levels=[1], intraday_only=True),
    Study("hilo52", "52-week high/low", "Volume", "price", {}, _hilo52),
    # breadth (index charts)
    Study("ad_line", "Advance/decline line", "Breadth", "own", {}, _ad_line_breadth, "Index charts on 1D and up: the index's current members, advancing minus declining, summed.", daily_only=True),
    Study("ad_ratio", "Advance/decline ratio", "Breadth", "own", {}, _ad_ratio, "Index charts: advancing ÷ declining members.", levels=[1], daily_only=True),
    Study("ad_ratio_bars", "Advance/decline ratio (bars)", "Breadth", "own", {}, _ad_ratio_bars, "Index charts: advancing (up) and declining (down) members.", daily_only=True),
    Study("cvi", "Cumulative volume index", "Breadth", "own", {}, _cvi, "Index charts: volume of advancing minus declining members, summed.", daily_only=True),
    # other
    Study("correlation", "Correlation coefficient", "Other", "own", {"symbol": "IDX:Nifty 50", "length": 20}, _correlation, levels=[0]),
    Study("correlation_log", "Correlation − log", "Other", "own", {"symbol": "IDX:Nifty 50", "length": 20}, _correlation_log, "Correlation of log returns.", levels=[0]),
    Study("rel_strength", "Relative strength (ratio)", "Other", "own", {"symbol": "IDX:Nifty 50", "length": 50}, _relative_strength, "Close ÷ the other symbol's close, with its average."),
    Study("performance", "Performance", "Other", "price", {}, _performance, "Price change over standard periods, shown in the legend."),
    Study("seasonality", "Seasonality", "Other", "price", {}, _seasonality, "Average return per calendar month over the years on the chart."),
    Study("gaps", "Gaps", "Other", "price", {"min_pct": 0.0, "show_filled": 0}, _gaps, "Open gaps run until a candle fills them."),
    Study("moon", "Moon phases", "Other", "price", {}, _moon, "● new moon, ○ full moon (mean synodic month)."),
    Study("sessions", "Trading sessions", "Other", "price", {}, _sessions, "Each session's high and low.", intraday_only=True),
    Study("ratings", "Technical ratings (counts)", "Other", "own", {}, _ratings,
          "Counts only: moving averages below or above the close, oscillators bullish, bearish or neutral.", levels=[0]),
    # Rob Booker
    Study("rb_intraday_pivots", "Rob Booker − intraday pivot points", "Rob Booker", "price", {"back": 10}, _rb_intraday_pivots, intraday_only=True),
    Study("rb_knoxville", "Rob Booker − Knoxville divergence", "Rob Booker", "price", {"momentum": 20, "lookback": 30}, _rb_knoxville),
    Study("rb_missed_pivots", "Rob Booker − missed pivot points", "Rob Booker", "price", {"max_lines": 10}, _rb_missed_pivots),
    Study("rb_reversal", "Rob Booker − reversal", "Rob Booker", "price", {"stoch_length": 70}, _rb_reversal),
    Study("rb_ziv_ghost", "Rob Booker − Ziv ghost pivots", "Rob Booker", "price", {}, _rb_ziv_ghost, "The next period's pivots as they stand now; they move until the period closes."),
]
