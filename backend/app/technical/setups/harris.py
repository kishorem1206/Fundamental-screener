"""Harris's pullback: a leading stock falls back to a level it held before, and one candle shows the selling pausing or being
taken up. The level to close above is that candle's high; the candle's low is where the method gives up.

The other methods wait for a rest to break upwards. This one acts inside the fall, so its numbers are those of one candle.

  the pullback   3% or more from the high it began at, within the last 60 sessions. Once half of a fall is won back that pullback
                 is over, and the next one is read from the high after it. 12 to 20% is what the method likes best (shown)
  the level      within 3% of the 10- or 21-day exponential, the 50-, 100- or 200-day average, or a high that was closed above
                 since. The day's low is measured, and the day has to close at or above it
  the candle     tail       went under the level and came back: lower tail 1.5 times the body or more, close in the top third
                 gap        opened under the close before, touched the level, closed higher than it opened, in the top third
                 reversal   went under the low of the day before and closed in the top third, higher than the day before
                 inside     stayed inside the range of the day before
                 tight      the narrowest day of ten, and at most two thirds of an average one
                 It counts for three sessions, as long as its low is not touched and its high is not closed above

  status      BREAKOUT   closed above the candle's high within the last few sessions, and not under its low since
              EXTENDED   the same, but more than 5% past that high
              FAILED     closed under the candle's low
              READY      a leader in an uptrend, pulled back to a level, with a candle that still counts
              BUILDING   the same without the candle, or with one too wide for the stop
              RISING     a leader in an uptrend that has not pulled back, or is between two levels
              NONE       not a leader, or not above a rising 50-day average

The stop shown is a reference, not advice.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from app.technical.setups.common import BROKE_WORDS, MIN_BARS, SLOPE_200, Base, Series, after_breakout, base_figures, breakout_checks, day_text, figure, holds, newest, one, reading, times_usual
from app.technical.setups.settings import Harris
from app.technical.setups.zanger import growth, growth_text

NEEDS = frozenset({"rs", "results"})
CANDLES = {"tail": "Demand tail", "gap": "Gap-down reversal", "reversal": "Upside reversal", "inside": "Inside day", "tight": "Tight day"}
QUIET = ("inside", "tight")                              # the selling pauses; in the other three it is taken up
AVERAGES = {"ema10": ("e10", "10-day average"), "ema21": ("e21", "21-day average"), "sma50": ("s50", "50-day average"), "sma100": ("s100", "100-day average"), "sma200": ("s200", "200-day average")}
SWING = 10                                               # an earlier high: the highest of this many sessions on both sides
LONG_FALL = 30                                           # the score's length points are full at this many sessions since the high
OWN_REST = True                                          # Explain: this method words its fall itself


@dataclass(frozen=True)
class Held:
    """The level the price came back to."""
    name: str
    price: float
    gap_pct: float             # the day's low from it: below zero when it went under


@dataclass(frozen=True)
class Pattern:
    base: Base                 # from the high the fall began at
    top: float                 # the highest high of 60 sessions, which can be an earlier one
    held: Held | None
    day: int                   # the candle's session; without a candle the session read
    kind: str | None
    level: float               # its high
    low: float

    @property
    def floor(self) -> float:
        return self.low


def old_high(x: Series, t: int, s: Harris) -> int:
    """The session of the highest high of the last 60: what the way back up is measured to."""
    lo = max(t - s.max_base + 1, 0)
    return t - int(np.argmax(x.h[lo:t + 1][::-1]))                                  # the latest of equal highs


def fall(x: Series, t: int, s: Harris) -> Base:
    """The pullback under way at `t`, from the high it began at; the rise before it as in the other methods."""
    lo, p = max(t - s.max_base + 1, 0), old_high(x, t, s)
    while p < t - 1:
        q = p + 1 + int(np.argmin(x.l[p + 1:t + 1]))
        if q == t:
            break
        r = t - int(np.argmax(x.h[q + 1:t + 1][::-1]))
        if x.h[r] - x.l[q] < s.min_recovery * (x.h[p] - x.l[q]):
            break
        p = r                                                                       # won back: the next pullback begins here
    m0 = max(0, p - s.move_sessions)
    f = m0 + int(np.argmin(x.l[m0:p + 1]))
    top, origin, n = float(x.h[p]), float(x.l[f]), t - p
    low = float(x.l[p + 1:t + 1].min()) if n else float(x.l[t])
    down = [i for i in range(p + 1, t + 1) if x.c[i] < x.c[i - 1]]
    usual = float(x.v50[p]) if np.isfinite(x.v50[p]) else 0.0
    return Base(p, t, top, n, p == lo > 0, (top / origin - 1) * 100 if origin > 0 else 0.0, f, low, (1 - low / top) * 100 if n else 0.0, 1 - (top - low) / max(top - origin, 1e-9) if n else 1.0, False, 1.0,
                float(x.v[down].mean()) / usual if down and usual > 0 else 1.0, False)      # the volume of the falling days only


def earlier_highs(x: Series, t: int, top: int, s: Harris) -> list[float]:
    """Highs of the last half year that stood out, were closed above later, and lie before the high the fall began at."""
    out = []
    for i in range(max(t - s.move_sessions, SWING), top - SWING):
        if x.h[i] == x.h[i - SWING:i + SWING + 1].max() and x.c[i + 1:top + 1].max() > x.h[i]:
            out.append(float(x.h[i]))
    return out


def held_at(x: Series, t: int, top: int, s: Harris) -> list[Held]:
    """The levels the day came within reach of and closed at or above, the one nearest to its low first."""
    found = [(name, float(getattr(x, k)[t])) for k, name in AVERAGES.values() if np.isfinite(getattr(x, k)[t])] + [("earlier high", v) for v in earlier_highs(x, t, top, s)]
    near = [Held(name, v, (float(x.l[t]) / v - 1) * 100) for name, v in found if v > 0 and x.c[t] >= v and x.l[t] <= v * (1 + s.near_support_pct / 100)]
    return sorted(near, key=lambda h: abs(h.gap_pct))


def candle(x: Series, t: int, held: list[Held], s: Harris) -> tuple[str, Held] | None:
    """What the candle of session `t` shows and at which level, the strongest reading first. A dip under a level and back is read
    at the level it went under."""
    o, h, l, c, before = (float(a[i]) for a, i in ((x.o, t), (x.h, t), (x.l, t), (x.c, t), (x.c, t - 1)))
    span, under = h - l, next((g for g in held if g.gap_pct < 0), None)
    if span <= 0 or not held:
        return None                                                                 # one price all day: locked, or hardly traded
    strong, body, adr = (h - c) / span <= s.close_top, abs(c - o), float(x.adr[t])
    if strong and c > o and under and before - o >= before * max(s.gap_pct, s.gap_ranges * adr) / 100:
        return "gap", under
    if strong and under and min(o, c) - l >= s.tail_body * body:
        return "tail", under
    if strong and l < x.l[t - 1] and c > before and c > o:
        return "reversal", held[0]
    if h <= x.h[t - 1] and l >= x.l[t - 1]:
        return "inside", held[0]
    if x.range_pct[t] <= s.tight_range * adr and x.range_pct[t] <= x.range_pct[max(t - s.tight_days + 1, 0):t + 1].min():
        return "tight", held[0]
    return None


def pattern(x: Series, t: int, s: Harris) -> Pattern | None:
    """The newest candle that still counts at the close of `t`; without one, the fall and the level it is at now."""
    if t < 40 or not np.isfinite(x.adr[t]):
        return None
    for k in range(t, max(t - s.trigger_days, MIN_BARS - 1), -1):
        b = fall(x, k, s)
        if b.depth_pct < s.min_pullback_pct or (k < t and (x.c[k + 1:t + 1].max() > x.h[k] or x.l[k + 1:t + 1].min() < x.l[k])):
            continue
        if found := candle(x, k, held_at(x, k, b.start, s), s):
            kind, held = found
            return Pattern(b, float(x.h[old_high(x, k, s)]), held, k, kind, float(x.h[k]), float(x.l[k]))
    b = fall(x, t, s)
    return Pattern(b, float(x.h[old_high(x, t, s)]), next(iter(held_at(x, t, b.start, s)), None), t, None, float(x.h[t]), float(x.l[t]))


def trend(x: Series, t: int, s: Harris) -> dict[str, bool | None]:
    return {"leader": bool(x.rs[t] >= s.min_rs) if np.isfinite(x.rs[t]) else None,
            "uptrend": bool(x.c[t] > x.s50[t] and (t < 49 + SLOPE_200 or x.s50[t] > x.s50[t - SLOPE_200]))}


def width_pct(p: Pattern) -> float:
    """How far the candle's low is under its high: the stop, measured from the level."""
    return (1 - p.low / p.level) * 100


def form(p: Pattern, s: Harris) -> dict[str, bool | None]:
    return {"pulled_back": p.base.depth_pct >= s.min_pullback_pct, "at_level": p.held is not None, "candle": p.kind is not None, "small_candle": width_pct(p) <= s.max_risk_pct if p.kind else None}


def ready(x: Series, t: int, p: Pattern, s: Harris) -> bool:
    return p.kind is not None and holds(trend(x, t, s)) and holds(form(p, s))


def broke_out(x: Series, t: int, s: Harris, without: tuple[str, ...] = ()) -> Pattern | None:
    """The candle whose high session `t` closed above for the first time. A day that went under its low first is not counted:
    the stop would have been met. `without`: rules left out, for the historical check."""
    if t < MIN_BARS + 1 or not x.c[t] > x.c[t - 1] or not holds({k: v for k, v in trend(x, t - 1, s).items() if k not in without}):
        return None
    p = pattern(x, t - 1, s)
    return p if p and x.c[t] > p.level and x.l[t] >= p.low and holds(form(p, s)) else None


def eligible(x: Series, t: int, s: Harris) -> bool:
    return bool(x.value_cr[t] >= s.min_value_cr and x.c[t] >= s.min_price)


def stop_of(low: float, entry: float, s: Harris) -> float:
    return max(low, entry * (1 - s.max_risk_pct / 100))


def reward(top: float, entry: float, stop: float) -> float | None:
    """The way back to the old high, for each rupee down to the stop."""
    return max(top - entry, 0.0) / (entry - stop) if entry > stop else None


def read(x: Series, s: Harris = Harris(), t: int | None = None) -> dict | None:
    """One stock at the close of session `t` (the last by default). None with too little history."""
    t = len(x) - 1 if t is None else t
    if t < MIN_BARS:
        return None
    p, age = newest(broke_out, pattern, ready, x, t, s)
    if p is None:
        return None
    day, close, b, up, f = t - (age or 0), float(x.c[t]), p.base, trend(x, t, s), form(p, s)
    above = (close / p.level - 1) * 100
    broke = None if age is None else after_breakout(x, day, t, p.level, s.volume_ratio, p.low)
    if broke:
        status = "FAILED" if broke["fell_back"] else "EXTENDED" if above > s.extended_pct else "BREAKOUT"
    elif not holds(up):
        status = "NONE"
    else:
        status = "RISING" if not (f["pulled_back"] and f["at_level"]) else "READY" if p.kind and f["small_candle"] else "BUILDING"
    entry = close if age is not None else max(p.level, close)
    stop = stop_of(p.low, entry, s)
    vol, times, q = times_usual(x, p.day) if p.kind else None, reward(p.top, p.level, stop_of(p.low, p.level, s)), growth(x, t, s)
    checks = {
        **up, **f, "deep_enough": s.deep_from <= b.depth_pct <= s.deep_to, "quiet_fall": b.volume_ratio <= s.dry_ratio if b.sessions else None,
        "candle_volume": None if vol is None else vol <= 1 if p.kind in QUIET else vol > 1, "reward": times >= s.min_reward if p.kind and times is not None else None,
        "growing": bool(q["profit"] and (q["turned"] or (q["profit_growth"] or 0) > 0) and (q["sales_growth"] or 0) > 0) if q else None, **breakout_checks(broke)}
    return reading(
        x, t, status=status, eligible=eligible(x, t, s), level=p.level, checks=checks, sessions=b.sessions, shortest=0, longest=LONG_FALL, broke=broke, stop=stop, entry=entry,
        base=base_figures(x, b), averages={k: getattr(x, a) for k, (a, _) in AVERAGES.items()}, low=figure(p.low), old_high=figure(p.top), kind=p.kind,
        candle={"date": x.dates[p.day], "high": figure(p.level), "low": figure(p.low), "width_pct": figure(width_pct(p)), "volume_ratio": figure(vol)} if p.kind else None,
        held={"name": p.held.name, "price": figure(p.held.price), "gap_pct": figure(p.held.gap_pct)} if p.held else None, reward=figure(times, 1) if p.kind else None,
        area={"start": x.dates[p.day], "end": x.dates[p.day], "top": figure(p.level), "low": figure(p.low), "sessions": 1, "width_pct": figure(width_pct(p))} if p.kind else None,
        growth={a: figure(v, 1) if isinstance(v, float) else v for a, v in q.items()} if q else None)


def lacking(k: dict) -> list[str]:
    """The checks still missing for READY, in the order of the page."""
    return [c for c in ("pulled_back", "at_level", "candle", "small_candle") if k[c] is False]


def held_text(h: dict) -> str:
    """The day's low against the level, in words."""
    name, gap = f"{'the' if h['name'] != 'earlier high' else 'an'} {h['name']}", h["gap_pct"]
    return f"{name} at ₹{h['price']:,.2f}: the low {'touched it' if abs(gap) < 0.05 else f'went {one(-gap)}% under it' if gap < 0 else f'stayed {one(gap)}% above it'}"


def tell(r: dict, s: dict) -> list[tuple[str, str, str]]:
    """The method's own checks: (key, label, its own number and the limit)."""
    b, a, k, c, h, q = r["base"], r["averages"], r["checks"], r["candle"], r["held"], r["growth"]
    quiet = r["kind"] in QUIET
    return [
        ("leader", "Leading the market", "Listed too recently for an RS Rating; not counted" if r["rs"] is None else f"RS Rating {r['rs']}; {s['min_rs']} or more wanted"),
        ("uptrend", "In an uptrend", f"Close ₹{r['close']:,.2f}, 50-day average ₹{a['sma50']:,.2f}. Above it wanted, and the average higher than {SLOPE_200} sessions ago"),
        ("pulled_back", "Pulled back", f"{b['depth_pct']:.1f}% from ₹{b['level']:,.2f} on {day_text(b['start'])} to its lowest since; {s['min_pullback_pct']:g}% or more wanted"),
        ("at_level", "At a level it held before", f"On {day_text(c['date']) if c else 'the last day'}, {held_text(h)}. Within {s['near_support_pct']:g}% and a close at or above it wanted" if h else f"The last low is not within {s['near_support_pct']:g}% of an average or an earlier high that it closed above"),
        ("candle", "A candle that shows the selling pause or be taken up", f"{CANDLES[r['kind']]} on {day_text(c['date'])}" if c else f"No such candle in the last {s['trigger_days']} sessions"),
        ("small_candle", "That candle is not too wide", f"{c['width_pct']:.1f}% from its high to its low; {s['max_risk_pct']:g}% or less wanted. The method likes less than an average day, here {r['adr_pct']:.1f}%" if c else "No candle yet; not counted"),
        ("deep_enough", "Depth the method likes best", f"{b['depth_pct']:.1f}%; {s['deep_from']:g} to {s['deep_to']:g}% wanted. Not needed for a status"),
        ("quiet_fall", "Little volume on the way down", f"Falling days had {b['volume_ratio'] * 100:.0f}% of the 50-day average at the high; {s['dry_ratio'] * 100:.0f}% or less wanted. Not needed for a status" if k["quiet_fall"] is not None else "No fall yet; not counted"),
        ("candle_volume", "Volume of the candle", f"{'Not known' if c['volume_ratio'] is None else format(c['volume_ratio'], '.1f') + ' times'} the 50-day average; {'less than usual wanted, as the day is a pause' if quiet else 'more than usual wanted, as the day is a turn'}. Not needed for a status" if c else "No candle yet; not counted"),
        ("reward", "Room back to the high", f"Up to ₹{r['old_high']:,.2f}, the highest of {s['max_base']} sessions: {r['reward']:.1f} times the way down to the stop; {s['min_reward']:g} or more wanted. Not needed for a status" if r["reward"] is not None else "No candle yet; not counted"),
        ("growing", "Company growing", f"{growth_text(q)}. Both up on a year before wanted. Not needed for a status" if q else "No recent quarter to compare with a year before; not counted"),
    ]


# ── its words elsewhere: Explain, the Opportunities lists ────────────────────────────────────────────────────────────
MISSING = {"leader": "a high enough RS Rating", "uptrend": "a close above a rising 50-day average", "pulled_back": "a pullback that is deep enough to count", "at_level": "a low close to a level it held before", "candle": "a candle that shows the selling pause or be taken up", "small_candle": "a candle narrow enough for the stop",
           "deep_enough": "the depth the method likes best", "quiet_fall": "little volume on the way down", "candle_volume": "fitting volume on the day of the candle", "reward": "enough room back to the high", "growing": "growing profit and sales",
           **BROKE_WORDS, "holds_level": "a close still above the low of the candle"}
TREND = ("leader", "uptrend")
LEVEL, STOP = "the high of the candle at the end of the pullback, or of the last day while there is none", "the low of the candle"
HOLD = "the candle's low"                                # what a breakout has to hold, where it is not the level itself
MARKET = "ema21"                                         # HPDF: the market has to be above its 21-day average


def why(r: dict) -> tuple[list[str], str, dict]:
    """For the Opportunities lists: why it is listed, what would end it, its own columns."""
    b, c, h = r["base"], r["candle"], r["held"]
    lines = [f"fell {b['depth_pct']:.0f}% from its high in {b['sessions']} session{'' if b['sessions'] == 1 else 's'}. {CANDLES[r['kind']]} on {day_text(c['date'])} at {held_text(h)}",
             f"RS Rating {r['rs']}, above a rising 50-day average" if r["rs"] is not None else "listed for under a year, so without an RS Rating; above a rising 50-day average",
             f"the way back to the high is {r['reward']:.1f} times the way down to the stop" if r["reward"] is not None else None]
    return lines, "a price under the low of the candle ends the setup", {"rs": r["rs"], "candle": CANDLES[r["kind"]], "held": h["name"], "reward": r["reward"]}
