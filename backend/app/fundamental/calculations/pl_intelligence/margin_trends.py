"""Margin trend engine (spec Stage 4) — classifies a margin series into
Expansion/Stable/Compression/Volatile, a stricter 4-state read than
`pnl_engine.py::_margin_stats`'s vs-average comparison (which only answers
"above/below own history", not "trending which way, and how noisily").

The window is the last three years (four fiscal years), stated wherever the label
is shown. Until 23 Dec 2026 the latest year was compared with the *first* year on
file, up to twelve years back, without saying so: Coromandel read "Expansion"
while its margins had fallen three years running, and Bosch read "Compression"
after five years of rises.
"""
from __future__ import annotations

import statistics

# Configurable thresholds (spec Rule 8 — never hardcode inline).
_VOLATILITY_STDEV_PP = 3.0   # margins that change direction and spread this widely are "Volatile"
STABLE_BAND_PP = 1.0        # a total move within this is "Stable"
WINDOW_POINTS = 4            # four fiscal year ends: three years of change


def classify_margin_direction(margin_series: dict[str, float], points: int = WINDOW_POINTS) -> str:
    """`margin_series`: {period: margin_pct}, at least 3 periods needed (two are one change, not a direction); the last `points` are used. Returns "EXPANSION" |
    "STABLE" | "COMPRESSION" | "VOLATILE" | "INSUFFICIENT_DATA"."""
    values = [v for _, v in sorted(margin_series.items()) if v is not None][-points:]
    if len(values) < 3:
        return "INSUFFICIENT_DATA"

    swing = values[-1] - values[0]
    moves = [b - a for a, b in zip(values, values[1:])]
    one_way = all(m >= -STABLE_BAND_PP / 2 for m in moves) or all(m <= STABLE_BAND_PP / 2 for m in moves)
    if not one_way and statistics.pstdev(values) >= _VOLATILITY_STDEV_PP:
        return "VOLATILE"
    if abs(swing) <= STABLE_BAND_PP:
        return "STABLE"
    # up over the window but clearly down in the latest year (or the reverse) is neither an expansion nor a compression
    if swing * moves[-1] < 0 and abs(moves[-1]) > STABLE_BAND_PP:
        return "VOLATILE"
    return "EXPANSION" if swing > 0 else "COMPRESSION"


def margin_window(margin_series: dict[str, float], points: int = WINDOW_POINTS) -> dict | None:
    """{"from", "to", "from_value", "to_value"} of the years the label describes."""
    known = [(p, v) for p, v in sorted(margin_series.items()) if v is not None][-points:]
    if len(known) < 2:
        return None
    return {"from": known[0][0], "to": known[-1][0], "from_value": known[0][1], "to_value": known[-1][1]}
