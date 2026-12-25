"""Kell's cycle of price action: where a stock is in the circle that prices go round, and the three points on the way up at
which the method acts.

The cycle, with the 10- and 20-day exponential averages as its spine:

    reversal extension   a last fall far below the averages
    wedge pop            the first close back above both averages and above the highs of the last week      ← entry point
                         (or a week of closes above both, which turns the phase but is no entry point)
    EMA crossback        the first pullback to the averages that holds                                     ← entry point
    base n' break        two weeks or more sideways while the averages catch up, then a close above it     ← entry point, again and again
    exhaustion extension far above the averages
    wedge drop           the first close back below both, and below the lows of the last week
    ... and the same again downwards: crossback, base n' break, until the next reversal extension

`walk` goes through the sessions once, reading nothing ahead, so the phase of a past day is what was known that day. The way
down is the way up with the prices turned over. Between two points a stock is simply in an uptrend or a downtrend.

  status      BREAKOUT   closed above the level of an entry point within the last few sessions, and still above it
              EXTENDED   the same, but now well past it
              FAILED     the same, but back at or under it
              READY      a leader at an entry point: every rule is met and the price is just under the level
              BUILDING   a leader at an entry point, but not every rule is met
              RISING     a leader on the way up, between two entry points
              NONE       not a leader, or on the way down. Its phase is still read and shown

The source gives the averages and the order of the cycle but no other numbers: those marked HOUSE in settings.py are ours.
The stop shown is a reference, not advice.
"""
from __future__ import annotations

from dataclasses import dataclass, replace

import numpy as np

from app.technical.setups.common import (BROKE_WORDS, MIN_BARS, Base, Series, after_breakout, base_at, base_figures, breakout_checks, day_text, figure, holds, latest_breakout, one, reading, status_of,
                                         times_usual)
from app.technical.setups.settings import Kell
from app.technical.setups.zanger import growth, growth_text

NEEDS = frozenset({"rs", "results"})
START = 25                                               # both averages and the daily range are known from here
MONTH = 20                                               # HOUSE  an extension is also the highest high (or lowest low) of a month
LONG_REST = 30                                           # HOUSE  all the points for length: its rests last "just a couple of weeks", so six is long
PHASES = {                                               # in the order of the cycle
    "reversal": "Reversal extension", "pop": "Wedge pop", "crossback": "EMA crossback", "base": "Base n' break", "up": "Uptrend", "exhaustion": "Exhaustion extension",
    "drop": "Wedge drop", "crossback_down": "EMA crossback, down", "base_down": "Base n' break, down", "down": "Downtrend",
}
UPWARD = ("pop", "crossback", "base", "up", "exhaustion")
ENTRY = {"pop": "a wedge pop", "crossback": "an EMA crossback", "base": "a base n' break"}


@dataclass(frozen=True)
class Cycle:
    """For every session: the direction, and the session at which each point of the cycle was last reached (-1: not in this leg)."""
    side: np.ndarray            # 1 on the way up, -1 on the way down
    turn: np.ndarray            # the wedge pop or drop this leg began with
    touch: np.ndarray           # its first return to the averages
    turned: np.ndarray          # the close that ended that return: the crossback held
    waiting: np.ndarray         # the return is under way
    broke: np.ndarray           # its last close beyond a rest of two weeks or more
    rest: np.ndarray            # sessions since the leg's top (its low on the way down)
    stretched: np.ndarray       # the last session far from the averages


def walk(x: Series, s: Kell) -> Cycle:
    n = len(x)
    side, waiting, rest = np.zeros(n, int), np.zeros(n, bool), np.zeros(n, int)
    turn, touch, turned, broke, far = (np.full(n, -1) for _ in range(5))
    if n <= START:
        return Cycle(side, turn, touch, turned, waiting, broke, rest, far)
    unit = x.adr / 100 * x.c                                       # one average daily range, in rupees
    limit = {k: np.minimum(s.stretch_pct, r * x.adr) / 100 * x.e10 for k, r in ((1, s.stretch_ranges), (-1, s.drop_ranges))}
    tolerance = np.clip(x.adr, 2.0, 6.0) / 100
    price = {1: (x.h, x.l, x.c, np.maximum(x.e10, x.e20), x.e10), -1: (-x.l, -x.h, -x.c, -np.minimum(x.e10, x.e20), -x.e10)}       # turned over for the way down
    d = 1 if x.c[START] > x.e20[START] else -1
    began, first, up_again, wait, last_break, stretch, away, resting, across = START, -1, -1, False, -1, -1, False, 0, 0
    for t in range(START, n):
        h, l, c, _, _ = price[-d]
        lines = -np.minimum(x.e10[t - 1], x.e20[t - 1]) if d == 1 else max(x.e10[t - 1], x.e20[t - 1])
        across = across + 1 if c[t] > lines else 0                                      # closes in a row on the other side of both averages
        if t > START and across and (c[t] > h[t - s.pivot_sessions:t].max() or across >= s.pivot_sessions):          # a slow slide may never clear the week's highs
            d, began, first, up_again, wait, last_break, stretch, away, resting, across = -d, t, -1, -1, False, -1, -1, False, 0, 0
        h, l, c, line, e10 = price[d]
        if t > began:
            top, was = h[max(began, t - s.max_base):t].max(), resting
            if wait:
                low = first + int(np.argmin(l[first:t]))
                if c[t] > h[low] and c[t] > line[t]:
                    up_again, wait = t, False
                elif t - first >= s.touch_days:
                    wait = False
            elif first < 0 and away and l[t] <= line[t] + s.touch_ranges * unit[t]:
                first, wait = t, True
            if was >= s.min_base and c[t] > top:
                last_break = t
        away = away or bool(c[t] >= line[t] + s.away_ranges * unit[t])
        if h[t] >= e10[t] + limit[d][t] and h[t] >= h[max(t - MONTH + 1, 0):t + 1].max():
            stretch = t
        lo = max(began, t - s.max_base + 1)
        top = h[lo:t + 1].max()
        resting = t - lo - int(np.argmax(h[lo:t + 1] >= top - tolerance[t] * abs(top)))
        side[t], turn[t], touch[t], turned[t], waiting[t], broke[t], rest[t], far[t] = d, began, first, up_again, wait, last_break, resting, stretch
    return Cycle(side, turn, touch, turned, waiting, broke, rest, far)


def cycle(x: Series, s: Kell) -> Cycle:
    """Worked out once for a stock: it reads nothing ahead, so every past day can use it."""
    kept = getattr(x, "_kell", None)
    if kept is None or kept[0] != s:
        kept = x._kell = (s, walk(x, s))
    return kept[1]


def phase_at(k: Cycle, t: int, s: Kell) -> str | None:
    """Where the stock was at the close of `t`: the newest point it reached, for as long as that still describes it."""
    if not k.side[t]:
        return None
    up, age, recent = k.side[t] == 1, t - k.turn[t], s.breakout_days
    if k.broke[t] >= 0 and t - k.broke[t] < recent:
        return "base" if up else "base_down"
    if k.stretched[t] >= 0 and t - k.stretched[t] < s.min_base and (not up or k.stretched[t] - k.turn[t] >= s.min_base):          # a pop that starts with a leap is not the end of a rise
        return "exhaustion" if up else "reversal"
    if k.rest[t] >= s.min_base:
        return "base" if up else "base_down"
    if k.waiting[t] or (k.turned[t] >= 0 and t - k.turned[t] < recent):
        return "crossback" if up else "crossback_down"
    if age < recent:
        return "pop" if up else "drop"
    return "up" if up else "down"


def events(x: Series, t: int, s: Kell, sessions: int = 130) -> list[dict]:
    """The points reached in the last sessions, for the chart: the first session of each new phase, the ones between left out."""
    k, out, last = cycle(x, s), [], None
    for i in range(max(START, t - sessions + 1), t + 1):
        p = phase_at(k, i, s)
        if p != last and p not in ("up", "down", None) and last is not None:
            out.append({"date": x.dates[i], "phase": p})
        last = p
    return out


@dataclass(frozen=True)
class Pattern:
    kind: str                  # the entry point it is at or on its way to: pop, crossback or base
    base: Base                 # the rest it is in, for the band on the chart and the length. Before a pop: the sessions since the low
    level: float
    start: int                 # the sessions the level and the stop are read from begin here
    low: float
    since_low: int             # sessions since the low of the fall (pop)


def pattern(x: Series, t: int, s: Kell) -> Pattern | None:
    k = cycle(x, s)
    if not k.side[t]:
        return None
    up = k.side[t] == 1
    b = base_at(x, t, s.max_base, s.move_sessions, int(k.turn[t]) if up else 0)
    if b is None:
        return None
    week = max(t - s.pivot_sessions + 1, 0)
    if not up:                                                                      # what would be a pop: the highs of the last week and both averages
        low_at = int(k.turn[t]) + int(np.argmin(x.l[k.turn[t]:t + 1]))
        top = float(x.h[low_at:t + 1].max())
        b = replace(b, start=low_at, sessions=t - low_at, level=top, full=False, low=float(x.l[low_at]), depth_pct=(1 - float(x.l[low_at]) / top) * 100)
        return Pattern("pop", b, float(max(x.h[week:t + 1].max(), x.e10[t], x.e20[t])), week, float(x.l[week:t + 1].min()), t - low_at)
    if k.waiting[t]:                                                                # the high of the day that made the pullback's low
        first = int(k.touch[t])
        low_at = first + int(np.argmin(x.l[first:t + 1]))
        return Pattern("crossback", b, float(x.h[low_at]), first, float(x.l[low_at]), t - low_at)
    return Pattern("base", b, b.level, week, float(x.l[week:t + 1].min()), 0)


def leads(x: Series, t: int, s: Kell) -> bool | None:
    return bool(x.rs[t] >= s.min_rs) if np.isfinite(x.rs[t]) else None


def span(x: Series, t: int, s: Kell) -> float:
    """The last week from its high to its low, in average daily ranges."""
    w = slice(max(t - s.tight_sessions + 1, 0), t + 1)
    return float((x.h[w].max() / x.l[w].min() - 1) * 100 / max(x.adr[t], 0.1))


def away_pct(x: Series, t: int) -> float:
    return float(x.c[t] / x.e10[t] - 1) * 100


def form(x: Series, t: int, p: Pattern, s: Kell) -> dict[str, bool | None]:
    pop, back = p.kind == "pop", p.kind == "crossback"
    return {"above_averages": None if pop else bool(x.c[t] > min(x.e10[t], x.e20[t])), "rested": None if back else p.since_low >= s.off_low if pop else p.base.sessions >= s.min_base,
            "tight": None if back else span(x, t, s) <= s.tight_ranges, "near_average": abs(away_pct(x, t)) <= s.close_ranges * float(x.adr[t])}


def complete(f: dict[str, bool | None]) -> bool:
    return holds({k: f[k] for k in ("above_averages", "rested", "tight", "near_average")})


def broke_out(x: Series, t: int, s: Kell, without: tuple[str, ...] = ()) -> Pattern | None:
    """The entry point session `t` closed above: complete the evening before. `without`: rules left out, for the historical check."""
    if t < MIN_BARS:
        return None
    k = cycle(x, s)
    if not ((k.side[t] == 1 and k.turn[t] == t) or k.turned[t] == t or k.broke[t] == t) or k.side[t] != 1:
        return None
    if "leader" not in without and leads(x, t - 1, s) is False:
        return None
    p = pattern(x, t - 1, s)
    if p is None or not x.c[t] > p.level or (p.kind == "base" and k.broke[t] != t):
        return None
    f = form(x, t - 1, p, s)
    return p if complete({key: None if key in without else v for key, v in f.items()}) else None


def eligible(x: Series, t: int, s: Kell) -> bool:
    return bool(x.value_cr[t] >= s.min_value_cr and x.c[t] >= s.min_price)


def stop_of(low: float, entry: float, s: Kell) -> float:
    return max(low, entry * (1 - s.max_risk_pct / 100))


def read(x: Series, s: Kell = Kell(), t: int | None = None) -> dict | None:
    """One stock at the close of session `t` (the last by default). None with too little history."""
    t = len(x) - 1 if t is None else t
    if t < MIN_BARS:
        return None
    k = cycle(x, s)
    p, age = latest_breakout(broke_out, x, t, s)
    p = p or pattern(x, t, s)                                                       # the phase is today's, so the level is the one for tomorrow
    if p is None:
        return None
    day, close, b = t - (age or 0), float(x.c[t]), p.base
    at = day - 1 if age is not None else t
    f, lead, up = form(x, at, p, s), leads(x, t, s), k.side[t] == 1
    if age is not None:
        f["above_averages"] = bool(close > min(x.e10[t], x.e20[t]))
    above = (close / p.level - 1) * 100
    on_way = up or p.since_low >= s.off_low                                         # falling to new lows: nothing to wait for yet
    status = status_of(age, above, s, trend=lead is not False and on_way, rested=p.kind != "base" or bool(f["rested"]), complete=complete(f))
    entry = close if age is not None else max(p.level, close)
    low = min(p.low, float(x.l[t]) if age is None else np.inf)
    stop = stop_of(low, entry, s)
    broke = None if age is None else after_breakout(x, day, t, p.level, s.volume_ratio)
    q, phase = growth(x, t, s), phase_at(k, t, s)
    longer = [bool(close > a[t]) for a in (x.s50, x.s200) if np.isfinite(a[t])]
    checks = {"leader": lead, "on_way_up": bool(on_way), **f, "near_level": bool(-s.near_pct <= above <= s.extended_pct), "longer_trend": all(longer) if longer else None,
              "growing": bool(q["profit"] and (q["turned"] or (q["profit_growth"] or 0) > 0) and (q["sales_growth"] or 0) > 0) if q else None, **breakout_checks(broke)}
    since = next((i for i in range(t, START, -1) if phase_at(k, i - 1, s) != phase), t)
    low_day = max(t - s.min_base + 1, START) + int(np.argmin(x.l[max(t - s.min_base + 1, START):t + 1]))
    return reading(
        x, t, status=status, eligible=eligible(x, t, s), level=p.level, checks=checks, sessions=b.sessions, shortest=s.off_low, longest=LONG_REST, broke=broke, stop=stop, entry=entry,
        base=base_figures(x, b, higher_lows=b.higher_lows), averages={"ema10": x.e10, "ema20": x.e20, "sma50": x.s50, "sma200": x.s200},
        phase=phase, phase_since=x.dates[since], phase_sessions=t - since + 1, kind=p.kind, from_average_pct=figure(away_pct(x, t)), week_ranges=figure(span(x, t, s), 1), since_low=p.since_low if p.kind == "pop" else None,
        heavy_volume=figure(times_usual(x, low_day)) if phase == "reversal" else None, area=None if p.kind == "base" else {"start": x.dates[p.start], "end": x.dates[at], "top": figure(p.level), "low": figure(p.low), "sessions": at - p.start + 1, "width_pct": figure((p.level / p.low - 1) * 100)},
        growth={a: figure(v, 1) if isinstance(v, float) else v for a, v in q.items()} if q else None, events=events(x, t, s), low=figure(low))


def lacking(k: dict) -> list[str]:
    """The checks still missing for READY, in the order of the page. None: not asked of this entry point."""
    return [c for c in ("above_averages", "rested", "tight", "near_average", "near_level") if k[c] is False]


def tell(r: dict, s: dict) -> list[tuple[str, str, str]]:
    """The method's own checks: (key, label, its own number and the limit)."""
    b, a, k, q, kind = r["base"], r["averages"], r["checks"], r["growth"], r["kind"]
    since = f", in it since {day_text(r['phase_since'])}"
    rest = {"pop": f"{r['since_low']} sessions since the low of the fall; {s['off_low']} or more wanted", "crossback": "Not asked of a pullback; not counted",
            "base": f"{b['sessions']}{' or more' if b['full'] else ''} sessions since {day_text(b['start'])}; {s['min_base']} or more wanted"}[kind]
    longer = [(n, a[f"sma{n}"]) for n in (50, 200) if a[f"sma{n}"] is not None]
    return [
        ("leader", "Leading the market", "Listed too recently for an RS Rating; not counted" if r["rs"] is None else f"RS Rating {r['rs']}; {s['min_rs']} or more wanted"),
        ("on_way_up", "On the way up, or turning", f"Phase: {PHASES[r['phase']]}{since}. " + (f"Next would be {ENTRY[kind]}" if not r["breakout"] else f"It closed above the level of {ENTRY[kind]}")),
        ("above_averages", "Holding its short averages", "A wedge pop is the close above them; not counted yet" if k["above_averages"] is None else f"Close ₹{r['close']:,.2f}; 10-day ₹{a['ema10']:,.2f}, 20-day ₹{a['ema20']:,.2f}. Above the lower one wanted"),
        ("rested", "Enough time", rest),
        ("tight", "Price has tightened", "Not asked of a pullback; not counted" if k["tight"] is None else f"The last {s['tight_sessions']} sessions span {r['week_ranges']:g} average daily ranges" + (" now" if r["breakout"] else "") + f"; {s['tight_ranges']:g} or less wanted" + (" the evening before the breakout" if r["breakout"] else "")),
        ("near_average", "Close to its 10-day average", f"{one(abs(r['from_average_pct']))}% {'above' if r['from_average_pct'] >= 0 else 'below'} it" + (" now" if r["breakout"] else "") + f"; {one(s['close_ranges'] * r['adr_pct'])}% or less wanted{' the evening before the breakout' if r['breakout'] else ''} ({'one average daily range' if s['close_ranges'] == 1 else format(s['close_ranges'], 'g') + ' average daily ranges'})" ),
        ("near_level", "Close to the level", f"{one(abs(r['to_level_pct']))}% {'below' if r['to_level_pct'] >= 0 else 'above'} it; within {s['near_pct']:g}% below or {s['extended_pct']:g}% above wanted"),
        ("longer_trend", "In a longer rise too", ("Close against " + ", ".join(f"{n}-day ₹{v:,.2f}" for n, v in longer) + ". Not needed for a status") if longer else "Listed too recently; not counted"),
        ("growing", "Company growing", f"{growth_text(q)}. Both up on a year before wanted. Not needed for a status" if q else "No recent quarter to compare with a year before; not counted"),
    ]


# ── its words elsewhere: Explain, the Opportunities lists ────────────────────────────────────────────────────────────
MISSING = {"leader": "a high enough RS Rating", "on_way_up": "a turn up in the cycle", "above_averages": "a close above the short averages", "rested": "enough sessions of rest", "tight": "a week tight enough", "near_average": "a price close to the 10-day average",
           "near_level": "a close near the level", "longer_trend": "a close above the 50- and 200-day averages", "growing": "growing profit and sales", **BROKE_WORDS}
TREND = ("leader", "on_way_up")
LEVEL, STOP = "the price the next point of the cycle has to close above", "the low of the last week, or of the pullback"
MARKET = "sma20"                                         # KREF: a warning when the market is below its 20-day average


def why(r: dict) -> tuple[list[str], str, dict]:
    """For the Opportunities lists: why it is listed, what would end it, its own columns."""
    side = "above" if r["from_average_pct"] >= 0 else "below"
    where = {"pop": "about to close above both its short averages" if not r["breakout"] else "closed above both its short averages", "crossback": "at its first pullback to the averages since the rise began", "base": f"resting for {r['base']['sessions']} sessions while the averages catch up"}[r["kind"]]
    lines = [f"{ENTRY[r['kind']]}: {where}. Phase now: {PHASES[r['phase']].lower()}", f"RS Rating {r['rs']}" if r["rs"] is not None else "listed for under a year, so without an RS Rating",
             f"{abs(r['from_average_pct']):.1f}% {side} its 10-day average"]
    return lines, "a close below both the 10- and the 20-day average ends the rise", {"rs": r["rs"], "phase": PHASES[r["phase"]], "from_average_pct": r["from_average_pct"]}
