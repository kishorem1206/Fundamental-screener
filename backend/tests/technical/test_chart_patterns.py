"""Pattern recognition (app/technical/chart/patterns): each of the 41 candlestick rules on a hand-built fixture, the
confirmation states, chart patterns on synthetic price paths, and the endpoint on stored candles."""
import numpy as np
import pytest
from fastapi.testclient import TestClient

from app.technical.chart.patterns import candles as cp
from app.technical.chart.patterns import charts as chp


def trend(direction: str, n: int = 14, start: float | None = None):
    """n candles of body 1 and range 2, each closing 1 lower (down) or higher (up)."""
    p = start if start is not None else (102.0 if direction == "down" else 98.0)
    out = []
    for _ in range(n):
        if direction == "down":
            out.append((p, p + 0.5, p - 1.5, p - 1)); p -= 1
        else:
            out.append((p, p + 1.5, p - 0.5, p + 1)); p += 1
    return out


DOWN = trend("down")      # last candle: o 89, h 89.5, l 87.5, c 88
UP = trend("up")          # last candle: o 111, h 112.5, l 110.5, c 112

FIXTURES = {   # rule: (candles, the rule's direction) — candle tuples are (open, high, low, close)
    "doji": (DOWN + [(88, 89, 87, 88.05)], "neutral"),
    "hammer": (DOWN + [(88, 88.35, 86.5, 88.3)], "bullish"),
    "inverted_hammer": (DOWN + [(88, 90, 87.95, 88.3)], "bullish"),
    "shooting_star": (UP + [(112, 114, 111.65, 111.7)], "bearish"),
    "hanging_man": (UP + [(112.3, 112.35, 110.5, 112)], "bearish"),
    "bullish_engulfing": (DOWN + [(87.9, 89.6, 87.8, 89.5)], "bullish"),
    "bearish_engulfing": (UP + [(112.1, 112.2, 110.4, 110.5)], "bearish"),
    "piercing_line": (DOWN + [(87.8, 88.8, 87.7, 88.7)], "bullish"),
    "dark_cloud_cover": (UP + [(112.2, 112.3, 111.2, 111.3)], "bearish"),
    "morning_star": (DOWN[:-1] + [(89, 89.2, 87.4, 87.5), (87.2, 87.6, 86.9, 87.3), (87.4, 88.7, 87.3, 88.6)], "bullish"),
    "evening_star": (UP[:-1] + [(111, 112.6, 110.9, 112.5), (112.7, 113.0, 112.5, 112.8), (112.6, 112.7, 111.4, 111.5)], "bearish"),
    "three_white_soldiers": (DOWN + [(88, 89.1, 87.9, 89), (88.5, 89.9, 88.4, 89.8), (89.2, 90.7, 89.1, 90.6)], "bullish"),
    "three_black_crows": (UP + [(112, 112.1, 110.9, 111), (111.5, 111.6, 110.1, 110.2), (110.8, 110.9, 109.3, 109.4)], "bearish"),
    "harami": (DOWN[:-1] + [(89, 89.2, 87.4, 87.5), (87.8, 88.4, 87.7, 88.3)], "bullish"),
    "tweezer_top": (UP + [(112, 112.48, 111.1, 111.2)], "bearish"),
    "tweezer_bottom": (DOWN + [(88, 89.0, 87.52, 88.9)], "bullish"),
    "marubozu": (DOWN + [(88, 90.02, 87.99, 90)], "bullish"),
    # W6: the rest of the standard set
    "dragonfly_doji": (DOWN + [(88, 88.05, 86, 88.02)], "bullish"),
    "gravestone_doji": (UP + [(112, 114, 111.98, 112.02)], "bearish"),
    "long_lower_shadow": (DOWN + [(88, 88.5, 85, 88.3)], "bullish"),
    "long_upper_shadow": (UP + [(112, 115, 111.8, 111.9)], "bearish"),
    "spinning_top": (DOWN + [(88, 89, 87, 88.4)], "neutral"),
    "bullish_doji_star": (DOWN + [(87.5, 87.6, 86.5, 87.52)], "bullish"),
    "bearish_doji_star": (UP + [(112.5, 113.5, 112.4, 112.52)], "bearish"),
    "morning_doji_star": (DOWN[:-1] + [(89, 89.2, 87.4, 87.5), (87.2, 87.4, 86.9, 87.21), (87.4, 88.7, 87.3, 88.6)], "bullish"),
    "evening_doji_star": (UP[:-1] + [(111, 112.6, 110.9, 112.5), (112.7, 113.0, 112.6, 112.71), (112.6, 112.7, 111.4, 111.5)], "bearish"),
    "bullish_abandoned_baby": (DOWN[:-1] + [(89, 89.2, 87.4, 87.5), (86.8, 87.0, 86.6, 86.81), (87.2, 88.5, 87.1, 88.4)], "bullish"),
    "bearish_abandoned_baby": (UP[:-1] + [(111, 112.6, 110.9, 112.5), (113.0, 113.2, 112.8, 113.01), (112.6, 112.7, 111.4, 111.5)], "bearish"),
    "bullish_harami_cross": (DOWN[:-1] + [(89, 89.2, 87.4, 87.5), (88.2, 88.4, 88.0, 88.21)], "bullish"),
    "bearish_harami_cross": (UP[:-1] + [(111, 112.6, 110.9, 112.5), (111.8, 112.0, 111.6, 111.81)], "bearish"),
    "bullish_kicking": (DOWN + [(89, 89.02, 87.98, 88), (89.5, 90.52, 89.48, 90.5)], "bullish"),
    "bearish_kicking": (UP + [(111, 112.02, 110.98, 112), (110.8, 110.82, 109.78, 109.8)], "bearish"),
    "rising_window": (DOWN + [(89.6, 90.5, 89.6, 90.3)], "bullish"),
    "falling_window": (UP + [(110.4, 110.4, 109.6, 109.8)], "bearish"),
    "upside_tasuki_gap": (UP[:-1] + [(111, 112.1, 110.9, 112), (112.5, 113.6, 112.4, 113.5), (113, 113.1, 112.2, 112.3)], "bullish"),
    "downside_tasuki_gap": (DOWN[:-1] + [(89, 89.1, 87.9, 88), (87.5, 87.6, 86.4, 86.5), (87.0, 87.8, 86.9, 87.7)], "bearish"),
    "rising_three_methods": (UP[:-1] + [(111, 113.1, 110.9, 113), (112.8, 112.9, 112.3, 112.5), (112.5, 112.6, 112.0, 112.2), (112.2, 112.4, 111.9, 112.3),
                                        (112.4, 113.9, 112.3, 113.8)], "bullish"),
    "falling_three_methods": (DOWN[:-1] + [(89, 89.1, 86.9, 87), (87.2, 87.7, 87.1, 87.5), (87.5, 88.0, 87.4, 87.8), (87.8, 88.1, 87.6, 87.7),
                                           (87.6, 87.7, 86.1, 86.2)], "bearish"),
    "on_neck": (DOWN + [(87.3, 87.55, 87.0, 87.52)], "bearish"),
    "bullish_tri_star": (DOWN + [(88, 88.3, 87.7, 88.01), (87.5, 87.8, 87.2, 87.51), (88.0, 88.3, 87.7, 88.01)], "bullish"),
    "bearish_tri_star": (UP + [(112, 112.3, 111.7, 112.01), (112.5, 112.8, 112.2, 112.51), (112.0, 112.3, 111.7, 112.01)], "bearish"),
}
SHAPE_ONLY = {"doji", "marubozu", "harami", "long_lower_shadow", "long_upper_shadow", "spinning_top", "rising_window", "falling_window",
              "bullish_kicking", "bearish_kicking", "on_neck"}     # read the candle's shape alone, so either side can fire with others


def arrays(cands, vol=None):
    a = np.array(cands, float)
    v = np.full(len(a), 1000.0) if vol is None else np.array(vol, float)
    return a[:, 0], a[:, 1], a[:, 2], a[:, 3], v


def test_all_rules_and_catalog():
    assert len(cp.RULES) == 41 and set(FIXTURES) == set(cp.RULES)
    cat = cp.catalog()
    assert all(r["conditions"] and r["confirmation"] and r["limits"] for r in cat)


@pytest.mark.parametrize("rule", sorted(FIXTURES))
def test_each_rule_matches_its_fixture(rule):
    cands, direction = FIXTURES[rule]
    o, h, l, c, v = arrays(cands)
    last = len(c) - 1
    found = [p for p in cp.detect(o, h, l, c, v) if p["last"] == last]
    ids = {p["id"]: p for p in found}
    assert rule in ids, f"{rule} not found; got {sorted(ids)}"
    assert ids[rule]["direction"] == direction
    assert ids[rule]["first"] == last - cp.RULES[rule].candles + 1
    # a reversal with no candle after it yet is pending, never confirmed
    if cp.RULES[rule].confirmation.startswith("A close") or rule == "doji":
        assert ids[rule]["confirmation"] == "pending"
    # the opposite direction is never reported on the same candle by a directional rule
    if direction in ("bullish", "bearish"):
        other = "bearish" if direction == "bullish" else "bullish"
        assert not [p for p in found if p["direction"] == other and p["id"] not in SHAPE_ONLY], [p["id"] for p in found if p["direction"] == other]


def test_reversals_need_the_trend_they_reverse():
    # the hammer's shape after a rise is a hanging man, not a hammer
    o, h, l, c, v = arrays(UP + [(112.3, 112.35, 110.5, 112)])
    ids = {p["id"] for p in cp.detect(o, h, l, c, v) if p["last"] == len(c) - 1}
    assert "hanging_man" in ids and "hammer" not in ids


def test_confirmation_states():
    hammer = DOWN + [(88, 88.35, 86.5, 88.3)]
    confirmed = hammer + [(88.3, 88.9, 88.2, 88.8)]               # closes above the hammer's high
    failed = hammer + [(88.3, 88.4, 86.0, 86.2)]                  # closes below its low first
    unconfirmed = hammer + [(88.3, 88.34, 88.0, 88.2)] * 3
    for cands, want in ((confirmed, "confirmed"), (failed, "failed"), (unconfirmed, "unconfirmed")):
        o, h, l, c, v = arrays(cands)
        got = next(p for p in cp.detect(o, h, l, c, v) if p["id"] == "hammer" and p["last"] == len(hammer) - 1)
        assert got["confirmation"] == want


def test_volume_and_approximate_candles():
    cands = FIXTURES["bullish_engulfing"][0]
    vol = [1000.0] * (len(cands) - 1) + [1300.0]
    o, h, l, c, v = arrays(cands, vol)
    approx = np.zeros(len(c), bool); approx[-1] = True
    p = next(p for p in cp.detect(o, h, l, c, v, approx) if p["id"] == "bullish_engulfing")
    assert p["volume_confirms"] is True and p["confidence"] == "lower" and p["reasons"]
    o, h, l, c, v = arrays(cands)
    p = next(p for p in cp.detect(o, h, l, c, v) if p["id"] == "bullish_engulfing")
    assert p["volume_confirms"] is False and p["confidence"] == "normal"


# ── chart patterns on synthetic paths ──────────────────────────────────────────────────────────────────────────────
def path(knots):
    xs, ys = zip(*knots)
    closes = np.interp(np.arange(xs[-1] + 1), xs, ys)
    o = np.concatenate([[closes[0]], closes[:-1]])
    h, l = np.maximum(o, closes) + 0.3, np.minimum(o, closes) - 0.3
    dates = [f"d{i}" for i in range(len(closes))]
    return dates, o, h, l, closes, np.full(len(closes), 1000.0)


def kinds(found):
    return {p["id"]: p for p in found}


def test_double_top_confirmed_through_the_neckline():
    found = kinds(chp.detect(*path([(0, 80), (40, 120), (55, 105), (70, 120), (95, 95)]), "1D"))
    assert found["double_top"]["status"] == "confirmed"
    assert abs(found["double_top"]["levels"][0]["price"] - 104.7) < 0.01


def test_head_and_shoulders():
    found = kinds(chp.detect(*path([(0, 60), (40, 100), (50, 90), (60, 110), (70, 90), (80, 100), (100, 80)]), "1D"))
    hs = found["head_shoulders"]
    assert hs["status"] == "confirmed" and hs["direction"] == "bearish"
    assert [round(p[1], 1) for p in hs["points"]][::2] == [100.3, 110.3, 100.3]


def test_ascending_triangle():
    found = kinds(chp.detect(*path([(0, 70), (30, 100), (40, 110), (50, 100), (60, 110), (70, 103), (80, 110), (88, 106), (96, 110), (104, 109.6)]), "1D"))
    assert found["ascending_triangle"]["status"] == "forming"


def test_bull_flag_needs_manual_confirmation():
    found = kinds(chp.detect(*path([(0, 100), (45, 100), (53, 120), (63, 116)]), "1D"))
    f = found["bull_flag"]
    assert f["needs_manual_confirmation"] and f["confidence"] == "lower"


def test_endpoint_on_stored_candles():
    from app.main import app
    client = TestClient(app)
    assert len(client.get("/api/technical/chart/patterns/catalog").json()["candlestick"]) == 41
    candles = client.get("/api/technical/chart/RELIANCE/candles", params={"tf": "1D", "limit": 400}).json()["candles"]
    r = client.get("/api/technical/chart/RELIANCE/patterns", params={"tf": "1D", "limit": 400})
    assert r.status_code == 200
    j = r.json()
    times = {c["t"] for c in candles if c["done"]}
    assert j["candlestick"] and all(p["t"] in times and p["t0"] in times for p in j["candlestick"])
    assert "errors" not in j and j["note"]
    for p in j["chart"]:
        assert p["status"] and p["notes"] and p["confidence"] in ("normal", "lower")


def test_replay_cut_off_reads_nothing_later():
    """With `to`, patterns and indicators are computed only from candles before it: the same as if later candles did
    not exist (no confirmation or lagging line from the future)."""
    from app.main import app
    client = TestClient(app)
    full = client.get("/api/technical/chart/RELIANCE/candles", params={"tf": "1D", "limit": 600}).json()["candles"]
    cut = full[-200]["t"]
    p = client.get("/api/technical/chart/RELIANCE/patterns", params={"tf": "1D", "limit": 300, "to": cut}).json()
    assert p["candlestick"] and all(x["t"] < cut for x in p["candlestick"])
    for x in p["chart"]:
        assert all(pt[0] < cut for pt in x["points"]) and all(q[0] < cut for ln in x["lines"] for q in ln)
    last = [x for x in p["candlestick"] if x["t"] == max(y["t"] for y in p["candlestick"])]
    assert all(x["confirmation"] in (None, "pending", "unconfirmed", "confirmed", "failed", "confirmed bullish", "confirmed bearish") for x in last)
    spec = '[{"key":"i","id":"ichimoku"}]'
    i = client.get("/api/technical/chart/RELIANCE/indicators", params={"tf": "1D", "limit": 300, "to": cut, "specs": spec}).json()["series"]["i"]
    assert all(pt["t"] < cut for line in i["lines"].values() for pt in line)
    lag = i["lines"]["lagging"]
    before = [c for c in full if c["t"] < cut]
    # the lagging line at a candle is the close 26 candles later; with the cut-off its last point is the close 26
    # candles before the cut-off's last candle, so the last candle's own close is the newest value it ever shows
    assert lag and abs(lag[-1]["v"] - before[-1]["c"]) < 1e-6 and lag[-1]["t"] == before[-27]["t"]


# ── W6: the added chart patterns ──────────────────────────────────────────────────────────────────────────────────
def test_triple_top_and_bottom():
    top = kinds(chp.detect(*path([(0, 100), (30, 130), (45, 115), (60, 130.2), (75, 115), (90, 130.1), (100, 112)]), "1D"))
    assert "triple_top" in top and top["triple_top"]["direction"] == "bearish" and top["triple_top"]["status"] == "confirmed"
    bot = kinds(chp.detect(*path([(0, 150), (30, 120), (45, 135), (60, 119.8), (75, 135), (90, 120.1), (100, 138)]), "1D"))
    assert "triple_bottom" in bot and bot["triple_bottom"]["status"] == "confirmed"


def test_pennant_needs_manual_confirmation():
    found = kinds(chp.detect(*path([(0, 100), (50, 100), (58, 125), (61, 121), (63, 124), (65, 121.8), (67, 123.4), (69, 122.4)]), "1D"))
    assert "bull_pennant" in found and found["bull_pennant"]["needs_manual_confirmation"]


def test_inverted_cup_and_elliott():
    cup = kinds(chp.detect(*path([(0, 120), (20, 100), (50, 112), (65, 125), (80, 112), (110, 101), (118, 106), (122, 104)]), "1D"))
    assert "inverted_cup_handle" in cup and cup["inverted_cup_handle"]["direction"] == "bearish"
    wave = kinds(chp.detect(*path([(0, 100), (10, 100), (25, 120), (35, 110), (60, 150), (70, 138), (85, 160), (100, 140)]), "1D"))
    assert "elliott_impulse" in wave and len(wave["elliott_impulse"]["points"]) == 6
