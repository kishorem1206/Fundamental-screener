"""What every setup reads: one stock's daily bars with their averages, and the base (the rest after a rise).

Bars are COMPLETED, split-adjusted sessions (as in opportunities/structure.py, whose Daily, ema and sma are reused).
Every function takes the index `t` of a session and reads nothing after it, so the same code gives today's reading and
a past day's.
"""
from __future__ import annotations

from dataclasses import dataclass
from functools import cached_property

import numpy as np

from app.technical.opportunities.structure import Daily, ema, sma
from app.technical.setups.settings import CHECK_POINTS, LENGTH_POINTS

CRORE = 1e7
MIN_BARS = 80              # fewer sessions than this: the 50-day average and a rise before a rest cannot both be read
SLOPE_200 = 20             # the 200-day average is rising when above its value this many sessions ago


def rolling_median(a: np.ndarray, n: int) -> np.ndarray:
    out = np.full(len(a), np.nan)
    if len(a) >= n:
        out[n - 1:] = np.median(np.lib.stride_tricks.sliding_window_view(a, n), axis=1)
    return out


class Series:
    """One stock's bars; each average is worked out once, when first asked for."""

    def __init__(self, d: Daily, rs: np.ndarray | None = None):
        """`rs`: the stock's RS Rating at each close (rs.py), for the methods that ask for it."""
        self.d, self.dates = d, d.dates
        self.rs = np.full(len(d.close), np.nan) if rs is None else rs
        self.o, self.h, self.l, self.c, self.v = d.open, d.high, d.low, d.close, d.volume

    def __len__(self) -> int:
        return len(self.c)

    @cached_property
    def e10(self): return ema(self.c, 10)
    @cached_property
    def e20(self): return ema(self.c, 20)
    @cached_property
    def s50(self): return sma(self.c, 50)
    @cached_property
    def s150(self): return sma(self.c, 150)
    @cached_property
    def s200(self): return sma(self.c, 200)
    @cached_property
    def v50(self): return sma(self.v, 50)

    @cached_property
    def range_pct(self) -> np.ndarray:
        """Each day's high over its low, %."""
        return (self.h / np.maximum(self.l, 1e-9) - 1) * 100

    @cached_property
    def adr(self) -> np.ndarray:
        """Average daily range over 20 sessions, %."""
        return sma(self.range_pct, 20)

    @cached_property
    def value_cr(self) -> np.ndarray:
        """Median traded value a day over 20 sessions, Rs crore (a median: one block deal is not liquidity)."""
        return rolling_median(self.c * self.v, 20) / CRORE


@dataclass(frozen=True)
class Base:
    """The rest after a rise, as known at the close of session `end`."""
    start: int             # the first session within one average daily range of the top
    end: int
    level: float           # the breakout level: the highest high of the rest
    sessions: int
    full: bool             # as long as the window looked at: it may have begun earlier
    move_pct: float        # the rise into it, from the lowest low before it
    move_from: int         # that low's session
    low: float
    depth_pct: float       # level to lowest low
    held: float            # share of the rise kept at that low (1 = all of it)
    higher_lows: bool
    range_ratio: float     # later average daily range ÷ earlier
    volume_ratio: float    # later average volume ÷ the 50-day average when the rest began
    inside_day: bool       # the last session stayed inside the one before


def base_at(x: Series, t: int, max_base: int, move_sessions: int) -> Base | None:
    """The base known at the close of `t`, or None without enough bars. Its top is the highest high of the last
    `max_base` sessions. It begins at the first session that came within one average daily range of that top: a small
    new high inside a range must not restart the count. A base of under 2 sessions has no halves to compare."""
    if t < 40 or not np.isfinite(x.adr[t]):
        return None
    lo = max(0, t - max_base + 1)
    top = float(x.h[lo:t + 1].max())
    tol = min(max(float(x.adr[t]), 2.0), 6.0) / 100
    p = lo + int(np.argmax(x.h[lo:t + 1] >= top * (1 - tol)))
    m0 = max(0, p - move_sessions)
    f = m0 + int(np.argmin(x.l[m0:p + 1]))
    origin = float(x.l[f])
    if origin <= 0:
        return None
    n = t - p
    move = (top / origin - 1) * 100
    if n < 2:
        return Base(p, t, top, n, p == lo, move, f, float(x.l[t]), 0.0, 1.0, False, 1.0, 1.0, False)
    lows, rng, vol = x.l[p + 1:t + 1], x.range_pct[p + 1:t + 1], x.v[p + 1:t + 1]
    k = n // 2                                         # the later half; an odd middle session goes to the earlier one
    low, before = float(lows.min()), float(rng[:n - k].mean())
    ref = float(x.v50[p]) if np.isfinite(x.v50[p]) else 0.0
    return Base(p, t, top, n, p == lo, move, f, low, (top - low) / top * 100, 1 - (top - low) / max(top - origin, 1e-9),
                bool(lows[-k:].min() > lows[:n - k].min()), float(rng[-k:].mean()) / before if before > 0 else 1.0,
                float(vol[-k:].mean()) / ref if ref > 0 else 1.0, bool(x.h[t] <= x.h[t - 1] and x.l[t] >= x.l[t - 1]))


def rising_200(x: Series, t: int) -> bool | None:
    """Above a rising 200-day average; None when listed too recently to say."""
    if t < 199 + SLOPE_200:
        return None
    return bool(x.c[t] > x.s200[t] and x.s200[t] > x.s200[t - SLOPE_200])


def score_of(passed: int, of: int, sessions: int, shortest: int, longest: int) -> dict[str, float]:
    """Points for the checks passed and for the length of the rest: none at the shortest rest allowed, all at the longest,
    rising evenly between."""
    share = min(max((sessions - shortest) / max(longest - shortest, 1), 0.0), 1.0)
    return {"checks": round(CHECK_POINTS * passed / max(of, 1), 1), "length": round(LENGTH_POINTS * share, 1)}


def times_usual(x: Series, i: int) -> float | None:
    """A session's volume against the 50-day average of the evening before."""
    usual = float(x.v50[i - 1])
    return float(x.v[i]) / usual if usual > 0 else None


def after_breakout(x: Series, day: int, t: int, level: float, wanted_volume: float) -> dict:
    """What the breakout of session `day` looked like and, when `t` is back at or under the level, when it fell back."""
    vol = times_usual(x, day)
    out = {"date": x.dates[day], "age": t - day, "close": figure(x.c[day]), "above_pct": figure((x.c[day] / level - 1) * 100), "volume_ratio": figure(vol),
           "strong_volume": bool(vol and vol >= wanted_volume), "fell_back": None}
    if x.c[t] <= level:
        i = t
        while i - 1 > day and x.c[i - 1] <= level:
            i -= 1
        out["fell_back"] = {"date": x.dates[i], "sessions": i - day, "close": figure(x.c[i]), "volume_ratio": figure(times_usual(x, i)), "lowest": figure(x.l[i:t + 1].min())}
    return out


def breakout_checks(broke: dict | None) -> dict[str, bool | None]:
    """Whether the breakout had the volume and still holds; None, not counted, before there is one."""
    return {"breakout_volume": broke and broke["strong_volume"], "holds_level": broke and broke["fell_back"] is None}


def figure(v, n: int = 2) -> float | None:
    """A figure as stored; None when there is none."""
    return None if v is None or not np.isfinite(v) else round(float(v), n)
