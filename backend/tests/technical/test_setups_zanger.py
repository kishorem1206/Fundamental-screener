"""Zanger's momentum breakout on made-up prices and quarters whose answer is known."""
from dataclasses import asdict, fields

import numpy as np
import pytest

from app.technical.opportunities.structure import Daily
from app.technical.setups import around, zanger
from app.technical.setups import history as H
from app.technical.setups.common import MIN_BARS, Series, told
from app.technical.setups.settings import COST_PCT, ZANGER_BOUNDS, Zanger
from app.technical.setups.zanger import MISSING, TREND, broke_out, complete, grew, growth, lacking, pattern, read, why

S = Zanger()
QUARTER = {"quarter": "2024-09-30", "public": "2024-11-14", "profit_growth": 62.0, "sales_growth": 55.0, "turned": False, "profit": True}


def series(close, rs=95.0, results=(QUARTER,), vol=1e6, rng=1.5) -> Series:
    c = np.asarray(close, float)
    lo = c * (1 - rng / 200)
    d = Daily([str(np.datetime64("2024-01-01") + np.timedelta64(i, "D")) for i in range(len(c))], c.copy(), lo * (1 + rng / 100), lo, c, np.broadcast_to(np.asarray(vol, float), c.shape).copy())
    return Series(d, np.broadcast_to(np.asarray(rs, float), c.shape).copy(), results=list(results))


RISE = [*np.linspace(80, 150, 260), *np.linspace(150, 200, 61)[1:]]
REST = [*np.linspace(200, 184, 9)[1:], *np.linspace(184, 196, 9)[1:], *np.linspace(196, 189, 5)[1:], *np.linspace(189, 194, 4)[1:]]          # 8% deep, then a handle of about 4%


def path(*last, rest=REST):
    return np.array([*RISE, *rest, *last])


def test_growth_a_leader_and_a_tight_rest_are_ready():
    m = read(series(path(194.0)))
    assert m["status"] == "READY" and not lacking(m["checks"]) and m["checks"]["breakout_volume"] is None
    assert m["handle"] and m["level"] == m["handle"]["high"] < m["base"]["level"] and m["low"] == m["handle"]["low"]
    assert m["growth"]["quarter"] == "2024-09-30" and m["rs"] == 95


@pytest.mark.parametrize("change,ok", [({}, True), ({"profit_growth": 50.0, "sales_growth": 50.0}, True), ({"profit_growth": 49.9}, False), ({"sales_growth": 49.9}, False), ({"sales_growth": None}, False),
                                       ({"profit_growth": None, "turned": True}, True), ({"profit_growth": None}, False), ({"profit": False, "profit_growth": 80.0}, False)])
def test_both_profit_and_sales_must_have_grown(change, ok):
    x = series(path(194.0), results=[QUARTER | change])
    assert grew(growth(x, len(x) - 1, S), S) is ok
    m = read(x)
    assert (m["status"] == "READY") is ok and ("growth" in lacking(m["checks"])) is not ok


def test_growth_that_is_not_known_is_never_ready():
    for results in ((), (QUARTER | {"public": "2025-12-31"},), (QUARTER | {"quarter": "2023-12-31", "public": "2024-02-14"},)):          # none, not out yet, too old
        m = read(series(path(194.0), results=results))
        assert m["growth"] is None and m["checks"]["growth"] is None and m["status"] == "BUILDING" and lacking(m["checks"]) == ["growth"]
        assert broke_out(series(path(194.0, 200.0), results=results), len(path(194.0, 200.0)) - 1, S) is None


def test_the_newest_public_quarter_counts():
    x = series(path(194.0), results=[QUARTER, QUARTER | {"quarter": "2024-12-31", "public": "2025-02-14", "profit_growth": 10.0}])
    assert grew(growth(x, len(x) - 1, S), S) is (x.dates[-1] < "2025-02-14")
    assert growth(x, x.dates.index("2024-11-14"), S)["quarter"] == "2024-09-30" and growth(x, x.dates.index("2024-11-13"), S) is None


def test_only_leaders_in_an_uptrend():
    assert read(series(path(194.0), rs=89.0))["status"] == "NONE" and read(series(path(194.0), rs=np.nan))["checks"]["leader"] is None
    fell = path(194.0)
    fell[:260] = np.linspace(400, 150, 260)
    assert read(series(fell))["checks"]["averages_in_order"] is False and read(series(fell))["status"] == "NONE"
    assert set(TREND) <= set(read(series(fell))["checks"])


def test_a_breakout_and_its_failure():
    m = read(series(path(194.0, 198.0), vol=[*[1e6] * len(path(194.0)), 2.5e6]))
    assert m["status"] == "BREAKOUT" and m["checks"]["breakout_volume"] and m["breakout"]["age"] == 0
    assert not read(series(path(194.0, 198.0), vol=[*[1e6] * len(path(194.0)), 1.9e6]))["checks"]["breakout_volume"]          # at least double
    assert read(series(path(194.0, 198.0, 210.0)))["status"] == "EXTENDED" and read(series(path(194.0, 198.0, 195.0)))["status"] == "FAILED"
    assert broke_out(series(path(194.0, 198.0, 199.0)), len(path(194.0, 198.0, 199.0)) - 1, S) is None                         # the second close above is not a new one


def test_a_short_rest_counts_only_as_a_flag():
    pole = [*np.linspace(80, 120, 260), *np.linspace(120, 180, 16)[1:]]
    flag = [178, 176, 175, 176, 177, 176.5, 177.5]
    m = read(series([*pole, *flag]))
    assert m["flag"] and m["checks"]["base_length"] and m["base"]["sessions"] < S.min_base
    slow = read(series([*np.linspace(80, 150, 260), *np.linspace(150, 180, 16)[1:], *flag]))          # up a fifth in the month before, not a quarter
    assert not slow["flag"] and not slow["checks"]["base_length"] and slow["status"] == "RISING"


def test_the_stop_is_eight_per_cent_at_most():
    m = read(series(path(194.0, 198.0)))
    assert m["risk_pct"] <= S.max_risk_pct + 0.01 and zanger.stop_of(50, 100, S) == 92 and zanger.stop_of(97, 100, S) == 97


def test_every_check_is_told_in_words():
    for x in (series(path(194.0)), series(path(194.0, 198.0, 195.0)), series(path(194.0), results=()), series(path(194.0), rs=np.nan), series([*RISE][-100:], results=[QUARTER | {"turned": True, "profit_growth": None}])):
        m = read(x)
        rows = told(zanger, m, asdict(S))
        assert [r["key"] for r in rows] and {r["key"] for r in rows} == set(m["checks"]) == set(MISSING)
        assert not any(w in f"{r['label']} {r['detail']}" for r in rows for w in ("None", "nan"))
        lines, ends, cols = why(m)
        assert all(lines) and "None" not in " ".join(lines) and set(cols) == {"rs", "profit_growth", "sales_growth"}


def test_nothing_reads_the_future():
    c = path(194.0, 198.0, 210.0, 190.0)
    x = series(c)
    for t in range(MIN_BARS, len(x)):
        d = x.d
        m = read(x, t=t)
        assert m == read(Series(Daily(d.dates[:t + 1], *(a[:t + 1] for a in (d.open, d.high, d.low, d.close, d.volume))), x.rs[:t + 1], results=x.results)), t
        if m["status"] == "READY":
            assert complete(m["checks"]) and not lacking(m["checks"])


def test_settings_and_history_leaves_at_once_when_it_falls_back():
    assert set(ZANGER_BOUNDS) == {f.name for f in fields(S)} and all(lo <= getattr(S, k) <= hi for k, (lo, hi) in ZANGER_BOUNDS.items())
    c = path(194.0, 198.0, 199.0, 195.5, 195.0)
    x = series(c)
    (e,) = H.replay(x, "zanger", first="2024-01-01")
    level = pattern(x, len(x) - 5, S).level
    assert 195.5 < level and e["exit"] == "average" and e["days"] == 2 and e["result"] == pytest.approx((195.5 / 198 - 1) * 100 - COST_PCT) and e["grew"]          # above the stop, but back under the level
    unknown = series(c, results=())
    assert H.replay(unknown, "zanger", first="2024-01-01") == [] and H.replay(unknown, "zanger", loose=True, first="2024-01-01")[0]["grew"] is None


def test_quarters_as_the_app_reads_them():
    q = around.growth({"2023-09-30": {"eps": 2.0, "profit": 20, "sales": 100}, "2024-09-30": {"eps": 3.2, "profit": 33, "sales": 160}, "2023-12-31": {"eps": -1.0, "profit": -9, "sales": 100}, "2024-12-31": {"eps": 1.0, "profit": 9, "sales": 90}, "2025-03-31": {"eps": 5.0}})
    assert [(r["quarter"], r["public"], r["turned"], r["profit"]) for r in q] == [("2024-09-30", "2024-11-14", False, True), ("2024-12-31", "2025-02-14", True, True)]
    assert q[0]["profit_growth"] == pytest.approx(60) and q[0]["sales_growth"] == pytest.approx(60) and q[1]["profit_growth"] is None
