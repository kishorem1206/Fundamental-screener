"""The rules of the other Open interest tabs, and the comparison with earlier days: each class at its limit and not before it."""
import re

import pytest

from app.insights import registry
from app.insights.contract import Finding, Gap, Past
from app.insights.rules import oi, oi_held, oi_time
from app.insights.rules.oi_held import Held, Option
from app.insights.rules.oi_time import FuturesDay, Strand
from tests.insights.test_rules import CFG, STRIKES, change

SIXTY = Past(tuple(i / 100 for i in range(60)), "60 past days")  # middle half: 0.1475 to 0.4425


def held(ce, pe, was_ce=None, was_pe=None, **kw):
    n = max(len(ce), len(pe))
    pad = lambda v: [*map(float, v), *[0.0] * (n - len(v))]  # noqa: E731
    return Held(**{"window": "w", "strikes": [100.0 + 10 * i for i in range(n)], "was": {"CE": pad(was_ce or ce), "PE": pad(was_pe or pe)}, "now": {"CE": pad(ce), "PE": pad(pe)}, "spot": 105.0, "expiries": 1} | kw)


def cls(made):
    return made and (made.cls if isinstance(made, Finding) else "GAP")


def test_a_past_needs_sixty_days_and_is_read_by_quarters():
    assert SIXTY.place(0.147) == -1 and SIXTY.place(0.148) == 0 and SIXTY.place(0.4425) == 0 and SIXTY.place(0.443) == 1
    assert oi_held.enough(SIXTY, CFG) and oi_held.enough(Past(SIXTY.values[:59], ""), CFG) is None and oi_held.enough(None, CFG) is None


# OI change ----------------------------------------------------------------------------------

def test_how_close_to_the_price_additions_are():
    even = {i: 1000 for i in range(21)}
    near = lambda moved, past=None, **kw: oi.proximity(change(moved, atm=STRIKES[10], near_past={"CE": past} if past else {}, **kw), "CE", CFG)  # noqa: E731
    assert near(even).cls == "NO_HISTORY" and near(even).values == {"near": "23.8%", "atm": "25,500"} and near(even, SIXTY).cls == "USUAL"
    assert near({i: 1000 for i in range(9, 13)}, SIXTY).cls == "NEAR_THE_PRICE" and near({i: 1000 for i in range(4)}, SIXTY).cls == "AWAY_FROM_THE_PRICE"
    assert near({0: 1, 1: 1, 2: 1}) is None and near({**even, 20: -90_000}) is None
    assert oi.proximity(change(even, atm=1.0), "CE", CFG) is None and oi.proximity(change(even), "CE", CFG) is None  # the strike at the money is not shown, or not known


def test_additions_above_and_below_the_price():
    where = lambda ce, pe, spot=25_510.0: oi.position(change(ce, pe, spot=(25_500.0, spot)), CFG)  # noqa: E731
    assert where({15: 75, 5: 25}, {5: 75, 15: 25}).cls == "USUAL_SHAPE" and where({15: 749, 5: 251}, {5: 1}).cls == "BOTH_SIDES"
    at_the_price = where({10: 50, 15: 50}, {10: 50, 5: 50}, STRIKES[10])
    assert at_the_price.values == {"share_above": "50.0%", "share_below": "50.0%"}
    assert where({15: 1}, {}) is None and where({15: 1}, {5: 1}, 30_000.0) is None


@pytest.mark.parametrize("price,balance,wanted", [
    ("ROSE", "BOTH_ROSE_CE_MORE", "PRICE_ROSE_CE_ADDED"), ("ROSE_LARGE", "BOTH_ROSE_PE_FAR_MORE", "PRICE_ROSE_PE_ADDED"), ("FELL", "BOTH_ROSE_CE_FAR_MORE", "PRICE_FELL_CE_ADDED"),
    ("FELL_LARGE", "BOTH_ROSE_PE_MORE", "PRICE_FELL_PE_ADDED"), ("ROSE", "BOTH_FELL_EVENLY", "PRICE_ROSE_OI_FELL"), ("FELL", "BOTH_FELL_CE_MORE", "PRICE_FELL_OI_FELL"),
    ("LITTLE_CHANGED", "BOTH_ROSE_CE_MORE", None), ("ROSE", "BOTH_ROSE_EVENLY", None), ("ROSE", "OPPOSITE_CE_ROSE", None), ("ROSE", "LITTLE_CHANGED", None)])
def test_the_price_beside_open_interest(price, balance, wanted):
    made = lambda rule, c: Finding(rule, c, "overview", "high", "A", {"pct": "1.0%"})  # noqa: E731
    assert cls(oi.price_context(made("SH_PRICE_WINDOW_001", price), made("OI_SIDE_BALANCE_001", balance))) == wanted
    assert oi.price_context(None, made("OI_SIDE_BALANCE_001", balance)) is None and oi.price_context(made("SH_PRICE_WINDOW_001", price), None) is None


# Open interest ------------------------------------------------------------------------------

def test_the_largest_strikes():
    top = lambda ce, pe: oi_held.largest_total(held(ce, pe), CFG)  # noqa: E731
    f = top([1, 2, 9], [9, 2, 1])
    assert f.cls == "BELOW_AND_ABOVE" and f.values == {"ce_strike": "120", "pe_strike": "100"} and "+14.3% from the price, 77.8% ahead of 110" in f.evidence[0].note
    assert top([1, 9], [1, 9]).cls == "SAME_STRIKE" and top([9, 1], [1, 9]).cls == "INVERTED" and top([0, 0], [1, 2]) is None
    assert top([5, 5], [5, 1]).values == {"strike": "100"}  # a tie keeps the lower strike, as the page does


def test_how_concentrated_all_open_interest_is():
    share = lambda n, past=None, **kw: oi_held.total_concentration(held([10] * n, [1] * n, past={"CE": past} if past else {}, **kw), "CE", CFG)  # noqa: E731
    assert cls(share(14)) == "GAP" and share(15).cls == "NO_HISTORY" and share(15).values == {"share": "20.0%"} and share(15, SIXTY).cls == "USUAL"
    assert share(30, SIXTY).cls == "SPREAD_OUT" and cls(share(15, expiries=2)) == "GAP" and oi_held.total_concentration(held([0], [1]), "CE", CFG) is None


def test_a_move_of_the_largest_strike_needs_a_lead():
    shift = lambda was, now: cls(oi_held.dominant_shift(held(now, [1], was_ce=was), "CE", CFG))  # noqa: E731
    assert shift([1000, 10], [950, 1000]) == "MOVED_UP" and shift([1000, 10], [951, 1000]) is None and shift([1, 9], [9, 1]) == "MOVED_DOWN"
    assert shift([9, 1], [9, 8]) is None and shift([9, 1], [9, 9]) is None and shift([0, 0], [1, 2]) is None


def test_the_put_call_ratio():
    level = lambda ce, pe, past=None: oi_held.pcr_level(ce, pe, past, "w", CFG)  # noqa: E731
    assert level(0, 5, SIXTY) is None and level(100, 30).cls == "NO_HISTORY" and [level(100, v, SIXTY).cls for v in (14, 30, 45)] == ["LOW", "USUAL", "HIGH"]
    moved = lambda was, now: cls(oi_held.pcr_change(was, now, "w", CFG))  # noqa: E731
    assert moved((100, 100), (200, 110)) == "FELL_CE_ROSE" and moved((100, 100), (99, 50)) == "FELL_PE_FELL" and moved((100, 100), (110, 200)) == "ROSE_PE_ROSE" and moved((100, 100), (50, 99)) == "ROSE_CE_FELL"
    assert moved((1000, 1000), (1000, 1019)) == "LITTLE_CHANGED" and moved((1000, 1000), (1000, 1020)) == "ROSE_PE_ROSE" and moved((0, 1), (1, 1)) is None


def test_one_option_is_read_only_when_price_and_count_moved_enough():
    read = lambda price, count, **kw: cls(oi_held.strike_pattern([Option("CE", 100, price, 100, count, 1000, **kw), Option("CE", 110, 200, 100, 1001, 1000)], "CE", "w", CFG))  # noqa: E731
    assert read(101, 1030) == "OI_UP_PRICE_UP" and read(99, 1030) == "OI_UP_PRICE_DOWN" and read(101, 970) == "OI_DOWN_PRICE_UP" and read(99, 970) == "OI_DOWN_PRICE_DOWN"
    assert read(100.9, 1030) is None and read(101, 1029) is None and read(120, 2000, old=True) is None and read(None, 2000) is None  # the largest change is the one read, or none
    assert oi_held.strike_pattern([Option("CE", 100, 5, 4, 50, 0)], "CE", "w", CFG) is None


# Over time ----------------------------------------------------------------------------------

def test_chosen_lines():
    lines = lambda *last: oi_time.strike_lines([Strand(f"n{i}", 100, v, "2026-12-01", "2026-12-23") for i, v in enumerate(last)], "w", CFG)  # noqa: E731
    f = lines(105, 100, 95)
    assert f.cls == "BOTH_WAYS" and f.values == {"grew": "n0", "up": "5", "up_by": "5.0%", "shrank": "n2", "down": "5", "down_by": "5.0%"}
    assert lines(104.9, 95.1).cls == "LITTLE_CHANGED" and lines(105, 96).cls == "GREW_MOST" and lines(104, 95).cls == "SHRANK_MOST" and lines() is None
    assert [lines(v).cls for v in (105, 95, 101)] == ["ONE_ROSE", "ONE_FELL", "ONE_LITTLE"]


def test_a_line_that_began_almost_empty_gets_no_percentage():
    big, tiny = Strand("big", 1_000_000, 3_000_000, "2026-12-01", "2026-12-23"), Strand("tiny", 65, 1_000_000, "2026-12-01", "2026-12-23")
    f = oi_time.strike_lines([tiny, big], "w", CFG)
    assert f.values["grew"] == "big" and f.values["up_by"] == "200.0%"  # by shares, as the chart shows
    assert oi_time.strike_lines([tiny], "w", CFG).values["by"] == "from almost nothing"


def test_a_name_the_user_typed_never_becomes_a_word():
    """`words` go into a wording request as they are; `values` go in as blanks."""
    f = oi_time.strike_lines([Strand("“my group”", 100, 200, "2026-12-01", "2026-12-23")], "w", CFG)
    assert f.words == {} and f.values["name"] == "“my group”"


def test_totals_are_compared_with_days_as_far_from_expiry():
    over = lambda total, past=SIXTY, days=5: oi_time.over_time("CE", total, past, days, "w", CFG)  # noqa: E731
    assert [over(v).cls for v in (0.1, 0.3, 0.5)] == ["LOWER_THAN_USUAL", "USUAL", "HIGHER_THAN_USUAL"] and over(0.3, None).cls == "NO_HISTORY" and over(0) is None and over(None) is None
    assert [over(0.3, days=d).values["when"] for d in (0, 1, 5)] == ["on expiry day", "one day before expiry", "5 days before expiry"]


def test_futures_beside_the_price():
    read = lambda price, count, near=False: oi_time.futures_action(FuturesDay("2026-12-23", price, count, near), ["2026-12-29"], "w", CFG)  # noqa: E731
    assert [read(p, o).cls for p, o in ((0.01, 0.03), (0.01, -0.03), (-0.01, 0.03), (-0.01, -0.03))] == ["LONG_BUILD_UP", "SHORT_COVERING", "SHORT_BUILD_UP", "LONG_UNWINDING"]
    assert read(0.0099, 0.05).cls == read(0.05, 0.029).cls == "TOO_SMALL" and read(0.02, 0.05).grade == "B" and read(0.02, 0.05, True).grade == "C"
    assert oi_time.futures_action(None, [], "w", CFG) is None


def test_futures_over_many_days():
    up, down, small = (FuturesDay("2026-12-01", p, o) for p, o in ((0.02, 0.05), (-0.02, 0.05), (0.001, 0.05)))
    count = lambda *days: oi_time.futures_over_time(list(days), "w", CFG)  # noqa: E731
    assert isinstance(count(*[up] * 19), Gap) and count(*[up] * 20).cls == "MOSTLY_LONG_BUILD_UP" and count() is None
    assert count(*[small] * 20).cls == "NONE_READABLE" and count(*[small] * 20, *[up] * 4).cls == "FEW_READABLE"
    assert count(*[small] * 20, *[up] * 3, *[down] * 3).cls == "MIXED"  # half each is not mostly
    assert count(*[small] * 20, *[up] * 4, *[down] * 2).values == {"days": "26", "readable": "6", "count": "4"}


def test_every_page_has_a_section_for_each_of_its_rules():
    pages = {p for r in registry.RULES.values() for p in r.pages if p.startswith("fno.")}
    assert pages == set(registry.SECTIONS)
    said = " ".join(t for r in registry.RULES.values() for t in (*r.say.values(), r.means, r.limit)).lower()
    assert not re.search(r"\b(writing|writers?|support|resistance)\b", said)
