"""The Blueprint swing on made-up candles whose answer is known."""
from dataclasses import asdict, fields

import numpy as np
import pytest

from app.technical.opportunities.structure import Daily
from app.technical.setups import blueprint
from app.technical.setups import history as H
from app.technical.setups.blueprint import CANDLES, MISSING, broke_out, cycle, lacking, pattern, read, why
from app.technical.setups.common import MIN_BARS, Series, told
from app.technical.setups.settings import BLUEPRINT_BOUNDS, COST_PCT, Blueprint

S = Blueprint()
RISE, REST = np.linspace(80, 200, 240), np.array([197, 194, 191, *[188] * 9])       # half a point a day, then twelve days down 6%


def bars(*last, rise=RISE, rest=REST):
    """Each day 3% wide around its close, then the candles given as open, high, low, close."""
    return [*((c * 0.9995, c * 1.015, c * 0.985, c) for c in (*rise, *rest)), *last]


def series(candles, rs=90.0, vol=1e6, market=None) -> Series:
    o, h, l, c = (np.array(a, float) for a in zip(*candles))
    v = np.full(len(c), 1e6)
    v[len(v) - np.size(vol):] = vol
    d = Daily([str(np.datetime64("2024-01-01") + np.timedelta64(i, "D")) for i in range(len(c))], o, h, l, c, v)
    return Series(d, np.broadcast_to(np.asarray(rs, float), c.shape).copy(), np.full(len(c), 100.0) if market is None else np.asarray(market, float))


QUIET = (188.4, 189.6, 187.0, 188.8)                       # 1.4% wide, inside the day before (185.2 to 190.8)
SHAKE = (188.6, 189.4, 183.5, 189.2)                       # under the lows of the week and back
GAP = (184.4, 189.0, 184.0, 188.6)                         # opens 2% lower, near its low
UP = (189.2, 192.4, 188.8, 192.0)


def test_a_quiet_day_at_an_average_after_a_rest_is_ready():
    m = read(series(bars(QUIET), vol=[5e5]))
    assert m["status"] == "READY" and m["kind"] == "trigger" and m["cycle"] == "2" and lacking(m["checks"]) == []
    assert (m["level"], m["low"], m["stop"]) == (189.6, 187.0, 187.0) and m["held"]["name"] == "21-day average"
    assert m["base"]["sessions"] == 13 and m["base"]["level"] == pytest.approx(203) and m["twice"] == pytest.approx(189.6 + 2 * 2.6)
    assert m["checks"]["quiet_day"] and m["checks"]["tight_stop"] and m["checks"]["breakout_volume"] is None


def test_the_three_candles():
    at = lambda *c: pattern(series(bars(c)), len(bars()), S).kind  # noqa: E731
    assert at(*QUIET) == "trigger" and at(*SHAKE) == "shakeout" and at(*GAP) == "gap"
    assert at(188.6, 189.4, 183.5, 184.4) is None                          # under the lows and closed there: weak
    assert at(187.0, 191.0, 186.0, 188.0) is None and at(188, 188, 188, 188) is None      # an ordinary day; one price all day
    assert at(184.4, 189.0, 184.0, 186.0) is None                          # the gap was not taken back


def test_the_rest_must_be_long_enough_and_not_too_deep():
    short = read(series(bars(QUIET, rest=REST[:7])))
    assert short["status"] == "RISING" and short["checks"]["base_length"] is False and short["base"]["sessions"] == 8
    deep = [*bars(), (188, 190, 128, 189)]                                  # one day down to 37% under the high
    m = read(series([*deep, QUIET]))
    assert m["checks"]["base_depth"] is False and m["status"] == "RISING"


def test_the_ten_day_average_counts_for_fast_stocks_only():
    x = series(bars(QUIET))
    t = len(x) - 1
    assert blueprint.held_at(x, t, S).name == "21-day average" and blueprint.held_at(x, t, S.with_(fast_adr_pct=2)).name == "10-day average"
    far = series(bars((205, 207, 203, 206)))
    assert blueprint.held_at(far, len(far) - 1, S) is None and read(far)["checks"]["at_average"] is False


def test_the_phases():
    at = lambda *c: cycle(series([(v, v * 1.01, v * 0.99, v) for v in np.concatenate(c)]), sum(map(len, c)) - 1, S)  # noqa: E731
    up, down, flat = np.linspace(100, 200, 300), np.linspace(200, 100, 300), np.full(300, 100.0)
    assert at(up) == "2" and at(down) == "4" and at(up[:150]) is None and at(flat) == "1"
    assert at(down, np.linspace(100, 160, 70)) in ("1L", "2E")                               # turning up near its highs
    assert at(flat, np.linspace(100, 130, 40)) == "2E" and at(flat, np.linspace(100, 200, 120)) == "2"
    assert at(up, np.linspace(200, 150, 25)) == "3"                                          # price under the 200-day, the 50-day still over it


@pytest.mark.parametrize("rs,leader,status", [(70, True, "READY"), (69, False, "NONE"), (np.nan, None, "READY")])
def test_only_leaders(rs, leader, status):
    m = read(series(bars(QUIET), rs=rs))
    assert m["checks"]["leader"] is leader and m["status"] == status


def test_a_topping_stock_is_left_out_and_a_new_one_read_from_its_50_day_average():
    down = series(bars(QUIET, rise=np.array([*np.linspace(400, 160, 210), *np.linspace(160, 200, 30)])))
    assert read(down)["status"] == "NONE" and read(down)["checks"]["right_phase"] is False
    young = read(series(bars(QUIET, rise=np.linspace(60, 200, 120)), rs=np.nan))
    assert young["cycle"] is None and young["checks"]["right_phase"] is True and young["status"] == "READY"


def test_a_stop_that_is_too_wide_is_not_ready():
    wide = (188.0, 190.0, 178.0, 189.4)                                    # 6.3%, over the 6% and one and a half average days
    m = read(series(bars(wide)))
    assert m["kind"] == "shakeout" and m["status"] == "BUILDING" and lacking(m["checks"]) == ["small_candle"]
    assert broke_out(series(bars(wide, UP)), len(bars()) + 1, S) is None


def test_the_candle_counts_on_its_own_day_only():
    idle = (188.8, 189.5, 186.4, 187.6)
    late = series(bars(SHAKE, (188.8, 189.3, 184.4, 185.2), UP))
    assert broke_out(late, len(late) - 1, S) is None and read(series(bars(SHAKE, (188.8, 189.3, 184.4, 185.2))))["kind"] is None
    assert pattern(series(bars(SHAKE, idle)), len(bars()) + 1, S.with_(trigger_days=3)).kind is not None


def test_a_breakout_holds_until_a_close_under_the_candles_low():
    m = read(series(bars(QUIET, UP), vol=[1e6, 2e6]))
    assert m["status"] == "BREAKOUT" and m["checks"]["breakout_volume"] and m["breakout"]["floor"] == 187.0 and m["level"] == 189.6
    assert read(series(bars(QUIET, UP, (190, 190.5, 187.4, 188))))["status"] == "BREAKOUT"             # under the level, over the low
    lost = read(series(bars(QUIET, UP, (189, 189.5, 178, 178.5))))
    assert lost["status"] == "FAILED" and lost["breakout"]["fell_back"]["sessions"] == 1
    assert read(series(bars(QUIET, UP, (193, 202, 192.5, 201))))["status"] == "EXTENDED"


def test_a_new_candle_after_a_failed_breakout_counts_again():
    lost, again = (189, 189.5, 186.0, 186.5), (186.4, 187.6, 185.9, 186.9)
    x = series(bars(QUIET, UP, lost, again))
    assert read(x, t=len(x) - 2)["status"] == "FAILED"
    m = read(x, S.with_(fast_adr_pct=2))                                   # so that the 10-day average, the nearest one, counts
    assert m["status"] == "READY" and m["breakout"] is None and m["level"] == 187.6


def test_an_opening_far_past_the_level_is_no_breakout():
    jump = (191.0, 193.0, 190.4, 192.0)                                    # 0.7% over the level at the open
    x = series(bars(QUIET, jump))
    assert broke_out(x, len(x) - 1, S) is None and broke_out(x, len(x) - 1, S, ("gapped",)).kind == "trigger"
    dipped = series(bars(QUIET, (188.8, 192.4, 186.5, 192.0)))             # went under the low first: the stop would have been met
    assert broke_out(dipped, len(dipped) - 1, S) is None


def test_the_line_against_the_market_and_the_big_gap():
    n = len(bars(QUIET))
    weak = np.concatenate([np.full(n - 6, 100.0), np.linspace(100, 88, 6)])                 # the market falls while the stock rests
    assert read(series(bars(QUIET), market=weak))["checks"]["rs_line"] is True and read(series(bars(QUIET)))["checks"]["rs_line"] is False
    assert read(series(bars(QUIET), market=np.full(n, np.nan)))["checks"]["rs_line"] is None
    rise = bars(QUIET)
    i = 200
    rise = [tuple(v * (1.05 if k >= i else 1) for v in c) for k, c in enumerate(rise)]
    vol = np.full(len(rise), 1e6)
    vol[i] = 3e6
    m = read(series(rise, vol=vol))
    assert m["checks"]["big_gap"] and m["gap_day"]["open_pct"] == pytest.approx(5.2, abs=0.3) and m["gap_day"]["volume_ratio"] == 3
    assert read(series(rise))["gap_day"] is None                            # without the volume


def test_every_check_is_told_in_words():
    for x in (series(bars(QUIET)), series(bars(SHAKE), rs=np.nan), series(bars(QUIET, UP, (189, 189.5, 178, 178.5))), series(bars()), series(bars(QUIET, rise=RISE[-120:]), market=np.full(133, np.nan)), series(bars((205, 207, 203, 206)))):
        m = read(x)
        rows = told(blueprint, m, asdict(S))
        assert {r["key"] for r in rows} == set(m["checks"]) == set(MISSING)
        words = " ".join(f"{r['label']} {r['detail']}" for r in rows).replace("None on the last day", "").replace("None in the last", "")
        assert "None" not in words and "nan" not in words
        if m["kind"]:
            lines, ends, cols = why(m)
            assert "None" not in " ".join(filter(None, lines)) and set(cols) == {"rs", "candle", "held", "cycle"} and cols["candle"] in CANDLES.values()


def test_nothing_reads_the_future():
    x = series(bars(QUIET, UP, (190, 190.5, 187.4, 188), SHAKE, (189, 189.5, 178, 178.5)))
    d = x.d
    for t in range(MIN_BARS, len(x)):
        assert read(x, t=t) == read(Series(Daily(d.dates[:t + 1], *(a[:t + 1] for a in (d.open, d.high, d.low, d.close, d.volume))), x.rs[:t + 1], x.market[:t + 1])), t


def test_settings_and_past_results():
    assert set(BLUEPRINT_BOUNDS) == {f.name for f in fields(S)} and all(lo <= getattr(S, k) <= hi for k, (lo, hi) in BLUEPRINT_BOUNDS.items())
    e = H.replay(series(bars(QUIET, UP, (188, 188.5, 186.0, 188), (188, 189, 187, 188))), "blueprint", first="2024-01-01")[-1]
    assert e["exit"] == "stop" and e["days"] == 1 and e["result"] == pytest.approx((187.0 / 192 - 1) * 100 - COST_PCT) and e["kind"] == "trigger" and e["cycle"] == "2" and not e["gapped"]
