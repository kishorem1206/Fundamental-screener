"""E7: contracting triangles and double threes (W-X-Y) in the Elliott engine: their rules, Fibonacci levels,
invalidation, their place as rare alternates (never primary while a common count holds), and the subdivision a
double three needs. Synthetic paths built from exact swings, as in test_elliott_engine.py."""
import pytest

from app.technical.elliott import counts as cn
from app.technical.elliott import fib, rules
from app.technical.elliott import settings as S
from app.technical.elliott.engine import analyse_arrays
from app.technical.elliott.momentum import ewo
from app.technical.elliott.swings import swings
from tests.technical.test_elliott_engine import mirror, path

# a rise into the start, then a falling contracting triangle: a 200→150, b →190, c →160, d →180, e running to 168
TRIANGLE = [(0, 100), (30, 200), (50, 150), (70, 190), (85, 160), (100, 180), (110, 168)]
# a rise into the start, then W as a three (170, 182, 150), X back to 180, Y running to 150
DOUBLE_THREE = [(0, 100), (30, 200), (40, 170), (48, 182), (60, 150), (75, 180), (90, 150)]


def _failed(checks):
    return [x["rule"] for x in checks if not x["ok"]]


def _cands(knots, degree):
    dates, o, h, l, c, v = path(knots)
    sw = swings(o, h, l, c, "1D")
    arr = {"h": h, "l": l, "c": c, "v": v, "atr": sw["atr"], "ewo": ewo(h, l)}
    return cn.candidates(sw[degree], degree, arr, sw["minor"])


def _shown(r):
    return [r["primary"]] + r["alternates"]


# ── rules ──────────────────────────────────────────────────────────────────────────────────────────────────────────
def test_a_contracting_triangle_holds_its_rules():
    assert _failed(rules.triangle([200, 150, 190, 160, 180, 168])) == []
    # ascending/descending: a flat side (d ends exactly at b's end) is still a contracting triangle
    assert _failed(rules.triangle([200, 150, 190, 160, 190])) == []


@pytest.mark.parametrize("p,broken", [
    ([200, 150, 190, 145, 170], "c stays short of the end of a"),
    ([200, 150, 190, 160, 195], "d stays short of the end of b"),
    ([200, 150, 190, 160, 180, 155], "e stays short of the end of c"),
    ([200, 150, 240, 200, 230], "b no larger than 161.8% of a"),
])
def test_each_triangle_rule_breaks_the_count(p, broken):
    assert broken in _failed(rules.triangle(p))


def test_double_three_y_is_capped_at_161_8_percent_of_w():
    checks, cap = rules.double_three([200, 150, 180, 150])
    assert _failed(checks) == [] and cap == pytest.approx(180 - 1.618 * 50)
    checks, cap = rules.double_three([200, 150, 180, 95])          # Y 170 % of W
    assert _failed(checks) == ["Y no larger than 161.8% of W"]
    checks, cap = rules.double_three([200, 150, 180, 140, 160])   # Y complete: no cap any more
    assert cap is None and _failed(checks) == []


# ── Fibonacci and invalidation ─────────────────────────────────────────────────────────────────────────────────────
def test_relationship_levels_are_exact():
    x = {r["label"]: round(r["price"], 2) for r in fib.relationships("X", "double_three", [200, 150, 170], -1)}
    assert x == {"50% of W": 175, "61.8% of W": 180.9, "76.4% of W": 188.2, "85.4% of W": 192.7}
    y = {r["label"]: round(r["price"], 2) for r in fib.relationships("Y", "double_three", [200, 150, 180, 160], -1)}
    assert y == {"Y = 61.8% of W": 149.1, "Y = 100% of W": 130, "Y = 123.6% of W": 118.2}
    e = {r["base"] for r in fib.relationships("TRI_E", "triangle", [200, 150, 190, 160, 180, 170], -1, ix=[0, 10, 20, 30, 40, 45])}
    assert e == {"c", "d", "a-c line"}
    line = [r for r in fib.relationships("TRI_E", "triangle", [200, 150, 190, 160, 180, 170], -1, ix=[0, 10, 20, 30, 40, 45])
            if r["base"] == "a-c line"][0]
    assert line["price"] == pytest.approx(150 + (160 - 150) / 20 * 35)      # the a–c line read at e's candle
    t = {r["label"]: round(r["price"], 2) for r in fib.relationships("TRI_DONE", "triangle", [200, 150, 190, 160, 180, 168, 175], -1)}
    assert t == {"thrust = 61.8% of the widest part (A)": 198.9, "thrust = 100% of the widest part (A)": 218}


@pytest.mark.parametrize("setup,pattern,p,s,price,side", [
    ("X", "double_three", [200, 150, 170], -1, 230.9, "above"),
    ("Y", "double_three", [200, 150, 180, 160], -1, 180, "above"),
    ("WXY_DONE", "double_three", [200, 150, 180, 140, 160], -1, 140, "below"),
    ("TRI_D", "triangle", [200, 150, 190, 160, 175], -1, 190, "above"),
    ("TRI_E", "triangle", [200, 150, 190, 160, 180, 168], -1, 160, "below"),
    ("TRI_DONE", "triangle", [200, 150, 190, 160, 180, 168, 185], -1, 168, "below"),
])
def test_invalidation_levels(setup, pattern, p, s, price, side):
    inv = fib.invalidation(setup, pattern, p, s, None)
    assert inv["price"] == pytest.approx(price) and inv["side"] == side and inv["rule"]


def test_y_cap_joins_the_invalidation_with_its_own_rule():
    inv = fib.invalidation("Y", "double_three", [200, 150, 180, 160], -1, 99.1)
    assert inv["cap"] == {"price": 99.1, "side": "below", "rule": "Y may not pass 161.8% of W"}
    assert fib.broken(inv, 98.0) and not fib.broken(inv, 120.0)


# ── whole readings ─────────────────────────────────────────────────────────────────────────────────────────────────
def test_triangle_wave_e_is_an_alternate_never_the_primary():
    r = analyse_arrays(*path(TRIANGLE), "1D", min_history=60, exploratory=True)
    assert r["status"] == "OK" and r["primary"]["pattern"] != "triangle"
    tri = [x for x in r["alternates"] if x["pattern"] == "triangle"]
    assert tri, "the triangle should be listed as an alternate"
    t = tri[0]
    assert t["setup"] == "TRI_E" and t["rare"] and t["direction"] == "down" and t["pattern_name"] == "contracting triangle"
    assert [x["label"] for x in t["points"]] == ["0", "A", "B", "C", "D", "E"]
    assert t["invalidation"]["price"] == pytest.approx(159.7) and t["invalidation"]["side"] == "below"     # C's end
    assert t["implication"] == "up" and t["context"] == "up"          # after E: the thrust, against wave A
    assert {x["name"] for x in t["ratios"]} == {"c/a triangle", "d/b triangle"}


def test_triangle_done_projects_the_thrust_from_e():
    r = analyse_arrays(*path(TRIANGLE + [(125, 200)]), "1D", min_history=60, exploratory=True)
    t = [x for x in _shown(r) if x["setup"] == "TRI_DONE"][0]
    assert t["points"][-1]["label"] == "thrust" and t["implication"] == "up"
    assert t["invalidation"]["price"] == pytest.approx(167.7)
    assert any(x["label"].startswith("thrust = 100%") for x in t["levels"])


def test_falling_triangle_mirrors_the_rising_one():
    r = analyse_arrays(*mirror(path(TRIANGLE)), "1D", min_history=60, exploratory=True)
    t = [x for x in _shown(r) if x["pattern"] == "triangle"][0]
    assert t["setup"] == "TRI_E" and t["direction"] == "up" and t["implication"] == "down"


def test_double_three_needs_w_to_subdivide_into_three():
    inter = [x for x in _cands(DOUBLE_THREE, "intermediate") if x.pattern == "double_three"]
    assert [(x.setup, x.ok, x.rare) for x in inter] == [("Y", True, True)]
    assert inter[0].labels == ("0", "W", "X", "Y")
    # never on the minor degree: there is no lower degree to show W's subdivision
    assert not [x for x in _cands(DOUBLE_THREE, "minor") if x.pattern == "double_three"]
    # W as one straight leg (no three inside it) is no double three
    straight = [(0, 100), (30, 200), (60, 150), (75, 180), (90, 150)]
    assert not [x for x in _cands(straight, "intermediate") if x.pattern == "double_three"]


def test_double_three_y_is_an_alternate_with_its_cap():
    r = analyse_arrays(*path(DOUBLE_THREE), "1D", min_history=60, exploratory=True)
    assert r["primary"]["pattern"] != "double_three"
    y = [x for x in r["alternates"] if x["pattern"] == "double_three"][0]
    assert y["setup"] == "Y" and y["name"] == "Wave Y developing" and y["implication"] == "up"
    assert y["invalidation"]["price"] == pytest.approx(180.3)                 # X's end
    assert y["invalidation"]["cap"]["price"] == pytest.approx(180.3 - 1.618 * (200.3 - 149.7), abs=0.01)
    assert {x["base"] for x in y["levels"]} >= {"W"}


def test_rare_patterns_are_primary_only_when_no_common_count_holds():
    from app.technical.elliott.engine import _choose
    cands = [x for x in _cands(TRIANGLE, "minor") if x.ok]
    tri = [x for x in cands if x.setup == "TRI_E"][0]
    assert tri.validity == pytest.approx(round(sum(tri.fit.values()) * S.RARE_FACTOR, 2))
    views = {id(x): {"invalidation": {"price": x.pts[-2].price}} for x in cands}
    common = [x for x in cands if not x.rare]
    assert common and max(x.validity for x in common) < tri.validity        # the triangle fits better here …
    primary, _, _ = _choose(cands, None, 1.0, views)
    assert not primary.rare                                                  # … and is still not the primary
    primary, _, _ = _choose([x for x in cands if x.rare], None, 1.0, views)
    assert primary.rare                                                      # alone, it may be


def test_every_setup_has_a_name_an_implication_and_a_core_band():
    for setup in ("X", "Y", "WXY_DONE", "TRI_D", "TRI_E", "TRI_DONE"):
        assert setup in cn.SETUP_NAME and setup in S.CORE
