"""The Blueprint swing: a leading stock in the right part of its price cycle rests for two weeks or more, comes back to an average
that carries it, and one candle there gives a level and a stop that are close together.

Like Harris's method it acts at one candle, but only inside a rest, only on that candle's own day, and it asks first where the stock
is in its cycle: "it's not just what happens, it's where it happens".

  the cycle    from the 50- and the 200-day average, see `cycle`. Only the end of phase 1 and phase 2 count
  the rest     since the highest high of 66 sessions: 10 sessions or more, and 35% deep at most
  the average  the 21-day exponential or the 50-day one; for a stock that moves 4% a day or more also the 10-day exponential. The low
               comes within half an average day of it, and the close is not more than that under it
  the candle   shakeout   went under the lows of the week before, or under a key average, and closed in the top third: the lower tail is
                          half of the day or more, the body 45% at most
               gap        opened well under the close before and near the low of the day, closed higher than it opened, in the top 40%
               trigger    two thirds of an average day or less, and the narrowest of ten or inside the day before

  status      BREAKOUT   closed above the candle's high within the last few sessions, and not under its low since
              EXTENDED   the same, but more than 5% past that high
              FAILED     closed under the candle's low
              READY      every rule holds and the candle is that of the last day
              BUILDING   resting at a key average without such a candle, or with one whose stop would be too wide
              RISING     a leader in the right phase that has not rested long enough, fell too far, or is away from its averages
              NONE       another phase, or not a leader

The stop shown is a reference, not advice.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from app.technical.setups.common import BROKE_WORDS, MIN_BARS, SLOPE_200, Base, Series, after_breakout, base_figures, breakout_checks, day_text, figure, holds, newest, one, reading
from app.technical.setups.harris import Held, held_text
from app.technical.setups.settings import Blueprint

NEEDS = frozenset({"rs", "market"})
CANDLES = {"trigger": "Trigger bar", "shakeout": "Shakeout tail", "gap": "Gap-down reversal"}
AVERAGES = {"ema10": ("e10", "10-day average"), "ema21": ("e21", "21-day average"), "sma50": ("s50", "50-day average"), "sma200": ("s200", "200-day average")}
CYCLE = {"1": "phase 1, building a base", "1L": "late phase 1, a base near its highs", "2E": "early phase 2, an uptrend that has just begun", "2": "phase 2, an uptrend", "3": "phase 3, a top forming", "4": "phase 4, a downtrend"}
RIGHT = ("1L", "2E", "2")
YEAR = 252
OWN_REST = True                                          # Explain: this method words its rest itself


@dataclass(frozen=True)
class Pattern:
    base: Base
    held: Held | None
    day: int                   # the candle's session; without a candle the session read
    kind: str | None
    level: float               # its high
    low: float

    @property
    def floor(self) -> float:
        return self.low


def cycle(x: Series, t: int, s: Blueprint) -> str | None:
    """The phase at `t`, from where the price, the 50-day and the 200-day average lie. None without a 200-day average.

      2    price and 50-day average above a rising 200-day average;  2E when the 50-day one crossed it within the last 63 sessions
      1L   price above a 200-day average that is not rising yet, the 50-day one rising, and the price near the high of the year
      1    around a 200-day average that has gone flat, or above it without being near the high
      3    the 50-day average still above the 200-day one, but the price under it, or the 200-day one no longer rising
      4    the rest: under a falling 200-day average"""
    if t < 199 or not np.isfinite(x.s200[t]):
        return None
    k = min(SLOPE_200, t - 199)
    slope = (x.s200[t] / x.s200[t - k] - 1) * 100 if k else 0.0
    above, over = bool(x.c[t] > x.s200[t]), bool(x.s50[t] > x.s200[t])
    first = max(t - s.early_sessions, 199)
    crossed = over and bool((x.s50[first:t + 1] <= x.s200[first:t + 1]).any())
    if above and over and (slope > 0 or not k):
        return "2E" if crossed else "2"
    if above and (not over or crossed):
        near = x.c[t] >= float(x.h[max(t - YEAR + 1, 0):t + 1].max()) * (1 - s.near_high_pct / 100)
        return "1L" if near and x.s50[t] > x.s50[t - SLOPE_200] else "1"
    if over:
        return "3"
    return "1" if slope > -s.flat_pct else "4"


def rest(x: Series, t: int, s: Blueprint) -> Base:
    """What followed the highest high of the last 66 sessions."""
    lo = max(t - s.max_base + 1, 0)
    p = t - int(np.argmax(x.h[lo:t + 1][::-1]))                                     # the latest of equal highs
    m0 = max(0, p - s.move_sessions)
    f = m0 + int(np.argmin(x.l[m0:p + 1]))
    top, origin, n, low = float(x.h[p]), float(x.l[f]), t - p, float(x.l[p:t + 1].min())
    usual = float(x.v50[p]) if np.isfinite(x.v50[p]) else 0.0
    return Base(p, t, top, n, p == lo > 0, (top / origin - 1) * 100 if origin > 0 else 0.0, f, low, (1 - low / top) * 100 if n else 0.0, 1 - (top - low) / max(top - origin, 1e-9) if n else 1.0, False, 1.0,
                float(x.v[p + 1:t + 1].mean()) / usual if n and usual > 0 else 1.0, False)


def held_at(x: Series, t: int, s: Blueprint) -> Held | None:
    """The key average the day came to: the 10-day one first for a fast stock, then the 21-day, then the 50-day."""
    reach = s.near_ranges * float(x.adr[t]) / 100
    for k in ("ema10", "ema21", "sma50") if x.adr[t] >= s.fast_adr_pct else ("ema21", "sma50"):
        a, name = float(getattr(x, AVERAGES[k][0])[t]), AVERAGES[k][1]
        if a > 0 and x.l[t] <= a * (1 + reach) and x.c[t] >= a * (1 - reach):
            return Held(name, a, (float(x.l[t]) / a - 1) * 100)
    return None


def candle(x: Series, t: int, s: Blueprint) -> str | None:
    """What the candle of session `t` is, the strongest reading first."""
    o, h, l, c, before = (float(a[i]) for a, i in ((x.o, t), (x.h, t), (x.l, t), (x.c, t), (x.c, t - 1)))
    span, adr = h - l, float(x.adr[t])
    if span <= 0:
        return None                                                                 # one price all day: locked, or hardly traded
    under = l < x.l[max(t - s.week, 0):t].min() or any(l < a[t] <= c for a in (x.e10, x.e21, x.s50) if np.isfinite(a[t]))
    if under and (h - c) / span <= s.close_top and min(o, c) - l >= s.tail_share * span and abs(c - o) <= s.max_body * span:
        return "shakeout"
    if before - o >= before * max(s.gap_pct, s.gap_ranges * adr) / 100 and (o - l) / span <= s.open_low and c > o and (h - c) / span <= s.gap_close_top:
        return "gap"
    if x.range_pct[t] <= s.tight_range * adr and (x.range_pct[t] <= x.range_pct[max(t - s.tight_days + 1, 0):t + 1].min() or (h <= x.h[t - 1] and l >= x.l[t - 1])):
        return "trigger"
    return None


def pattern(x: Series, t: int, s: Blueprint) -> Pattern | None:
    """The newest candle that still counts at the close of `t`; without one, the rest as it stands."""
    if t < 40 or not np.isfinite(x.adr[t]):
        return None
    for k in range(t, max(t - s.trigger_days, MIN_BARS - 1), -1):
        if k < t and (x.c[k + 1:t + 1].max() > x.h[k] or x.l[k + 1:t + 1].min() < x.l[k]):
            continue
        if (kind := candle(x, k, s)) and (held := held_at(x, k, s)):
            return Pattern(rest(x, k, s), held, k, kind, float(x.h[k]), float(x.l[k]))
    return Pattern(rest(x, t, s), held_at(x, t, s), t, None, float(x.h[t]), float(x.l[t]))


def trend(x: Series, t: int, s: Blueprint) -> dict[str, bool | None]:
    """A stock too new for a 200-day average is read from the 50-day one: above it, and it rising."""
    phase = cycle(x, t, s)
    young = bool(x.c[t] > x.s50[t] and (t < 49 + SLOPE_200 or x.s50[t] > x.s50[t - SLOPE_200]))
    return {"right_phase": young if phase is None else phase in RIGHT, "leader": bool(x.rs[t] >= s.min_rs) if np.isfinite(x.rs[t]) else None}


def width_pct(p: Pattern) -> float:
    """How far the candle's low is under its high: the stop, measured from the level."""
    return (1 - p.low / p.level) * 100


def widest_pct(kind: str, adr: float, s: Blueprint) -> float:
    """The widest stop the method takes: one average day for a trigger bar, one and a half for the others, never over 6%."""
    return min((s.trigger_stop if kind == "trigger" else s.other_stop) * adr, s.max_risk_pct)


def form(x: Series, p: Pattern, s: Blueprint) -> dict[str, bool | None]:
    adr = float(x.adr[p.day])
    return {"base_length": p.base.sessions >= s.min_base, "base_depth": p.base.depth_pct <= s.max_depth_pct, "at_average": p.held is not None, "candle": p.kind is not None,
            "small_candle": width_pct(p) <= widest_pct(p.kind, adr, s) if p.kind else None, "not_extended": bool(x.c[p.day] <= x.e10[p.day] * (1 + s.away_ranges * adr / 100))}


def ready(x: Series, t: int, p: Pattern, s: Blueprint) -> bool:
    return p.kind is not None and holds(trend(x, t, s)) and holds(form(x, p, s))


def broke_out(x: Series, t: int, s: Blueprint, without: tuple[str, ...] = ()) -> Pattern | None:
    """The candle whose high session `t` closed above for the first time. A day that went under its low first is not counted (the stop
    would have been met), nor one that opened well past the high (the method cancels its order then: "gapped"). `without`: rules
    left out, for the historical check."""
    if t < MIN_BARS + 1 or not x.c[t] > x.c[t - 1]:
        return None
    p = pattern(x, t - 1, s)
    if p is None or p.kind is None or not (x.c[t] > p.level and x.l[t] >= p.low):
        return None
    rules = {**trend(x, t - 1, s), **form(x, p, s), "gapped": bool(x.o[t] <= p.level * (1 + s.max_gap_pct / 100))}
    return p if holds({k: v for k, v in rules.items() if k not in without}) else None


def eligible(x: Series, t: int, s: Blueprint) -> bool:
    return bool(x.value_cr[t] >= s.min_value_cr and x.c[t] >= s.min_price)


def stop_of(low: float, entry: float, s: Blueprint) -> float:
    return max(low, entry * (1 - s.max_risk_pct / 100))


def rs_line_high(x: Series, start: int, t: int) -> bool | None:
    """The stock divided by the Nifty 500 made its high of the year after the price made its own: it rests while the market gives
    way. On the day of the price's high itself it says little, and the reference does not count that either."""
    lo = max(t - YEAR + 1, 0)
    line = x.c[lo:t + 1] / x.market[lo:t + 1]
    if t < YEAR // 2 or np.isfinite(line).sum() < YEAR // 2:
        return None
    return bool(lo + int(np.nanargmax(line)) > start)


def big_gap(x: Series, t: int, s: Blueprint) -> int | None:
    """The newest day of the last 90 that opened well above the close before on twice the usual volume, with no close back at or under
    that close since."""
    for i in range(t, max(t - s.gap_window, 30), -1):
        before = float(x.c[i - 1])
        if x.v[i] >= s.gap_volume * x.v30[i - 1] > 0 and x.o[i] - before >= before * max(s.gap_pct, s.gap_ranges * float(x.adr[i - 1])) / 100 and x.c[i:t + 1].min() > before:
            return i
    return None


def read(x: Series, s: Blueprint = Blueprint(), t: int | None = None) -> dict | None:
    """One stock at the close of session `t` (the last by default). None with too little history."""
    t = len(x) - 1 if t is None else t
    if t < MIN_BARS:
        return None
    p, age = newest(broke_out, pattern, ready, x, t, s)
    if p is None:
        return None
    day, close, b, up, f = t - (age or 0), float(x.c[t]), p.base, trend(x, t, s), form(x, p, s)
    above = (close / p.level - 1) * 100
    broke = None if age is None else after_breakout(x, day, t, p.level, s.volume_ratio, p.low)
    if broke:
        status = "FAILED" if broke["fell_back"] else "EXTENDED" if above > s.extended_pct else "BREAKOUT"
    elif not holds(up):
        status = "NONE"
    else:
        status = "RISING" if not (f["base_length"] and f["base_depth"] and f["at_average"]) else "READY" if p.kind and f["small_candle"] and f["not_extended"] else "BUILDING"
    entry = close if age is not None else max(p.level, close)
    stop = stop_of(p.low, entry, s)
    i, adr, usual = p.day, float(x.adr[p.day]), float(x.v30[p.day])
    span, vol, gap = float(x.h[i] - x.l[i]), float(x.v[i]) / usual if usual > 0 else None, big_gap(x, t, s)
    checks = {
        **up, **f, "rs_line": rs_line_high(x, b.start, t), "quiet_day": vol < 1 if p.kind and vol is not None else None, "strong_close": bool((x.h[i] - x.c[i]) / span <= s.close_top) if p.kind and span > 0 else None,
        "tight_stop": width_pct(p) <= (s.trigger_tight if p.kind == "trigger" else s.other_tight) * adr if p.kind else None, "big_gap": gap is not None, **breakout_checks(broke)}
    return reading(
        x, t, status=status, eligible=eligible(x, t, s), level=p.level, checks=checks, sessions=b.sessions, shortest=s.min_base, longest=s.max_base - 1, broke=broke, stop=stop, entry=entry,
        base=base_figures(x, b), averages={k: getattr(x, a) for k, (a, _) in AVERAGES.items()}, low=figure(p.low), kind=p.kind, cycle=cycle(x, t, s),
        candle={"date": x.dates[i], "high": figure(p.level), "low": figure(p.low), "width_pct": figure(width_pct(p)), "volume_ratio": figure(vol)} if p.kind else None,
        held={"name": p.held.name, "price": figure(p.held.price), "gap_pct": figure(p.held.gap_pct)} if p.held else None, widest_pct=figure(widest_pct(p.kind, adr, s)) if p.kind else None,
        twice=figure(p.level + 2 * (p.level - stop_of(p.low, p.level, s))) if p.kind else None, gap_day=None if gap is None else {"date": x.dates[gap], "open_pct": figure((x.o[gap] / x.c[gap - 1] - 1) * 100), "volume_ratio": figure(x.v[gap] / x.v30[gap - 1])},
        area={"start": x.dates[i], "end": x.dates[i], "top": figure(p.level), "low": figure(p.low), "sessions": 1, "width_pct": figure(width_pct(p))} if p.kind else None)


def lacking(k: dict) -> list[str]:
    """The checks still missing for READY, in the order of the page."""
    return [c for c in ("base_length", "base_depth", "at_average", "candle", "small_candle", "not_extended") if k[c] is False]


def phase_text(r: dict) -> str:
    return "Too new for a 200-day average, so read from its 50-day average" if r["cycle"] is None else CYCLE[r["cycle"]][0].upper() + CYCLE[r["cycle"]][1:]


def tell(r: dict, s: dict) -> list[tuple[str, str, str]]:
    """The method's own checks: (key, label, its own number and the limit)."""
    b, a, k, c, h, g = r["base"], r["averages"], r["checks"], r["candle"], r["held"], r["gap_day"]
    none, trigger = "No candle yet; not counted", r["kind"] == "trigger"
    long = "" if a["sma200"] is None else f", 200-day average ₹{a['sma200']:,.2f}"
    return [
        ("right_phase", "In the right part of its cycle", f"{phase_text(r)}: close ₹{r['close']:,.2f}, 50-day average ₹{a['sma50']:,.2f}{long}. Late phase 1 or phase 2 wanted"),
        ("leader", "Leading the market", "Listed too recently for an RS Rating; not counted" if r["rs"] is None else f"RS Rating {r['rs']}; {s['min_rs']} or more wanted"),
        ("base_length", "Rested long enough", f"{b['sessions']} session{'' if b['sessions'] == 1 else 's'} since the high of ₹{b['level']:,.2f} on {day_text(b['start'])}; {s['min_base']} or more wanted, and a longer rest scores more"),
        ("base_depth", "Rest not too deep", f"{b['depth_pct']:.1f}% from its high to its low; {s['max_depth_pct']:g}% or less wanted"),
        ("at_average", "At a key average", f"On {day_text(c['date']) if c else 'the last day'}, {held_text(h)}. A low that reaches it and a close around it or above wanted, give or take half an average day" if h else f"The last day was not within half an average day of its 21- or 50-day average{', nor of its 10-day one' if r['adr_pct'] >= s['fast_adr_pct'] else ''}"),
        ("candle", "An entry candle", f"{CANDLES[r['kind']]} on {day_text(c['date'])}" if c else "None on the last day" if s["trigger_days"] == 1 else f"None in the last {s['trigger_days']} sessions"),
        ("small_candle", "The stop is not too wide", f"{c['width_pct']:.1f}% from the high of the candle to its low; {r['widest_pct']:.1f}% or less wanted, as an average day moves {r['adr_pct']:.1f}%" if c else none),
        ("not_extended", "Not far above its 10-day average", f"10-day average ₹{a['ema10']:,.2f}; a close less than {'one average day' if s['away_ranges'] == 1 else format(s['away_ranges'], 'g') + ' average days'} above it wanted"),
        ("rs_line", "Its line against the market at a high", ("The stock divided by the Nifty 500 made its high of the year during this rest" if k["rs_line"] else "The stock divided by the Nifty 500 has not made a high of the year since the rest began") + ". Not needed for a status" if k["rs_line"] is not None else "Too little history of the stock or the index; not counted"),
        ("quiet_day", "Little volume on the candle", f"{one(c['volume_ratio'])} times its 30-day average; less than usual wanted. Not needed for a status" if c and c["volume_ratio"] is not None else none),
        ("strong_close", "The candle closed near its high", f"In the top third of the day wanted. {'Not needed for a status' if trigger or r['kind'] == 'gap' else 'Part of what a shakeout tail is'}" if c else none),
        ("tight_stop", "A stop as near as the method likes", f"{c['width_pct']:.1f}%; {'two thirds of an average day' if trigger else 'one average day'} or less wanted. Not needed for a status" if c else none),
        ("big_gap", "A big gap up that held", f"Opened {one(g['open_pct'])}% higher on {day_text(g['date'])}, with {one(g['volume_ratio'])} times its usual volume. Not needed for a status" if g else f"None in the last {s['gap_window']} sessions with {s['gap_volume']:g} times the usual volume. Not needed for a status"),
    ]


# ── its words elsewhere: Explain, the Opportunities lists ────────────────────────────────────────────────────────────
MISSING = {"right_phase": "the end of a base or an uptrend in its 50- and 200-day averages", "leader": "a high enough RS Rating", "base_length": "a long enough rest", "base_depth": "a rest that is not too deep", "at_average": "a price at one of its key averages",
           "candle": "an entry candle on the last day", "small_candle": "a stop that is close enough", "not_extended": "a close that is not far above the 10-day average", "rs_line": "a line against the market at its high", "quiet_day": "little volume on the candle",
           "strong_close": "a candle that closed near its high", "tight_stop": "a stop as near as the method likes", "big_gap": "a big gap up that held", **BROKE_WORDS, "holds_level": "a close still above the low of the candle"}
TREND = ("right_phase", "leader")
LEVEL, STOP = "the high of the entry candle, or of the last day while there is none", "the low of the entry candle"
HOLD = "the candle's low"                                # what a breakout has to hold, where it is not the level itself


def why(r: dict) -> tuple[list[str], str, dict]:
    """For the Opportunities lists: why it is listed, what would end it, its own columns."""
    b, c, h = r["base"], r["candle"], r["held"]
    lines = [f"rested {b['sessions']} sessions, {b['depth_pct']:.0f}% deep. {CANDLES[r['kind']]} on {day_text(c['date'])} at {held_text(h)}", f"{phase_text(r)}{'' if r['rs'] is None else f', RS Rating ' + str(r['rs'])}",
             "its line against the Nifty 500 made its high of the year during the rest" if r["checks"]["rs_line"] else None, f"a big gap up on {day_text(r['gap_day']['date'])} has held" if r["gap_day"] else None]
    return lines, "a price under the low of the candle ends the setup", {"rs": r["rs"], "candle": CANDLES[r["kind"]], "held": h["name"], "cycle": r["cycle"]}
