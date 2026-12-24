"""The rules for one stock on one timeframe (RSI, MACD, Bollinger, Elliott): each class at its limit and not before it, and what the views leave out."""
from datetime import date, datetime, timedelta

import pytest

from app.insights import registry_ta, settings
from app.insights.days import sessions_since
from app.insights.registry import RULES
from app.insights.rules import elliott, technical as ta
from app.technical import explain
from app.technical.bollinger.candles import Candle
from app.technical.bollinger.sessions import IST

CFG = settings.defaults()
NOW = datetime(2026, 12, 24, 18, 0, tzinfo=IST)


def rsi(value=65.0, before=60.0, zone="Strong", way="Rising", **kw):
    return {"status": "OK", "rsi": value, "rsi_3_ago": before, "zone": zone, "direction": way, "rsi_min_20": 40, "rsi_max_20": 70, "signal": {"class": "STRONG", "label": "Strong"}, **kw}


def test_every_class_has_its_words():
    """A rule may only give a class the registry can say."""
    assert {r.id for r in registry_ta.RULES} <= set(RULES)
    f = ta.rsi_state(rsi(), "4H")
    assert f.cls == "STRONG_RISING" and f.values == {"rsi": "65.0", "before": "60.0", "timeframe": "4-hour"} and f.cls in RULES[f.rule].say
    assert len([c for c in RULES["TA_RSI_STATE_001"].say]) == 15


@pytest.mark.parametrize("ups,of,wanted", [(10, 10, "AGREE_UP"), (9, 10, "AGREE_UP"), (8, 10, "SPLIT_MOSTLY_UP"), (5, 10, "SPLIT"), (2, 10, "SPLIT"), (1, 10, "AGREE_DOWN"), (0, 10, "NONE_UP"), (3, 4, "AGREE_UP"), (2, 3, None)])
def test_rsi_across_timeframes(ups, of, wanted):
    cells = {tf: rsi(60 if i < ups else 40) for i, tf in enumerate(list(ta.NAMES)[:of])}
    f = ta.rsi_frames(cells, lambda c: c["rsi"] >= 50, CFG)
    assert (f and f.cls) == wanted
    if wanted == "SPLIT_MOSTLY_UP":
        assert f.values["names"] == "10-minute and 5-minute"  # those that differ
    if f:
        RULES[f.rule].say[f.cls].format(**f.values)


def test_divergences_are_named_once_each_and_by_their_candle():
    point = lambda day, price, value: {"date": day, "price": price, "rsi": value}  # noqa: E731
    d = {"type": "REGULAR_BEARISH", "age": 4, "strength": 50, "p1": point("2026-10-05", 100, 70), "p2": point("2026-11-02", 110, 65)}
    made = ta.divergences({"divergences": [d, {**d, "age": 9}, {**d, "type": "HIDDEN_BEARISH"}]}, "1W")
    assert len(made) == 1 and made[0].values == {"first": "the week of 5 Oct 2026", "second": "the week of 2 Nov 2026"}
    assert ta.swing("2026-10-01", "1M") == "Oct 2026" and ta.swing("2026-10-01", "1D") == "1 Oct 2026" and ta.swing("2026-10-01T09:15:00+05:30", "1H") == "1 Oct, 9:15 am"


def macd(**kw):
    return {"status": "OK", "macd": 1.0, "signal_line": 0.5, "histogram": 0.5, "histogram_prev": 0.4, "histogram_direction": "Rising", "histogram_rising_candles": 3, "above_signal": True, "above_zero": True,
            "macd_pct_of_price": 1.0, "last_cross": None, "last_cross_ago": None, "last_cross_date": None, "zero_cross": None, "zero_cross_ago": None, "signal": {"class": "STRONG_BULLISH"}, **kw}


@pytest.mark.parametrize("m,wanted,values", [
    (macd(last_cross="BULLISH below zero", last_cross_ago=0, last_cross_date="2026-12-23"), "UP_BELOW_ZERO", {"ago": "on the last candle"}),
    (macd(last_cross="BEARISH above zero", last_cross_ago=2, last_cross_date="2026-12-21", zero_cross="DOWN", zero_cross_ago=0), "DOWN_ABOVE_ZERO", {"ago": "2 candles ago"}),
    (macd(last_cross="BULLISH above zero", last_cross_ago=3, last_cross_date="2026-12-18"), "NO_CROSS", {"fresh": "3"}),
    (macd(zero_cross="UP", zero_cross_ago=1, signal={"class": "ZERO_CROSS_UP"}), "ZERO_CROSS_UP", {"ago": "1 candle ago"})])
def test_macd_crosses(m, wanted, values):
    f = ta.macd_cross(m, "1D", 3)
    assert f.cls == wanted and f.values == values
    RULES[f.rule].say[f.cls].format(**f.values, **f.words)


@pytest.mark.parametrize("hist,way,run,wanted", [(1, "Rising", 1, "UP_GROWING"), (1, "Falling", -7, "UP_SHRINKING"), (-1, "Falling", -8, "DOWN_GROWING"), (-1, "Rising", 2, "DOWN_SHRINKING"), (0, "Rising", 1, None), (1, "Flat", 1, None)])
def test_macd_histogram(hist, way, run, wanted):
    f = ta.macd_histogram(macd(histogram=hist, histogram_direction=way, histogram_rising_candles=run), "1D")
    assert (f and f.cls) == wanted and (not f or f.values["run"].startswith(str(abs(run))))


def bands(b=0.6, **kw):
    return {"status": "OK", "percent_b": b, "price": 100.0, "upper": 110.0, "middle": 100.0, "lower": 90.0, "middle_direction": "Rising", "dist_upper_pct": 1.0, "dist_lower_pct": -1.0,
            "bandwidth_percentile": 50.0, "percentile_window": 120, "bandwidth_change_5_pct": 0.0, "bandwidth_change_10_pct": 0.0, "relative_volume": 1.0, "volume": 1000, "volume_basis": "previous 20 candles", **kw}


@pytest.mark.parametrize("b,wanted", [(-0.01, "BELOW_LOWER"), (0, "LOWER_HALF"), (0.499, "LOWER_HALF"), (0.5, "UPPER_HALF"), (0.8, "NEAR_UPPER"), (1.0, "NEAR_UPPER"), (1.01, "ABOVE_UPPER"), (1.2, "EXTENDED")])
def test_place_in_the_bands(b, wanted):
    assert ta.bands_position(bands(b), "1D").cls == wanted


@pytest.mark.parametrize("pct,five,ten,wanted", [(20, 10, 0, "SQUEEZE"), (20, 10.1, 0, "WIDENING"), (21, 0, -15, "BUILDING"), (41, 0, -15, "ORDINARY"), (30, 1, -15, "ORDINARY"), (30, 0, -14.9, "ORDINARY"), (100, None, None, "ORDINARY"), (None, 50, 50, None)])
def test_width_of_the_bands(pct, five, ten, wanted):
    f = ta.bands_width(bands(bandwidth_percentile=pct, bandwidth_change_5_pct=five, bandwidth_change_10_pct=ten), "1D")
    assert (f and f.cls) == wanted
    if wanted == "SQUEEZE":
        assert f.values == {"share": "80%", "count": "120"}


def test_a_breakout_says_which_test_it_met():
    made = lambda detail, ratio: ta.bands_breakout(bands(1.05, relative_volume=ratio), {"class": "BULLISH_BREAKOUT", "detail": detail}, "1D")  # noqa: E731
    assert made("confirmed; volume strong", 1.5).words == {"test": "volume was high"} and made("confirmed; volume normal", 1.49).words == {"test": "the close before was above it too"}
    assert made("developing; volume normal", 1.0).words == {"volume": "volume was not high"} and made("developing; volume unknown", None).words == {"volume": "its volume is not known"}
    assert made("extended; volume normal", 1.0).cls == "EXTENDED" and ta.bands_breakout(bands(), {"class": "SQUEEZE", "detail": None}, "1D") is None


@pytest.mark.parametrize("ratio,wanted", [(0.99, "LOW"), (1.0, "NORMAL"), (1.49, "NORMAL"), (1.5, "HIGH"), (None, None)])
def test_volume_beside_its_average(ratio, wanted):
    f = ta.volume_ratio(bands(relative_volume=ratio), "1D")
    assert (f and f.cls) == wanted


@pytest.mark.parametrize("score,cuts,wanted", [(75, [], "STRONG"), (74.9, [], "DEVELOPING"), (55, [], "DEVELOPING"), (54.9, [], "LOW"), (80, [{"kind": "bearish", "points": 10, "why": "x"}], "STRONG_CUT")])
def test_what_a_score_is_made_of(score, cuts, wanted):
    parts = {"htf": {"points": 10, "max": 25}, "setup": {"points": 20, "max": 25}, "volume": {"points": 0, "max": 10}}
    f = ta.score_parts({"score": score, "parts": parts, "penalties": cuts})
    assert f.values["score"] == {74.9: "74.9", 54.9: "54.9"}.get(score, f"{score:.0f}")  # never "75, which it calls developing"
    assert f.cls == wanted and f.words["best"] == "the setup" and f.words["weak"] == "volume" and ta.score_parts({"score": 1, "parts": {"htf": parts["htf"]}}) is None
    RULES[f.rule].say[f.cls].format(**f.values, **f.words)


# Elliott ------------------------------------------------------------------------------------

def counted(setup="W3", way="up", state="FORMING", fit=70, others=(), zone=True, **kw):
    primary = {"setup": setup, "direction": way, "state": state, "validity": fit, "pattern_name": "Impulse", "zone": {"low": 110, "high": 120, "n": 3} if zone else {}, "invalidation": {"side": "below", "price": 90}}
    return {"status": "OK", "state": state, "pattern": "impulse", "inval_pct": 5.0, "invalidated": None, "last_completed": "2026-12-22",
            "reading": {"primary": primary, "alternates": [{"setup": s, "direction": d, "validity": v} for s, d, v in others]}, **kw}


@pytest.mark.parametrize("state", ["FORMING", "APPROACHING", "TESTING", "NEAR_PROJECTION", "TURNING", "PAST_ZONE"])
def test_a_count_in_each_state(state):
    f = elliott.count(counted(state=state))
    said = RULES[f.rule].say[f.cls].format(**f.values, **f.words)
    assert f.cls == state and "110.00 to 120.00" in said and said.endswith("The count fails if price goes below 90.00.")


def test_a_count_without_a_zone_and_one_that_failed():
    assert elliott.count(counted(zone=False)).cls == "NO_ZONE"
    f = elliott.count(counted(state="FORMING") | {"state": "INVALIDATED", "invalidated": {"price": 95.0}})
    assert f.cls == "INVALIDATED" and f.values == {"fails": "95.00"}


@pytest.mark.parametrize("others,wanted", [((), "ALONE"), ((("C", "down", 60),), "CLOSE_AND_OPPOSITE"), ((("W5", "up", 60),), "CLOSE_SAME_WAY"), ((("C", "down", 59.9),), "CLEAR"), ((("C", "down", 50), ("W5", "up", 65)), "CLOSE_SAME_WAY")])
def test_the_second_count(others, wanted):
    f = elliott.second(counted(others=others), 10)
    assert f.cls == wanted and f.part == ("conflicts" if wanted == "CLOSE_AND_OPPOSITE" else "second")
    RULES[f.rule].say[f.cls].format(**f.values, **f.words)


def test_past_readings_against_chance():
    row = lambda held, failed, chance=50.0: {"held": held, "failed": failed, "held_pct": 100 * held / (held + failed), "chance_pct": chance, "first_date": date(2020, 1, 1), "last_date": date(2026, 12, 1)}  # noqa: E731
    made = lambda *a: elliott.baseline(row(*a), CFG["ew_errors"]).cls  # noqa: E731
    assert made(60, 40) == "NO_CLEAR_DIFFERENCE" and made(61, 39) == "ABOVE_CHANCE" and made(39, 61) == "BELOW_CHANCE"  # two standard errors of 100 readings are 10 points
    assert elliott.baseline(None, 2) is None
    assert elliott.tested("W3", "FORMING") == "W3" and elliott.tested("W3", "TESTING") is None and elliott.tested("W2", "TESTING") == "W2" and elliott.tested("C", "NEAR_PROJECTION") == "C"


# The views ----------------------------------------------------------------------------------

def days(n, until=date(2026, 12, 23), last_live=False):
    dates, d = [], until
    while len(dates) < n:
        if d.weekday() < 5:
            dates.append(d)
        d -= timedelta(days=1)
    out = [Candle(d, 100 + i, 102 + i, 99 + i, 100 + i, 1000.0) for i, d in enumerate(reversed(dates))]
    out[-1].complete = not last_live
    return out


def ask(tf="1D", bars=60):
    return explain.StockIn(symbol="ACME", tf=tf, bars=bars)


def test_a_view_reads_completed_candles_and_says_what_it_left_out():
    r = explain.read_rsi("ACME", ask(), {"1D": days(120, last_live=True)}, {}, NOW)
    said = " ".join(r["limits"])
    assert r["data_timestamp"] == "2026-12-22" and "1 later day is left out" in said and "9 of 10 readings are missing" in said
    price = next(f for f in r["findings"] if f["rule"] == "SH_PRICE_WINDOW_001")
    assert price["text"].startswith("ACME rose") and "over the last 59 completed candles shown" in price["text"]
    today = explain.read_rsi("ACME", ask(), {"1D": days(120, until=date(2026, 12, 24), last_live=True)}, {}, NOW)
    assert "The candle still forming is left out." in today["limits"]


def test_old_prices_are_called_old():
    old = {"1D": days(120, until=date(2026, 12, 18))}
    assert "3 sessions have finished since" in " ".join(explain.read_macd("ACME", ask(), old, {}, NOW)["limits"])
    assert "sessions have finished" not in " ".join(explain.read_macd("ACME", ask(), old, {"2026-12-21": "", "2026-12-22": ""}, NOW)["limits"])
    assert sessions_since("2026-12-18", date(2026, 12, 24), {}) == 3


def test_a_week_and_an_hour_end_when_their_last_session_does():
    d = days(10)
    week = Candle(date(2026, 12, 14), 1, 1, 1, 1, 1)
    assert explain.ended(week, "1W", d) == "2026-12-18" and explain.ended(d[-1], "1D", d) == "2026-12-23"
    assert explain.ended(Candle(datetime(2026, 12, 23, 15, 15, tzinfo=IST), 1, 1, 1, 1, 1), "1H", d) == "2026-12-23T15:30"


def test_too_little_history_leaves_only_what_can_be_said():
    r = explain.read_bands("ACME", ask(), {"1D": days(10)}, {}, NOW)
    assert [f["rule"] for f in r["findings"]] == ["SH_PRICE_WINDOW_001"] and "10 of 10 readings" in " ".join(r["limits"])
    with pytest.raises(LookupError):
        explain.read_bands("ACME", ask(), {"1D": []}, {}, NOW)


def test_the_elliott_view_without_a_count_says_why():
    said = lambda row: " ".join(explain.read_elliott("ACME", explain.ElliottIn(symbol="ACME", tf="1D", bars=60), row, None, {"1D": days(120)}, {}, NOW)["limits"])  # noqa: E731
    assert "has not been scanned" in said(None) and "no count passes the rules" in said({"status": "NO_COUNT", "state": None})
    failed = said({"status": "NO_COUNT", "state": "INVALIDATED"})
    assert "earlier count failed" in failed and "The count was made before the last 1 completed candle." in said(counted())


def test_a_browser_cannot_send_a_figure():
    with pytest.raises(ValueError):
        explain.StockIn(symbol="ACME", tf="1D", bars=60, rsi=70)
    with pytest.raises(ValueError):
        explain.ElliottIn(symbol="ACME", tf="5M", bars=60)
