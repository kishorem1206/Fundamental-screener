"""The Setups tab in the Explain panel: each class at its limit, the list as the page shows it, and no figure taken from a browser."""
from dataclasses import asdict
from datetime import datetime

import pytest
from pydantic import ValidationError

from app.insights import registry_setups, settings
from app.insights import render as say
from app.insights.registry import RULES, problems
from app.insights.rules import scores, setups
from app.insights.contract import Reading
from app.technical import explain_setups as pages
from app.technical.bollinger.sessions import IST
from app.technical.setups.settings import CHECK_POINTS, LENGTH_POINTS, Minervini, Qullamaggie

LIMITS, NOW = asdict(Qullamaggie()), datetime(2026, 12, 24, 20, 0, tzinfo=IST)
told = lambda f: say.fill(RULES[f.rule].say[f.cls], f, {"instrument": "ACME", "window": ""})  # noqa: E731
CHECKS = dict.fromkeys(setups.CHECKS, True)


def broken(status):
    back = {"date": "2026-12-24", "sessions": 2, "close": 98.0, "volume_ratio": 0.4, "lowest": 97.0} if status == "FAILED" else None
    return {"date": "2026-12-22", "age": 2, "close": 102.5, "above_pct": 2.5, "volume_ratio": 1.8, "strong_volume": True, "fell_back": back} if status in ("BREAKOUT", "EXTENDED", "FAILED") else None


def after(broke):
    return {"breakout_volume": broke and broke["strong_volume"], "holds_level": broke and broke["fell_back"] is None}


def reading(status="READY", base=None, checks=None, **kw):
    broke = kw.pop("breakout", broken(status))
    c = CHECKS | after(broke) | (checks or {})
    known = [v for v in c.values() if v is not None]
    return {"as_of": "2026-12-24", "status": status, "eligible": True, "close": 98.0, "level": 100.0, "to_level_pct": 2.0, "score": 80.0, "points": {"checks": 70.0, "length": 10.0}, "checks": c, "passed": sum(known), "of": len(known),
            "signs": sum(bool(c[k]) for k in setups.SIGNS), "breakout": broke, "stop": 95.0, "risk_pct": 5.0, "risk_adr": 1.2, "adr_pct": 4.2, "value_cr": 12.0,
            "base": {"sessions": 20, "full": False, "move_pct": 45.0, "move_from": "2026-10-01", "start": "2026-11-26", "depth_pct": 10.0, "held": 0.7, "range_ratio": 0.7, "volume_ratio": 0.6} | (base or {})} | kw


group = lambda n=100, won=26.7, average=1.3: {"n": n, "won_pct": won, "average": average, "middle": -3.35, "average_win": 18.0, "average_loss": -4.8, "without_best_5pct": -1.54}  # noqa: E731
PAST = {"from": "2020-06-01", "groups": {"all": {"the screen's breakouts": group(2720)}, "length of the rest": {"5 to 9 sessions, very tight": group(5), "10 to 20": group(10), "over 20": group(20)},
                                         "score the evening before": {"80 or more": group(80), "70 to 80": group(70), "under 70": group(69)},
                                         "stocks above their 200-day average": {"60% or more": group(60, average=1.9), "40 to 60%": group(40, average=0.3), "under 40%": group(39, average=1.0)}}}


def test_every_rule_is_complete_and_gives_advice_to_no_one():
    assert [p for r in registry_setups.RULES for p in problems(r)] == []
    for r in registry_setups.RULES:
        for text in (*r.say.values(), r.limit, r.means):
            plain = text.replace("{", " {").lower()
            assert not [w for w in ("buy ", "sell ", "bullish", "bearish", "support", "resistance", "expect") if w in plain], (r.id, text)


@pytest.mark.parametrize("r,wanted", [
    (reading(), "READY"), (reading(to_level_pct=0.0), "READY_AT"), (reading("BREAKOUT", to_level_pct=-2.0), "BREAKOUT"), (reading("EXTENDED", to_level_pct=-6.0), "EXTENDED"), (reading("FAILED", to_level_pct=1.0), "FAILED"),
    (reading("BUILDING", to_level_pct=9.0), "BUILDING"), (reading("RISING"), "RISING"), (reading("NONE", checks={"prior_move": False, "above_50": False}), "NO_RISE"), (reading("NONE", checks={"above_50": False}), "NO_TREND"),
    (reading("NONE", checks={"held_gain": False}, base={"held": -0.2}), "GAVE_BACK")])
def test_each_status_has_its_sentence(r, wanted):
    f = setups.status(r, LIMITS)
    assert f.cls == wanted and "{" not in told(f)


def test_what_a_building_stock_lacks_is_named_and_follows_the_limits():
    r = reading("BUILDING", checks={"base_length": False, "tighter": False, "quieter": False}, to_level_pct=6.0)
    assert told(setups.status(r, LIMITS)).endswith("a long enough rest, enough signs that it is getting tighter and a close near enough to the level.")
    assert told(setups.status(r, LIMITS | {"near_pct": 6.0, "min_signs": 1})).endswith("next step: a long enough rest.")


def test_a_200_day_average_that_does_not_exist_is_not_a_failed_check():
    r = reading("NONE", checks={"rising_200": None, "above_50": False})
    assert setups.status(r, LIMITS).values["missing"] == "a close above the 50-day average"
    f = setups.checks(reading(checks={"rising_200": None}))
    assert f.cls == "ALL" and told(f) == "All 10 checks pass." and any(x.value == "not counted" for x in f.evidence)


def test_checks_are_named_until_there_are_too_many():
    lacks = lambda n: setups.checks(reading(checks=dict.fromkeys(list(CHECKS)[:n], False)))  # noqa: E731
    assert [lacks(n).cls for n in (1, 4, 5)] == ["SOME", "SOME", "MANY"] and told(lacks(5)) == "Only 6 of 11 checks pass."
    assert told(setups.checks(reading("FAILED"))) == "12 of 13 checks pass. Not passed: a close still above the level."


FELL = "Price closed back at or under the level of 100.00 on 24 Dec 2026, 2 sessions after the breakout. That alone makes it a failed breakout."


@pytest.mark.parametrize("volume,above,wanted", [(0.8, 1.0, "BOTH"), (0.8, 2.1, "VOLUME"), (1.5, 2.0, "MARGIN"), (1.5, 2.1, "SOUND"), (None, 2.1, "SOUND")])
def test_why_a_breakout_failed(volume, above, wanted):
    b = broken("FAILED") | {"volume_ratio": volume, "strong_volume": bool(volume and volume >= 1.5), "above_pct": above}
    when, weak, common = setups.failure(reading("FAILED", breakout=b), LIMITS, {"nifty_pct": -0.96, "past_fell_back_pct": 41.3})
    assert told(when) == FELL and weak.cls == wanted and "{" not in told(weak)
    assert {x.label: x.value for x in when.evidence} == {"Breakout close": "102.50", "Close when it fell back": "98.00", "Volume when it fell back": "0.4 times", "Nifty 50 that day": "−1.0%", "Reference stop": "not reached"}
    assert told(common) == "This is common: in the app’s own test, 41% of past breakouts closed back under their level within 5 sessions."


def test_a_failure_with_less_known_and_no_failure_at_all():
    got = setups.failure(reading("FAILED", stop=97.0), LIMITS, {"nifty_pct": None, "past_fell_back_pct": None})
    assert [f.rule for f in got] == ["SU_FAIL_001", "SU_FAIL_002"] and got[0].evidence[-1].value == "reached" and "Nifty 50 that day" not in [x.label for x in got[0].evidence]
    assert setups.failure(reading("BREAKOUT"), LIMITS, None) == setups.failure(reading(), LIMITS, None) == []


def test_the_rest_before_and_after_a_breakout():
    assert told(setups.rest(reading(base={"full": True, "sessions": 44}), LIMITS)) == "Price rose 45%, and has since rested for 44 sessions or more. At its low the rest kept 70% of the rise."
    assert "before the breakout" in told(setups.rest(reading("BREAKOUT"), LIMITS))
    assert setups.rest(reading(base={"sessions": 5}), LIMITS) and setups.rest(reading(base={"sessions": 4}), LIMITS) is None and setups.tightness(reading(base={"sessions": 4}), LIMITS) is None


@pytest.mark.parametrize("off,wanted", [((), "ALL"), (("tighter",), "SOME"), (tuple(setups.SIGNS), "NONE")])
def test_signs_of_a_tighter_rest(off, wanted):
    f = setups.tightness(reading(checks=dict.fromkeys(off, False)), LIMITS)
    assert f.cls == wanted and "{" not in told(f)


def test_the_stop_and_the_score():
    assert told(setups.stop(reading(), LIMITS)) == "The reference stop of the method is at 95.00, 5.0% away. That is 1.2 average daily ranges."
    assert told(setups.stop(reading(checks={"stop_distance": False}, risk_adr=1.6), LIMITS)).endswith("more than the 1.5 it allows.")
    assert setups.stop(reading("FAILED"), LIMITS) is None
    assert told(setups.score(reading(), (CHECK_POINTS, LENGTH_POINTS))) == "The score is 80 of 100: 70 for the checks passed and 10 for the length of the rest."


@pytest.mark.parametrize("sessions,score,length,ranked", [(9, 80, "5 breakouts", "80 breakouts"), (10, 79.9, "10 breakouts", "70 breakouts"), (20, 70, "10 breakouts", "70 breakouts"), (21, 69.9, "20 breakouts", "69 breakouts")])
def test_past_breakouts_like_this_one(sessions, score, length, ranked):
    f = setups.history(PAST, reading(base={"sessions": sessions}, score=score))
    assert [x.value for x in f.evidence[-2:]] == [length, ranked]
    assert told(f) == "In the app’s own test since Jun 2020, 27% of 2,720 such breakouts made money. The average result was +1.3% and the middle one −3.4%."
    assert setups.history(None) is None and setups.history({"groups": {"all": {"x": {"n": 0}}}}) is None


@pytest.mark.parametrize("above,like", [(39.9, "+1.0%"), (40, "+0.3%"), (59.9, "+0.3%"), (60, "+1.9%")])
def test_the_market_is_set_beside_its_own_group(above, like):
    assert setups.market(above, PAST).values["like"] == like
    assert setups.market(above, None).cls == "SHARE" and setups.market(None, PAST) is None


def test_the_groups_named_here_are_the_ones_the_test_stores():
    from app.technical.setups import history
    stored = history.groups([])
    assert all(set(stored[name]) == set(PAST["groups"][name]) for name in PAST["groups"])


def test_how_many_are_at_their_level():
    assert told(setups.in_view(["READY", "BUILDING"])) == "Of these, 1 is ready." and told(setups.in_view(["READY"] * 2 + ["BREAKOUT"])) == "Of these, 2 are ready and 1 is breaking out."
    assert setups.in_view(["RISING"]).cls == "NONE" and setups.in_view([]) is None


def data(r, **kw):
    return {"symbol": "ACME", "name": "Acme", "limits": LIMITS, "reading": r, "break": None, "why_not": None, "traded_last_day": True, "last_trade": "2026-12-24"} | kw


def texts(d):
    return [f["text"] for f in d["findings"]]


def test_one_stock_and_one_that_cannot_be_read():
    ask = pages.SetupStockIn(setup="qullamaggie", symbol="ACME")
    d = pages.stock(ask, data(reading()), PAST, {}, NOW)
    assert len(d["findings"]) == 7 and [s["id"] for s in d["sections"]] == ["state", "rest", "checks", "stop", "past"]
    failed = pages.stock(ask, data(reading("FAILED"), failure={"nifty_pct": -1.0, "past_fell_back_pct": 40.0}), PAST, {}, NOW)
    assert [s["id"] for s in failed["sections"]][:2] == ["state", "failure"] and FELL in texts(failed)
    none = pages.stock(ask, data(reading("NONE", checks={"prior_move": False})), PAST, {}, NOW)
    assert not [f for f in none["findings"] if f["rule"] in ("SU_SCORE_001", "SU_PAST_001", "SU_STOP_001")]
    gone = pages.stock(ask, data(None, why_not="Only 20 sessions of prices; 81 are needed."), PAST, {}, NOW)
    assert gone["findings"] == [] and "The setup is not given: Only 20 sessions of prices; 81 are needed." in gone["limits"]
    with pytest.raises(LookupError):
        pages.stock(ask, data(None, last_trade=None), PAST, {}, NOW)


def test_a_quiet_stock_and_own_limits_are_said():
    d = pages.stock(pages.SetupStockIn(setup="qullamaggie", symbol="ACME", limits={"min_adr_pct": 5}), data(reading(eligible=False)), PAST, {}, NOW)
    assert any("not in the list: an average daily range of 4.2% and ₹12.0 crore a day" in x for x in d["limits"]) and pages.OWN_LIMITS in d["limits"]


def test_only_stocks_on_the_servers_own_list_are_counted():
    rows = [{"symbol": f"S{i}", "status": "READY" if i < 3 else "BUILDING", "sector": "Steel"} for i in range(30)]
    got = {"rows": rows, "read": 2500, "left_out": [], "above_200_pct": 32.0, "as_of": "2026-12-24", "changed": []}
    d = pages.listing(pages.SetupListIn(setup="qullamaggie", shown=[r["symbol"] for r in rows] + ["MADEUP"]), got, ["Steel"] * 5 + ["Banks"] * 95, None, PAST, {}, NOW)
    assert texts(d)[0] == "30 of 2,500 stocks pass the filters. Most of them, 27, are building." and "Of these, 3 are ready." in texts(d) and d["filters"]["shown"] == 30
    with pytest.raises(LookupError):
        pages.listing(pages.SetupListIn(setup="qullamaggie", shown=[]), got | {"as_of": None}, [], None, None, {}, NOW)


VCP = asdict(Minervini())


def vcp(status="READY", depths=(15.6, 9.1, 4.6), checks=None, **kw):
    r = reading(status)
    c = dict.fromkeys(setups.VCP_CHECKS, True) | after(r["breakout"]) | (checks or {})
    known = [v for v in c.values() if v is not None]
    dips = [{"high_day": "2026-11-02", "high": 100.0, "low_day": "2026-11-12", "low": 100 - d, "depth_pct": d} for d in depths]
    return {k: v for k, v in r.items() if k not in ("signs", "risk_adr")} | {"checks": c, "passed": sum(known), "of": len(known), "rs": 92, "dips": dips, "last_low": 95.0,
            "from_year_high_pct": -4.2, "from_year_low_pct": 88.0, "averages": {"sma50": 90.0, "sma150": 80.0, "sma200": 75.0}} | kw


@pytest.mark.parametrize("depths,even,wanted", [((15.6, 9.1, 4.6), True, "The rest holds 3 pullbacks, each smaller than the one before: 15.6%, 9.1% and 4.6%."),
                                                ((9.0, 14.0), False, "The rest holds 2 pullbacks, and not every one is smaller than the one before: 9.0% and 14.0%."), ((12.0,), False, "The rest holds one pullback so far, of 12.0%.")])
def test_the_pullbacks_are_told_first_to_last(depths, even, wanted):
    assert told(setups.pullbacks(vcp(depths=depths, checks={"smaller_each_time": even}), VCP)) == wanted
    assert setups.pullbacks(vcp(depths=()), VCP) is None


def test_the_second_method_in_its_own_words():
    assert told(setups.leader(vcp(), VCP)) == "The RS Rating is 92, and the method asks for 70 or more." and setups.leader(vcp(rs=None), VCP) is None
    assert told(setups.leader(vcp(rs=69, checks={"leader": False}), VCP)) == "The RS Rating is 69, below the 70 the method asks for."
    assert told(setups.score(vcp(), (CHECK_POINTS, LENGTH_POINTS))) == "The score is 80 of 100: 70 for the checks passed and 10 for the length of the rest."
    assert told(setups.stop(vcp(), VCP)).endswith("at the low of the last pullback.")
    assert told(setups.stop(vcp(checks={"stop_distance": False}, last_low=88.0), VCP)).endswith("the furthest it allows. The low of the last pullback is further down, at 88.00.")
    assert setups.status(vcp("RISING", to_level_pct=-3.0), VCP).cls == "RISING_PAST" and setups.status(vcp("RISING", depths=()), VCP).cls == "RISING"
    building = setups.status(vcp("BUILDING", checks={"pullbacks": False, "smaller_each_time": False}), VCP)
    assert told(building).endswith("next step: enough pullbacks and each pullback smaller than the one before.")
    many = setups.status(vcp("BUILDING", checks=dict.fromkeys(setups.VCP_SHAPE, False)), VCP)
    assert [x.value for x in many.evidence if x.label == "Also not met"] == [setups.VCP_CHECKS[k] for k in setups.VCP_SHAPE[4:]]
    assert told(setups.status(vcp("NONE", checks={"leader": False}), VCP)).endswith("Not met: a high enough RS Rating.")


def test_the_second_methods_checks_and_groups_are_the_ones_the_app_makes():
    from app.technical.setups import history, minervini
    assert set(setups.VCP_CHECKS) == {*minervini.TREND, *minervini.PATTERN, "quieter", "near_level", "stop_distance", "breakout_volume", "holds_level"} and setups.VCP_SHAPE == minervini.PATTERN and set(setups.VCP_TREND) | {"prior_move"} == set(minervini.TREND)
    past = {"from": "2020-06-01", "groups": {k: {n: group(i + 7) for i, n in enumerate(v)} for k, v in history.groups([], "minervini").items()}}
    for sessions in (10, 19, 20, 30, 31, 45, 46):
        for points in (69.9, 70, 79.9, 80, 90):
            assert [x.label for x in setups.history(past, vcp(base=reading()["base"] | {"sessions": sessions}, score=points)).evidence[-2:]] == ["Rests about this long", "Scores about this high"]


def test_one_stock_of_the_second_method():
    ask = pages.SetupStockIn(setup="minervini", symbol="ACME")
    d = pages.stock(ask, data(vcp()) | {"limits": VCP}, None, {}, NOW)
    assert len(d["findings"]) == 7 and "{" not in " ".join(texts(d))
    quiet = pages.stock(ask, data(vcp(eligible=False)) | {"limits": VCP}, None, {}, NOW)
    assert any("a close of 98.00 and ₹12.0 crore a day" in x for x in quiet["limits"])


def test_a_page_may_send_only_its_choices():
    for kind, extra in ((pages.SetupStockIn, {"symbol": "A", "status": "READY"}), (pages.SetupListIn, {"shown": [], "counts": {}}), (pages.SetupStockIn, {"symbol": "A", "setup": "other"})):
        with pytest.raises(ValidationError):
            kind(**{"setup": "qullamaggie", **extra})


def test_the_stock_view_names_a_setup_only_when_there_is_one():
    row = {"setup": "qullamaggie", "status": "READY", "eligible": True, "as_of": "2026-12-24"}
    def of(**kw):
        r = Reading()
        scores.glance(r, {"setups": [row | kw]}, settings.defaults())
        return [told(f) for f in r.findings if f.cls == "SETUP"]
    assert of() == ["Setups, Qullamaggie breakout: “ready”."] and of(status="NONE") == of(eligible=False) == of(status="LEFT_OUT") == []
