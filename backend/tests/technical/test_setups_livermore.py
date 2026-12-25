"""Livermore's pivotal point on made-up prices whose answer is known."""
from dataclasses import asdict, fields

import numpy as np
import pytest

from app.technical.opportunities.structure import Daily
from app.technical.setups import history as H
from app.technical.setups.common import MIN_BARS, Series, told
from app.technical.setups.livermore import FORM, MISSING, QUIET, SHAPES, TREND, broke_out, complete, lacking, pattern, read, tight_area, warning, why
from app.technical.setups.settings import COST_PCT, LIVERMORE_BOUNDS, Livermore

S = Livermore()
STATUSES = ("READY", "BREAKOUT", "BUILDING", "RISING", "EXTENDED", "FAILED", "NONE")


def series(close, market=None, group=80.0, vol=1e6, rng=2.0) -> Series:
    c = np.asarray(close, float)
    lo = c * (1 - rng / 200)
    d = Daily([str(np.datetime64("2024-01-01") + np.timedelta64(i, "D")) for i in range(len(c))], c.copy(), lo * (1 + rng / 100), lo, c, np.broadcast_to(np.asarray(vol, float), c.shape).copy())
    m = np.full(len(c), 100.0) if market is None else np.asarray(market, float)
    return Series(d, np.full(len(c), 85.0), m, np.full(len(c), group))


RISE = [*np.linspace(80, 150, 240), *np.linspace(150, 200, 61)[1:]]
REST = [*np.linspace(200, 178, 11)[1:], *np.linspace(178, 192, 11)[1:]]          # down 11%, then most of the way back
QUIET_AREA = [192.0, 191.5, 192.3, 191.8, 192.1]


def path(*last, rest=REST, area=QUIET_AREA):
    return np.array([*RISE, *rest, *area, *last])


def test_a_quiet_area_inside_the_rest_is_the_pivotal_point():
    m = read(series(path(192.0)))
    assert m["status"] == "READY" and all(m["checks"][k] for k in (*TREND, *FORM)) and any(m["checks"][k] for k in QUIET)
    assert m["level"] == m["area"]["top"] == pytest.approx(192.3 * 0.99 * 1.02, abs=0.3) and m["level"] < m["base"]["level"]          # not the top of the rest
    assert m["area"]["sessions"] >= 5 and m["low"] == m["area"]["low"] and m["stop"] == m["low"] and m["shape"] in SHAPES


def test_the_first_close_above_it_is_the_breakout_and_the_level_was_known_before():
    up = path(192.0, 196.0)
    m = read(series(up))
    assert m["status"] == "BREAKOUT" and m["breakout"]["age"] == 0 and m["level"] == read(series(up[:-1]))["level"]
    assert m["close"] < m["base"]["level"]                                                          # above the pivotal point, still under the top of the rest
    assert read(series(path(192.0, 196.0, 206.0)))["status"] == "EXTENDED"
    fell = read(series(path(192.0, 196.0, 190.0)))
    assert fell["status"] == "FAILED" and fell["breakout"]["fell_back"]["sessions"] == 1 and fell["checks"]["holds_level"] is False


def test_an_area_is_as_long_as_it_stays_narrow():
    x = series(path())
    a = tight_area(x, len(x) - 1, S)
    assert a and a.top / a.low - 1 <= S.tight_ranges * x.adr[-1] / 100 and len(x) - a.start >= 5
    wide = series([*RISE, 200, 185, 199, 184, 198.0])
    assert tight_area(wide, len(wide) - 1, S) is None and pattern(wide, len(wide) - 1, S).level == pattern(wide, len(wide) - 1, S).base.level


def test_only_a_longer_rise_that_beats_the_market():
    behind = series(path(192.0), market=np.linspace(50, 300, len(path(192.0))) ** 1.5)
    assert read(behind)["status"] == "NONE" and read(behind)["checks"]["beats_market"] is False
    falling = path(192.0)
    falling[:240] = np.linspace(500, 160, 240)
    assert read(series(falling))["checks"]["rising_200"] is False and read(series(falling))["status"] == "NONE"
    unknown = read(series(path(192.0), market=np.full(len(path(192.0)), np.nan)))
    assert unknown["checks"]["beats_market"] is None and unknown["status"] == "READY"          # not known is not counted, not failed


@pytest.mark.parametrize("kind", ["drop", "gap", "reversal"])
def test_one_warning_candle_holds_it_back(kind):
    c = path(192.0)
    x = series(c)
    i = len(c) - 3
    x.v[i] = 3e6
    if kind == "reversal":
        x.h[i], x.l[i], x.c[i] = 202, 191, 191.5
    elif kind == "gap":
        x.h[i], x.o[i], x.c[i], x.l[i] = 188, 187.5, 187.4, 187
    else:
        x.c[i], x.l[i] = 188, 187.9
    got = warning(x, len(c) - 1, S)
    assert got == (kind, i)
    m = read(x)
    assert m["warning"]["kind"] == kind and m["status"] == "BUILDING" and "no_warning" in lacking(m["checks"])
    x.v[i] = 1e6
    assert warning(x, len(c) - 1, S) is None                                                         # the same candle on usual volume is none


def test_a_short_rest_is_only_rising():
    m = read(series([*RISE, 199, 198.5, 199.2, 198.8, 199.0]))
    assert m["status"] == "RISING" and not m["checks"]["base_length"]


def test_the_stop_is_never_more_than_ten_per_cent_away():
    m = read(series(path(192.0, 196.0), rng=7.0))
    if m["breakout"]:
        assert m["risk_pct"] <= S.max_risk_pct + 0.01 and m["checks"]["stop_distance"] == (m["low"] >= m["stop"] - 0.01)
    text = next(c["detail"] for c in told(__import__("app.technical.setups.livermore", fromlist=["x"]), m, asdict(S)) if c["key"] == "stop_distance")
    assert ("held at 10%" in text) == (not m["checks"]["stop_distance"])


def test_every_check_is_told_in_words():
    from app.technical.setups import livermore
    for last in ((), (192.0,), (192.0, 196.0), (192.0, 196.0, 190.0)):
        m = read(series(path(*last)))
        rows = told(livermore, m, asdict(S))
        assert [r["key"] for r in rows] and {r["key"] for r in rows} == set(m["checks"]) == set(MISSING) and all(r["ok"] is m["checks"][r["key"]] for r in rows)
        assert not any(w in r["detail"] for r in rows for w in ("None", "nan")) or m["warning"] is None
        lines, ends, cols = why(m)
        assert lines[0] and ends and set(cols) == {"rs", "shape", "group_pct"}
    m = read(series([*RISE, 200, 185, 199, 184, 198.0], group=np.nan))
    assert m["area"] is None and m["group_pct"] is None and all(r["detail"] for r in told(livermore, m, asdict(S)))


def test_what_is_lacking_matches_the_status():
    x = series(path(192.0, 196.0, 190.0, 189.0, 191.0, 190.0, 191.0, 192.0, 191.0))
    for t in range(MIN_BARS, len(x)):
        m = read(x, t=t)
        assert m["status"] in STATUSES
        if m["status"] == "BUILDING":
            assert lacking(m["checks"])
        if m["status"] == "READY":
            assert not lacking(m["checks"]) and complete(m["checks"])


def test_nothing_reads_the_future():
    c = path(192.0, 196.0, 206.0, 190.0)
    x = series(c, market=np.linspace(90, 110, len(c)))
    for t in range(MIN_BARS, len(x)):
        d = x.d
        cut = Series(Daily(d.dates[:t + 1], *(a[:t + 1] for a in (d.open, d.high, d.low, d.close, d.volume))), x.rs[:t + 1], x.market[:t + 1], x.group[:t + 1])
        assert read(x, t=t) == read(cut), t


def test_settings_and_history():
    assert set(LIVERMORE_BOUNDS) == {f.name for f in fields(S)} and all(lo <= getattr(S, k) <= hi for k, (lo, hi) in LIVERMORE_BOUNDS.items())
    x = series(path(192.0, 196.0, 197.0, 170.0, 170.0))
    (e,) = H.replay(x, "livermore", first="2024-01-01")
    low = broke_out(x, len(x) - 4, S).area.low
    assert e["exit"] == "stop" and e["days"] == 2 and e["result"] == pytest.approx((170 / 196 - 1) * 100 - COST_PCT) and 170 < low
    assert e["clean"] and e["inside"] and e["rs"] == 85
