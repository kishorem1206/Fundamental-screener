"""Kell's cycle on made-up prices whose turns are known, and on nothing that looks ahead."""
from dataclasses import asdict, fields

import numpy as np
import pytest

from app.technical.opportunities.structure import Daily
from app.technical.setups import history as H
from app.technical.setups import kell
from app.technical.setups.common import MIN_BARS, Series, told
from app.technical.setups.kell import ENTRY, MISSING, PHASES, UPWARD, broke_out, cycle, events, lacking, pattern, phase_at, read, walk, why
from app.technical.setups.settings import COST_PCT, KELL_BOUNDS, Kell

S = Kell()


def series(close, rs=85.0, rng=2.0, vol=1e6, results=()) -> Series:
    c = np.asarray(close, float)
    lo = c * (1 - rng / 200)
    d = Daily([str(np.datetime64("2024-01-01") + np.timedelta64(i, "D")) for i in range(len(c))], c.copy(), lo * (1 + rng / 100), lo, c, np.broadcast_to(np.asarray(vol, float), c.shape).copy())
    return Series(d, np.broadcast_to(np.asarray(rs, float), c.shape).copy(), results=list(results))


def line(a, b, n):
    return list(np.linspace(a, b, n + 1)[1:])


# one whole turn: a slow rise, a fall that ends in a plunge, a drift, a pop, a pullback that holds, a rest, a break, a blow-off, a drop
RISE = [100 + i * 0.4 for i in range(100)]                                          # to 139.6
FALL = [*line(139.6, 126, 12), *line(126, 111, 4)]
DRIFT = [113, 114, 113, 113.5, 113, 113.6, 113.2, 113.7, 113.1, 113.6, 113.3, 113.8, 113.2, 113.6]
POP = [118.5, 121, 123, 125, 126]
BACK = [124.5, 122.8, 121.6]                                                       # to the averages
TURN = [124.6, 126, 127]
REST = [126, 127, 126.4, 126.8, 126.2, 126.9, 126.3, 126.8, 126.5, 126.9, 126.4, 126.7]
BREAK = [129.5, 131]
BLOW = [134, 138, 143, 149, 156, 164]
DROP = [150, 146, 141, 136, 131]
WHOLE = [*RISE, *FALL, *DRIFT, *POP, *BACK, *TURN, *REST, *BREAK, *BLOW, *DROP]


def at(*parts):
    return len(RISE) + sum(map(len, parts)) - 1


def phases(x):
    k = cycle(x, S)
    return [phase_at(k, i, S) for i in range(len(x))]


def test_the_whole_cycle_is_read_in_its_order():
    x = series(WHOLE)
    seen = [e["phase"] for e in events(x, len(x) - 1, S)]
    for a, b in zip(wanted := ["drop", "reversal", "pop", "crossback", "base", "exhaustion"], wanted[1:]):
        assert a in seen and b in seen[seen.index(a):], (a, b, seen)
    p = phases(x)
    assert p[at(FALL)] == "reversal" and p[at(FALL, DRIFT) + 1] == "pop" and p[at(FALL, DRIFT, POP, BACK)] == "crossback"
    assert p[at(FALL, DRIFT, POP, BACK, TURN, REST)] == "base" and p[at(FALL, DRIFT, POP, BACK, TURN, REST, BREAK, BLOW)] == "exhaustion" and p[-1] in ("drop", "reversal")
    assert all(q in PHASES for q in p[kell.START:]) and set(p[:kell.START]) == {None}


def test_the_way_down_is_the_way_up_turned_over():
    c = np.array(WHOLE)
    x, y = series(c), series(300 - c)
    k, m = walk(x, S), walk(y, S)
    late = slice(at() + 30, None)
    assert (k.side[late] == 1).any() and (k.side[late] == -1).any()
    turned = {"pop": "drop", "drop": "pop"}
    a, b = phases(x), phases(y)
    pop, drop = at(FALL, DRIFT) + 1, next(i for i, v in enumerate(b) if v == "drop" and i > at(FALL))
    assert a[pop] == "pop" and abs(drop - pop) <= 1 and turned[b[drop]] == "pop"


def test_nothing_reads_ahead():
    whole = series(WHOLE)
    k, p = cycle(whole, S), phases(whole)
    for n in range(MIN_BARS + 5, len(WHOLE), 7):
        x = series(WHOLE[:n])
        part = cycle(x, S)
        assert all((getattr(part, f)[:n] == getattr(k, f)[:n]).all() for f in part.__dataclass_fields__)
        assert phases(x) == p[:n] and read(x) == read(whole, t=n - 1)


def test_a_wedge_pop_needs_both_averages_and_the_highs_of_the_week():
    x, t = series(WHOLE), at(FALL, DRIFT) + 1
    p = broke_out(x, t, S)
    assert p and p.kind == "pop" and x.c[t] > p.level >= max(x.e10[t - 1], x.e20[t - 1], x.h[t - 5:t].max()) and x.c[t - 1] <= p.level
    low = series([*WHOLE[:t], p.level * 0.999])
    assert broke_out(low, t, S) is None and phases(low)[-1] != "pop"
    m = read(x, t=t)
    assert m["status"] in ("BREAKOUT", "EXTENDED") and m["kind"] == "pop" and m["phase"] == "pop" and m["phase_sessions"] == 1
    assert m["stop"] >= round(m["close"] * 0.92, 2) - 0.01


def test_before_the_pop_a_leader_waits_and_a_fresh_fall_is_no_setup():
    m = read(series(WHOLE[:at(FALL, DRIFT) + 1]))
    assert m["kind"] == "pop" and m["phase"] in ("reversal", "crossback_down", "base_down", "down") and m["status"] in ("READY", "BUILDING") and m["checks"]["above_averages"] is None
    assert read(series(WHOLE[:at(FALL) + 1]))["status"] == "NONE"          # the low is today's
    assert read(series(WHOLE[:at(FALL, DRIFT) + 1], rs=50.0))["status"] == "NONE"


def test_only_the_first_pullback_of_a_rise_is_a_crossback():
    x = series(WHOLE)
    end = at(FALL, DRIFT, POP, BACK)
    m = read(x, t=end)
    assert m["kind"] == "crossback" and m["status"] in ("READY", "BUILDING") and m["checks"]["rested"] is None and m["checks"]["tight"] is None
    assert m["level"] == round(float(x.h[end]), 2) and m["low"] == round(float(x.l[end]), 2)          # the high and the low of the pullback's lowest day
    b = broke_out(x, end + 1, S)
    assert b and b.kind == "crossback"
    k = cycle(x, S)
    assert k.turned[end + 1] == end + 1 and not k.waiting[end + 1] and k.touch[at(FALL, DRIFT, POP, BACK, TURN, REST)] == k.touch[end]          # a later return does not count again


def test_a_base_needs_two_weeks_and_a_close_above_it():
    x, end = series(WHOLE), at(FALL, DRIFT, POP, BACK, TURN, REST)
    m = read(x, t=end)
    assert m["kind"] == "base" and m["status"] == "READY" and not lacking(m["checks"]) and m["base"]["sessions"] >= 10
    p = broke_out(x, end + 1, S)
    assert p and p.kind == "base" and read(x, t=end + 1)["status"] == "BREAKOUT"
    longer = read(x, S.with_(min_base=25), end)
    assert longer["status"] == "RISING" and longer["checks"]["rested"] is False


def test_a_slow_slide_under_both_averages_turns_the_cycle_too():
    c = [*RISE, *line(139.6, 125, 25)]                                              # under 0.5% a day: never below the lows of the week
    p = phases(series(c))
    first = p.index("drop")
    x = series(c)
    assert all(x.c[first - i] < min(x.e10[first - i], x.e20[first - i]) for i in range(S.pivot_sessions)) and p[-1] in ("down", "base_down", "drop")
    up = series(300 - np.array(c))
    k = cycle(up, S)
    turn = int(k.turn[-1])
    assert k.side[-1] == 1 and broke_out(up, turn, S) is None                       # turned, but it closed above no level


def test_an_extension_is_a_new_extreme_of_a_month():
    p = phases(series(WHOLE))
    assert p[len(WHOLE) - 2] == "drop"                                              # far below the average after a blow-off, but no new low


def test_back_under_the_level_is_a_failure_and_far_past_it_is_extended():
    end = at(FALL, DRIFT, POP, BACK, TURN, REST)
    level = read(series(WHOLE), t=end)["level"]
    m = read(series([*WHOLE[:end + 2], level * 0.99]))
    assert m["status"] == "FAILED" and m["breakout"]["fell_back"]["sessions"] == 1 and m["checks"]["holds_level"] is False
    assert read(series([*WHOLE[:end + 2], level * 1.07]))["status"] == "EXTENDED"


@pytest.mark.parametrize("rs,trend,status", [(70.0, True, "READY"), (69.0, False, "NONE"), (np.nan, None, "READY")])
def test_only_a_leader_or_a_new_listing(rs, trend, status):
    m = read(series(WHOLE[:at(FALL, DRIFT, POP, BACK, TURN, REST) + 1], rs=rs))
    assert m["status"] == status and m["checks"]["leader"] is trend and m["phase"] == "base"          # the phase is read for every stock


def test_growth_and_the_longer_trend_are_shown_but_not_needed():
    cut = WHOLE[:at(FALL, DRIFT, POP, BACK, TURN, REST) + 1]
    bad = {"quarter": "2024-03-31", "public": "2024-05-14", "profit_growth": -20.0, "sales_growth": 4.0, "turned": False, "profit": True}
    m = read(series(cut, results=[bad]))
    assert m["checks"]["growing"] is False and m["status"] == "READY"
    assert read(series(cut))["checks"]["growing"] is None and read(series(cut, results=[{**bad, "profit_growth": 1.0}]))["checks"]["growing"] is True


def test_every_check_and_phase_has_words():
    x = series(WHOLE)
    for t in range(MIN_BARS + 1, len(x)):
        m = read(x, t=t)
        lines = told(kell, m, asdict(S))
        assert [c["key"] for c in lines if c["key"] not in m["checks"]] == [] and {c["key"] for c in lines} == set(m["checks"]) == set(MISSING)
        assert not any("nan" in c["detail"] or "None" in c["detail"] for c in lines)
        text, ends, cols = why(m)
        assert all(text) and ends and set(cols) == {"rs", "phase", "from_average_pct"}
    assert set(ENTRY) < set(UPWARD) < set(PHASES)


def test_limits_have_bounds_and_change_the_reading():
    assert {f.name for f in fields(S)} == set(KELL_BOUNDS) and all(lo <= getattr(S, k) <= hi for k, (lo, hi) in KELL_BOUNDS.items())
    x, end = series(WHOLE), at(FALL, DRIFT, POP, BACK, TURN, REST)
    assert read(x, S.with_(min_base=40), end)["status"] != "READY"
    assert read(x, S, end)["status"] == "READY"                                     # the kept walk belongs to its settings


def test_past_results_use_the_same_breakouts():
    x = series(WHOLE)
    ev = H.replay(x, "kell", first="2024-01-01")
    assert ev and {e["kind"] for e in ev} <= set(ENTRY) and all(broke_out(x, x.dates.index(e["date"]), S) for e in ev)
    loose = H.replay(series(WHOLE, rs=40.0), "kell", loose=True, first="2024-01-01")
    assert loose and not H.replay(series(WHOLE, rs=40.0), "kell", first="2024-01-01") and COST_PCT > 0


def test_a_flat_or_short_history_does_not_break_it():
    assert read(series([100.0] * MIN_BARS)) is None
    m = read(series([100.0] * 120, rng=0.0))
    assert m is None or m["status"] in ("NONE", "RISING", "BUILDING", "READY")
    assert pattern(series([100.0] * 120), 119, S) is not None
