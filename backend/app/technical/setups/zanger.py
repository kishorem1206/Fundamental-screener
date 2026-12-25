"""Zanger's momentum breakout: a company whose profit and sales grew by half or more, a share price that leads the market, and
a tight rest with rising lows. A breakout is the first close above the top of that rest, or of its handle.

It is the only method here that reads the business, so a stock can have the whole chart and still not be ready. When the
growth is not known it is never called ready either: the first filter cannot be left out.

  status      BREAKOUT   closed above the level within the last few sessions, and still above it
              EXTENDED   the same, but now more than 5% past it: the method no longer buys there
              FAILED     back at or under the level. The method leaves at once, without waiting for a stop
              READY      every rule is met and the price is just under the level
              BUILDING   a leader in an uptrend and resting, but not every rule is met (often the growth)
              RISING     a leader in an uptrend, with no rest long enough yet
              NONE       not a leader, or not in an uptrend

Quieter volume before the breakout and twice the usual volume on the day are shown as checks. As in every method the rest is
read up to the evening before. The stop shown is a reference, not advice.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date

import numpy as np

from app.technical.setups.common import (BROKE_WORDS, MIN_BARS, Base, Series, after_breakout, base_at, base_figures, breakout_checks, change, day_text, figure, holds, latest_breakout, one, reading, signed,
                                         status_of)
from app.technical.setups.minervini import Dip, pullbacks
from app.technical.setups.settings import Zanger

NEEDS = frozenset({"rs", "results"})
FORM = ("growth", "base_length", "tight", "higher_lows")
POLE_SESSIONS = 21


def growth(x: Series, t: int, s: Zanger) -> dict | None:
    """The newest quarter that was public at the close of `t`, unless it is too old to describe the business now."""
    day = x.dates[t]
    q = next((r for r in reversed(x.results) if r["public"] <= day), None)
    return q if q and (date.fromisoformat(day) - date.fromisoformat(q["quarter"])).days <= s.max_result_age else None


def grew(q: dict | None, s: Zanger) -> bool | None:
    """Profit per share and sales both up by the wanted share, in a quarter with a profit. A profit after a loss has no rate
    and counts as grown. None when it is not known."""
    if q is None:
        return None
    return bool(q["profit"] and (q["turned"] or (q["profit_growth"] or 0) >= s.min_growth_pct) and q["sales_growth"] is not None and q["sales_growth"] >= s.min_growth_pct)


@dataclass(frozen=True)
class Pattern:
    base: Base
    handle: Dip | None         # the last pullback, when it began in the upper part of the rest
    level: float               # the handle's high, else the top of the rest
    low: float                 # the low the stop is measured from: the handle's, else that of the rest
    flag: bool                 # a rest of under two weeks after a steep rise


def pattern(x: Series, t: int, s: Zanger) -> Pattern | None:
    b = base_at(x, t, s.max_base, s.move_sessions)
    if b is None:
        return None
    dips = pullbacks(x, b.start, t, max(1.25 * float(x.adr[t]), 3.0), 0.5)          # measured as in the second method
    last = dips[-1] if len(dips) > 1 else None
    handle = last if last and last.high >= b.low + s.upper_part * (b.level - b.low) else None
    pole = change(x.h, b.start, min(POLE_SESSIONS, b.start)) if b.start else None
    flag = s.short_base <= b.sessions < s.min_base and pole is not None and pole >= s.pole_pct and b.depth_pct <= s.max_tight_pct
    return Pattern(b, handle, handle.high if handle else b.level, handle.low if handle else b.low, flag)


def trend(x: Series, t: int, s: Zanger) -> dict[str, bool | None]:
    """A recent listing is judged on the averages it has; without a year of prices it has no RS Rating (None: not counted)."""
    steps = [getattr(x, k)[t] for k in ("s50", "s150", "s200") if np.isfinite(getattr(x, k)[t])]
    return {"averages_in_order": all(bool(p > q) for p, q in zip(steps, steps[1:])) if len(steps) > 1 else None, "above_50": bool(x.c[t] > x.s50[t]), "leader": bool(x.rs[t] >= s.min_rs) if np.isfinite(x.rs[t]) else None}


def form(x: Series, t: int, p: Pattern, s: Zanger) -> dict[str, bool | None]:
    b = p.base
    return {"growth": grew(growth(x, t, s), s), "base_length": b.sessions >= s.min_base or p.flag, "tight": b.depth_pct <= s.max_tight_pct or bool(p.handle and p.handle.depth_pct <= s.max_tight_pct),
            "higher_lows": b.higher_lows, "quieter": b.volume_ratio <= s.dry_ratio}


def complete(f: dict[str, bool | None]) -> bool:
    return all(f[k] is True for k in FORM)                                          # growth that is not known is not enough


def broke_out(x: Series, t: int, s: Zanger, without: tuple[str, ...] = ()) -> Pattern | None:
    """The pattern session `t` broke: complete the evening before; the first close above its level. `without`: rules left out,
    for the historical check of what they add."""
    if t < MIN_BARS or not x.c[t] > x.c[t - 1] or not holds(trend(x, t - 1, s)) or ("growth" not in without and not grew(growth(x, t - 1, s), s)):
        return None
    p = pattern(x, t - 1, s)
    if p is None or not x.c[t] > p.level or x.c[t - 1] > p.level:
        return None
    f = form(x, t - 1, p, s)
    return p if complete({k: True if k in without else v for k, v in f.items()}) else None


def eligible(x: Series, t: int, s: Zanger) -> bool:
    return bool(x.value_cr[t] >= s.min_value_cr and x.c[t] >= s.min_price)


def stop_of(low: float, entry: float, s: Zanger) -> float:
    return max(low, entry * (1 - s.max_risk_pct / 100))


def read(x: Series, s: Zanger = Zanger(), t: int | None = None) -> dict | None:
    """One stock at the close of session `t` (the last by default). None with too little history."""
    t = len(x) - 1 if t is None else t
    if t < MIN_BARS:
        return None
    p, age = latest_breakout(broke_out, x, t, s)
    p = p or pattern(x, t - 1, s)
    if p is None:
        return None
    day, close, b = t - (age or 0), float(x.c[t]), p.base
    up, f, q = trend(x, t, s), form(x, day - 1 if age is not None else t - 1, p, s), growth(x, t, s)
    f["growth"] = grew(q, s)                                                        # a result that came out since counts at once
    above = (close / p.level - 1) * 100
    status = status_of(age, above, s, trend=holds(up), rested=b.sessions >= s.min_base or p.flag, complete=complete(f))
    entry = close if age is not None else max(p.level, close)
    low = min(p.low, float(x.l[t]) if age is None else np.inf)
    stop = stop_of(low, entry, s)
    broke = None if age is None else after_breakout(x, day, t, p.level, s.volume_ratio)
    checks = {"growth": f.pop("growth"), **up, **f, "near_level": bool(-s.near_pct <= above <= s.extended_pct), **breakout_checks(broke)}
    return reading(
        x, t, status=status, eligible=eligible(x, t, s), level=p.level, checks=checks, sessions=b.sessions, shortest=s.short_base, longest=s.max_base - 1, broke=broke, stop=stop, entry=entry,
        base=base_figures(x, b, higher_lows=b.higher_lows), averages={"sma50": x.s50, "sma150": x.s150, "sma200": x.s200},
        growth={k: figure(v, 1) if isinstance(v, float) else v for k, v in q.items()} if q else None, handle={"start": x.dates[p.handle.high_at], "high": figure(p.handle.high), "low": figure(p.handle.low), "depth_pct": figure(p.handle.depth_pct)} if p.handle else None,
        flag=p.flag, low=figure(low))


def lacking(k: dict) -> list[str]:
    """The checks still missing for READY, in the order of the page."""
    return [c for c in (*FORM, "near_level") if not k[c]]


def quarter_text(iso: str) -> str:
    d = date.fromisoformat(iso)
    return f"{d:%b %Y} quarter"


def growth_text(q: dict) -> str:
    profit = "a profit after a loss" if q["turned"] else "a loss" if not q["profit"] else f"profit per share {signed(q['profit_growth'])}" if q["profit_growth"] is not None else "profit growth not known"
    return f"{quarter_text(q['quarter'])}: {profit}, sales {signed(q['sales_growth'])}"


def tell(r: dict, s: dict) -> list[tuple[str, str, str]]:
    """The method's own checks: (key, label, its own number and the limit)."""
    b, q, h, a, k = r["base"], r["growth"], r["handle"], r["averages"], r["checks"]
    have = [(n, a[f"sma{n}"]) for n in (50, 150, 200) if a[f"sma{n}"] is not None]
    return [
        ("growth", "Growing fast", f"{growth_text(q)}. {s['min_growth_pct']:g}% or more in both wanted, against a year before" if q else "No recent quarter to compare with a year before. Not known, so the stock cannot be called ready"),
        ("averages_in_order", "Averages in order", (", ".join(f"{n}-day ₹{v:,.2f}" for n, v in have) + "; each above the next wanted") if k["averages_in_order"] is not None else "Listed too recently for a 150-day average; not counted"),
        ("above_50", "Above its 50-day average", f"Close ₹{r['close']:,.2f} against ₹{a['sma50']:,.2f}"),
        ("leader", "Leading the market", "Listed too recently for an RS Rating; not counted" if r["rs"] is None else f"RS Rating {r['rs']}; {s['min_rs']} or more wanted"),
        ("base_length", "Long enough rest", f"{b['sessions']}{' or more' if b['full'] else ''} sessions since {day_text(b['start'])}; {s['min_base']} or more wanted, or {s['short_base']} for a flag after a rise of {s['pole_pct']:g}% within a month"),
        ("tight", "A tight rest", f"{b['depth_pct']:.1f}% deep" + (f"; its last pullback {h['depth_pct']:.1f}%" if h else "") + f". One of the two at {s['max_tight_pct']:g}% or less wanted"),
        ("higher_lows", "Rising lows", "The later half of the rest against the earlier half"),
        ("quieter", "Quieter volume", f"Later volume is {b['volume_ratio'] * 100:.0f}% of the 50-day average when the rest began; {s['dry_ratio'] * 100:.0f}% or less wanted. Not needed for a status"),
        ("near_level", "Close to the level", f"{one(abs(r['to_level_pct']))}% {'below' if r['to_level_pct'] >= 0 else 'above'} it; within {s['near_pct']:g}% below or {s['extended_pct']:g}% above wanted"),
    ]


# ── its words elsewhere: Explain, the Opportunities lists ────────────────────────────────────────────────────────────
MISSING = {"growth": "a quarter with fast enough growth in profit and sales", "averages_in_order": "a 50-day average above the 150-day and that above the 200-day", "above_50": "a close above the 50-day average", "leader": "a high enough RS Rating",
           "base_length": "a long enough rest", "tight": "a tight enough rest", "higher_lows": "rising lows", "quieter": "quieter volume", "near_level": "a close near the level", **BROKE_WORDS}
TREND = ("averages_in_order", "above_50", "leader")
LEVEL, STOP = "the top of the rest, or of its handle when there is one", "the low of the rest, or of its handle"
MARKET = "sma50"                                         # ZPDF: green above a rising 50-day average, red below it


def why(r: dict) -> tuple[list[str], str, dict]:
    """For the Opportunities lists: why it is listed, what would end it, its own columns."""
    b, q, h = r["base"], r["growth"], r["handle"]
    lines = [growth_text(q) if q else "growth not known", f"RS Rating {r['rs']}, with its averages in order" if r["rs"] is not None else "listed for under a year, so without an RS Rating",
             f"rested for {b['sessions']} sessions, {b['depth_pct']:.0f}% deep, with rising lows" + (f"; the last pullback was {h['depth_pct']:.0f}%" if h else "")]
    return lines, "a close under the 50-day average, or a weaker quarter, ends the setup", {"rs": r["rs"], "profit_growth": "from a loss" if q and q["turned"] else q and q["profit_growth"], "sales_growth": q and q["sales_growth"]}
