"""Trendline Pressure engine (app/technical/trendlines/) on made-up prices. Offline."""
from types import SimpleNamespace

import numpy as np
import pytest

from app.technical.trendlines import brief, engine, settings

CFG = settings.TIMEFRAMES["1W"]


def _bars(closes, volume=None, wiggle=0.012):
    c = np.array(closes, float)
    o = np.concatenate(([c[0]], c[:-1]))
    v = np.array(volume if volume is not None else [1000.0] * len(c), float)
    # highs follow the close: a bar opening at a peak must not stand above the line through that peak
    return engine.Bars([f"2024-{1 + i // 28:02d}-{1 + i % 28:02d}" for i in range(len(c))], o, c * (1 + wiggle), np.minimum(o, c) * (1 - wiggle), c, v)


def _falling(peaks=(160, 150, 140, 130)):
    """A rise to the first peak, then bounces that each stop lower, on one straight line."""
    closes = list(np.linspace(peaks[0] * 0.6, peaks[0], 30))
    for now, next_peak in zip(peaks, peaks[1:]):
        closes += list(np.linspace(now, now - 18, 7)[1:]) + list(np.linspace(now - 18, next_peak, 5)[1:])
    return closes


def _pattern(after=()):
    return _falling() + [118, 116, 114, 113, 114, 115, 114, 113, 114, 115, 114, 115] + list(after)


def test_a_rise_then_falling_highs_gives_a_line_through_them():
    b = _bars(_pattern())
    r = engine.read(b, CFG)
    assert r is not None and r["line"]["slope"] < 0 and len(r["line"]["touches"]) >= 3
    assert r["line"]["break"] is None and r["advance"] >= 20 and r["resistance"] > r["close"]


def test_a_line_touches_highs_exactly_with_nothing_above_it():
    b = _bars(_pattern())
    r = engine.read(b, CFG)
    line = r["line"]
    between = np.arange(line["a"], line["touches"][-1][0] + 1)
    assert (b.high[between] <= line["pa"] + line["slope"] * (between - line["a"]) + 1e-6).all()
    assert b.high[line["a"]] == line["pa"] and b.high[line["b"]] == line["pb"]


def _flat_line():
    value = lambda t: 100.0 + 0 * t
    return value


def test_a_close_above_the_line_is_the_break():
    b = _bars([90.0] * 5 + [101.0, 90.0])
    assert engine.first_break(b, _flat_line(), 0, 6)[0] == 5


def test_a_wick_never_breaks_a_line():
    b = _bars([90.0] * 8)
    b.high[3] = 105.0
    b.high[4] = 104.0
    assert engine.first_break(b, _flat_line(), 0, 7) == (None, [3, 4])


def test_the_page_rules_can_ask_more_of_a_breakout():
    closes = [90.0] * 5 + [102.0, 90.0, 102.0, 103.0, 90.0]
    b, plain = _bars(closes), {"break_atr": 0, "confirm_closes": 1, "require_volume": 0, "breakout_volume": 1.5}
    ctx = {"ranges": np.full(len(b), 4.0), "volume_avg": np.full(len(b), 1000.0)}
    assert engine.first_break(b, _flat_line(), 0, 9, plain, ctx)[0] == 5
    assert engine.first_break(b, _flat_line(), 0, 9, {**plain, "confirm_closes": 2}, ctx)[0] == 8
    assert engine.first_break(b, _flat_line(), 0, 9, {**plain, "break_atr": 1}, ctx)[0] is None
    assert engine.first_break(b, _flat_line(), 0, 9, {**plain, "require_volume": 1}, ctx)[0] is None
    loud = _bars(closes, [1000.0] * 8 + [3000.0, 1000.0])
    assert engine.first_break(loud, _flat_line(), 0, 9, {**plain, "require_volume": 1}, ctx)[0] == 8


def test_the_active_line_starts_at_the_major_high_and_a_shorter_line_stays_a_candidate():
    tail = [150, 147, 150, 146, 149, 145, 148, 144, 147, 143, 146, 142, 145, 141, 144, 140, 143, 139, 142, 138]
    r = engine.read(_bars(_falling((200, 188, 176, 164)) + tail), CFG)
    assert round(r["line"]["pa"]) == round(200 * 1.012)
    assert r["lines"][-1]["state"] in ("ACTIVE", "APPROACHING") and all(x["line"]["a"] >= r["line"]["b"] for x in r["candidates"])


def test_rising_prices_have_no_falling_line():
    assert engine.read(_bars(list(np.linspace(100, 300, 90))), CFG) is None


def test_a_pivot_is_known_only_after_the_candles_following_it():
    b = _bars(_pattern())
    high = int(np.argmax(b.high[:40]))
    known = {i: k for i, _, k in engine.pivot_highs(b, engine.atr(b), CFG)}
    assert known[high] >= high + CFG["pivot_right"]


def _same(a, b):
    if a is None or b is None:
        return a is b
    keep = lambda r: (r["status"], r["distance"], r["number"], r["line"]["a"], r["line"]["b"], r["line"]["quality"], [(x["number"], x["state"], x["to"], x["line"]["a"], x["line"]["b"]) for x in r["lines"] + r["candidates"]])
    return keep(a) == keep(b)


def test_every_past_date_reads_the_same_with_or_without_later_bars():
    closes = _pattern([140, 150, 160, 165, 170, 175, 150, 145, 140, 160, 158, 150, 152])
    full = _bars(closes)
    known = engine.structure(full, CFG)
    for e in range(CFG["min_bars"], len(closes)):
        cut = engine.Bars(full.dates[:e + 1], full.open[:e + 1], full.high[:e + 1], full.low[:e + 1], full.close[:e + 1], full.volume[:e + 1])
        assert _same(engine.read(full, CFG, e, known), engine.read(cut, CFG)), e


def test_a_close_above_on_volume_is_confirmed_and_without_is_not():
    base = _pattern()
    quiet = [1000.0] * len(base)
    assert engine.read(_bars(base + [125], quiet + [1000.0]), CFG)["status"] == "BREAKING_OUT"
    assert engine.read(_bars(base + [125], quiet + [3000.0]), CFG)["status"] == "CONFIRMED"
    assert engine.read(_bars(base + [140], quiet + [1000.0]), CFG)["status"] == "EXTENDED"


def test_a_poke_above_that_closes_under_is_not_a_breakout():
    b = _bars(_pattern([115]))
    b.high[-1] = 150.0
    r = engine.read(b, CFG)
    assert r["line"]["break"] is None and r["status"] not in ("CONFIRMED", "BREAKING_OUT")


def test_closing_back_under_is_a_failed_breakout():
    closes = _pattern([140, 112])
    assert engine.read(_bars(closes, [1000.0] * (len(closes) - 2) + [3000.0, 1000.0]), CFG)["status"] == "FAILED"


def test_collapsing_under_the_pattern_is_invalidated():
    assert engine.read(_bars(_pattern([100, 96, 94, 92, 90, 88])), CFG)["status"] == "INVALIDATED"


def test_distance_labels():
    assert [engine.proximity_label(d, CFG) for d in (-1, 1, 3, 6, 12)] == ["Above the line", "Very close", "Near", "Developing", "Early formation"]


def test_dry_up_and_accumulation_are_read_separately():
    closes = list(np.linspace(100, 120, 80))
    quiet = _bars(closes, [2000.0] * 60 + [800.0] * 20)
    assert engine._volume(quiet, 79)["score"] > 80 and engine._accumulation(quiet, 79)["score"] > 80
    falling = _bars(closes[::-1], [2000.0] * 60 + [800.0] * 20)
    assert engine._volume(falling, 79)["score"] > 80 and not engine._accumulation(falling, 79)["positive"]


def test_pressure_weights_add_up_and_a_missing_part_is_left_out():
    assert sum(settings.WEIGHTS.values()) == 100
    r = engine.read(_bars(_pattern()), CFG)
    with_rs, parts = engine.pressure(r, 10.0, settings.WEIGHTS)
    without, others = engine.pressure(r, None, settings.WEIGHTS)
    assert parts["relative_strength"] == 75 and others["relative_strength"] is None and with_rs is not None and without is not None


def _broken_then_lower_highs():
    """Line 1 falls from 201, breaks on a close, price pushes well past it, then a lower high."""
    return _falling((180, 172, 164)) + [148, 144, 141, 140, 141, 140, 141, 140, 141, 140, 141, 140] + [168, 174, 170, 158, 150, 146, 143, 145, 147, 146, 147, 146, 147, 146, 147, 148]


def test_a_break_retires_the_line_and_the_next_one_takes_over():
    b = _bars(_broken_then_lower_highs())
    r = engine.read(b, CFG)
    first, last = next(x for x in r["lines"] if x["state"] == "BROKEN"), r["lines"][-1]
    assert first["number"] == 1 and first["next"] == 2
    assert last["number"] == 2 and last["state"] in ("ACTIVE", "APPROACHING") and last["line"]["a"] == first["line"]["a"]
    assert r["number"] == 2 and r["status"] != "CONFIRMED" and last["line"]["pb"] > engine.line_value(first["line"], last["line"]["b"])


def test_a_broken_line_never_comes_back_when_price_falls_under_it():
    r = engine.read(_bars(_broken_then_lower_highs() + [135, 130, 128, 126]), CFG)
    live = [x for x in r["lines"] if x["state"] in ("ACTIVE", "APPROACHING")]
    assert len(live) == 1 and live[0]["number"] == 2 and r["lines"][0]["state"] == "BROKEN"


def test_a_high_that_pokes_the_line_moves_it_and_it_keeps_its_number():
    closes = _pattern()
    b = _bars(closes)
    poke = len(closes) - 6
    b.high[poke] = float(engine.read(b, CFG)["resistance"]) * 1.03
    b.low[poke + 1:] *= 0.9
    r = engine.read(b, CFG)
    numbers = {x["number"] for x in r["lines"]}
    assert len(numbers) == 1 and r["line"]["break"] is None


def test_a_candidate_waits_for_price_to_fall_from_its_last_high():
    closes = _pattern()
    r = engine.read(_bars(closes), CFG)
    b = _bars(closes)
    known = engine.structure(b, CFG)
    assert all(x["confirmed"] is None or x["confirmed"] > x["b"] for x in known["lines"])
    assert r["lines"][0]["from"] >= r["lines"][0]["line"]["confirmed"]


def test_an_unfinished_week_cannot_break_a_line():
    closes = _pattern([125])
    done, open_week = _bars(closes), _bars(closes)
    open_week.unfinished = True
    assert engine.read(done, CFG)["line"]["break"] is not None
    r = engine.read(open_week, CFG)
    assert r["line"]["break"] is None and r["status"] == "BREAKING_OUT"


def test_a_line_is_retired_when_price_falls_far_below_it():
    r = engine.read(_bars(_pattern([100, 90, 85, 80, 70, 60])), CFG)
    assert r["lines"][0]["state"] == "RETIRED" and r["lines"][0]["reason"]


def test_a_weekly_bar_ending_before_friday_is_unfinished():
    bar = lambda d: SimpleNamespace(date=d, open=1.0, high=1.0, low=1.0, close=1.0, volume=1.0)
    assert engine.from_ohlcv([bar("2026-10-28")], "1W").unfinished and not engine.from_ohlcv([bar("2026-10-30")], "1W").unfinished
    assert not engine.from_ohlcv([bar("2026-10-28")], "1D").unfinished


def test_settings_refuse_a_bad_value_and_weights_that_do_not_add_up():
    current = {k: float(v[0]) for k, v in settings.EDITABLE.items()}
    settings.check(current, {})
    weight = next(k for k in settings.EDITABLE if k.startswith("weight_"))
    for bad in ({"no_such_setting": 1}, {"touch_tolerance_atr": 9}, {weight: current[weight] + 1}):
        with pytest.raises(ValueError):
            settings.check(current, bad)


def test_settings_keep_the_distances_in_order():
    current = {k: float(v[0]) for k, v in settings.EDITABLE.items()}
    with pytest.raises(ValueError):
        settings.check(current, {"very_close_pct": current["near_pct"] + 0.5})


def test_the_brief_prefers_pre_breakout_then_the_weekly():
    row = lambda status, tf: SimpleNamespace(status=status, timeframe=tf, distance_pct=2.0, pressure=60.0)
    assert brief.best([row("DEVELOPING", "1W"), row("PRE_BREAKOUT", "1D")])["status"] == "PRE_BREAKOUT"
    assert brief.best([row("PRE_BREAKOUT", "1D"), row("PRE_BREAKOUT", "1W")])["timeframe"] == "1W"
    assert brief.best([row("FAILED", "1W")]) is None
