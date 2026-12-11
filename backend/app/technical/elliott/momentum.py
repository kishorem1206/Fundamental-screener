"""Momentum and volume inside a count.

The Elliott Wave Oscillator is SMA 5 − SMA 35 of the median price (high + low) / 2 (F&P). In a textbook impulse it
peaks inside wave 3, comes back towards zero in wave 4, and makes a lower peak in wave 5 than in wave 3 (divergence).
The chart's EWO indicator (chart/studies_more.py::_ewo) calls the same function.
"""
from __future__ import annotations

import numpy as np

from app.technical.opportunities.structure import sma


def ewo(h: np.ndarray, l: np.ndarray, fast: int = 5, slow: int = 35) -> np.ndarray:
    hl2 = (np.asarray(h, dtype=float) + np.asarray(l, dtype=float)) / 2
    return sma(hl2, fast) - sma(hl2, slow)


def extreme(e: np.ndarray, i0: int, i1: int, s: int) -> float | None:
    """The oscillator's extreme in direction s (+1 highest, −1 lowest) between candles i0 and i1, or None if unknown."""
    seg = e[max(0, i0):i1 + 1]
    seg = seg[~np.isnan(seg)]
    if not len(seg):
        return None
    return float(seg.max() if s > 0 else seg.min())


def mean_volume(v: np.ndarray, i0: int, i1: int) -> float | None:
    seg = v[max(0, i0 + 1):i1 + 1]
    seg = seg[~np.isnan(seg)] if len(seg) else seg
    return float(seg.mean()) if len(seg) and np.any(seg > 0) else None
