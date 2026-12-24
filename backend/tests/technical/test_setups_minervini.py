"""Minervini's shrinking pullbacks on made-up prices whose answer is known, and the RS Rating on past days."""
from dataclasses import fields
from datetime import date, timedelta

import numpy as np
import pandas as pd
import pytest
from sqlalchemy import text

from app.technical.opportunities.structure import Daily
from app.technical.setups import history as H
from app.technical.setups import rs
from app.technical.setups.common import Series
from app.technical.setups.minervini import MIN_BARS, PATTERN, STATUSES, TREND, broke_out, pullbacks, read, score, stop_of
from app.technical.setups.settings import COST_PCT, MINERVINI_BOUNDS, Minervini

S = Minervini()
TOP = 200.0


def series(close, rs_=90.0, vol=1e6, rng=1.0) -> Series:
    c = np.asarray(close, float)
    lo = c * (1 - rng / 200)
    d = Daily([str(np.datetime64("2024-01-01") + np.timedelta64(i, "D")) for i in range(len(c))], c.copy(), lo * (1 + rng / 100), lo, c, np.broadcast_to(np.asarray(vol, float), c.shape).copy())
    return Series(d, np.broadcast_to(np.asarray(rs_, float), c.shape).copy())


def path(*lows, tops=(TOP, 197.0, 195.0, 193.0), leg=6, last=()):
    """300 rising days to 200, then one pullback to each low, each from its own top; it ends halfway back up."""
    c = list(np.linspace(80, 150, 240)) + list(np.linspace(150, TOP, 61)[1:])
    for low, top in zip(lows, [*tops[1:len(lows)], None]):
        c += list(np.linspace(c[-1], low, leg + 1)[1:])
        c += list(np.linspace(low, top if top else low + (tops[len(lows) - 1] - low) * 0.6, leg + 1)[1:])
    return np.array([*c, *last])


GOOD = (170.0, 180.0, 187.0)         # falls of about 16, 9 and 5%


def test_shrinking_pullbacks_under_the_level_are_ready():
    m = read(series(path(*GOOD)))
    assert m["status"] == "READY" and all(m["checks"][k] for k in (*TREND, *PATTERN)) and m["rs"] == 90
    assert m["checks"]["breakout_volume"] is m["checks"]["holds_level"] is None and m["of"] == len(m["checks"]) - 2          # no breakout yet: not counted
    assert [round(d["depth_pct"]) for d in m["dips"]] == [16, 10, 5]
    assert m["level"] == pytest.approx(195 * 0.995 * 1.01, abs=0.01)            # the high the last pullback began from, not the top of the rest
    assert m["base"]["level"] > m["level"] and 0 < m["to_level_pct"] <= S.near_pct


@pytest.mark.parametrize("lows,fails", [((180.0, 165.0, 188.0), {"smaller_each_time", "higher_lows"}),      # 12, 18, 6 per cent: the article's own example of what is not one
                                        ((186.0,), {"pullbacks", "smaller_each_time", "higher_lows"}), ((150.0, 172.0), {"last_pullback"}), ((120.0, 176.0, 187.0), {"first_pullback"})])
def test_what_is_not_the_pattern_is_only_building(lows, fails):
    m = read(series(path(*lows, leg=10)), S.with_(near_pct=15))
    assert m["status"] in ("BUILDING", "NONE") and {k for k in PATTERN if not m["checks"][k]} == fails


def test_a_small_bounce_on_the_way_down_is_one_pullback():
    c = np.array([*np.linspace(150, 200, 60), 190, 180, 187, 175, 165, 170, 185, 195.0])
    x = series(c)
    assert len(pullbacks(x, 59, len(c) - 1, 3, 0.5)) == 1 and len(pullbacks(x, 59, len(c) - 1, 3, 0)) == 2
    (one,) = pullbacks(x, 59, len(c) - 1, 3, 0.5)
    assert (one.high_at, one.low_at) == (59, 64)


@pytest.mark.parametrize("change", ["weak", "falling", "short"])
def test_only_leaders_in_an_uptrend(change):
    c = path(*GOOD)
    if change == "falling":
        c[:200] = np.linspace(400, 160, 200)
    m = read(series(c, rs_=69 if change == "weak" else 90) if change != "short" else series(c[-MIN_BARS:]))
    assert m is None if change == "short" else m["status"] == "NONE" and not m["checks"]["leader" if change == "weak" else "averages_in_order"]


def test_a_recent_listing_is_judged_on_what_there_is():
    c = path(*GOOD)
    m = read(series(c[-120:], rs_=np.nan))
    assert m["status"] == "READY" and m["checks"]["leader"] is None and m["rs"] is None and m["averages"]["sma150"] is None
    assert m["of"] == len(m["checks"]) - 3 and read(series([*c[-120:], 197.5], rs_=np.nan))["status"] == "BREAKOUT"


def test_a_failed_breakout_says_when_and_how_it_fell_back():
    c = path(*GOOD, last=[197.5, 198.0, 195.0, 194.0])
    m = read(series(c, vol=[*[1e6] * (len(c) - 4), 5e5, 1e6, 2e6, 1e6]))
    b = m["breakout"]
    assert m["status"] == "FAILED" and b["age"] == 3 and b["volume_ratio"] == 0.5 and not b["strong_volume"] and b["above_pct"] == pytest.approx((197.5 / m["level"] - 1) * 100, abs=0.01)
    assert b["fell_back"] == {"date": b["fell_back"]["date"], "sessions": 2, "close": 195.0, "volume_ratio": pytest.approx(2, abs=0.05), "lowest": pytest.approx(194 * 0.995, abs=0.01)}
    assert m["checks"]["breakout_volume"] is m["checks"]["holds_level"] is False
    again = read(series(path(*GOOD, last=[197.5, 195.0, 198.0, 195.5])))["breakout"]["fell_back"]          # above once more, then back: the last fall counts
    assert again["sessions"] == 3 and read(series(path(*GOOD, last=[197.5, 195.0, 198.0])))["breakout"]["fell_back"] is None


def test_a_breakout_is_the_first_close_above_the_level():
    c = path(*GOOD, last=[197.5])
    x = series(c)
    m = read(x)
    assert m["status"] == "BREAKOUT" and m["breakout"]["age"] == 0 and m["level"] < 197.5 and m["checks"]["level_unbroken"]
    later = series([*c, 199.0])
    assert broke_out(later, len(later) - 1, S) is None and read(later)["breakout"]["age"] == 1       # the second close above is not a new one
    assert read(series([*c, 206.0]))["status"] == "EXTENDED" and read(series([*c, 194.0]))["status"] == "FAILED"


def test_the_stop_is_the_last_low_or_eight_per_cent():
    assert stop_of(95, 100, S) == 95 and stop_of(80, 100, S) == 92
    m = read(series(path(*GOOD)))
    assert m["checks"]["stop_distance"] and m["stop"] == m["last_low"] == pytest.approx(187 * 0.995, abs=0.01)


def test_the_longer_the_rest_the_higher_the_score():
    assert score(16, 16, S.max_base - 1, S) == {"checks": 70.0, "length": 30.0} and score(8, 16, 10, S)["checks"] == 35
    points = [score(16, 16, n, S)["length"] for n in range(S.min_base - 1, S.max_base)]
    assert points == sorted(points) and len(set(points[1:])) == len(points) - 1 and S.min_base == 10          # two weeks; every session adds


def test_nothing_reads_the_future():
    x = series(path(*GOOD, last=[197.5, 206.0, 190.0]), rng=2.0)
    for t in range(MIN_BARS, len(x)):
        d = x.d
        m = read(x, t=t)
        assert m == read(Series(Daily(d.dates[:t + 1], *(a[:t + 1] for a in (d.open, d.high, d.low, d.close, d.volume))), x.rs[:t + 1])), t
        assert m["status"] in STATUSES


def test_settings_and_who_is_listed():
    assert set(MINERVINI_BOUNDS) == {f.name for f in fields(S)} and all(lo <= getattr(S, k) <= hi for k, (lo, hi) in MINERVINI_BOUNDS.items())
    with pytest.raises(ValueError):
        S.with_(min_rs=100)
    cheap, thin = series(path(*GOOD) / 100), series(path(*GOOD), vol=10)
    assert read(cheap)["status"] == read(thin)["status"] == "READY" and read(cheap)["eligible"] and read(thin)["eligible"]          # every stock is considered
    assert not read(cheap, S.with_(min_price=50))["eligible"] and not read(thin, S.with_(min_value_cr=1))["eligible"]


def test_history_follows_the_screens_breakout_to_its_exit():
    c = path(*GOOD, last=[197.5, 196.0, 170.0, 170.0])
    x = series(c)
    (e,) = H.replay(x, "minervini", first="2024-01-01")
    stop = 187 * 0.995
    assert e["exit"] == "stop" and e["days"] == 2 and e["dips"] == 3 and e["smaller"] and e["rs"] == 90
    assert e["result"] == pytest.approx((min(170.0, stop) / 197.5 - 1) * 100 - COST_PCT)


def test_history_loose_set_also_holds_pullbacks_that_do_not_shrink():
    c = path(185.0, 176.0, 186.0, leg=10, last=[199.0, 198.0, 199.0])
    assert H.replay(series(c), "minervini", first="2024-01-01") == []
    (e,) = H.replay(series(c), "minervini", loose=True, first="2024-01-01")
    assert not e["smaller"]


def bars(n=300, stocks=5, seed=3):
    days = [date(2025, 1, 1) + timedelta(days=int(i * 7 / 5)) for i in range(n)]
    r = np.random.default_rng(seed)
    return {f"S{k}": pd.DataFrame({"bar_date": days, "adj_close": 100 * np.exp(np.cumsum(r.normal(k * 1e-3, 0.01, n)))}) for k in range(stocks)}


def test_ratings_rank_against_every_stock_and_never_look_ahead():
    b = bars()
    b["NEW"] = b["S0"].tail(60).reset_index(drop=True)
    days, got = rs.ratings(b)
    last = {s: a[-1] for s, a in got.items()}
    assert sorted(v for s, v in last.items() if s != "NEW") == [1, 25, 50, 75, 99] or len({v for s, v in last.items() if s != "NEW"}) == 5
    assert np.isnan(got["NEW"]).all() and np.isnan(got["S0"][0])                # under a year of prices
    cut = {s: g[g["bar_date"] <= days[-20]] for s, g in b.items()}
    assert rs.ratings(cut)[1]["S3"][-1] == got["S3"][-20]
    tail_days, tail = rs.ratings(b, last=5)
    assert tail_days == days[-5:] and (tail["S2"] == got["S2"][-5:]).all()


def test_todays_rating_is_the_canslim_pages(db):
    from app.canslim.score import rs_ratings
    from app.fundamental.framework.price_stats import universe_returns
    from app.technical.setups import scan
    day = scan.last_day(db)
    ours, theirs = rs.recent(db, day, refresh=True), rs_ratings(universe_returns(day))
    assert ours["days"][-1] == str(day) and len(theirs) > 100
    assert {s: v[-1] for s, v in ours["ratings"].items() if v[-1] is not None} == theirs


def test_the_reading_agrees_with_the_database(db):
    """One real stock read twice, from the whole market and alone, gives the same reading."""
    if db.execute(text("select to_regclass('setup_scan')")).scalar() is None:
        pytest.skip("migration 0091 not applied here")
    from app.routes.technical.setups import stock
    from app.technical.setups import scan
    got, counts = scan.readings(db, "minervini")
    assert counts["failed"] == 0 and counts["read"] > 100
    sid = next(s for s, r in got.items() if r["status"] in ("BUILDING", "RISING", "READY"))
    alone = stock(db, "minervini", sid.removeprefix("NSE:"), {})["reading"]
    assert {k: v for k, v in got[sid].items() if k != "break_day"} == alone
