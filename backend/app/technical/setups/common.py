"""What every setup reads: one stock's daily bars with their averages, and the base (the rest after a rise).

Bars are COMPLETED, split-adjusted sessions (as in opportunities/structure.py, whose Daily, ema and sma are reused).
Every function takes the index `t` of a session and reads nothing after it, so the same code gives today's reading and
a past day's.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date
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

    def __init__(self, d: Daily, rs: np.ndarray | None = None, market: np.ndarray | None = None, group: np.ndarray | None = None, results: list[dict] | None = None):
        """What some methods read beside the bars (around.py), each at every close, NaN where unknown: `rs` the stock's RS
        Rating, `market` the Nifty 500, `group` the share of its industry above the 50-day average. `results` holds its
        quarters, oldest first, each with the day it was public by."""
        none = np.full(len(d.close), np.nan)
        self.d, self.dates = d, d.dates
        self.rs, self.market, self.group = (none if a is None else a for a in (rs, market, group))
        self.results = results or []
        self.o, self.h, self.l, self.c, self.v = d.open, d.high, d.low, d.close, d.volume

    def __len__(self) -> int:
        return len(self.c)

    @cached_property
    def e10(self): return ema(self.c, 10)
    @cached_property
    def e20(self): return ema(self.c, 20)
    @cached_property
    def e21(self): return ema(self.c, 21)
    @cached_property
    def s50(self): return sma(self.c, 50)
    @cached_property
    def s100(self): return sma(self.c, 100)
    @cached_property
    def s150(self): return sma(self.c, 150)
    @cached_property
    def s200(self): return sma(self.c, 200)
    @cached_property
    def v50(self): return sma(self.v, 50)
    @cached_property
    def v30(self): return sma(self.v, 30)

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


def base_at(x: Series, t: int, max_base: int, move_sessions: int, since: int = 0) -> Base | None:
    """The base known at the close of `t`, or None without enough bars. Its top is the highest high of the last
    `max_base` sessions. It begins at the first session that came within one average daily range of that top: a small
    new high inside a range must not restart the count. A base of under 2 sessions has no halves to compare.
    `since`: nothing before this session belongs to the rest."""
    if t < 40 or not np.isfinite(x.adr[t]):
        return None
    lo = min(max(since, t - max_base + 1, 0), t)
    top = float(x.h[lo:t + 1].max())
    tol = min(max(float(x.adr[t]), 2.0), 6.0) / 100
    p = lo + int(np.argmax(x.h[lo:t + 1] >= top * (1 - tol)))
    m0 = max(0, p - move_sessions)
    f = m0 + int(np.argmin(x.l[m0:p + 1]))
    origin = float(x.l[f])
    if origin <= 0:
        return None
    n, full = t - p, p == lo and not lo == since > 0
    move = (top / origin - 1) * 100
    if n < 2:
        return Base(p, t, top, n, full, move, f, float(x.l[t]), 0.0, 1.0, False, 1.0, 1.0, False)
    lows, rng, vol = x.l[p + 1:t + 1], x.range_pct[p + 1:t + 1], x.v[p + 1:t + 1]
    k = n // 2                                         # the later half; an odd middle session goes to the earlier one
    low, before = float(lows.min()), float(rng[:n - k].mean())
    ref = float(x.v50[p]) if np.isfinite(x.v50[p]) else 0.0
    return Base(p, t, top, n, full, move, f, low, (top - low) / top * 100, 1 - (top - low) / max(top - origin, 1e-9),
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


def after_breakout(x: Series, day: int, t: int, level: float, wanted_volume: float, floor: float | None = None) -> dict:
    """What the breakout of session `day` looked like and, when `t` is back at or under the level, when it fell back.
    `floor`: a method that buys next to one candle gives up at a close under that candle's low, not under the level."""
    lost = (lambda i: x.c[i] <= level) if floor is None else (lambda i: x.c[i] < floor)
    vol = times_usual(x, day)
    out = {"date": x.dates[day], "age": t - day, "close": figure(x.c[day]), "above_pct": figure((x.c[day] / level - 1) * 100), "volume_ratio": figure(vol),
           "strong_volume": bool(vol and vol >= wanted_volume), "fell_back": None, **({} if floor is None else {"floor": figure(floor)})}
    if lost(t):
        i = t
        while i - 1 > day and lost(i - 1):
            i -= 1
        out["fell_back"] = {"date": x.dates[i], "sessions": i - day, "close": figure(x.c[i]), "volume_ratio": figure(times_usual(x, i)), "lowest": figure(x.l[i:t + 1].min())}
    return out


def breakout_checks(broke: dict | None) -> dict[str, bool | None]:
    """Whether the breakout had the volume and still holds; None, not counted, before there is one."""
    return {"breakout_volume": broke and broke["strong_volume"], "holds_level": broke and broke["fell_back"] is None}


def change(a: np.ndarray, t: int, n: int) -> float | None:
    """Change over `n` sessions, %; None when either end is unknown."""
    if t < n or not (np.isfinite(a[t]) and np.isfinite(a[t - n]) and a[t - n] > 0):
        return None
    return float(a[t] / a[t - n] - 1) * 100


def latest_breakout(broke_out, x: Series, t: int, s) -> tuple[object | None, int | None]:
    """(the pattern that broke, sessions since) for the newest breakout still listed at `t`; (None, None) without one."""
    for k in range(s.breakout_days):
        if p := broke_out(x, t - k, s):
            return p, k
    return None, None


def newest(broke_out, pattern, ready, x: Series, t: int, s) -> tuple[object | None, int | None]:
    """For the methods that act at one candle: the newest breakout and its age, or the pattern of today and None. A breakout that
    failed gives way to a candle printed since that is `ready`: the stock can be acted on again."""
    p, age = latest_breakout(broke_out, x, t, s)
    if p is not None and (x.c[t] >= p.floor or (q := pattern(x, t, s)) is None or q.day <= t - age or not ready(x, t, q, s)):
        return p, age
    return pattern(x, t, s), None


def status_of(age: int | None, above: float, s, *, trend: bool, rested: bool, complete: bool) -> str:
    """`above`: the close over the level, %. `trend`: the first part of the method holds. `rested`: a long enough rest."""
    if age is not None:
        return "FAILED" if above <= 0 else "EXTENDED" if above > s.extended_pct else "BREAKOUT"
    if not trend:
        return "NONE"
    if not rested or above > 0:
        return "RISING"
    return "READY" if complete and -above <= s.near_pct else "BUILDING"


def holds(rules: dict[str, bool | None]) -> bool:
    """A rule that cannot be judged is not held against a stock."""
    return all(v is not False for v in rules.values())


def reading(x: Series, t: int, *, status: str, eligible: bool, level: float, checks: dict[str, bool | None], sessions: int, shortest: int, longest: int, broke: dict | None,
            stop: float, entry: float, base: dict, averages: dict[str, np.ndarray], **own) -> dict:
    """What every method's reading holds, as the page and the lists use it; `own` adds what only this one has."""
    close, known = float(x.c[t]), [v for v in checks.values() if v is not None]
    points = score_of(sum(known), len(known), sessions, shortest, longest)
    return {
        "score": round(sum(points.values()), 1), "points": points, "as_of": x.dates[t], "status": status, "eligible": eligible, "close": figure(close), "level": figure(level),
        "to_level_pct": figure((1 - close / level) * 100), "checks": checks, "passed": sum(known), "of": len(known), "rs": int(x.rs[t]) if np.isfinite(x.rs[t]) else None, "breakout": broke,
        "stop": figure(stop), "risk_pct": figure((entry - stop) / entry * 100), "adr_pct": figure(x.adr[t]), "value_cr": figure(x.value_cr[t]), "return_3m_pct": figure(change(x.c, t, 63)),
        "averages": {k: figure(a[t]) for k, a in averages.items()}, "base": base, **own,
    }


def base_figures(x: Series, b: Base, **more) -> dict:
    """A rest as stored: its dates, not its indexes."""
    return {"start": x.dates[b.start], "end": x.dates[b.end], "level": figure(b.level), "sessions": b.sessions, "full": b.full, "move_pct": figure(b.move_pct), "move_from": x.dates[b.move_from],
            "low": figure(b.low), "depth_pct": figure(b.depth_pct), "held": figure(b.held), "volume_ratio": figure(b.volume_ratio), **more}


def told(rules, r: dict, s: dict) -> list[dict]:
    """Every check of a reading with its own number and the limit it was held against, in reading order. `rules.tell` gives the
    method's own ones; the two about the breakout day are the same for all."""
    b, none = r["breakout"], "No breakout yet; not counted"
    after = [("breakout_volume", "Enough volume on the breakout day", none if not b else f"{'Not known' if b['volume_ratio'] is None else format(b['volume_ratio'], '.1f') + ' times'} the 50-day average; {s['volume_ratio']:g} or more wanted"),
             ("holds_level", f"Still above {getattr(rules, 'HOLD', 'the level')}", none if not b else f"Closed {'' if 'floor' in b else 'back '}under it on {day_text(b['fell_back']['date'])}" if b["fell_back"] else f"Since the breakout on {day_text(b['date'])}")]
    return [{"key": k, "label": label, "ok": r["checks"][k], "detail": detail} for k, label, detail in (*rules.tell(r, s), *after)]


BROKE_WORDS = {"breakout_volume": "enough volume on the breakout day", "holds_level": "a close still above the level"}


def day_text(iso: str) -> str:
    d = date.fromisoformat(iso)
    return f"{d.day} {d:%b %Y}"


def signed(v: float | None) -> str:
    return "not known" if v is None else f"{v:+.1f}%".replace("-", "−")


def one(v: float) -> str:
    """One decimal, as the page rounds it: 1.65 is 1.7."""
    return f"{v + 1e-9:.1f}"


def figure(v, n: int = 2) -> float | None:
    """A figure as stored; None when there is none."""
    return None if v is None or not np.isfinite(v) else round(float(v), n)
