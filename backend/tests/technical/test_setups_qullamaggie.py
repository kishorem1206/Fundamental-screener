"""The Qullamaggie breakout on made-up prices whose answer is known, and the rule that nothing reads the future."""
from dataclasses import fields

import numpy as np
import pytest

from app.technical.opportunities.structure import Daily
from app.technical.setups import history as H
from app.technical.setups.common import Series, base_at
from app.technical.setups.qullamaggie import STATUSES, broke_out, in_trend, read, score
from app.technical.setups.settings import BOUNDS, COST_PCT, Qullamaggie

S = Qullamaggie()


def series(close, rng=4.0, vol=1e6) -> Series:
    """Bars around the given closes: `rng` is each day's high over low in %, a number or one per day."""
    c = np.asarray(close, float)
    r = np.broadcast_to(np.asarray(rng, float), c.shape) / 100
    lo = c * (1 - r / 2)
    d = Daily([str(np.datetime64("2024-01-01") + np.timedelta64(i, "D")) for i in range(len(c))], c.copy(), lo * (1 + r), lo, c, np.broadcast_to(np.asarray(vol, float), c.shape).copy())
    return Series(d)


def setup(last=()):
    """230 slow days, a 60% rise in 40, then a 20-day rest that tightens and quietens with rising lows; then `last`."""
    flat, rise = np.linspace(90, 100, 230), np.linspace(100, 160, 41)[1:]
    wave = np.array([154, 150, 148, 150, 153, 155, 152, 150, 152, 154, 156, 155, 154, 155, 156, 157, 156, 156, 157, 157.0])
    c = np.concatenate([flat, rise, wave, last])
    n = len(c)
    rng, vol = np.full(n, 4.0), np.full(n, 1e6)
    rng[280:290], vol[270:280], vol[280:290] = 2.0, 1.2e6, 4e5
    return c, rng, vol


def make(last=(), **kw):
    c, r, v = setup(last)
    v = v.copy()
    if "last_volume" in kw:
        v[-len(last):] = kw["last_volume"]
    return series(c, r, v)


def test_a_tight_rest_under_its_high_is_ready():
    m = read(make([157.0]))
    assert m["status"] == "READY" and m["signs"] == 3
    # every check passes but one: a 5.7% stop is too wide for a stock that moves 3% a day
    assert {k for k, v in m["checks"].items() if v is False} == {"stop_distance"} and m["risk_adr"] > S.max_risk_adr
    assert m["level"] == pytest.approx(160 * 0.98 * 1.04, abs=0.01)          # the highest high of the rest
    assert m["to_level_pct"] == pytest.approx((1 - 157 / m["level"]) * 100, abs=0.01)
    assert m["base"]["move_pct"] > 60 and m["base"]["held"] > 0.5


def test_the_day_judged_never_sets_its_own_level():
    x = make([170.0], last_volume=2e6)
    m = read(x)
    assert m["status"] == "BREAKOUT" and m["level"] < 170                    # the level is the evening before's
    assert m["breakout"]["age"] == 0 and m["breakout"]["strong_volume"]
    assert m["stop"] == pytest.approx(x.l[-1], abs=0.01)


def test_a_breakout_can_run_away_or_fail():
    assert read(make([165.0, 180.0]))["status"] == "EXTENDED"
    failed = read(make([165.0, 158.0]))
    assert failed["status"] == "FAILED" and failed["breakout"]["age"] == 1 and failed["to_level_pct"] > 0
    assert failed["breakout"]["fell_back"]["sessions"] == 1 and failed["breakout"]["fell_back"]["close"] == 158 and failed["checks"]["holds_level"] is False


def test_a_wide_noisy_rest_is_only_building():
    c, r, v = setup([157.0])
    r[280:290], v[280:290] = 6.0, 1.5e6
    m = read(series(c, r, v))
    assert m["status"] == "BUILDING" and not m["checks"]["tighter"] and not m["checks"]["quieter"]


def test_no_rest_yet_is_rising_and_no_rise_is_nothing():
    c = np.concatenate([np.linspace(90, 100, 230), np.linspace(100, 160, 41)[1:]])
    assert read(series(c))["status"] == "RISING"
    assert read(series(np.linspace(90, 100, 300)))["status"] == "NONE"


def short_rest(quiet=True):
    """The same rise, then only 7 sessions of rest, very tight or with ordinary volume."""
    c = np.concatenate([np.linspace(90, 100, 230), np.linspace(100, 145, 40)[1:], [160, 153, 150, 152, 154, 155, 156, 157.0]])
    n = len(c)
    rng, vol = np.full(n, 4.0), np.full(n, 1e6)
    rng[-4:], vol[-4:] = 2.0, 4e5 if quiet else 1e6
    return read(series(c, rng, vol))


def test_a_rest_under_two_weeks_counts_only_when_very_tight():
    tight, plain = short_rest(), short_rest(quiet=False)
    assert S.short_base <= tight["base"]["sessions"] < S.min_base
    assert tight["signs"] == 3 and tight["status"] == "READY" and tight["checks"]["base_length"]
    assert plain["signs"] == 2 and plain["status"] == "BUILDING" and not plain["checks"]["base_length"]


def test_the_longer_the_rest_the_higher_the_score():
    points = [score(9, 11, n, S)["length"] for n in range(3, 60)]
    assert points == sorted(points) and points[0] == 0 and points[-1] == 30
    assert len({score(9, 11, n, S)["length"] for n in range(S.short_base, S.max_base)}) == S.max_base - S.short_base      # every session adds
    assert score(11, 11, S.max_base - 1, S) == {"checks": 70.0, "length": 30.0}
    m = read(make([157.0]))
    assert m["score"] == pytest.approx(sum(m["points"].values())) and m["points"]["checks"] == round(70 * m["passed"] / m["of"], 1)


def test_giving_back_most_of_the_rise_is_no_base():
    c, r, v = setup([157.0])
    c[275:280] = 118.0
    m = read(series(c, r, v))
    assert m["status"] == "NONE" and not m["checks"]["held_gain"]


def test_a_falling_200_day_average_is_a_bounce_not_a_setup():
    c, r, v = setup([157.0])
    c[:230] = np.linspace(400, 100, 230)
    x = series(c, r, v)
    assert not in_trend(x, len(x) - 1) and read(x)["status"] == "NONE"


def test_a_recent_listing_is_judged_on_the_shorter_averages():
    c, r, v = setup([157.0])
    x = series(c[170:], r[170:], v[170:])
    m = read(x)
    assert m["checks"]["rising_200"] is None and m["status"] == "READY" and m["of"] == len(m["checks"]) - 3          # nor the two checks of a breakout


def test_a_small_new_high_inside_the_range_does_not_restart_the_rest():
    c, r, v = setup([157.0])
    before = base_at(series(c, r, v), len(c) - 1, S.max_base, S.move_sessions)
    c2 = c.copy()
    c2[283] = 161.5
    after = base_at(series(c2, r, v), len(c2) - 1, S.max_base, S.move_sessions)
    assert abs(after.start - before.start) <= 1


def test_nothing_reads_the_future():
    x = make([165.0, 180.0, 150.0, 120.0])
    for t in range(260, len(x)):
        d = x.d
        cut = Series(Daily(d.dates[:t + 1], *(a[:t + 1] for a in (d.open, d.high, d.low, d.close, d.volume))))
        assert read(x, t=t) == read(cut), t
        assert read(x, t=t)["status"] in STATUSES


def test_every_stock_is_considered_unless_a_limit_is_set():
    c, r, v = setup([157.0])
    thin, calm = series(c, r, v / 100), series(c, r / 4, v)                  # Rs 0.1 crore a day; a 1% daily range
    assert read(thin)["eligible"] and read(calm)["eligible"] and read(thin)["status"] == "READY"
    assert not read(thin, S.with_(min_value_cr=1))["eligible"] and not read(calm, S.with_(min_adr_pct=3))["eligible"]


def test_settings_are_checked():
    assert S.with_(min_move_pct=25, near_pct=None).min_move_pct == 25
    assert set(BOUNDS) == {f.name for f in fields(S)} and all(lo <= getattr(S, k) <= hi for k, (lo, hi) in BOUNDS.items())
    for bad in ({"nope": 1}, {"min_move_pct": 5}):
        with pytest.raises(ValueError):
            S.with_(**bad)


def test_history_uses_the_screens_own_breakout_and_counts_the_losers():
    x = make([165.0, 158.0, 150.0, 150.0])
    t = 290
    assert broke_out(x, t, S)
    (e,) = H.replay(x, first="2024-01-01")
    assert e["date"] == x.dates[t] and e["exit"] == "stop" and e["days"] == 1
    # the next day opens (its open is its close here) below the stop: sold at the open, not at the stop
    assert e["result"] == pytest.approx((min(x.o[t + 1], x.l[t]) / 165 - 1) * 100 - COST_PCT)


def test_history_follows_a_winner_to_its_average():
    up = np.linspace(165, 260, 30)
    x = make([*up, 200.0, 200.0])
    (e,) = H.replay(x, first="2024-01-01")
    assert e["exit"] == "average" and e["days"] == 30 and e["result"] == pytest.approx((200 / 165 - 1) * 100 - COST_PCT)


def test_summary_shows_what_the_best_few_carry():
    ev = [{"result": -3.0, "days": 2, "risk": 4, "exit": "stop", "x20": -1.0, "x60": None}] * 19 + [{"result": 100.0, "days": 40, "risk": 4, "exit": "average", "x20": 5.0, "x60": None}]
    s = H.summary(ev)
    assert s["n"] == 20 and s["won_pct"] == 5 and s["average"] > 0 > s["without_best_5pct"] and s["middle"] == -3 and s["against_60"] is None
