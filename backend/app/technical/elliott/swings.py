"""Swings for wave counting: an ATR-relative zigzag that reads completed candles one at a time.

A swing high becomes a pivot once price has fallen from it by the threshold (and the mirror for a low). The threshold
at candle i is max(k × ATR, floor % × close), with the ATR never taken below half its median over the last 50 candles,
so a quiet stretch does not breed micro-swings. Everything is known at candle i from candles up to i, which makes the
pivots causal: adding candles appends pivots and never moves one (the test checks this). The extreme of the leg still
running is returned as a provisional last point (`known` is None): it moves with price and is never stored as a pivot.

Inside one candle the path is assumed open → low → high → close for a rising candle and open → high → low → close for
a falling one; a reversal is never confirmed on the candle that set the extreme, so two pivots never share a candle.

This is deliberately not the chart's Zig Zag study (chart/studies_more.py::_zigzag): that one picks fractal pivots
and redraws its last leg, which suits a drawing but not a stored count.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from numpy.lib.stride_tricks import sliding_window_view

from app.technical.elliott import settings as S


@dataclass(frozen=True)
class Pivot:
    i: int                 # candle index
    price: float
    kind: str              # "H" or "L"
    known: int | None      # the candle that confirmed it; None for the provisional extreme of the running leg

    @property
    def confirmed(self) -> bool:
        return self.known is not None


def atr(h: np.ndarray, l: np.ndarray, c: np.ndarray, n: int = S.ATR_LEN) -> np.ndarray:
    """Average true range (simple mean, as the trendline engine); the first n−1 candles average what exists so far."""
    if not len(c):
        return np.array([])
    prev = np.concatenate([[c[0]], c[:-1]])
    tr = np.maximum(h - l, np.maximum(np.abs(h - prev), np.abs(l - prev)))
    cs = np.cumsum(tr)
    out = np.empty(len(tr))
    k = min(n, len(tr))
    out[:k] = cs[:k] / np.arange(1, k + 1)
    if len(tr) > n:
        out[n:] = (cs[n:] - cs[:-n]) / n
    return out


def _floor_atr(a: np.ndarray, n: int = S.ATR_MEDIAN_LEN) -> np.ndarray:
    """max(ATR, half its median over the last n candles), causal."""
    med = np.empty(len(a))
    head = min(n - 1, len(a))
    for i in range(head):
        med[i] = np.median(a[:i + 1])
    if len(a) >= n:
        med[n - 1:] = np.median(sliding_window_view(a, n), axis=1)
    return np.maximum(a, 0.5 * med)


def thresholds(h, l, c, k: float, floor_pct: float, a: np.ndarray | None = None) -> np.ndarray:
    a = atr(h, l, c) if a is None else a
    return np.maximum(k * _floor_atr(a), floor_pct / 100.0 * c)


def zigzag(o, h, l, c, thr: np.ndarray, min_bars: int) -> list[Pivot]:
    """Confirmed pivots plus the running leg's provisional extreme (last item, `known` None)."""
    n = len(c)
    piv: list[Pivot] = []
    if n < 2:
        return piv
    d = 0                       # 0: no swing yet; +1: rising leg (tracking a high); −1: falling leg (tracking a low)
    hi_i = lo_i = 0
    ext = 0

    def confirm(i: int) -> bool:
        """May the tracked extreme become a pivot at candle i? It must be far enough in time from the previous pivot,
        unless the move is twice the threshold or price has already gone past the previous pivot."""
        if not piv or ext - piv[-1].i >= min_bars:
            return True
        move = (h[ext] - l[i]) if d == 1 else (h[i] - l[ext])
        if move >= 2 * thr[i]:
            return True
        return (l[i] < piv[-1].price) if d == 1 else (h[i] > piv[-1].price)

    for i in range(1, n):
        if d == 0:
            if h[i] >= h[hi_i]:
                hi_i = i
            if l[i] <= l[lo_i]:
                lo_i = i
            if hi_i != lo_i and h[hi_i] - l[lo_i] >= thr[i]:
                if lo_i < hi_i:
                    piv.append(Pivot(lo_i, float(l[lo_i]), "L", i))
                    d, ext = 1, hi_i
                else:
                    piv.append(Pivot(hi_i, float(h[hi_i]), "H", i))
                    d, ext = -1, lo_i
            continue
        rising = c[i] >= o[i]
        if d == 1:
            # a rising candle went low first: test the reversal on its low before taking its high
            if rising and ext != i and h[ext] - l[i] >= thr[i] and confirm(i):
                piv.append(Pivot(ext, float(h[ext]), "H", i))
                d, ext = -1, i
                continue
            if h[i] > h[ext]:
                ext = i
            elif not rising and h[ext] - l[i] >= thr[i] and confirm(i):
                piv.append(Pivot(ext, float(h[ext]), "H", i))
                d, ext = -1, i
        else:
            if not rising and ext != i and h[i] - l[ext] >= thr[i] and confirm(i):
                piv.append(Pivot(ext, float(l[ext]), "L", i))
                d, ext = 1, i
                continue
            if l[i] < l[ext]:
                ext = i
            elif rising and h[i] - l[ext] >= thr[i] and confirm(i):
                piv.append(Pivot(ext, float(l[ext]), "L", i))
                d, ext = 1, i
    if d == 1:
        piv.append(Pivot(ext, float(h[ext]), "H", None))
    elif d == -1:
        piv.append(Pivot(ext, float(l[ext]), "L", None))
    return piv


def swings(o, h, l, c, tf: str, a: np.ndarray | None = None) -> dict:
    """Both degrees for one timeframe: {"minor": [...], "intermediate": [...], "atr": ATR array}."""
    cfg = S.swing(tf)
    a = atr(h, l, c) if a is None else a
    return {"minor": zigzag(o, h, l, c, thresholds(h, l, c, cfg.minor, cfg.floor_pct, a), cfg.min_bars),
            "intermediate": zigzag(o, h, l, c, thresholds(h, l, c, cfg.intermediate, cfg.floor_pct, a), cfg.min_bars),
            "atr": a}
