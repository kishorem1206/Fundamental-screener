"""Minervini's volatility contraction pattern (VCP): a leading stock in an uptrend rests in pullbacks that get smaller
each time, then closes above the top of the last one.

As in the first method the rest is read up to the session BEFORE the one judged, so the level is known in advance. The
level is the high the last pullback began from, and a breakout is the first close above it since.

  status      BREAKOUT   closed above the level within the last few sessions, and still above it
              EXTENDED   the same, but now well past the level
              FAILED     closed above the level within the last few sessions, and is back under it
              READY      every rule of the pattern is met and the price is just under the level
              BUILDING   a leader in an uptrend with a pullback behind it, but the pattern is not complete
              RISING     a leader in an uptrend with no pullback yet, or already past its level
              NONE       not in the uptrend, not a leader, or no strong rise before

A recent listing is read on the averages it has; it has no RS Rating before a year of prices, and that check is not counted.
The score orders the list: the share of checks passed, plus more for a longer rest. It is not a forecast (history.py).

The two rules shown but not needed for a status are quieter volume and the distance to the stop: the sources call them
signs, not conditions. The stop shown is a reference (the last pullback's low, or 8% down if that is nearer), not advice.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from app.technical.setups.common import MIN_BARS, Base, Series, after_breakout, base_at, breakout_checks, score_of
from app.technical.setups.common import figure as _r
from app.technical.setups.settings import Minervini

YEAR = 252
NEEDS = frozenset({"rs"})
RISING = {"s50": 5, "s150": 10, "s200": 20}        # TV: each average is above its value this many sessions ago
STATUSES = ("BREAKOUT", "READY", "BUILDING", "RISING", "EXTENDED", "FAILED", "NONE")
TREND = ("averages_in_order", "averages_rising", "near_year_high", "above_year_low", "leader", "prior_move")
PATTERN = ("base_length", "pullbacks", "smaller_each_time", "higher_lows", "first_pullback", "last_pullback", "level_unbroken")


@dataclass(frozen=True)
class Dip:
    """One pullback: from a high to the lowest low before the price turned up again."""
    high_at: int
    high: float
    low_at: int
    low: float

    @property
    def depth_pct(self) -> float:
        return (1 - self.low / self.high) * 100


def pullbacks(x: Series, start: int, t: int, size_pct: float, recovery: float) -> list[Dip]:
    """Every fall of `size_pct` or more between the two sessions. A pullback ends when the price has risen as much from its
    low and won back `recovery` of the fall: a small bounce on the way down belongs to the same pullback. The last one may
    still be under way."""
    out, high_at, low_at, down = [], start, start, False
    for i in range(start + 1, t + 1):
        if down:
            if x.l[i] <= x.l[low_at]:
                low_at = i
            elif x.h[i] >= max(x.l[low_at] * (1 + size_pct / 100), x.l[low_at] + recovery * (x.h[high_at] - x.l[low_at])):
                out.append(Dip(high_at, float(x.h[high_at]), low_at, float(x.l[low_at])))
                high_at, down = i, False
        elif x.h[i] >= x.h[high_at]:
            high_at = i
        elif x.l[i] <= x.h[high_at] * (1 - size_pct / 100):
            low_at, down = i, True
    if down:
        out.append(Dip(high_at, float(x.h[high_at]), low_at, float(x.l[low_at])))
    return out


@dataclass(frozen=True)
class Pattern:
    base: Base
    dips: list[Dip]
    level: float           # the high the last pullback began from; the top of the rest while there is none
    unbroken: bool         # no close above the level since
    volume_ratio: float    # average volume since that high ÷ the 50-day average when the rest began


def pattern(x: Series, t: int, s: Minervini) -> Pattern | None:
    """The rest known at the close of `t`."""
    b = base_at(x, t, s.max_base, s.move_sessions)
    if b is None:
        return None
    dips = pullbacks(x, b.start, t, max(s.dip_ranges * float(x.adr[t]), s.min_dip_pct), s.min_recovery)
    if not dips:
        return Pattern(b, [], b.level, True, b.volume_ratio)
    k, ref = dips[-1].high_at, float(x.v50[b.start])
    return Pattern(b, dips, dips[-1].high, bool(x.c[k:t + 1].max() <= dips[-1].high), float(x.v[k + 1:t + 1].mean()) / ref if ref > 0 else 1.0)


def trend(x: Series, t: int, b: Base, s: Minervini) -> dict[str, bool | None]:
    """The uptrend and the leadership the method asks for at the close of `t`. A recent listing is judged on the averages it
    has and on its high and low since it listed; without a year of prices it has no RS Rating (None: not counted)."""
    c, a = x.c[t], max(0, t - YEAR + 1)
    have = [k for k in RISING if np.isfinite(getattr(x, k)[t])]
    steps = [c, *(getattr(x, k)[t] for k in have)]
    past = [(getattr(x, k)[t], getattr(x, k)[t - RISING[k]]) for k in have if np.isfinite(getattr(x, k)[t - RISING[k]])]
    return {"averages_in_order": all(bool(p > q) for p, q in zip(steps, steps[1:])), "averages_rising": all(bool(now > then) for now, then in past),
            "near_year_high": bool(c >= x.h[a:t + 1].max() * (1 - s.below_high_pct / 100)), "above_year_low": bool(c >= x.l[a:t + 1].min() * (1 + s.above_low_pct / 100)),
            "leader": bool(x.rs[t] >= s.min_rs) if np.isfinite(x.rs[t]) else None, "prior_move": b.move_pct >= s.min_move_pct}


def holds(rules: dict[str, bool | None]) -> bool:
    """No rule fails; one that cannot be judged yet does not count against the stock."""
    return all(v is not False for v in rules.values())


def shape(p: Pattern, s: Minervini) -> dict[str, bool]:
    """The pattern itself. With no pullback nothing about pullbacks holds."""
    d = p.dips
    depth = [x.depth_pct for x in d]
    return {"base_length": p.base.sessions >= s.min_base, "pullbacks": len(d) >= s.min_dips,
            "smaller_each_time": len(d) > 1 and all(b < a for a, b in zip(depth, depth[1:])), "higher_lows": len(d) > 1 and all(b.low > a.low for a, b in zip(d, d[1:])),
            "first_pullback": bool(d) and depth[0] <= s.max_first_pct, "last_pullback": bool(d) and depth[-1] <= s.max_last_pct, "level_unbroken": p.unbroken}


def eligible(x: Series, t: int, s: Minervini) -> bool:
    """Within the page's own limits for traded value and price; the standard ones leave no stock out."""
    return bool(x.value_cr[t] >= s.min_value_cr and x.c[t] >= s.min_price)


def is_setup(x: Series, t: int, p: Pattern | None, s: Minervini, without: tuple[str, ...] = ()) -> bool:
    """`without`: rules of the pattern left out, for the historical check of what they add."""
    return p is not None and all(v for k, v in shape(p, s).items() if k not in without) and holds(trend(x, t, p.base, s))


def broke_out(x: Series, t: int, s: Minervini, without: tuple[str, ...] = ()) -> Pattern | None:
    """The pattern that session `t` broke: complete the evening before; the first close above its level."""
    if t < MIN_BARS or not x.c[t] > x.c[t - 1] or x.rs[t - 1] < s.min_rs:
        return None
    p = pattern(x, t - 1, s)
    return p if p and x.c[t] > p.level and is_setup(x, t - 1, p, s, without) else None


def score(passed: int, of: int, sessions: int, s: Minervini) -> dict[str, float]:
    """The longer the rest, the more points, as in the first method."""
    return score_of(passed, of, sessions, s.min_base, s.max_base - 1)


def stop_of(low: float, entry: float, s: Minervini) -> float:
    """The last pullback's low, but never further from `entry` than the method allows."""
    return max(low, entry * (1 - s.max_risk_pct / 100))


def read(x: Series, s: Minervini = Minervini(), t: int | None = None) -> dict | None:
    """One stock at the close of session `t` (the last by default). None with too little history."""
    t = len(x) - 1 if t is None else t
    if t < MIN_BARS:
        return None
    age = p = None
    for k in range(s.breakout_days):
        p = broke_out(x, t - k, s)
        if p:
            age = k
            break
    p = p or pattern(x, t - 1, s)
    if p is None:
        return None
    b, close = p.base, float(x.c[t])
    up, form = trend(x, t, b, s), shape(p, s)
    above = (close / p.level - 1) * 100                              # % above the level; negative is below it
    if age is not None:
        status = "FAILED" if above <= 0 else "EXTENDED" if above > s.extended_pct else "BREAKOUT"
    elif not holds(up):
        status = "NONE"
    elif not p.dips or above > 0:
        status = "RISING"
    else:
        status = "READY" if all(form.values()) and -above <= s.near_pct else "BUILDING"
    day = t - (age or 0)
    low = p.dips[-1].low if p.dips else b.low
    if age is None:
        low = min(low, float(x.l[t]))                                # today may have gone lower
    entry = close if age is not None else max(p.level, close)
    stop = stop_of(low, entry, s)
    broke = None if age is None else after_breakout(x, day, t, p.level, s.volume_ratio)
    checks = {**up, **form, "quieter": p.volume_ratio <= s.dry_ratio, "near_level": bool(-s.near_pct <= above <= s.extended_pct), "stop_distance": low >= stop, **breakout_checks(broke)}
    known, rs = [v for v in checks.values() if v is not None], float(x.rs[t])
    points = score(sum(known), len(known), b.sessions, s)
    year = max(0, t - YEAR + 1)
    return {
        "score": round(sum(points.values()), 1), "points": points,
        "as_of": x.dates[t], "status": status, "eligible": eligible(x, t, s), "close": _r(close), "level": _r(p.level), "to_level_pct": _r(-above),
        "checks": checks, "passed": sum(known), "of": len(known), "rs": int(rs) if np.isfinite(rs) else None,
        "breakout": broke,
        "stop": _r(stop), "risk_pct": _r((entry - stop) / entry * 100), "last_low": _r(low), "adr_pct": _r(x.adr[t]), "value_cr": _r(x.value_cr[t]),
        "return_3m_pct": _r((close / x.c[t - 63] - 1) * 100) if t >= 63 and x.c[t - 63] > 0 else None,
        "from_year_high_pct": _r((close / x.h[year:t + 1].max() - 1) * 100), "from_year_low_pct": _r((close / x.l[year:t + 1].min() - 1) * 100),
        "averages": {"sma50": _r(x.s50[t]), "sma150": _r(x.s150[t]), "sma200": _r(x.s200[t])},
        "dips": [{"high_day": x.dates[d.high_at], "high": _r(d.high), "low_day": x.dates[d.low_at], "low": _r(d.low), "depth_pct": _r(d.depth_pct)} for d in p.dips],
        "base": {"start": x.dates[b.start], "end": x.dates[b.end], "level": _r(b.level), "sessions": b.sessions, "full": b.full, "move_pct": _r(b.move_pct), "move_from": x.dates[b.move_from],
                 "low": _r(b.low), "depth_pct": _r(b.depth_pct), "held": _r(b.held), "volume_ratio": _r(p.volume_ratio)},
    }
