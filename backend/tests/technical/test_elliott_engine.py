"""Elliott Wave + Fibonacci engine (app/technical/elliott), E1: swings, the hard rules, the templates, the Fibonacci
relationships and zones, invalidation, status, the oscillator and the wording, on synthetic price paths built from
exact ratios. The real reference counts are pinned separately, after they are confirmed by eye."""
import json
import re

import numpy as np
import pytest

from app.technical.elliott import counts as cn
from app.technical.elliott import fib, rules
from app.technical.elliott import settings as S
from app.technical.elliott import status as stt
from app.technical.elliott.engine import analyse_arrays
from app.technical.elliott.momentum import ewo
from app.technical.elliott.swings import atr, swings, thresholds, zigzag


def path(knots):
    """Straight lines between (candle, price) knots; each candle ±0.3 around its open/close."""
    xs, ys = zip(*knots)
    closes = np.interp(np.arange(xs[-1] + 1), xs, ys)
    o = np.concatenate([[closes[0]], closes[:-1]])
    h, l = np.maximum(o, closes) + 0.3, np.minimum(o, closes) - 0.3
    return [f"d{i}" for i in range(len(closes))], o, h, l, closes, np.full(len(closes), 1000.0)


def mirror(d, top=300.0):
    dates, o, h, l, c, v = d
    return dates, top - o, top - l, top - h, top - c, v


# W1 20, W2 50 %, W3 2.0×W1, W4 31 % of W3, W5 ≈ W1, then a fall: the chart pattern test's impulse
IMPULSE = [(0, 100), (10, 100), (25, 120), (35, 110), (60, 150), (70, 138), (85, 160), (100, 140)]


# ── swings ─────────────────────────────────────────────────────────────────────────────────────────────────────────
def test_swings_alternate_and_the_last_point_is_provisional():
    dates, o, h, l, c, v = path(IMPULSE)
    piv = swings(o, h, l, c, "1D")["minor"]
    kinds = [x.kind for x in piv]
    assert all(a != b for a, b in zip(kinds, kinds[1:]))
    assert all(x.confirmed for x in piv[:-1]) and not piv[-1].confirmed
    assert [x.i for x in piv] == [11, 25, 35, 60, 70, 85, 100]
    assert all(x.known >= x.i for x in piv[:-1])


def test_swings_are_causal_adding_candles_never_moves_a_pivot():
    dates, o, h, l, c, v = path(IMPULSE + [(115, 152), (130, 128), (150, 170)])
    a = atr(h, l, c)
    thr = thresholds(h, l, c, 2.5, 3.0, a)
    full = [x for x in zigzag(o, h, l, c, thr, 3) if x.confirmed]
    for k in (40, 66, 90, 120, 140):
        part = [x for x in zigzag(o[:k], h[:k], l[:k], c[:k], thr[:k], 3) if x.confirmed]
        assert part == [x for x in full if x.known < k]


def test_percent_floor_ignores_small_wiggles():
    # 1 % wiggles around a flat line: below the 3 % floor of a daily swing
    knots = [(i * 5, 100 + (1 if i % 2 else 0)) for i in range(40)]
    dates, o, h, l, c, v = path(knots)
    piv = swings(o, h, l, c, "1D")["minor"]
    assert len([x for x in piv if x.confirmed]) == 0


# ── hard rules ─────────────────────────────────────────────────────────────────────────────────────────────────────
def _failed(checks):
    return [x["rule"] for x in checks if not x["ok"]]


def test_wave_two_may_not_pass_the_start_of_wave_one():
    checks, _, _ = rules.impulse([100, 120, 95], 1)
    assert _failed(checks) == ["W2 stays inside the start of W1"]


def test_wave_three_may_not_be_the_shortest():
    checks, _, _ = rules.impulse([100, 120, 110, 126, 121, 150], 1)
    assert _failed(checks) == ["W3 is not the shortest of 1, 3 and 5"]


def test_wave_four_overlap_breaks_the_count_unless_the_waves_contract():
    checks, diagonal, _ = rules.impulse([100, 120, 110, 140, 115], 1)
    assert not diagonal and _failed(checks) == ["W4 stays out of W1's territory"]
    checks, diagonal, _ = rules.impulse([100, 120, 108, 124, 113, 122], 1)
    assert diagonal and not _failed(checks)


def test_running_wave_five_is_capped_when_wave_three_is_shorter_than_wave_one():
    checks, _, cap = rules.impulse([100, 120, 110, 126, 121, 135], 1)
    assert not _failed(checks) and cap == pytest.approx(137)
    checks, _, _ = rules.impulse([100, 120, 110, 126, 121, 140], 1)       # W5 already longer than W3
    assert _failed(checks) == ["W3 is not the shortest of 1, 3 and 5"]


@pytest.mark.parametrize("p,pattern,rare,ok", [
    ([100, 80, 92, 70], "zigzag", False, True),              # B 60 % of A
    ([100, 80, 99, 78], "flat_regular", False, True),        # B 95 %
    ([100, 80, 104.7, 75, 90], "flat_expanded", False, True),  # B 123.5 %, C beyond A's end
    ([100, 80, 104, 85, 95], "flat_running", True, True),    # B 120 %, C short of A's end
    ([100, 80, 115], "flat_expanded", False, False),          # B 175 %: no correction of that A
])
def test_correction_patterns(p, pattern, rare, ok):
    checks, got, is_rare = rules.correction(p)
    assert got == pattern and is_rare == rare and all(x["ok"] for x in checks) == ok


# ── Fibonacci ──────────────────────────────────────────────────────────────────────────────────────────────────────
def _prices(rel):
    return [round(x["price"], 2) for x in rel]


def test_relationship_levels_are_exact():
    assert _prices(fib.relationships("W2", "impulse", [100, 120, 112], 1)) == [110, 107.64, 104.72, 102.92]
    assert _prices(fib.relationships("W3", "impulse", [100, 120, 110, 125], 1)) == [142.36, 150, 162.36, 174.72]
    w5 = {x["label"]: round(x["price"], 2) for x in fib.relationships("W5", "impulse", [100, 120, 110, 150, 138, 145], 1)}
    assert w5 == {"W5 = W1": 158, "61.8% of 0→3 from W4's end": 168.9, "inverse 123.6% of W4": 152.83, "inverse 161.8% of W4": 157.42}
    c = fib.relationships("C", "zigzag", [100, 80, 92, 85], -1, prior=130)
    assert {x["base"] for x in c} == {"A", "prior"} and round(c[1]["price"], 2) == 72    # C = A from B's end


def test_two_ratios_of_one_swing_are_not_confluence():
    rel = fib.relationships("W2", "impulse", [100, 120, 112], 1)
    z = fib.zone(rel, [], 112, 1.0, "W2", [100, 120, 112], 1)
    assert z["single"] and z["n"] == 1                       # the core band 50–61.8 %
    assert z["low"] == pytest.approx(107.64 - 0.25) and z["high"] == pytest.approx(110 + 0.25)
    swing = [{"price": 107.5, "label": "swing low", "base": "swing:3", "kind": "swing"},
             {"price": 107.8, "label": "swing low", "base": "swing:9", "kind": "swing"}]
    z = fib.zone(rel, swing, 112, 1.0, "W2", [100, 120, 112], 1)
    assert not z["single"] and z["n"] == 2                   # W1's 61.8 % + earlier swings (all swings count once)
    assert z["low"] <= 107.5 and z["high"] >= 107.8


def test_a_zone_the_leg_has_passed_loses_to_one_ahead():
    rel = fib.relationships("W2", "impulse", [100, 120, 106], 1)        # price already below 61.8 %
    extra = [{"price": 107.7, "label": "s", "base": "swing:1", "kind": "swing"},
             {"price": 103.0, "label": "s", "base": "swing:2", "kind": "swing"}]
    z = fib.zone(rel, extra, 106, 1.0, "W2", [100, 120, 106], 1)
    assert z["low"] < 103.0 < z["high"]                      # the 85.4 % + swing cluster still ahead


@pytest.mark.parametrize("setup,pattern,p,s,price,side", [
    ("W2", "impulse", [100, 120, 112], 1, 100, "below"),
    ("W3", "impulse", [100, 120, 110, 125], 1, 110, "below"),
    ("W4", "impulse", [100, 120, 110, 150, 140], 1, 120, "below"),
    ("W5", "impulse", [100, 120, 110, 150, 138, 150], 1, 138, "below"),
    ("W5_DONE", "impulse", [100, 120, 110, 150, 138, 160, 150], 1, 160, "above"),
    ("B", "zigzag", [100, 80, 90], -1, 100, "above"),
    ("C", "zigzag", [100, 80, 90, 85], -1, 90, "above"),
    ("ABC_DONE", "zigzag", [100, 80, 90, 70, 78], -1, 70, "below"),
    ("W2", "impulse", [200, 180, 188], -1, 200, "above"),
])
def test_invalidation_levels(setup, pattern, p, s, price, side):
    inv = fib.invalidation(setup, pattern, p, s, None)
    assert inv["price"] == price and inv["side"] == side and inv["rule"]


def test_status_from_forming_to_turning():
    zone = {"low": 100.0, "high": 105.0}
    st = lambda **k: stt.status(zone, -1, k.get("ext", k["close"]), k.get("h", k["close"] + 0.5), k.get("l", k["close"] - 0.5), k["close"], 2.0)["state"]
    assert st(close=120) == "FORMING"
    assert st(close=108) == "APPROACHING"
    assert st(close=105.5, l=104.0) == "TESTING"
    assert st(close=106.5, ext=103.0, l=105.8) == "TURNING"
    assert st(close=98.0, h=99.5) == "PAST_ZONE"
    assert stt.status(zone, -1, 105.5, 106.0, 104.0, 105.5, 2.0, projection=True)["state"] == "NEAR_PROJECTION"


def test_ratio_fit():
    assert cn.ratio_fit("W2/W1", 0.618) == 1.0 and cn.ratio_fit("W2/W1", 0.64) == 1.0
    assert 0.5 <= cn.ratio_fit("W2/W1", 0.69) < 1.0
    assert cn.ratio_fit("W2/W1", 0.95) == 0.0 and cn.ratio_fit("W2/W1", 0.3) == 0.0


# ── whole readings ─────────────────────────────────────────────────────────────────────────────────────────────────
def test_textbook_impulse_is_the_primary_reading():
    r = analyse_arrays(*path(IMPULSE), "1D", min_history=60, exploratory=True)
    p = r["primary"]
    assert r["status"] == "OK" and p["setup"] == "W5_DONE" and p["family"] == "impulse" and p["direction"] == "up"
    assert [x["label"] for x in p["points"]] == ["0", "1", "2", "3", "4", "5", "A"]
    assert [x["i"] for x in p["points"]] == [11, 25, 35, 60, 70, 85, 100]
    assert all(x["ok"] for x in p["rules"])
    assert p["invalidation"]["price"] == pytest.approx(160.3) and p["invalidation"]["side"] == "above"
    assert p["implication"] == "down"
    ratios = {x["name"]: x["value"] for x in p["ratios"]}
    assert ratios["W2/W1"] == pytest.approx(10.6 / 20.6, abs=1e-3) and ratios["W3/W1"] == pytest.approx(40.6 / 20.6, abs=1e-3)


def test_falling_impulse_mirrors_the_rising_one():
    r = analyse_arrays(*mirror(path(IMPULSE)), "1D", min_history=60, exploratory=True)
    p = r["primary"]
    assert p["setup"] == "W5_DONE" and p["direction"] == "down" and p["implication"] == "up"
    assert [x["i"] for x in p["points"]] == [11, 25, 35, 60, 70, 85, 100]


def test_wave_three_after_a_wave_two_in_its_zone():
    # a fall into the start, W1 100→120, W2 to 107.6 (61.8 %), W3 running to 131
    r = analyse_arrays(*path([(0, 115), (20, 100), (40, 120), (55, 107.64), (80, 131)]), "1D", min_history=60, exploratory=True)
    w3 = r["primary"]
    assert w3["setup"] == "W3" and w3["direction"] == "up" and w3["completed_in_zone"] is True
    assert w3["invalidation"]["price"] == pytest.approx(107.34) and w3["invalidation"]["hard"]["price"] == pytest.approx(99.7)
    assert w3["projection"]["label"].startswith("161.8% of W1")
    assert w3["projection"]["price"] == pytest.approx(107.34 + 1.618 * 20.6, abs=0.01)
    assert {x["setup"] for x in r["alternates"]} <= {"C", "ABC_DONE"}       # the same swings read as a correction


def test_a_running_leg_short_of_the_first_legs_end_gives_no_momentum_evidence():
    # the same three swings read as W3 or as C; the running leg (to 117) has not passed W1's / A's end (120.3)
    d = path([(0, 115), (20, 100), (40, 120), (55, 107.64), (70, 117)])
    dates, o, h, l, c, v = d
    piv = swings(o, h, l, c, "1D")
    arr = {"h": h, "l": l, "c": c, "v": v, "atr": piv["atr"], "ewo": ewo(h, l)}
    got = {x.setup: x.fit["momentum"] for x in cn.candidates(piv["minor"], "minor", arr, piv["minor"]) if len(x.pts) == 4}
    assert got == {"W3": 0, "C": 0}


def test_reading_is_deterministic_with_at_most_two_differing_alternates():
    d = path(IMPULSE + [(115, 152), (130, 128), (150, 170)])
    a, b = analyse_arrays(*d, "1D", min_history=60, exploratory=True), analyse_arrays(*d, "1D", min_history=60, exploratory=True)
    assert json.dumps(a, sort_keys=True, default=str) == json.dumps(b, sort_keys=True, default=str)
    alts = a["alternates"]
    assert len(alts) <= 2
    keys = [(a["primary"]["setup"], a["primary"]["direction"], a["primary"]["pattern"])] + [(x["setup"], x["direction"], x["pattern"]) for x in alts]
    assert len(set(keys)) == len(keys)
    assert all(x["validity"] >= S.ALT_MIN_SHARE * a["primary"]["validity"] for x in alts)


def test_short_history_is_not_counted():
    r = analyse_arrays(*path([(0, 100), (40, 120)]), "1D")
    assert r["status"] == "INSUFFICIENT_DATA" and r["limited"]


def _strings(x):
    if isinstance(x, dict):
        for v in x.values():
            yield from _strings(v)
    elif isinstance(x, list):
        for v in x:
            yield from _strings(v)
    elif isinstance(x, str):
        yield x


def test_wording_never_says_buy_sell_entry_or_stop_loss():
    for d in (path(IMPULSE), mirror(path(IMPULSE)), path(IMPULSE + [(115, 152), (130, 128), (150, 170)])):
        r = analyse_arrays(*d, "1D", min_history=60, exploratory=True)
        assert "not targets or stops" in r["disclaimer"]
        text = " ".join(_strings({k: v for k, v in r.items() if k != "disclaimer"})).lower()
        assert not re.search(r"\b(buy|sell|entry|stop[- ]loss|target price)\b", text)


def test_ewo_is_sma5_minus_sma35_of_the_median_price():
    dates, o, h, l, c, v = path(IMPULSE)
    e = ewo(h, l)
    hl2 = (h + l) / 2
    k = 60
    assert e[k] == pytest.approx(hl2[k - 4:k + 1].mean() - hl2[k - 34:k + 1].mean())
    assert np.isnan(e[33]) and not np.isnan(e[34])


def test_chart_ewo_study_uses_the_engine():
    from app.technical.chart.studies import Bars
    from app.technical.chart.studies_more import _ewo
    dates, o, h, l, c, v = path(IMPULSE)
    b = Bars(np.arange(len(c), dtype=float), o, h, l, c, v, False)
    assert np.allclose(_ewo(b, {"fast": 5, "slow": 35})["histogram"]["ewo"], ewo(h, l), equal_nan=True)
