"""The chart workspace's indicator library (docs/specs/tradingview/CONTRACTS.md, GET …/indicators).

One definition per indicator. Where a screener already computes an indicator, the chart calls the screener's own code,
so the two show the same numbers:
  RSI         app.technical.mtf.rsi.rsi_series         (the RSI/MACD screener; Wilder, SMA seed)
  MACD        app.technical.macd.engine._build_aligned_series   (the MACD screener; EMA with SMA seed)
  Bollinger   app.technical.bollinger.engine.bands     (the Bollinger screener; population standard deviation)
  EMA         app.technical.macd.engine._ema_series    (as app.technical.opportunities.structure.ema)
  ATR         the trendline screener's definition (mean true range); Wilder smoothing is an option
  OBV         as the trendline chart (cumulative signed volume)
Everything else is new here, computed on request from the candles; nothing is stored or cached. Indicators are causal:
a value depends only on the candles up to it, so including the still-forming candle never changes earlier values.
Volume-based studies treat an unknown volume (a `partial` NSE bar) as missing.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field, replace
from datetime import datetime, timezone
from typing import Callable

import numpy as np

NaN = float("nan")


@dataclass
class Bars:
    t: np.ndarray      # epoch seconds (IST wall clock written as UTC)
    o: np.ndarray
    h: np.ndarray
    l: np.ndarray
    c: np.ndarray
    v: np.ndarray      # NaN where unknown
    intraday: bool
    ctx: dict | None = None     # W5: {"db", "stock", "tf"} for indicators that read another series (breadth, correlation)
    first_shown: int = 0        # W5: index of the first candle the chart shows (visible average price)


@dataclass
class Study:
    id: str
    label: str
    group: str
    pane: str                                   # "price" (overlay) or "own" (its own pane)
    inputs: dict
    fn: Callable[[Bars, dict], dict]
    note: str = ""
    levels: list = field(default_factory=list)  # horizontal guide lines for oscillators
    intraday_only: bool = False
    daily_only: bool = False
    tab: str = "indicators"                     # W5/W6 dialog tab: indicators, strategies, profiles, patterns


# ── helpers ─────────────────────────────────────────────────────────────────────────────────────────────────────────
def sma(x: np.ndarray, n: int) -> np.ndarray:
    out = np.full(len(x), NaN)
    if n <= 0 or len(x) < n:
        return out
    for i in range(n - 1, len(x)):
        w = x[i - n + 1:i + 1]
        out[i] = NaN if np.isnan(w).any() else w.mean()
    return out


def ema(x: np.ndarray, n: int) -> np.ndarray:
    """The screeners' EMA: SMA of the first n values, then the usual recursion (macd.engine._ema_series)."""
    from app.technical.macd.engine import _ema_series
    out = np.full(len(x), NaN)
    finite = np.where(~np.isnan(x))[0]
    if not len(finite):
        return out
    start = finite[0]
    s = _ema_series([float(v) for v in x[start:]], n)
    if s:
        out[len(x) - len(s):] = s
    return out


def rma(x: np.ndarray, n: int) -> np.ndarray:
    """Wilder's smoothing (TradingView's `rma`): SMA seed, then (prev*(n-1) + x)/n."""
    out = np.full(len(x), NaN)
    if len(x) < n:
        return out
    out[n - 1] = np.nanmean(x[:n])
    for i in range(n, len(x)):
        out[i] = (out[i - 1] * (n - 1) + x[i]) / n
    return out


def wma(x: np.ndarray, n: int) -> np.ndarray:
    out = np.full(len(x), NaN)
    w = np.arange(1, n + 1, dtype=float)
    for i in range(n - 1, len(x)):
        out[i] = float(np.dot(x[i - n + 1:i + 1], w) / w.sum())
    return out


def rolling(x: np.ndarray, n: int, f) -> np.ndarray:
    out = np.full(len(x), NaN)
    for i in range(n - 1, len(x)):
        out[i] = f(x[i - n + 1:i + 1])
    return out


def true_range(b: Bars) -> np.ndarray:
    prev = np.concatenate(([b.c[0]], b.c[:-1]))
    return np.maximum.reduce([b.h - b.l, np.abs(b.h - prev), np.abs(b.l - prev)])


def atr_series(b: Bars, n: int, smoothing: str = "sma") -> np.ndarray:
    tr = true_range(b)
    return rma(tr, n) if smoothing == "rma" else sma(tr, n)


def source(b: Bars, name: str) -> np.ndarray:
    return {"close": b.c, "open": b.o, "high": b.h, "low": b.l, "hl2": (b.h + b.l) / 2,
            "hlc3": (b.h + b.l + b.c) / 3, "ohlc4": (b.o + b.h + b.l + b.c) / 4}.get(name, b.c)


def _day(t: float) -> str:
    return datetime.fromtimestamp(float(t), tz=timezone.utc).strftime("%Y-%m-%d")


# ── trend ───────────────────────────────────────────────────────────────────────────────────────────────────────────
def _sma(b, p):
    return {"lines": {"sma": sma(source(b, p["source"]), int(p["length"]))}}


def _ema(b, p):
    return {"lines": {"ema": ema(source(b, p["source"]), int(p["length"]))}}


def _wma(b, p):
    return {"lines": {"wma": wma(source(b, p["source"]), int(p["length"]))}}


def _vwap(b, p):
    """Session VWAP: typical price × volume, cumulated from each session's first candle."""
    tp, v = (b.h + b.l + b.c) / 3, np.nan_to_num(b.v)
    out = np.full(len(b.c), NaN)
    num = den = 0.0
    day = None
    for i in range(len(b.c)):
        d = _day(b.t[i])
        if d != day:
            day, num, den = d, 0.0, 0.0
        num += tp[i] * v[i]
        den += v[i]
        out[i] = num / den if den else NaN
    return {"lines": {"vwap": out}}


def _avwap(b, p):
    anchor = float(p.get("anchor") or 0)
    tp, v = (b.h + b.l + b.c) / 3, np.nan_to_num(b.v)
    out = np.full(len(b.c), NaN)
    num = den = 0.0
    for i in range(len(b.c)):
        if b.t[i] < anchor:
            continue
        num += tp[i] * v[i]
        den += v[i]
        out[i] = num / den if den else NaN
    return {"lines": {"avwap": out}}


def _supertrend(b, p):
    n, m = int(p["atr_length"]), float(p["multiplier"])
    a = atr_series(b, n, "rma")
    hl2 = (b.h + b.l) / 2
    up_band, dn_band = hl2 - m * a, hl2 + m * a
    trend = np.ones(len(b.c))
    final_up, final_dn = up_band.copy(), dn_band.copy()
    line = np.full(len(b.c), NaN)
    for i in range(len(b.c)):
        if np.isnan(a[i]):
            continue
        if i > 0 and not np.isnan(final_up[i - 1]) and not np.isnan(a[i - 1]):
            final_up[i] = max(up_band[i], final_up[i - 1]) if b.c[i - 1] > final_up[i - 1] else up_band[i]
            final_dn[i] = min(dn_band[i], final_dn[i - 1]) if b.c[i - 1] < final_dn[i - 1] else dn_band[i]
            trend[i] = 1 if (trend[i - 1] == -1 and b.c[i] > final_dn[i - 1]) else (-1 if (trend[i - 1] == 1 and b.c[i] < final_up[i - 1]) else trend[i - 1])
        line[i] = final_up[i] if trend[i] == 1 else final_dn[i]
    return {"lines": {"up": np.where(trend == 1, line, NaN), "down": np.where(trend == -1, line, NaN)}}


def _ichimoku(b, p):
    """Ichimoku without the forward displacement of the cloud into future dates (shown aligned to the bar it was
    computed from; the lagging line is shifted back). Noted in the catalog."""
    def mid(n):
        return (rolling(b.h, n, np.max) + rolling(b.l, n, np.min)) / 2
    conv, base = mid(int(p["conversion"])), mid(int(p["base"]))
    lag = int(p["displacement"])
    chikou = np.full(len(b.c), NaN)
    if len(b.c) > lag:
        chikou[:-lag] = b.c[lag:]
    return {"lines": {"conversion": conv, "base": base, "span_a": (conv + base) / 2, "span_b": mid(int(p["span_b"])), "lagging": chikou}}


def _psar(b, p):
    step, mx = float(p["step"]), float(p["max"])
    out = np.full(len(b.c), NaN)
    if len(b.c) < 2:
        return {"lines": {"psar": out}}
    up = b.c[1] >= b.c[0]
    sar, ep, af = (b.l[0], b.h[0], step) if up else (b.h[0], b.l[0], step)
    for i in range(1, len(b.c)):
        sar = sar + af * (ep - sar)
        if up:
            sar = min(sar, b.l[i - 1], b.l[i - 2] if i > 1 else b.l[i - 1])
            if b.l[i] < sar:
                up, sar, ep, af = False, ep, b.l[i], step
            elif b.h[i] > ep:
                ep, af = b.h[i], min(af + step, mx)
        else:
            sar = max(sar, b.h[i - 1], b.h[i - 2] if i > 1 else b.h[i - 1])
            if b.h[i] > sar:
                up, sar, ep, af = True, ep, b.h[i], step
            elif b.l[i] < ep:
                ep, af = b.l[i], min(af + step, mx)
        out[i] = sar
    return {"lines": {"psar": out}}


def _adx(b, p):
    n = int(p["length"])
    up_move = np.diff(b.h, prepend=b.h[0])
    down_move = -np.diff(b.l, prepend=b.l[0])
    plus_dm = np.where((up_move > down_move) & (up_move > 0), up_move, 0.0)
    minus_dm = np.where((down_move > up_move) & (down_move > 0), down_move, 0.0)
    tr = rma(true_range(b), n)
    plus_di = 100 * rma(plus_dm, n) / tr
    minus_di = 100 * rma(minus_dm, n) / tr
    dx = 100 * np.abs(plus_di - minus_di) / (plus_di + minus_di)
    adx = np.full(len(dx), NaN)
    first = np.where(~np.isnan(dx))[0]
    if len(first) and len(dx) - first[0] >= n:
        adx[first[0]:] = rma(dx[first[0]:], n)
    return {"lines": {"adx": adx, "plus_di": plus_di, "minus_di": minus_di}}


# ── momentum ───────────────────────────────────────────────────────────────────────────────────────────────────────
def _rsi(b, p):
    """The RSI screener's RSI (Wilder) on the chosen source, its moving average (TradingView's "RSI-based MA") and the
    three bands, whose values are inputs."""
    from app.technical.mtf.rsi import rsi_series
    src = source(b, p.get("source", "close"))
    vals = rsi_series([float(x) for x in src], int(p["length"]))
    r = np.array([NaN if v is None else v for v in vals])
    n = int(p.get("ma_length", 14))
    kind = str(p.get("ma_type", "SMA")).upper()
    ma = ema(r, n) if kind == "EMA" else rma(r, n) if kind in ("RMA", "SMMA") else wma(r, n) if kind == "WMA" else sma(r, n)
    lines = {"rsi": r}
    if kind != "NONE":
        lines["rsi_ma"] = ma
    return {"lines": lines, "levels": [float(p.get("upper", 70)), float(p.get("middle", 50)), float(p.get("lower", 30))]}


def _macd(b, p):
    """EMA/EMA on the close: the MACD screener's own series. Another source or SMA for either average: computed here
    the same way (fast − slow, then the signal on that, histogram = MACD − signal)."""
    osc, sig, src = str(p.get("osc_ma", "EMA")).upper(), str(p.get("signal_ma", "EMA")).upper(), p.get("source", "close")
    if osc == "EMA" and sig == "EMA" and src == "close":
        from app.technical.indicators.plugin import OHLCVBar
        from app.technical.macd.engine import _build_aligned_series
        bars = [OHLCVBar(str(int(t)), o, h, lo, c, 0.0 if math.isnan(v) else v) for t, o, h, lo, c, v in zip(b.t, b.o, b.h, b.l, b.c, b.v)]
        got = _build_aligned_series(bars, "Close", int(p["fast"]), int(p["slow"]), int(p["signal"]), "EMA", "EMA")
        m = np.full(len(b.c), NaN); s_ = m.copy(); h = m.copy()
        if got is not None:
            _, _, mv, sv, hv = got
            k = len(mv)
            m[len(b.c) - k:], s_[len(b.c) - k:], h[len(b.c) - k:] = mv, sv, hv
        return {"lines": {"macd": m, "signal": s_}, "histogram": {"hist": h}, "levels": [0.0]}
    x = source(b, src)
    avg = lambda arr, n, kind: sma(arr, n) if kind == "SMA" else ema(arr, n)
    m = avg(x, int(p["fast"]), osc) - avg(x, int(p["slow"]), osc)
    s_ = avg(m, int(p["signal"]), sig)
    return {"lines": {"macd": m, "signal": s_}, "histogram": {"hist": m - s_}, "levels": [0.0]}


def _stoch(b, p):
    n = int(p["k_length"])
    hh, ll = rolling(b.h, n, np.max), rolling(b.l, n, np.min)
    raw = 100 * (b.c - ll) / np.where(hh - ll == 0, NaN, hh - ll)
    k = sma(raw, int(p["k_smooth"]))
    return {"lines": {"k": k, "d": sma(k, int(p["d_length"]))}, "levels": _bands(p)}


def _bands(p, upper=80, middle=50, lower=20):
    """The upper, middle and lower bands, whose values are inputs (TradingView: 80 / 50 / 20 for the stochastics)."""
    return [float(p.get("upper", upper)), float(p.get("middle", middle)), float(p.get("lower", lower))]


def _stoch_rsi(b, p):
    r = _rsi(b, {"length": p["rsi_length"], "source": p.get("source", "close")})["lines"]["rsi"]
    n = int(p["stoch_length"])
    hh, ll = rolling(r, n, np.max), rolling(r, n, np.min)
    raw = 100 * (r - ll) / np.where(hh - ll == 0, NaN, hh - ll)
    k = sma(raw, int(p["k_smooth"]))
    return {"lines": {"k": k, "d": sma(k, int(p["d_length"]))}, "levels": _bands(p)}


def _cci(b, p):
    n = int(p["length"])
    tp = (b.h + b.l + b.c) / 3
    m = sma(tp, n)
    md = rolling(tp, n, lambda w: np.mean(np.abs(w - w.mean())))
    return {"lines": {"cci": (tp - m) / (0.015 * np.where(md == 0, NaN, md))}}


def _roc(b, p):
    n = int(p["length"])
    out = np.full(len(b.c), NaN)
    out[n:] = 100 * (b.c[n:] / b.c[:-n] - 1)
    return {"lines": {"roc": out}}


def _willr(b, p):
    n = int(p["length"])
    hh, ll = rolling(b.h, n, np.max), rolling(b.l, n, np.min)
    return {"lines": {"willr": -100 * (hh - b.c) / np.where(hh - ll == 0, NaN, hh - ll)}}


# ── volatility ─────────────────────────────────────────────────────────────────────────────────────────────────────
def _bollinger(b, p):
    from app.technical.bollinger.engine import bands
    got = bands([float(x) for x in b.c], int(p["length"]), float(p["mult"]))
    mid = np.array([NaN if g is None else g[0] for g in got]); up = np.array([NaN if g is None else g[1] for g in got])
    lo = np.array([NaN if g is None else g[2] for g in got])
    return {"lines": {"upper": up, "middle": mid, "lower": lo}}


def _atr(b, p):
    return {"lines": {"atr": atr_series(b, int(p["length"]), p.get("smoothing", "sma"))}}


def _keltner(b, p):
    mid = ema(b.c, int(p["length"]))
    a = atr_series(b, int(p["atr_length"]), "rma")
    m = float(p["mult"])
    return {"lines": {"upper": mid + m * a, "middle": mid, "lower": mid - m * a}}


def _donchian(b, p):
    n = int(p["length"])
    up, lo = rolling(b.h, n, np.max), rolling(b.l, n, np.min)
    return {"lines": {"upper": up, "middle": (up + lo) / 2, "lower": lo}}


def _stdev(b, p):
    return {"lines": {"stdev": rolling(b.c, int(p["length"]), lambda w: float(np.std(w)))}}


# ── volume ─────────────────────────────────────────────────────────────────────────────────────────────────────────
def _vol_sma(b, p):
    return {"histogram": {"volume": b.v}, "lines": {"sma": sma(b.v, int(p["length"]))}}


def _obv(b, p):
    direction = np.sign(np.diff(b.c, prepend=b.c[0]))
    return {"lines": {"obv": np.cumsum(direction * np.nan_to_num(b.v))}}


def _mfi(b, p):
    n = int(p["length"])
    tp = (b.h + b.l + b.c) / 3
    flow = tp * b.v
    d = np.diff(tp, prepend=tp[0])
    pos, neg = np.where(d > 0, flow, 0.0), np.where(d < 0, flow, 0.0)
    out = np.full(len(tp), NaN)
    for i in range(n, len(tp)):
        ps, ns = pos[i - n + 1:i + 1], neg[i - n + 1:i + 1]
        if np.isnan(ps).any() or np.isnan(ns).any():
            continue
        out[i] = 100.0 if ns.sum() == 0 else 100 - 100 / (1 + ps.sum() / ns.sum())
    return {"lines": {"mfi": out}}


def _mfv(b):
    rng = np.where(b.h - b.l == 0, NaN, b.h - b.l)
    return ((b.c - b.l) - (b.h - b.c)) / rng * b.v


def _cmf(b, p):
    n = int(p["length"])
    mfv = np.nan_to_num(_mfv(b))
    vol = np.nan_to_num(b.v)
    out = rolling(mfv, n, np.sum) / np.where(rolling(vol, n, np.sum) == 0, NaN, rolling(vol, n, np.sum))
    return {"lines": {"cmf": out}}


def _ad(b, p):
    return {"lines": {"ad": np.cumsum(np.nan_to_num(_mfv(b)))}}


def _rvol(b, p):
    n = int(p["length"])
    prev = np.full(len(b.v), NaN)
    prev[1:] = sma(b.v, n)[:-1]
    return {"histogram": {"rvol": b.v / np.where(prev == 0, NaN, prev)}}


# ── other ──────────────────────────────────────────────────────────────────────────────────────────────────────────
def _pivots(b, p):
    """Classic floor pivots from the previous period: the previous session for intraday candles, the previous candle
    for daily, weekly and monthly. P = (H+L+C)/3, R1 = 2P−L, S1 = 2P−H, R2 = P+(H−L), S2 = P−(H−L)."""
    n = len(b.c)
    keys = ["p", "r1", "s1", "r2", "s2"]
    out = {k: np.full(n, NaN) for k in keys}
    if b.intraday:
        days: dict[str, list[int]] = {}
        for i in range(n):
            days.setdefault(_day(b.t[i]), []).append(i)
        order = sorted(days)
        for prev, cur in zip(order, order[1:]):
            idx = days[prev]
            hi, lo, cl = b.h[idx].max(), b.l[idx].min(), b.c[idx[-1]]
            pv = (hi + lo + cl) / 3
            for i in days[cur]:
                out["p"][i], out["r1"][i], out["s1"][i] = pv, 2 * pv - lo, 2 * pv - hi
                out["r2"][i], out["s2"][i] = pv + (hi - lo), pv - (hi - lo)
    else:
        for i in range(1, n):
            hi, lo, cl = b.h[i - 1], b.l[i - 1], b.c[i - 1]
            pv = (hi + lo + cl) / 3
            out["p"][i], out["r1"][i], out["s1"][i], out["r2"][i], out["s2"][i] = pv, 2 * pv - lo, 2 * pv - hi, pv + (hi - lo), pv - (hi - lo)
    return {"lines": out}


def _ma_cross(b, p):
    f, s = ema(b.c, int(p["fast"])), ema(b.c, int(p["slow"]))
    return {"lines": {"fast": f, "slow": s}}


STUDIES: dict[str, Study] = {s.id: s for s in [
    Study("sma", "Simple moving average", "Trend", "price", {"length": 20, "source": "close"}, _sma),
    Study("ema", "Exponential moving average", "Trend", "price", {"length": 20, "source": "close"}, _ema, "Same EMA as the screeners (SMA seed)."),
    Study("wma", "Weighted moving average", "Trend", "price", {"length": 20, "source": "close"}, _wma),
    Study("vwap", "VWAP (session)", "Trend", "price", {}, _vwap, "Resets each session; volume of partial NSE bars is unknown and counts as zero.", intraday_only=True),
    Study("avwap", "Anchored VWAP", "Trend", "price", {"anchor": 0}, _avwap, "From the anchor candle onwards (anchor = candle time)."),
    Study("supertrend", "Supertrend", "Trend", "price", {"atr_length": 10, "multiplier": 3.0}, _supertrend, "ATR with Wilder smoothing, as TradingView."),
    Study("ichimoku", "Ichimoku cloud", "Trend", "price", {"conversion": 9, "base": 26, "span_b": 52, "displacement": 26}, _ichimoku,
          "Spans are drawn on the candle they are computed from (not projected into future dates); the lagging line is shifted back."),
    Study("psar", "Parabolic SAR", "Trend", "price", {"step": 0.02, "max": 0.2}, _psar),
    Study("adx", "ADX / DMI", "Trend", "own", {"length": 14}, _adx, levels=[20, 25]),
    Study("ma_cross", "Moving average cross", "Trend", "price", {"fast": 20, "slow": 50}, _ma_cross),
    Study("rsi", "RSI", "Momentum", "own", {"length": 14, "source": "close", "ma_type": "SMA", "ma_length": 14, "upper": 70, "middle": 50, "lower": 30}, _rsi,
          "Same RSI as the RSI screener (Wilder), with its moving average and bands.", levels=[70, 50, 30]),
    Study("macd", "MACD", "Momentum", "own", {"source": "close", "fast": 12, "slow": 26, "signal": 9, "osc_ma": "EMA", "signal_ma": "EMA"}, _macd,
          "Same MACD as the MACD screener (EMA/EMA on the close).", levels=[0]),
    Study("stoch", "Stochastic", "Momentum", "own", {"k_length": 14, "k_smooth": 1, "d_length": 3, "upper": 80, "middle": 50, "lower": 20}, _stoch,
          "%K = close within the high-low range of %K Length bars, smoothed; %D = SMA of %K (TradingView's formula).", levels=[80, 50, 20]),
    Study("stoch_rsi", "Stochastic RSI", "Momentum", "own", {"k_smooth": 3, "d_length": 3, "rsi_length": 14, "stoch_length": 14, "source": "close",
                                                                          "upper": 80, "middle": 50, "lower": 20}, _stoch_rsi, levels=[80, 50, 20]),
    Study("cci", "CCI", "Momentum", "own", {"length": 20}, _cci, levels=[100, -100]),
    Study("roc", "Rate of change", "Momentum", "own", {"length": 9}, _roc, levels=[0]),
    Study("willr", "Williams %R", "Momentum", "own", {"length": 14}, _willr, levels=[-20, -80]),
    Study("bollinger", "Bollinger Bands", "Volatility", "price", {"length": 20, "mult": 2.0}, _bollinger, "Same bands as the Bollinger screener."),
    Study("atr", "ATR", "Volatility", "own", {"length": 14, "smoothing": "sma"}, _atr, "Default = the trendline screener's ATR (mean true range); 'rma' = Wilder as TradingView."),
    Study("keltner", "Keltner channels", "Volatility", "price", {"length": 20, "atr_length": 10, "mult": 2.0}, _keltner),
    Study("donchian", "Donchian channels", "Volatility", "price", {"length": 20}, _donchian),
    Study("stdev", "Standard deviation", "Volatility", "own", {"length": 20}, _stdev),
    Study("vol_sma", "Volume + average", "Volume", "own", {"length": 20}, _vol_sma),
    Study("obv", "On-balance volume", "Volume", "own", {}, _obv, "As the trendline chart."),
    Study("mfi", "Money flow index", "Volume", "own", {"length": 14}, _mfi, levels=[80, 20]),
    Study("cmf", "Chaikin money flow", "Volume", "own", {"length": 20}, _cmf, levels=[0]),
    Study("ad", "Accumulation / distribution", "Volume", "own", {}, _ad),
    Study("rvol", "Relative volume", "Volume", "own", {"length": 20}, _rvol, "Volume ÷ the average of the previous N candles.", levels=[1]),
    Study("pivots", "Pivot points (classic)", "Other", "price", {}, _pivots, "Previous session (intraday) or previous candle (daily and up)."),
]}


def catalog() -> list[dict]:
    return [{"id": s.id, "label": s.label, "group": s.group, "pane": s.pane, "inputs": s.inputs, "note": s.note, "tab": s.tab,
             "levels": s.levels, "intraday_only": s.intraday_only, "daily_only": s.daily_only} for s in STUDIES.values()]


def compute(study_id: str, bars: Bars, params: dict | None = None, depth: int = 0) -> dict:
    """One study. A `source` input may name another indicator ({"study", "params", "line"}): that indicator is computed
    first and its line is used as the price the study reads (W5, "apply to another indicator")."""
    s = STUDIES[study_id]
    p = {**s.inputs, **{k: v for k, v in (params or {}).items() if k in s.inputs}}
    if s.intraday_only and not bars.intraday:
        raise ValueError(f"{s.label} needs an intraday timeframe")
    if s.daily_only and bars.intraday:
        raise ValueError(f"{s.label} needs a daily or longer timeframe")
    asked = p
    if isinstance(p.get("source"), dict):
        inner = p["source"]
        if depth >= 2 or inner.get("study") not in STUDIES:
            raise ValueError("the source indicator is unknown (or nested too deep)")
        got = compute(inner["study"], bars, inner.get("params") or {}, depth + 1)
        line = got.get("lines", {}).get(inner.get("line")) if inner.get("line") else next(iter(got.get("lines", {}).values()), None)
        if line is None:
            raise ValueError("the source indicator has no such line")
        bars = replace(bars, o=line, h=line, l=line, c=line)
        p = {**p, "source": "close"}
    return {"id": s.id, "pane": s.pane, "levels": s.levels, "params": asked, **s.fn(bars, p)}


# W5: the rest of the built-in list
from app.technical.chart.studies_more import MORE  # noqa: E402

STUDIES.update({s.id: s for s in MORE})

# W6: profiles, patterns, strategies, my scripts
from app.technical.chart.studies_w6 import w6_studies  # noqa: E402

STUDIES.update({s.id: s for s in w6_studies()})

# W13: fundamentals as chart indicators and the price target
from app.technical.chart.fundamentals import studies as _fund_studies  # noqa: E402

STUDIES.update({s.id: s for s in _fund_studies()})

# Options and futures history from NSE's daily F&O files (read on demand)
from app.technical.chart.fo_history import studies as _fo_studies  # noqa: E402

STUDIES.update({s.id: s for s in _fo_studies()})
