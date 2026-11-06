"""Relative strength of an index against a benchmark, for the rotation graph.

    RS line      index close / benchmark close, on the days both traded
    RS-Ratio     100 x RS line / its simple average
    RS-Momentum  100 x RS-Ratio / its simple average

Both are percentages of their own recent level, so every index is on the same scale around
100. Windows of 20 and 10 came closest of about 1,300 combinations to the reference site's
published values. Only past bars enter each reading, so a date reads the same with or without
later bars. Relative strength says nothing about whether price is rising: that is `structure`.
"""
from __future__ import annotations

import pandas as pd

LEADING, IMPROVING, WEAKENING, LAGGING, BENCHMARK = "LEADING", "IMPROVING", "WEAKENING", "LAGGING", "BENCHMARK"


def ratio_and_momentum(close: pd.Series, benchmark: pd.Series, window: int, momentum_window: int) -> pd.DataFrame:
    both = pd.concat([close, benchmark], axis=1, keys=["i", "b"]).dropna()
    line = both["i"] / both["b"]
    ratio = 100 * line / line.rolling(window).mean()
    return pd.DataFrame({"rs_ratio": ratio, "rs_momentum": 100 * ratio / ratio.rolling(momentum_window).mean()})


def quadrant(ratio: float, momentum: float) -> str:
    if ratio >= 100:
        return LEADING if momentum >= 100 else WEAKENING
    return IMPROVING if momentum >= 100 else LAGGING


def relative_return(close: pd.Series, benchmark: pd.Series, bars: int) -> pd.Series:
    """How much better the index did than the benchmark over `bars`, in %."""
    return ((close / close.shift(bars)) / (benchmark / benchmark.shift(bars)) - 1) * 100


def last_of_period(series: pd.Series, timeframe: str) -> pd.Series:
    """The last close of each week or month, on the day it really happened."""
    if timeframe == "1D":
        return series
    when = pd.DatetimeIndex(series.index)
    groups = when.to_period("W-FRI") if timeframe == "1W" else when.to_period("M")
    return series.groupby(groups).tail(1)
