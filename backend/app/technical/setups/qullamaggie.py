"""The Qullamaggie breakout: a strong rise, a tight rest above the averages, then a close above the top of the rest.

The base is read up to the session BEFORE the one judged, so the level is known before the day that may break it.

  status      BREAKOUT   closed above the level within the last few sessions, and still above it
              EXTENDED   the same, but now well past the level
              FAILED     closed above the level within the last few sessions, and is back under it
              READY      every check passes and the price is just under the level
              BUILDING   a rest is under way, but it is not long or tight enough yet, or the price is too far under the level
              RISING     a strong rise with no rest yet
              NONE       no strong rise, or the averages are lost

A rest lasts two weeks to two months; one of five to nine sessions counts only when very tight (all three signs). The
score orders the list: the share of checks passed, plus more for a longer rest. It is not a forecast (history.py).

The stop shown is a reference (the breakout day's low, or the last three sessions' low before one), not advice.
"""
from __future__ import annotations

from dataclasses import asdict

import numpy as np

from app.technical.setups.common import MIN_BARS, Base, Series, base_at, rising_200
from app.technical.setups.settings import CHECK_POINTS, LENGTH_POINTS, Qullamaggie

STATUSES = ("BREAKOUT", "READY", "BUILDING", "RISING", "EXTENDED", "FAILED", "NONE")


def _r(v, n: int = 2):
    return None if v is None or not np.isfinite(v) else round(float(v), n)


def eligible(x: Series, t: int, s: Qullamaggie) -> bool:
    """Moves enough and trades enough for the method. NaN (too few bars) fails."""
    return bool(x.adr[t] >= s.min_adr_pct and x.value_cr[t] >= s.min_value_cr)


def in_trend(x: Series, t: int) -> bool:
    """Above the 10- and 20-day exponential and the 50-day simple average, and above a rising 200-day one if it exists."""
    return bool(x.c[t] > x.e10[t] and x.c[t] > x.e20[t] and x.c[t] > x.s50[t] and rising_200(x, t) is not False)


def signs(b: Base, s: Qullamaggie) -> dict[str, bool]:
    return {"higher_lows": b.higher_lows, "tighter": b.range_ratio <= s.tight_ratio, "quieter": b.volume_ratio <= s.dry_ratio}


def shortest(s: Qullamaggie) -> int:
    return min(s.short_base, s.min_base)


def is_base(b: Base | None, s: Qullamaggie) -> bool:
    """A strong rise followed by a rest, still perhaps a short one, that kept most of it."""
    return b is not None and b.move_pct >= s.min_move_pct and b.sessions >= shortest(s) and b.held >= s.min_held


def long_enough(b: Base, s: Qullamaggie) -> bool:
    """Two weeks or more, or shorter when very tight."""
    return b.sessions >= s.min_base or (b.sessions >= shortest(s) and all(signs(b, s).values()))


def is_setup(b: Base | None, s: Qullamaggie) -> bool:
    return is_base(b, s) and long_enough(b, s) and sum(signs(b, s).values()) >= s.min_signs


def score(passed: int, of: int, sessions: int, s: Qullamaggie) -> dict[str, float]:
    """Points for the checks passed and for the length of the rest: none at the shortest rest allowed, all at the longest
    (`max_base` sessions with the top itself, so one fewer after it), rising evenly between."""
    lo, hi = shortest(s), s.max_base - 1
    return {"checks": round(CHECK_POINTS * passed / max(of, 1), 1), "length": round(LENGTH_POINTS * min(max((sessions - lo) / max(hi - lo, 1), 0.0), 1.0), 1)}


def broke_out(x: Series, t: int, s: Qullamaggie) -> Base | None:
    """The base that session `t` broke: a setup, in trend, the evening before; the first close above its level."""
    if t < MIN_BARS or not x.c[t] > x.c[t - 1] or not in_trend(x, t - 1):
        return None
    b = base_at(x, t - 1, s.max_base, s.move_sessions)
    return b if is_setup(b, s) and x.c[t] > b.level else None        # the level is a high, so no earlier close was above it


def read(x: Series, s: Qullamaggie = Qullamaggie(), t: int | None = None) -> dict | None:
    """One stock at the close of session `t` (the last by default). None with too little history."""
    t = len(x) - 1 if t is None else t
    if t < MIN_BARS:
        return None
    age = b = None
    for k in range(s.breakout_days):
        b = broke_out(x, t - k, s)
        if b:
            age = k
            break
    b = b or base_at(x, t - 1, s.max_base, s.move_sessions)
    if b is None:
        return None
    close, trend, tight = float(x.c[t]), in_trend(x, t), signs(b, s)
    above = (close / b.level - 1) * 100                              # % above the level; negative is below it
    strong = b.move_pct >= s.min_move_pct
    if age is not None:
        status = "FAILED" if above <= 0 else "EXTENDED" if above > s.extended_pct else "BREAKOUT"
    elif not (strong and trend):
        status = "NONE"
    elif b.sessions < shortest(s) or above > 0:                       # above an unfinished rest: it is simply still rising
        status = "RISING"
    elif not is_base(b, s):
        status = "NONE"                                              # gave back too much of the rise
    else:
        status = "READY" if is_setup(b, s) and -above <= s.near_pct else "BUILDING"
    day = t - (age or 0)
    stop = float(x.l[day]) if age is not None else float(x.l[t - 2:t + 1].min())
    entry = close if age is not None else max(b.level, close)
    risk = (entry - stop) / entry * 100
    adr, vol = float(x.adr[t]), float(x.v[day] / x.v50[day - 1]) if x.v50[day - 1] > 0 else None
    above_200 = rising_200(x, t)
    checks = {
        "prior_move": strong, "short_averages": bool(close > x.e10[t] and close > x.e20[t]), "above_50": bool(close > x.s50[t]),
        "rising_200": above_200, "base_length": long_enough(b, s), "held_gain": b.held >= s.min_held, **tight,
        "near_level": bool(-s.near_pct <= above <= s.extended_pct), "stop_distance": bool(np.isfinite(adr) and adr > 0 and risk <= s.max_risk_adr * adr),
    }
    known = [v for v in checks.values() if v is not None]
    points = score(sum(known), len(known), b.sessions, s)
    return {
        "score": round(sum(points.values()), 1), "points": points,
        "as_of": x.dates[t], "status": status, "eligible": eligible(x, t, s), "close": _r(close), "level": _r(b.level),
        "to_level_pct": _r(-above), "checks": checks, "passed": sum(known), "of": len(known), "signs": sum(tight.values()),
        "breakout": None if age is None else {"date": x.dates[day], "age": age, "volume_ratio": _r(vol), "strong_volume": bool(vol and vol >= s.volume_ratio)},
        "stop": _r(stop), "risk_pct": _r(risk), "risk_adr": _r(risk / adr) if adr > 0 else None,
        "adr_pct": _r(adr), "value_cr": _r(x.value_cr[t]), "return_3m_pct": _r((close / x.c[t - 63] - 1) * 100) if t >= 63 and x.c[t - 63] > 0 else None,
        "averages": {"ema10": _r(x.e10[t]), "ema20": _r(x.e20[t]), "sma50": _r(x.s50[t]), "sma200": _r(x.s200[t])},
        "base": {**{k: _r(v) if isinstance(v, float) else v for k, v in asdict(b).items()},
                 "start": x.dates[b.start], "end": x.dates[b.end], "move_from": x.dates[b.move_from]},
    }
