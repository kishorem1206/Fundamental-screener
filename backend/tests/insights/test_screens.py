"""Trendline Pressure, stages, Opportunities and the list views: each class at its limit, lists counted as the page counts them, and no figure taken from a browser."""
from datetime import datetime
from types import SimpleNamespace

import pytest
from pydantic import ValidationError

from app.insights import registry_screens, settings
from app.insights import render as say
from app.insights.registry import RULES, problems
from app.insights.rules import lists, stages, trendlines as tl
from app.insights.rules.shared import list_mix, list_sectors
from app.technical import explain_screens as screens
from app.technical.bollinger.sessions import IST
from app.technical.opportunities import top
from app.technical.trendlines import settings as scan

CFG, SCAN, NOW = settings.defaults(), scan.configs({k: v[0] for k, v in scan.EDITABLE.items()}), datetime(2026, 12, 24, 18, 0, tzinfo=IST)
WEEK, WEIGHTS = SCAN[0]["1W"], SCAN[1]
told = lambda f: say.fill(RULES[f.rule].say[f.cls], f, {"instrument": "ACME", "window": ""})  # noqa: E731


def test_every_rule_is_complete_and_gives_advice_to_no_one():
    assert [p for r in registry_screens.RULES for p in problems(r)] == []
    for r in registry_screens.RULES:
        for text in r.say.values():
            plain = text.replace("{", " {")
            assert not [w for w in ("buy ", "sell ", "bullish", "bearish", "support", "resistance", "expect", "because of") if w in plain.lower()], (r.id, text)


def reading(**kw):
    line = {"number": 2, "start": "2026-01-02", "start_price": 100.0, "slope": -0.5, "break": None} | kw.pop("line", {})
    return {"status": "DEVELOPING", "pressure": 60.0, "quality": 70.0, "touches": 3, "resistance": 106.0, "distance_pct": 6.0, "prior_advance_pct": 30.0, "dried_up": True, "accumulating": False, "tightening": True,
            "stage": 2, "sub_stage": "Early Stage 2", "as_of": "2026-12-23",
            "detail": {"line": line, "touches": [{"date": "2026-01-02", "price": 100.0}], "pressure_parts": {}, "volume": {}, "accumulation": {}}} | kw


ACTIVE = {"number": 2, "lead": True, "state": "ACTIVE", "pokes": 0}


@pytest.mark.parametrize("r,state,since,wanted", [
    (reading(status="EARLY", distance_pct=WEEK["developing_pct"] + 0.1), "ACTIVE", None, "EARLY_FAR"), (reading(status="EARLY", distance_pct=WEEK["developing_pct"]), "CANDIDATE", None, "EARLY_CANDIDATE"),
    (reading(status="EARLY", quality=39.9), "ACTIVE", None, "EARLY_WEAK"), (reading(), "ACTIVE", None, "DEVELOPING"), (reading(status="PRE_BREAKOUT", distance_pct=3), "ACTIVE", None, "PRE_BREAKOUT"),
    (reading(status="BREAKING_OUT", distance_pct=-1), "ACTIVE", None, "ABOVE_UNCONFIRMED"), (reading(status="BREAKING_OUT", line={"break": "2026-12-21"}), "BROKEN", 2, "BREAKING_OUT"),
    (reading(status="CONFIRMED", line={"break": "2026-12-21"}), "BROKEN", 2, "CONFIRMED"), (reading(status="FAILED", line={"break": "2026-12-21"}), "BROKEN", 2, "FAILED"),
    (reading(status="EXTENDED", distance_pct=-20, line={"break": "2026-12-01"}), "BROKEN", int(WEEK["fresh_break"]) + 1, "EXTENDED_OLD"), (reading(status="EXTENDED", distance_pct=-20, line={"break": "2026-12-01"}), "BROKEN", int(WEEK["fresh_break"]), "EXTENDED_FAR"),
    (reading(status="INVALIDATED"), "RETIRED", None, "INVALIDATED_ENDED"), (reading(status="INVALIDATED"), "SUPERSEDED", None, "INVALIDATED_ENDED"),
    (reading(status="INVALIDATED", line={"break": "2026-09-01"}), "BROKEN", 2 * int(WEEK["failed_window"]) + 1, "INVALIDATED_BACK"), (reading(status="INVALIDATED"), "ACTIVE", None, "INVALIDATED_FLOOR")])
def test_why_a_line_has_its_status(r, state, since, wanted):
    f = tl.status(r, {**ACTIVE, "state": state}, since, WEEK)
    assert f.cls == wanted and "{" not in told(f)


def test_what_a_developing_line_lacks_is_named_and_follows_the_settings():
    assert told(tl.status(reading(), ACTIVE, None, WEEK)).endswith("Not met for the next step: a close near enough to the line and accumulation.")
    assert "within 12% of the line" in told(tl.status(reading(), ACTIVE, None, {**WEEK, "developing_pct": 12.0}))


@pytest.mark.parametrize("d,wanted", [(-0.1, "ABOVE"), (0, "ON_LINE"), (WEEK["very_close_pct"], "VERY_CLOSE"), (WEEK["very_close_pct"] + 0.1, "NEAR"), (WEEK["near_pct"], "NEAR"), (WEEK["near_pct"] + 0.1, "DEVELOPING"),
                                      (WEEK["developing_pct"], "DEVELOPING"), (WEEK["developing_pct"] + 0.1, "FAR")])
def test_distance_from_the_line(d, wanted):
    f = tl.distance(reading(distance_pct=d), 100.0, WEEK)
    assert f.cls == wanted and "{" not in told(f)


def test_quality_at_its_limit_and_highs_above_the_line():
    assert tl.touches(reading(quality=WEEK["min_quality"]), ACTIVE, WEEK).cls == "GOOD" and tl.touches(reading(quality=WEEK["min_quality"] - 0.1), ACTIVE, WEEK).cls == "LOW"
    f = tl.touches(reading(), {**ACTIVE, "pokes": 1}, WEEK)
    assert f.cls == "GOOD_POKED" and "1 high went above it later" in told(f)


def test_the_slope_of_a_daily_line_is_given_for_a_week():
    assert tl.slope(reading(), 100.0, "1W").values == {"slope": "0.50%"} and tl.slope(reading(), 100.0, "1D").values == {"slope": "2.50%"}


def test_only_the_unbroken_run_near_the_line_is_counted():
    line = {"start": "2026-01-01", "start_price": 100.0, "slope": 0.0}
    closes = lambda *v: [(f"2026-01-{i:02d}", float(c)) for i, c in enumerate(v, 1)]  # noqa: E731
    assert tl.time_near(closes(100, 98, 80, 97, 98), line, WEEK).values["run"] == "2 candles"
    assert tl.time_near(closes(100, 98, 80, 80, 98), line, WEEK).values["run"] == "1 candle"
    assert tl.time_near(closes(100, 98, 98, 98, 101), line, WEEK) is None and tl.time_near(closes(100, 98, 80), line, WEEK) is None


def ended(state, kind=None, reason=None, n=1):
    return {"number": n, "lead": True, "state": state, "kind": kind, "reason": reason, "start_date": "2025-01-03", "start_price": 90.0, "touches": [1, 2], "ended_on": "2025-06-06", "resistance": 80.0, "distance_pct": 4.0, "confirmed": False}


@pytest.mark.parametrize("x,wanted", [(ended("BROKEN", "VOLUME"), "VOLUME"), (ended("BROKEN", "CLOSE"), "CLOSE"), (ended("BROKEN", "FAILED"), "FAILED"), (ended("RETIRED", reason="Price fell too far below it to be relevant"), "FAR"),
                                      (ended("RETIRED", reason="Not touched for too long"), "STALE"), (ended("SUPERSEDED", reason="A stronger line took over"), "SUPERSEDED")])
def test_what_became_of_the_line_before(x, wanted):
    f = tl.earlier([x, {**ended("ACTIVE", n=2), "ended_on": None}], 2)
    assert f.cls == wanted and "3 Jan 2025" in told(f)
    assert tl.earlier([x], 1) is None  # nothing came before the first line


def test_the_next_line_is_the_nearest_one_above():
    below, near, far = ({**ended("CANDIDATE", n=n), "ended_on": None, "distance_pct": d, "resistance": 100 + d} for n, d in ((3, -2.0), (4, 5.0), (5, 9.0)))
    assert tl.next_line([far, below, near], 2).values == {"line": "105.00", "distance": "5.0%"} and tl.next_line([below], 2) is None and tl.next_line([near], 4) is None


def test_weekly_and_daily_lines_side_by_side():
    assert told(tl.frames("1D", "DEVELOPING", ("EARLY", 9.0))) == "The weekly line reads early formation and the daily line developing."
    assert tl.frames("1W", "EARLY", ("EARLY", 9.0)).cls == "SAME" and "daily chart" in told(tl.frames("1W", "EARLY", None))


def test_pressure_names_equal_parts_together_and_leaves_out_a_missing_one():
    r = reading()
    r["detail"]["pressure_parts"] = {"quality": 80, "proximity": 100, "dry_up": 10, "accumulation": 10, "contraction": None, "relative_strength": 90}
    f = tl.pressure(r, {"quality": 25, "proximity": 20, "dry_up": 10, "accumulation": 10, "contraction": 15, "relative_strength": 20})
    assert f.words == {"best": "The line’s quality and closeness to the line", "weak": "volume drying up and accumulation"} and len(f.evidence) == 5


def stock(**kw):
    met = lambda label, w: {"label": label, "weight": w, "value": "", "met": True}  # noqa: E731
    return {"symbol": "ACME", "company_name": "Acme", "stage": 2, "sub_stage": "Early Stage 2", "confidence": 80.0, "reason": None, "prev_stage": 1, "stage_since": "2026-12-18", "weeks_in_stage": 1, "rs": 5.0, "rs_change": -1.0, "sma_distance_pct": 4.0,
            "sma_slope_pct": 1.0, "spells": [], "supporting": [met("Close above the 30-week average", 25)], "contradicting": [], "not_read": [], "provisional": False, "as_of": "2026-12-23", "detail": {}} | kw


def test_stages_with_their_weeks_and_a_stock_without_one():
    assert told(stages.stage(stock())) == "The app reads this as Early Stage 2, an advance, for 1 week since 18 Dec 2026."
    assert told(stages.stage(stock(stage=None, reason="Best fit is Stage 3 at 45, below the 50 needed"))) == "The app gives this no stage. Best fit is Stage 3 at 45, below the 50 needed."


def test_the_heaviest_conditions_not_met_are_named():
    no = lambda label, w: {"label": label, "weight": w, "value": "", "met": False}  # noqa: E731
    all_of = [no("Volume quiet", 5), no("Selling pressure easing: no new low lately", 15), no("30-week average is flat", 25)]
    assert stages.conditions(stock()).cls == "ALL_MET" and stages.conditions(stock(contradicting=all_of[:2])).cls == "SOME"
    f = stages.conditions(stock(contradicting=all_of))
    assert f.cls == "MANY_UNMET" and f.values["unmet"] == "30-week average is flat and selling pressure easing (no new low lately)"
    assert stages.conditions(stock(supporting=[])) is None


@pytest.mark.parametrize("rs,change,wanted", [(5, 1, "ABOVE_RISING"), (5, -1, "ABOVE_FALLING"), (-5, 1, "BELOW_RISING"), (0, 0, "BELOW_FLAT")])
def test_strength_has_a_level_and_a_direction(rs, change, wanted):
    assert stages.strength(stock(rs=rs, rs_change=change)).cls == wanted and stages.strength(stock(rs=None)) is None


def test_a_stage_page_shows_a_stage_and_strength_that_disagree():
    signal = {"from": 2, "to": 3, "met": 1, "of": 5, "watch": False, "checks": [{"label": "Close under the average", "met": None}]}
    d = screens.stage(screens.StageIn(stock_id="NSE:ACME"), stock(rs=-5.0, detail={"signal": signal, "pending": 3}, provisional=True), {"confirm_weeks": 2.0, "signal_min_checks": 4.0}, {}, NOW)
    assert d["links"] and d["links"][0]["kind"] == "conflicts"
    texts = " ".join(f["text"] for f in d["findings"])
    assert "waits for 2 weeks in a row" in texts and "It starts watching at 4." in texts and any("week is still open" in x for x in d["limits"])


def test_list_mix_names_the_group_and_rows_with_no_class():
    assert list_mix(["Stage 2"] * 25, 100, CFG).cls == "ALL_SAME" and list_mix(["Stage 2"] * 25, 100, CFG).values["group"] == "Stage 2"
    f = list_mix(["weak"] * 13 + [None] * 12, 100, CFG)
    assert f.cls == "MOSTLY" and f.words == {"group": "weak"} and f.evidence[1].label == "not rated"
    assert list_mix(["a"] * 19, 100, CFG).cls == "TOO_FEW" and list_mix(["a", "b"] * 10, 100, CFG).cls == "MOSTLY" and list_mix([], 100, CFG).cls == "EMPTY"


def test_a_sector_filter_keeps_the_sector_rule_silent():
    shown, everyone = ["Steel"] * 5 + ["Banks"] * 15, ["Steel"] * 10 + ["Banks"] * 90
    assert [f.words["sector"] for f in list_sectors(shown, everyone, False, CFG, "the Nifty 500")] == ["Steel"] and list_sectors(shown, everyone, True, CFG) == []
    assert list_sectors(["Steel"] * 4 + ["Banks"] * 16, everyone, False, CFG) == []


LISTS = {"a": {"title": "Squeeze", "qualifying": 9}, "b": {"title": "Breakouts", "qualifying": 9}, "c": {"title": "Retest", "qualifying": 0}}


def test_the_fullest_lists():
    ranked, group = lists.fullest({**LISTS, "d": {"title": "Trend", "qualifying": 30}}, ["a", "b"], None)
    assert ranked.values == {"first": "Trend", "first_count": "30", "second": "Breakouts", "second_count": "9"} and group.values["first"] == "Breakouts"
    assert lists.fullest({"c": LISTS["c"]}, ["c"], None)[0].cls == "EMPTY" and len(lists.fullest(LISTS, ["b", "a"], None)) == 1  # the group's fullest is already named


def test_kinds_of_list_are_counted_as_the_top_list_counts_them():
    item = lambda s, rank, label="x": {"id": s, "rank": rank, "label": label}  # noqa: E731
    cats = {"squeeze": {"items": [item("A", 1), item("B", 47), item("C", 48), item("D", 2, "Bearish squeeze")]}, "consolidation": {"items": [item("A", 3)]}, "rs": {"items": [item("A", 2), item("B", None)]}}
    assert top.kinds(cats) == {"A": {"contraction", "strength"}, "B": {"contraction"}}
    f = lists.several(top.kinds(cats), 2)
    assert told(f) == "The app finds 1 stock high up on 2 or more different kinds of list." and lists.several({}, 3).cls == "NO_MANY"


def test_one_stock_on_the_lists():
    x = lambda rank, **kw: {"rank": rank, "label": "Fresh", "why": ["a reason"], "pending": [], "invalidation": [], **kw}  # noqa: E731
    made = lists.place({"a": x(5, pending=["a close above."], invalidation=["a close below 10", "the average falling", "a third"]), "b": x(2)}, LISTS, "a")
    assert [f.cls for f in made] == ["ON_SOME", "WAITING", "FAILS"] and made[0].values["first"] == "Breakouts" and made[2].values["fails"] == "a close below 10; or the average falling"
    assert [f.cls for f in lists.place({"a": x(5), "b": x(None)}, LISTS, "a")] == ["ON_ONE"] and lists.place({"b": x(None)}, LISTS, "a")[0].cls == "NOT_RANKED"


@pytest.mark.parametrize("state", ["below", "approaching", "developing", "confirmed", "retest", "failed"])
def test_a_level_of_past_highs(state):
    broke = {} if state in ("below", "approaching") else {"break_date": "2026-12-22", "broken_ago": 0, "closes_above": 1, "break_volume": 1.2}
    f = lists.level({"level": 99.0, "top": 100.0, "touches": 2, "state": state, "dist_pct": -4.0, "first_touch": "2026-05-01", "last_touch": "2026-11-02", **broke})
    assert f.cls == state.upper() and "100.00" in told(f) and "{" not in told(f)
    assert lists.level(None) is None


def test_rows_from_tradingview():
    text = lambda *a: told(lists.scan(*a, "india"))  # noqa: E731
    assert text(250, 100, 1) == "250 rows match 1 filter. The page shows the first 100." and text(3, 3, 0) == "3 rows match the market chosen, without a filter." and text(0, 0, 2) == "No row matches 2 filters."


def test_a_page_may_send_only_its_choices():
    for kind, extra in ((screens.LineIn, {"stock_id": "NSE:A", "timeframe": "1W", "pressure": 90}), (screens.StageIn, {"stock_id": "NSE:A", "stage": 2}), (screens.ShownIn, {"timeframe": "1D", "shown": [], "classes": []}),
                        (screens.LinesIn, {"total": 3}), (screens.StagesIn, {"total": 3}), (screens.OppIn, {"count": 1}), (screens.OppStockIn, {"symbol": "A", "opened": "a", "rank": 1})):
        with pytest.raises(ValidationError):
            kind(**extra)


def test_unknown_symbols_are_not_counted_and_a_whole_number_setting_stays_whole():
    rows = [SimpleNamespace(symbol=s, sector="Steel", cls="NEUTRAL", last="2026-12-22") for s in ("A", "B")]
    db = SimpleNamespace(execute=lambda q, p=None: SimpleNamespace(all=lambda: rows, scalar=lambda: "2026-12-22"))
    d = screens.scan_list(db, "rsi", screens.ShownIn(timeframe="1D", shown=["A", "A", "GONE"]), NOW)
    assert d["findings"][0]["values"] == {"shown": "1", "all": "2"} and d["filters"] == {"timeframe": "1D", "universe": "ALL", "shown": 1}
    assert screens.OppIn(settings={"top": 10, "min_rs": 1.5, "hidden_divergence": True}).settings["top"] == 10


def test_no_line_on_the_chart_is_said_and_not_counted_as_missing():
    d = screens.trendline(screens.LineIn(stock_id="NSE:ACME", timeframe="1W"), {"symbol": "ACME", "company_name": "Acme", "reading": None, "bars": [{"date": "2026-12-23", "close": 5.0}], "lifecycle": []}, None, None, SCAN, {}, NOW)
    assert d["findings"] == [] and "The falling line is not given: no line fits the weekly chart now." in d["limits"]


def test_an_index_list_is_compared_with_its_index():
    shown, app, index = [("weak", "Power")] * 5 + [("weak", "Banks")] * 15, ["Power"] * 5 + ["Banks"] * 195, ["Power"] * 5 + ["Banks"] * 15
    made = lambda **kw: [f["text"] for f in screens._listing("list.rsi", "RSI", [], {}, shown, app, False, "2026-12-24", False, [], {}, NOW, **kw)["findings"][1:]]  # noqa: E731
    assert made() == ["Power makes up 25.0% of this list, against 2.5% of all stocks."] and made(index=("the Nifty 50", index)) == []
