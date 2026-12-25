"""Livermore's pivotal point: a stock in a longer rise, stronger than the market, goes quiet in a narrow area near the top of
its rest. The top of that quiet area is the pivotal point, and a breakout is the first close above it.

What sets it apart from the first two methods is the level: the pivotal point lies INSIDE the rest, at the top of its last
tight area, not at the rest's highest high. And one warning candle is enough to hold a stock back.

As before everything is read up to the session BEFORE the one judged, so the level is known in advance.

  status      BREAKOUT   closed above the pivotal point within the last few sessions, and still above it
              EXTENDED   the same, but now well past it
              FAILED     closed above it within the last few sessions, and is back under it
              READY      every rule is met and the price is just under the pivotal point
              BUILDING   in a longer rise, stronger than the market and resting, but not every rule is met
              RISING     in a longer rise and stronger than the market, with no rest of two weeks yet
              NONE       not in a longer rise, or weaker than the market

The industry check and the volume of the breakout day are shown, not needed. The stop shown is a reference, not advice.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from app.technical.setups.common import (BROKE_WORDS, MIN_BARS, Base, Series, after_breakout, base_at, base_figures, breakout_checks, change, day_text, figure, holds, latest_breakout, one, reading, rising_200, signed,
                                         status_of, times_usual)
from app.technical.setups.minervini import Dip, pullbacks
from app.technical.setups.settings import Livermore

NEEDS = frozenset({"rs", "market", "group"})
QUIET = ["higher_lows", "quieter"]                       # one of the two is enough
FORM = ("base_length", "shape", "tight_area", "upper_half", "no_warning", "stop_distance")
SHAPES = {"shrinking": "pullbacks that shrink", "cup": "a cup with a handle", "box": "a flat box", "flag": "a flag after a fast rise", "triangle": "a triangle: lower highs and higher lows"}
WARNINGS = {"reversal": "a new high that closed near the day's low on heavy volume", "drop": "a wide fall on heavy volume", "gap": "a gap down on heavy volume"}


@dataclass(frozen=True)
class Area:
    """The last narrow area of a rest."""
    start: int
    top: float
    low: float


def tight_area(x: Series, t: int, s: Livermore) -> Area | None:
    """The longest run of sessions ending at `t` whose highest high and lowest low lie within a few average daily ranges."""
    room, found = s.tight_ranges * float(x.adr[t]) / 100, None
    top, low = -np.inf, np.inf
    for i in range(t, max(t - s.max_tight, -1), -1):
        top, low = max(top, float(x.h[i])), min(low, float(x.l[i]))
        if top / low - 1 > room:
            break
        if t - i + 1 >= s.min_tight:
            found = Area(i, top, low)
    return found


def shape_of(x: Series, b: Base, dips: list[Dip], s: Livermore) -> str | None:
    """The resting shape the price made, or None. The sources name the shapes; their measures are ours."""
    if b.sessions < s.min_base:
        return None
    lows, highs = x.l[b.start + 1:b.end + 1], x.h[b.start + 1:b.end + 1]
    n = len(lows)
    k, at = n // 2, int(np.argmin(lows)) / max(n - 1, 1)                 # where in the rest its low was made: 0 its start, 1 its end
    if len(dips) >= 2 and all(q.depth_pct < p.depth_pct and q.low > p.low for p, q in zip(dips, dips[1:])):
        return "shrinking"
    if n >= 30 and 12 <= b.depth_pct <= 35 and 0.2 <= at <= 0.75:
        return "cup"
    if b.depth_pct <= 15 and n >= 15:
        return "box"
    if n <= 25 and b.move_pct >= 25 and b.held >= 0.6:
        return "flag"
    if b.higher_lows and highs[-k:].max() < highs[:n - k].max():
        return "triangle"
    return None


def warning(x: Series, t: int, s: Livermore) -> tuple[str, int] | None:
    """The latest warning candle of the last few sessions: (kind, its session)."""
    for i in range(t, max(t - s.warning_days, 20), -1):
        span, vol, adr = float(x.h[i] - x.l[i]), times_usual(x, i), float(x.adr[i - 1])
        if vol is None or vol < s.heavy_volume or not x.c[i] < x.c[i - 1]:
            continue
        if x.h[i] >= x.h[i - 20:i].max() and span > 0 and (x.c[i] - x.l[i]) / span <= 0.25:
            return "reversal", i
        if x.o[i] < x.l[i - 1] and x.c[i] < x.l[i - 1]:
            return "gap", i
        if (1 - x.c[i] / x.c[i - 1]) * 100 >= adr:
            return "drop", i
    return None


def beats_market(x: Series, t: int) -> tuple[bool | None, dict]:
    """Ahead of the Nifty 500 over three months, or already over the last one ("starting to"). None without an index."""
    own, idx = {n: change(x.c, t, n) for n in (63, 21)}, {n: change(x.market, t, n) for n in (63, 21)}
    ahead = [own[n] > idx[n] for n in (63, 21) if own[n] is not None and idx[n] is not None]
    return (any(ahead) if ahead else None), {"own_3m": figure(own[63]), "market_3m": figure(idx[63]), "own_1m": figure(own[21]), "market_1m": figure(idx[21])}


@dataclass(frozen=True)
class Pattern:
    base: Base
    area: Area | None
    dips: list[Dip]
    level: float               # the pivotal point; the top of the rest while there is no tight area
    volume_ratio: float        # average volume of the tight area ÷ the 50-day average when the rest began


def pattern(x: Series, t: int, s: Livermore) -> Pattern | None:
    b = base_at(x, t, s.max_base, s.move_sessions)
    if b is None:
        return None
    a = tight_area(x, t, s)
    dips = pullbacks(x, b.start, t, max(1.25 * float(x.adr[t]), 3.0), 0.5)          # measured as in the second method
    ref = float(x.v50[b.start])
    return Pattern(b, a, dips, a.top if a else b.level, float(x.v[a.start:t + 1].mean()) / ref if a and ref > 0 else b.volume_ratio)


def trend(x: Series, t: int) -> dict[str, bool | None]:
    return {"rising_200": rising_200(x, t), "beats_market": beats_market(x, t)[0]}


def form(x: Series, t: int, p: Pattern, s: Livermore) -> dict[str, bool]:
    b, a = p.base, p.area
    return {"base_length": b.sessions >= s.min_base, "shape": shape_of(x, b, p.dips, s) is not None, "tight_area": a is not None,
            "upper_half": bool(a and a.top >= b.low + (b.level - b.low) / 2), "higher_lows": b.higher_lows, "quieter": p.volume_ratio <= s.dry_ratio,
            "no_warning": warning(x, t, s) is None, "stop_distance": bool(a and (1 - a.low / a.top) * 100 <= s.max_risk_pct)}


def eligible(x: Series, t: int, s: Livermore) -> bool:
    return bool(x.value_cr[t] >= s.min_value_cr and x.c[t] >= s.min_price)


def complete(f: dict[str, bool]) -> bool:
    return all(f[k] for k in FORM) and any(f[k] for k in QUIET)


def broke_out(x: Series, t: int, s: Livermore, without: tuple[str, ...] = ()) -> Pattern | None:
    """The pattern session `t` broke: complete the evening before; the first close above its level. `without`: rules left
    out, for the historical check of what they add."""
    if t < MIN_BARS or not x.c[t] > x.c[t - 1] or not holds(trend(x, t - 1)):
        return None
    a = tight_area(x, t - 1, s)
    if a is None or not x.c[t] > a.top:                              # the quick checks first: this runs for every past day
        return None
    p = pattern(x, t - 1, s)
    if p is None:
        return None
    f = form(x, t - 1, p, s)
    return p if complete({k: v or k in without for k, v in f.items()}) else None


def read(x: Series, s: Livermore = Livermore(), t: int | None = None) -> dict | None:
    """One stock at the close of session `t` (the last by default). None with too little history."""
    t = len(x) - 1 if t is None else t
    if t < MIN_BARS:
        return None
    p, age = latest_breakout(broke_out, x, t, s)
    p = p or pattern(x, t - 1, s)
    if p is None:
        return None
    day, close, b, a = t - (age or 0), float(x.c[t]), p.base, p.area
    up, f = trend(x, t), form(x, day - 1 if age is not None else t - 1, p, s)
    bad = warning(x, t, s)                                            # today's candle counts too
    f["no_warning"] = bad is None
    above = (close / p.level - 1) * 100
    status = status_of(age, above, s, trend=holds(up), rested=b.sessions >= s.min_base, complete=complete(f))
    entry = close if age is not None else max(p.level, close)
    low = min(a.low if a else b.low, float(x.l[t]) if age is None else np.inf)
    stop = max(low, entry * (1 - s.max_risk_pct / 100))
    broke = None if age is None else after_breakout(x, day, t, p.level, s.volume_ratio)
    against, group = beats_market(x, t)[1], x.group[t]
    checks = {**up, **f, "stop_distance": low >= stop - 1e-9, "near_level": bool(-s.near_pct <= above <= s.extended_pct),
              "group_rising": bool(group >= s.min_group_pct) if np.isfinite(group) else None, **breakout_checks(broke)}
    shape = shape_of(x, b, p.dips, s)
    return reading(
        x, t, status=status, eligible=eligible(x, t, s), level=p.level, checks=checks, sessions=b.sessions, shortest=s.min_base, longest=s.max_base - 1, broke=broke, stop=stop, entry=entry,
        base=base_figures(x, b, volume_ratio=figure(p.volume_ratio), higher_lows=b.higher_lows), averages={"ema10": x.e10, "ema21": x.e21, "sma50": x.s50, "sma200": x.s200},
        shape=shape, area={"start": x.dates[a.start], "end": x.dates[b.end], "top": figure(a.top), "low": figure(a.low), "sessions": b.end - a.start + 1, "width_pct": figure((a.top / a.low - 1) * 100)} if a else None,
        warning={"kind": bad[0], "date": x.dates[bad[1]]} if bad else None, against=against, group_pct=figure(group, 0), low=figure(low))


def lacking(k: dict) -> list[str]:
    """The checks still missing for READY, in the order of the page."""
    out = [c for c in ("base_length", "shape", "tight_area", "upper_half") if not k[c]]
    if not any(k[c] for c in QUIET):
        out += QUIET
    return out + [c for c in ("no_warning", "near_level", "stop_distance") if not k[c]]


def tell(r: dict, s: dict) -> list[tuple[str, str, str]]:
    """The method's own checks: (key, label, its own number and the limit)."""
    b, a, g, ag, k = r["base"], r["area"], r["group_pct"], r["against"], r["checks"]
    entry = r["close"] if r["breakout"] else max(r["level"], r["close"])
    far = (entry - r["low"]) / entry * 100
    return [
        ("rising_200", "In a longer rise", "Listed too recently for a 200-day average; not counted" if k["rising_200"] is None else f"Close against a rising 200-day average of ₹{r['averages']['sma200']:,.2f}"),
        ("beats_market", "Stronger than the market", "The index is not known; not counted" if k["beats_market"] is None else
         f"3 months {signed(ag['own_3m'])} against {signed(ag['market_3m'])} for the Nifty 500; 1 month {signed(ag['own_1m'])} against {signed(ag['market_1m'])}. Ahead in one of them wanted"),
        ("group_rising", "Its industry rising too", "Too few stocks in its industry to say; not counted" if g is None else f"{g:.0f}% of the industry's stocks are above their 50-day average; {s['min_group_pct']:g}% or more wanted. Not needed for a status"),
        ("base_length", "Long enough rest", f"{b['sessions']}{' or more' if b['full'] else ''} sessions since {day_text(b['start'])}; {s['min_base']} or more wanted"),
        ("shape", "A known resting shape", f"Looks like {SHAPES[r['shape']]}" if r["shape"] else "None of the five shapes the method knows"),
        ("tight_area", "A quiet, narrow area", f"The last {a['sessions']} sessions lie within {a['width_pct']:.1f}%, for a stock that moves {r['adr_pct']:.1f}% on an average day; at most {s['tight_ranges']:g} daily ranges wanted" if a else f"The last {s['min_tight']} sessions moved over more than {s['tight_ranges']:g} average daily ranges"),
        ("upper_half", "In the upper half of the rest", f"The rest runs from ₹{b['low']:,.2f} to ₹{b['level']:,.2f}; the narrow area's top {'is ₹' + format(a['top'], ',.2f') if a else 'is not there yet'}"),
        ("higher_lows", "Rising lows", "The later half of the rest against the earlier half. This or quieter volume is needed"),
        ("quieter", "Quieter volume", f"{'In the narrow area' if a else 'In the later half'} {b['volume_ratio'] * 100:.0f}% of the 50-day average when the rest began; {s['dry_ratio'] * 100:.0f}% or less wanted. This or rising lows is needed"),
        ("no_warning", "No warning candle", f"{day_text(r['warning']['date'])}: {WARNINGS[r['warning']['kind']]}" if r["warning"] else f"None in the last {s['warning_days']} sessions"),
        ("near_level", "Close to the pivotal point", f"{one(abs(r['to_level_pct']))}% {'below' if r['to_level_pct'] >= 0 else 'above'} it; within {s['near_pct']:g}% below or {s['extended_pct']:g}% above wanted"),
        ("stop_distance", "Reference stop not too far", f"The {'narrow area' if a else 'rest'}'s low, ₹{r['low']:,.2f}, is {far:.1f}% away; {s['max_risk_pct']:g}% or less wanted, 5% or less is called good" + ("" if k["stop_distance"] else f". The stop shown is held at {s['max_risk_pct']:g}%")),
    ]


# ── its words elsewhere: Explain, the Opportunities lists ────────────────────────────────────────────────────────────
MISSING = {"rising_200": "a close above a rising 200-day average", "beats_market": "a stock ahead of the market", "group_rising": "an industry that is rising too", "base_length": "a long enough rest", "shape": "a known resting shape",
           "tight_area": "a quiet, narrow area", "upper_half": "a narrow area in the upper half of the rest", "higher_lows": "rising lows", "quieter": "quieter volume", "no_warning": "no warning candle in the last sessions",
           "near_level": "a close near the pivotal point", "stop_distance": "a reference stop close enough", **BROKE_WORDS}
TREND = ("rising_200", "beats_market")
LEVEL, STOP = "the top of the last narrow area inside the rest", "the low of the narrow area"
MARKET = "sma200"                                        # LPDF: only while the market itself is rising


def why(r: dict) -> tuple[list[str], str, dict]:
    """For the Opportunities lists: why it is listed, what would end it, its own columns."""
    b, a, ag = r["base"], r["area"], r["against"]
    lines = [f"above a rising 200-day average and resting for {b['sessions']} sessions, in {SHAPES[r['shape']]}" if r["shape"] else f"above a rising 200-day average and resting for {b['sessions']} sessions",
             f"quiet for the last {a['sessions']} sessions, within {a['width_pct']:.1f}%" if a else None,
             f"over 3 months {signed(ag['own_3m'])} against {signed(ag['market_3m'])} for the Nifty 500, over 1 month {signed(ag['own_1m'])} against {signed(ag['market_1m'])}" if ag["market_1m"] is not None else None]
    return lines, "a close under the narrow area, or a warning candle, ends the setup", {"rs": r["rs"], "shape": SHAPES.get(r["shape"]), "group_pct": r["group_pct"]}
