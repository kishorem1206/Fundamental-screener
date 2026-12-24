"""The rules behind the Explain button: every rule is complete, each class appears at its limit and not before it, and no sentence says more than the figures do."""
import dataclasses
import re
from datetime import datetime

import pytest

from app.insights import build, registry, render as say, settings
from app.insights.contract import Finding, Gap, Page, Reading, Source
from app.insights.rules import oi, shared

CFG = settings.defaults()
NOW = datetime.fromisoformat("2026-12-24T15:31:00+05:30")
STRIKES = [25_000.0 + 50 * i for i in range(21)]
USUAL = oi.Usual(100, (42, 51), (22, 84), "100 past days")


def change(ce=None, pe=None, base=1_000_000.0, **kw):
    """21 strikes with the same open interest each, and the changes given by place."""
    was = {s: [base] * 21 for s in ("CE", "PE")}
    now = {s: [base + (moved or {}).get(i, 0) for i in range(21)] for s, moved in (("CE", ce), ("PE", pe))}
    return oi.OiChange(**{"symbol": "NIFTY", "window": "since the previous close", "strikes": STRIKES, "was": was, "now": now, "every_strike": False, "expiries": ["2026-12-29"],
                          "spot": (25_500.0, 25_510.0), "volatility": 0.13, "sessions": 1.0, "vix": (13.0, 13.1)} | kw)


# The registry -------------------------------------------------------------------------------

def test_every_rule_is_complete():
    assert [p for r in registry.RULES.values() for p in registry.problems(r)] == []
    r = registry.RULES["OI_NET_CHANGE_001"]
    assert registry.problems(dataclasses.replace(r, limit="")) and registry.problems(dataclasses.replace(r, thresholds=(registry.Threshold("oi_little_pct", "guess", "because"),)))
    assert registry.problems(dataclasses.replace(r, thresholds=(registry.Threshold("not_there", "choice", "x"),)))
    assert registry.problems(dataclasses.replace(r, say={"ROSE": "It rose by 5 lakh shares."}))  # a typed figure would go wrong unnoticed


def test_defaults_are_inside_their_range_and_a_change_gives_another_version():
    assert all(low <= v <= high for v, low, high, _, _ in settings.DEFAULTS.values())
    assert settings.version(CFG) == "1.0" and settings.version(CFG | {"oi_far": 0.6}).startswith("1.0-")


def test_no_sentence_gives_advice_a_cause_or_a_side():
    said = " ".join(t for r in registry.RULES.values() for t in (*r.say.values(), r.means)).lower()
    for word in ("buy ", "sell ", "bullish", "bearish", "support", "resistance", "writing", "writer", "because of", "due to", "build-up", "unwinding", "expect"):
        assert word not in said, word


def test_figures_are_only_in_blanks():
    for r in registry.RULES.values():
        for text in (*r.say.values(), r.means):
            assert not re.search(r"\d", re.sub(r"\{[^{}]*\}", "", text)), (r.id, text)


# Figures in words ---------------------------------------------------------------------------

def test_how_figures_read():
    assert say.grouped(1234567.5) == "12,34,568" and say.grouped(-0.001, 2) == "0.00" and say.signed(-45) == "−45" and say.signed(0) == "0"
    assert say.shares(37_273_415) == "3.73 crore" and say.shares(9_995_000) == "1.00 crore" and say.shares(-7_662_720) == "76.6 lakh" and say.shares(45_500) == "45,500"
    assert say.pct(0.0001) == "under 0.1%" and say.pct(0) == "0.0%" and say.signed_pct(-0.0103, 2) == "−1.03%"
    assert say.moment("2026-12-24T15:29:00+05:30") == "24 Dec, 3:29 pm" and say.clock("2026-12-24T00:05:00+05:30") == "12:05 am" and say.moment("2026-12-23") == "23 Dec 2026"
    assert say.listed([]) == "" and say.listed(["a"]) == "a" and say.listed(["a", "b", "c"]) == "a, b and c"


# Shared rules -------------------------------------------------------------------------------

def test_how_old_the_figures_are():
    one = lambda behind=0, **kw: [f.cls for f in shared.freshness([Source("Counts", kw.get("as_of", "2026-12-23"), kw.get("provisional", False))], behind, CFG)]  # noqa: E731
    assert one() == ["FINAL"] and one(provisional=True) == ["PROVISIONAL"] and one(1) == ["FINAL"] and one(2) == ["STALE"] and one(as_of=None) == ["UNKNOWN"]
    two = shared.freshness([Source("Prices", "2026-12-23"), Source("Results", "2026-12-16")], 0, CFG)
    assert [f.cls for f in two] == ["MIXED_DATES", "FINAL"] and two[0].values["dates"] == "Prices 23 Dec and Results 16 Dec"


def test_what_is_missing():
    asked = [f"r{i}" for i in range(10)]
    gone = lambda n, missing=True: [Gap("", f"r{i}", "none stored", missing) for i in range(n)]  # noqa: E731
    assert shared.coverage(asked, [], CFG) is None and shared.coverage(asked, gone(9, False), CFG) is None
    assert shared.coverage(asked, gone(3), CFG).cls == "PARTIAL" and shared.coverage(asked, gone(4), CFG).cls == "THIN" and shared.coverage(asked, gone(10), CFG).cls == "THIN"


@pytest.mark.parametrize("end,sessions,cls", [(100, 1, "LITTLE_CHANGED"), (100.2, 1, "LITTLE_CHANGED"), (100.5, 1, "ROSE"), (98, 1, "FELL_LARGE"), (100.2, 15 / 375, "ROSE"), (98, 10, "FELL")])
def test_a_price_move_is_measured_against_the_usual_one_for_its_length(end, sessions, cls):
    assert shared.price_window(100, end, 0.13, sessions, "today", CFG).cls == cls  # 13% a year is 0.82% a day


def test_a_price_move_without_volatility_or_price():
    assert shared.price_window(100, 110, None, 1, "today", CFG).cls == "ROSE" and shared.price_window(100, 100, None, 1, "today", CFG).cls == "LITTLE_CHANGED"
    assert shared.price_window(None, 100, 0.1, 1, "today", CFG) is None and shared.price_window(100, None, 0.1, 1, "today", CFG) is None


def test_what_a_list_holds():
    mix = lambda *rows: shared.list_mix(list(rows), 500, CFG)  # noqa: E731
    assert mix().cls == "EMPTY" and mix(*["a"] * 19).cls == "TOO_FEW" and mix(*["a"] * 20).cls == "ALL_SAME" and mix(*["a"] * 19, "b").cls == "MOSTLY" and mix(*["a"] * 9, *["b"] * 6, *[None] * 5).cls == "MIXED"
    assert mix(*[None] * 12, *["a"] * 8).words == {"group": "not rated"}


def test_sectors_that_stand_out():
    everyone = ["Banks"] * 50 + ["Metals"] * 25 + ["Others"] * 425
    seen = lambda metals, others, by_sector=False: [f.words["sector"] for f in shared.list_sectors(["Metals"] * metals + ["Others"] * others, everyone, by_sector, CFG)]  # noqa: E731
    assert seen(5, 20) == ["Metals"] and seen(4, 20) == [] and seen(5, 14) == [] and seen(5, 20, True) == []


def test_only_declared_pairs_are_linked():
    made = lambda i, rule, cls, about="CE", window="w", grade="A": Finding(rule, cls, "totals", "high", grade, about=about, window=window, id=i)  # noqa: E731
    net, turn = made("F1", "OI_NET_CHANGE_001", "ROSE_USUAL"), made("F2", "OI_WINDOW_COMPARE_001", "REVERSED_FELL")
    assert shared.conflicts([net, turn]) == [{"kind": "conflicts", "of": ["F1", "F2"], "told_by": "F2"}]
    for other in (made("F2", "OI_WINDOW_COMPARE_001", "SAME_ROSE"), made("F2", "OI_WINDOW_COMPARE_001", "REVERSED_FELL", "PE"), made("F2", "OI_WINDOW_COMPARE_001", "REVERSED_FELL", grade="C")):
        assert shared.conflicts([net, other]) == []


def test_a_figure_that_failed_the_report_check_is_held_back():
    check = {"checks": [{"figure": "P/E", "status": "MISMATCH", "values": {"Screener": 20, "metrics": 25}}, {"figure": "ROCE %", "status": "OK"}, {"figure": "Market cap", "status": "MISMATCH"}]}
    held, found, limits = shared.report_gate(check, ["P/E", "ROCE %"])
    assert held == {"P/E"} and found[0].evidence[0].value == "Screener: 20, metrics: 25" and limits == []
    assert shared.report_gate({"checks": []}, ["P/E"]) == (set(), [], []) and shared.report_gate(None, ["P/E"])[2]


# Open interest ------------------------------------------------------------------------------

def test_the_net_change_and_its_limits():
    net = lambda total, **kw: oi.net_change(change(ce={0: total}, **kw), "CE", CFG).cls  # noqa: E731  # 2.1 crore open at the start
    assert net(207_900) == "LITTLE_CHANGED" and net(210_000) == "ROSE" and net(-210_000) == "FELL" and net(0) == "LITTLE_CHANGED"
    assert net(4_000_000, usual=USUAL) == "ROSE_SMALLER_THAN_USUAL" and net(6_000_000, usual=USUAL) == "ROSE_USUAL" and net(18_000_000, usual=USUAL) == "ROSE_LARGER_THAN_USUAL"
    assert net(5_000, base=0.0) == "NEW" and oi.net_change(change(base=0.0), "CE", CFG) is None


def test_which_side_changed_more():
    side = lambda ce, pe: (f := oi.side_balance(change({0: ce}, {0: pe}), CFG)) and f.cls  # noqa: E731
    assert side(3_000_000, 1_000_000) == "BOTH_ROSE_CE_FAR_MORE" and side(2_900_000, 1_000_000) == "BOTH_ROSE_CE_MORE" and side(1_000_000, 1_100_000) == "BOTH_ROSE_EVENLY"
    assert side(-900_000, -300_000) == "BOTH_FELL_CE_FAR_MORE" and side(900_000, -900_000) == "OPPOSITE_CE_ROSE" and side(-900_000, 900_000) == "OPPOSITE_PE_ROSE"
    assert side(0, 0) == "LITTLE_CHANGED" and side(900_000, 0) is None


def test_how_concentrated_additions_are():
    even = {i: 1000 for i in range(21)}
    top = lambda moved, **kw: oi.concentration(change(moved, **kw), "CE", CFG)  # noqa: E731
    assert top(even).cls == "NO_HISTORY" and top(even, usual=USUAL).cls == "SPREAD_OUT" and top({0: 9000, 1: 9000, 2: 9000, 3: 1000}, usual=USUAL).cls == "CONCENTRATED"
    assert "too" not in top(even).cls and top({0: 5, 1: 5, 2: 5}).reason.startswith("only a few") and "closed" in top({0: 10, 1: -20}).reason and top({0: -1}) is None
    few = change(even)
    few = dataclasses.replace(few, strikes=STRIKES[:9], was={s: v[:9] for s, v in few.was.items()}, now={s: v[:9] for s, v in few.now.items()})
    assert oi.concentration(few, "CE", CFG).reason == "too few strikes are shown"


def test_the_strikes_that_added_most():
    f = oi.top_additions(change({3: 100, 5: 100, 7: 9, 8: 9}), "CE", CFG)
    assert f.cls == "NAMED_2" and (f.values["k1"], f.values["k2"]) == ("25,150", "25,250")  # a tie keeps the lower strike first; under 10% is not named
    assert oi.top_additions(change({3: 1}), "CE", CFG).cls == "NAMED_1" and oi.top_additions(change({3: -1}), "CE", CFG) is None
    assert oi.top_additions(change({3: 100, 4: -500}), "CE", CFG).weight == "low"


def test_closed_positions():
    closed = lambda moved, **kw: oi.unwinding(change(moved, **kw), "CE", CFG)  # noqa: E731
    assert closed({0: -1_050_000, 1: 5_000_000}).cls == "NOTABLE_1" and closed({0: -1_040_000, 1: 5_000_000}) is None and closed({0: -10, 1: 10}) is None
    assert closed({0: -11, 1: 10}).weight == "high" and closed({0: -5_000_000}, ends_expiry=True) is None
    assert closed({19: -5_000_000, 20: -1}).words["where"] == ", above the price" and closed({0: -5_000_000, 20: -9}).words["where"] == ""


def test_a_short_window_against_the_day():
    day = lambda now_, short_start, chosen="long": oi.window_compare(dataclasses.replace(change({0: now_}), other=("in the last 15 minutes", {s: [short_start / 21] * 21 for s in ("CE", "PE")}), chosen=chosen), "CE", CFG)  # noqa: E731
    f = day(5_000_000, 28_000_000)
    assert f.cls == "REVERSED_FELL" and f.values == {"day_pct": "23.8%", "pct": "7.1%", "short": "in the last 15 minutes"}
    assert day(5_000_000, 24_000_000) is None and day(5_000_000, 26_000_000) is None and oi.window_compare(change({0: 9}), "CE", CFG) is None


def test_india_vix():
    vix = lambda a, b, **kw: (f := oi.vix_context(change(vix=(a, b), **kw), CFG)) and f.cls  # noqa: E731
    year = tuple(10 + i / 10 for i in range(100))
    assert vix(13, 13.24) == "LITTLE_CHANGED" and vix(13, 13.25) == "ROSE" and vix(13, 12.5, vix_year=year) == "FELL_USUAL" and vix(13, 19, vix_year=year) == "ROSE_HIGH" and vix(13, 11, vix_year=year[:59]) == "FELL"
    assert vix(None, 13) is None and vix(13, 14, symbol="BANKNIFTY") is None


def test_usual_sizes_need_enough_past_days():
    assert oi.usual_for("NIFTY", 5, CFG)[0].net == (22, 84) and "52 past days" in oi.usual_for("BANKNIFTY", 6, CFG)[1] and "not been measured" in oi.usual_for("TCS", 6, CFG)[1]


# The record ---------------------------------------------------------------------------------

def record(x, live=False):
    page = Page("fno.oi.change", "Open interest change", "NIFTY", x.window, ["NIFTY"], {}, "2026-12-23", live)
    return build.record(page, oi.read_change(x, CFG), [Source("Open interest counts", "2026-12-23")], CFG, NOW)


def test_a_record_is_complete_and_repeatable():
    x = change({3: 5_000_000, 4: 900_000}, {8: -2_000_000}, other=("in the last 15 minutes", {s: [1_400_000.0] * 21 for s in ("CE", "PE")}))
    r = record(x)
    ids = [f["id"] for f in r["findings"]]
    assert ids == [f"F{i}" for i in range(1, len(ids) + 1)] and sorted(i for s in r["sections"] for i in s["findings"]) == sorted(ids)
    assert not any("{" in f["text"] for f in r["findings"]) and not any("{" in t for t in r["limits"]) and r["scope"] == "public"
    turned = next(f for f in r["findings"] if f["class"] == "REVERSED_FELL")
    assert turned["part"] == "conflicts" and turned["against"] and record(x) == r


def test_the_fingerprint_follows_findings_and_not_figures():
    a, b, c = (record(change({3: moved}))["fingerprint"] for moved in (5_000_000, 5_100_000, -5_000_000))
    assert a == b != c


def test_a_running_count_lowers_every_grade():
    x = change({3: 5_000_000})
    pairs = [(a["grade"], b["grade"]) for a, b in zip(record(x)["findings"], record(x, live=True)["findings"])]
    assert pairs and set(pairs) <= {("A", "B"), ("B", "C"), ("C", "C")}


def test_missing_figures_are_said():
    r = record(change({3: 5_000_000}, spot=(None, None), vix=(None, None)))
    assert any("2 of" in t and "the price and India VIX" in t for t in r["limits"])
    assert not record(change({3: 5_000_000}, symbol="TCS", vix=(None, None)))["limits"][-1].startswith("1 of")  # India VIX is never missing for a stock


def test_nothing_at_all():
    r = build.record(Page("fno.oi.change", "t", "TCS", "w", [], {}, "2026-12-23"), Reading(), [Source("Counts", None)], CFG, NOW)
    assert r["findings"] == [] and r["sections"] == [] and r["limits"] == ["No date is stored for Counts."]
