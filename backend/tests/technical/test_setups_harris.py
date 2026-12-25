"""Harris's pullback on made-up candles whose answer is known."""
from dataclasses import asdict, fields

import numpy as np
import pytest

from app.technical.opportunities.structure import Daily
from app.technical.setups import harris
from app.technical.setups import history as H
from app.technical.setups.common import MIN_BARS, Series, told
from app.technical.setups.harris import CANDLES, MISSING, broke_out, held_at, lacking, pattern, read, why
from app.technical.setups.settings import COST_PCT, HARRIS_BOUNDS, Harris

S = Harris()
RISE = np.linspace(60, 200, 200)                           # 0.7 points a day: the 50-day average ends 17 points under it


def bars(*last, rise=RISE):
    """A steady rise and a calm fall of 6% to its 50-day average, each day 2% wide; then the candles given as open, high, low, close."""
    fall = np.linspace(rise[-1], rise[-1] * 0.94, 9)[1:]
    out = [(c * 0.9995, c * 1.01, c * 0.99, c) for c in (*rise, *fall)]
    return [*out, *last]


def series(candles, rs=90.0, vol=1e6, results=()) -> Series:
    o, h, l, c = (np.array(a, float) for a in zip(*candles))
    v = np.full(len(c), 1e6)
    v[len(v) - np.size(vol):] = vol
    d = Daily([str(np.datetime64("2024-01-01") + np.timedelta64(i, "D")) for i in range(len(c))], o, h, l, c, v)
    return Series(d, np.broadcast_to(np.asarray(rs, float), c.shape).copy(), results=list(results))


LAST = bars()[-1]                                          # close 188, high 189.88, low 186.12
INSIDE = (188.6, 189.5, 187.0, 187.9)
TAIL = (188.4, 189.2, 184.0, 189.0)
UP = (189.0, 191.5, 188.6, 191.0)


def test_a_candle_inside_the_day_before_at_an_average_is_ready():
    m = read(series(bars(INSIDE)))
    assert m["status"] == "READY" and m["kind"] == "inside" and not lacking(m["checks"])
    assert (m["level"], m["low"], m["stop"]) == (189.5, 187.0, 187.0) and m["held"]["name"] in {n for _, n in harris.AVERAGES.values()}
    assert m["base"]["level"] == pytest.approx(202) and m["base"]["sessions"] == 9 and m["reward"] == pytest.approx((202 - 189.5) / 2.5, abs=0.05)


def test_the_five_candles():
    before = LAST[3]
    at = lambda *c: pattern(series(bars(c)), len(bars()), S).kind
    assert at(*TAIL) == "tail" and at(before * 0.975, 188.6, 183.0, 188.4) == "gap"
    assert at(187.8, 189.6, 185.9, 189.4) == "reversal" and at(*INSIDE) == "inside"
    assert at(188.6, 190.2, 189.0 - 0.6, 189.4) == "tight"                                   # over the high before, so not inside, but narrow
    assert at(188.0, 189.0, 183.5, 184.4) is None and at(188, 188, 188, 188) is None          # closed near its low; one price all day


def test_the_day_has_to_close_at_or_above_the_level_it_went_to():
    x = series(bars((188.0, 188.4, 150.0, 151.0)))
    assert held_at(x, len(x) - 1, 199, S) == []
    m = read(x)
    assert m["checks"]["at_level"] is False and m["checks"]["uptrend"] is False and m["status"] == "NONE"


def test_an_earlier_high_counts_once_it_was_closed_above():
    c = np.array([*np.linspace(100, 150, 80), *np.linspace(150, 135, 16)[1:], *np.linspace(135, 178, 60)[1:], *np.linspace(178, 153, 13)[1:]])
    x = series([(v, v * 1.01, v * 0.99, v) for v in c])
    highs = harris.earlier_highs(x, len(x) - 1, int(np.argmax(x.h)), S)
    assert highs == [pytest.approx(151.5)] and held_at(x, len(x) - 1, int(np.argmax(x.h)), S)[0].name == "earlier high"


def test_a_pullback_is_over_once_half_of_it_is_won_back():
    back = [(c, c * 1.01, c * 0.99, c) for c in np.linspace(188, 197, 6)[1:]]
    x = series(bars(*back, (196, 197.5, 194.0, 195.0)))
    b = harris.fall(x, len(x) - 1, S)
    assert b.level == pytest.approx(197 * 1.01) and b.sessions == 1 and b.depth_pct < 3 and x.h[harris.old_high(x, len(x) - 1, S)] == pytest.approx(202)
    m = read(x)
    assert m["status"] == "RISING" and m["old_high"] == 202 and m["checks"]["pulled_back"] is False


def test_without_a_candle_it_is_building_and_without_a_pullback_rising():
    m = read(series(bars((188.0, 190.4, 185.0, 187.4))))
    assert m["status"] == "BUILDING" and lacking(m["checks"]) == ["candle"] and m["kind"] is None and m["reward"] is None and m["candle"] is None
    up = read(series([(c, c * 1.01, c * 0.99, c) for c in RISE]))
    assert up["status"] == "RISING" and up["checks"]["pulled_back"] is False


def test_too_wide_a_candle_is_not_ready():
    wide = (187.0, 190.0, 172.0, 189.5)
    m = read(series(bars(wide)))
    assert m["kind"] == "tail" and m["candle"]["width_pct"] > 8 and m["status"] == "BUILDING" and lacking(m["checks"]) == ["small_candle"]
    assert broke_out(series(bars(wide, UP)), len(bars()) + 1, S) is None


def test_the_candle_counts_for_three_sessions_while_its_low_holds():
    quiet = (188.5, 189.4, 187.0, 188.0)
    wide = (188.0, 189.4, 186.7, 187.2)
    assert read(series(bars(TAIL, quiet)))["status"] == "READY"
    x = series(bars(TAIL, wide, (187.5, 189.9 - 0.8, 183.9, 184.4)))                          # under the low of the tail
    assert read(x)["kind"] != "tail"
    assert broke_out(series(bars(INSIDE, (188, 191.4, 186.5, 191))), len(bars()) + 1, S) is None          # went under the low first: the stop would have been met


def test_a_breakout_holds_until_a_close_under_the_candles_low():
    m = read(series(bars(INSIDE, UP), vol=[1e6, 2e6]))
    assert m["status"] == "BREAKOUT" and m["checks"]["breakout_volume"] and m["level"] == 189.5 and m["breakout"]["floor"] == 187.0
    under = read(series(bars(INSIDE, UP, (190, 190.5, 188, 188.5))))
    assert under["status"] == "BREAKOUT" and under["to_level_pct"] > 0 and under["checks"]["holds_level"]          # under the level, over the low
    lost = read(series(bars(INSIDE, UP, (188, 188.5, 185, 185.5))))
    assert lost["status"] == "FAILED" and lost["breakout"]["fell_back"]["sessions"] == 1 and not lost["checks"]["holds_level"]
    assert read(series(bars(INSIDE, UP, (192, 202, 191.5, 201))))["status"] == "EXTENDED"


@pytest.mark.parametrize("rs,leader,status", [(70, True, "READY"), (69, False, "NONE"), (np.nan, None, "READY")])
def test_only_leaders(rs, leader, status):
    m = read(series(bars(INSIDE), rs=rs))
    assert m["checks"]["leader"] is leader and m["status"] == status


def test_the_trend_needs_a_rising_average():
    down = series(bars(INSIDE, rise=np.array([*np.linspace(500, 160, 180), *np.linspace(160, 200, 20)])))
    assert read(down)["checks"]["uptrend"] is False and read(down)["status"] == "NONE"


def test_every_check_is_told_in_words():
    q = {"quarter": "2024-06-30", "public": "2024-07-01", "profit_growth": 20.0, "sales_growth": 5.0, "turned": False, "profit": True}
    for x in (series(bars(INSIDE)), series(bars(TAIL), results=[q]), series(bars(INSIDE, UP, (188, 188.5, 185, 185.5)), rs=np.nan), series(bars()), series([(c, c * 1.01, c * 0.99, c) for c in RISE])):
        m = read(x)
        rows = told(harris, m, asdict(S))
        assert {r["key"] for r in rows} == set(m["checks"]) == set(MISSING)
        assert not any(w in f"{r['label']} {r['detail']}" for r in rows for w in ("None", "nan"))
        assert "the candle's low" in rows[-1]["label"]
        if m["kind"]:
            lines, ends, cols = why(m)
            assert "None" not in " ".join(filter(None, lines)) and set(cols) == {"rs", "candle", "held", "reward"} and cols["candle"] in CANDLES.values()


def test_nothing_reads_the_future():
    x = series(bars(TAIL, INSIDE, UP, (190, 190.5, 188, 188.5), (188, 188.5, 183, 183.5)))
    d = x.d
    for t in range(MIN_BARS, len(x)):
        assert read(x, t=t) == read(Series(Daily(d.dates[:t + 1], *(a[:t + 1] for a in (d.open, d.high, d.low, d.close, d.volume))), x.rs[:t + 1])), t


def test_settings_and_past_results():
    assert set(HARRIS_BOUNDS) == {f.name for f in fields(S)} and all(lo <= getattr(S, k) <= hi for k, (lo, hi) in HARRIS_BOUNDS.items())
    x = series(bars(INSIDE, UP, (188, 188.5, 186.0, 188), (188, 189, 187, 188)))
    e = H.replay(x, "harris", first="2024-01-01")[-1]
    assert e["exit"] == "stop" and e["days"] == 1 and e["result"] == pytest.approx((187.0 / 191 - 1) * 100 - COST_PCT) and e["kind"] == "inside" and not e["back"]
