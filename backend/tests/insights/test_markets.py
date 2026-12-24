"""The Markets pages: usual is measured against the list's own past, an open session has no delivery, an old series gives no reading, the
list's limits are the page's own, no share is named, and which companies a person holds never leaves the page."""
import re
from datetime import date, datetime

import pytest
from pydantic import ValidationError

from app.insights import registry_markets, settings
from app.insights import render as say
from app.insights.contract import Reading
from app.insights.registry import RULES, SECTIONS, problems
from app.insights.rules import markets as m
from app.markets import explain
from app.markets.daily import lists, session
from app.markets.macro import overview as macro
from app.markets.macro import results
from app.markets.structure import rs, structure
from app.markets.structure import settings as method
from app.technical.bollinger.sessions import IST

CFG, NOW = settings.defaults(), datetime(2026, 12, 24, 18, 0, tzinfo=IST)
LIVE = {k: float(v[0]) for k, v in method.EDITABLE.items()}
PAST = [30 + i % 41 for i in range(82)]  # quarters at 40 and 60
told = lambda x: say.fill(RULES[x.rule].say[x.cls], x, {"instrument": "", "window": ""})  # noqa: E731
classes = lambda r: [x.cls for x in r.findings]  # noqa: E731


def run(rule, *a, **k) -> Reading:
    r = Reading()
    rule(r, *a, **k)
    assert not [t for t in map(told, r.findings) if re.search(r"\{|\bnan\b", t)]
    return r


def test_the_rules_are_complete_and_their_pages_have_sections():
    assert not [p for r in registry_markets.RULES for p in problems(r)]
    assert {p for r in registry_markets.RULES for p in r.pages} == set(registry_markets.SECTIONS) <= set(SECTIONS)


# ── The day ──

@pytest.mark.parametrize("up, cls", [(39, "FEW_ROSE"), (40, "USUAL"), (60, "USUAL"), (61, "MANY_ROSE")])
def test_a_day_is_placed_among_the_lists_own_past(up, cls):
    assert classes(run(m.advance, up, 100 - up, 0, PAST, None, CFG)) == [cls]


def test_a_short_past_gives_no_word_for_usual():
    assert classes(run(m.advance, 10, 90, 0, PAST[:59], None, CFG)) == ["NO_HISTORY"]
    assert classes(run(m.advance, 10, 90, 0, PAST[:60], None, CFG)) == ["FEW_ROSE"]
    empty = run(m.advance, 0, 0, 0, [], None, CFG)
    assert not empty.findings and empty.gaps[0].missing


def test_an_index_that_went_the_other_way_is_said():
    assert classes(run(m.advance, 45, 55, 0, PAST, m.Move("Nifty 500", 0.4), CFG)) == ["USUAL", "INDEX_UP"]
    assert classes(run(m.advance, 55, 45, 0, PAST, m.Move("Nifty 500", -0.4), CFG)) == ["USUAL", "INDEX_DOWN"]
    assert classes(run(m.advance, 45, 55, 0, PAST, m.Move("Nifty 500", 0.004), CFG)) == ["USUAL"]  # reads 0.00%
    assert classes(run(m.advance, 50, 50, 0, PAST, m.Move("Nifty 500", 0.4), CFG)) == ["USUAL"]


def test_large_companies_against_the_rest():
    past = [(i % 41 - 20) / 100 for i in range(82)]  # quarters near −0.1 and +0.1
    assert classes(run(m.size_gap, 0.5, 0.2, past, CFG)) == ["LARGE_AHEAD"]
    assert classes(run(m.size_gap, -0.5, 0.2, past, CFG)) == ["REST_AHEAD"]
    assert classes(run(m.size_gap, 0.25, 0.2, past, CFG)) == ["TOGETHER"]
    assert classes(run(m.size_gap, 0.25, 0.2, past[:10], CFG)) == ["NO_HISTORY"]
    assert classes(run(m.size_gap, 0.25, 0.2, [0.1 + i / 1000 for i in range(100)], CFG)) == ["TOGETHER"]  # in the lowest quarter, yet still ahead
    assert run(m.size_gap, None, 0.2, past, CFG).gaps


def test_averages_need_a_whole_day_and_a_past():
    now, before = ({"above_20": 30.0, "above_50": 35.0, "above_200": x} for x in (40.0, 34.0))
    past = [float(i % 9) for i in range(100)]  # the upper quarter starts at 6
    assert classes(run(m.averages, now, before, past, 1.0, CFG)) == ["LITTLE_CHANGED"]
    assert classes(run(m.averages, now | {"above_200": 40.1}, before, past, 1.0, CFG)) == ["BROADENING"]
    assert classes(run(m.averages, now | {"above_200": 27.9}, before, past, 1.0, CFG)) == ["NARROWING"]
    assert classes(run(m.averages, now, None, past, None, CFG)) == ["NO_HISTORY"]
    part = run(m.averages, now, before, past, 1.0, CFG, partial="it covers only part of the shares of that day")
    assert not part.findings and part.gaps[0].missing


def test_highs_lows_and_sectors():
    assert [classes(run(m.highs_lows, *x)) for x in ((3, 1), (1, 3), (2, 2), (0, 0))] == [["MORE_HIGHS"], ["MORE_LOWS"], ["EVEN"], ["NONE"]]
    moves = [("Power", "Nifty Energy", 1.0, True), ("Oil", "Nifty Energy", 1.0, False), ("IT", "Nifty IT", -0.5, False)]
    r = run(m.sectors, moves, 2)
    assert told(r.findings[0]) == "Power and Oil did best at +1.00% and IT worst at −0.50%. 2 of 3 sectors rose." and r.gaps[0].reason.startswith("2 sectors have") and not r.gaps[0].missing
    assert classes(run(m.sectors, [("A", "a", -1.0, False), ("B", "b", -2.0, False)], 0)) == ["NONE_ROSE"]
    assert run(m.sectors, moves[:2], 0).gaps  # one index only


# ── The lists ──

def _row(**k):
    return {"stock_id": "NSE:A", "symbol": "A", "name": "A Ltd", "etf": False, "change_pct": 1.0, "close": 100.0, "sector": "Power", "mcap_class": "Large Cap", "avg_turnover20_cr": 5.0, "universes": [], "watch": False} | k


def test_the_limits_of_the_lists_at_their_edges():
    passes = lambda part, name, r, **c: bool(lists.rows_of(lists.find(part, name, lists.Chosen(**c)), [r]))  # noqa: E731
    assert not passes("unusual", None, _row(rvol=2.0)) and passes("unusual", None, _row(rvol=2.01)) and passes("unusual", None, _row(rvol=0.1), rvol=0) and not passes("unusual", None, _row(rvol=None), rvol=0)
    assert passes("unusual", None, _row(rvol=3.0, vol_trend=1.0, change_pct=-1.0), pv="down-up") and not passes("unusual", None, _row(rvol=3.0, vol_trend=1.0, change_pct=-1.0), pv="up-up")
    assert passes("expansion", None, _row(rvol=1.5, clv=0.5, change_pct=3.0), rvol=1.5) and not passes("expansion", None, _row(rvol=1.0, clv=0.5, change_pct=3.0), rvol=0)
    assert passes("expansion", None, _row(wk_change=3.0, wk_rvol=2.0, wk_clv=0.9, change_pct=-2.0), rvol=1.5, frame="1W")
    assert passes("closing", "vs", _row(rvol=1.5, clv=0.6)) and not passes("closing", "vs", _row(rvol=1.49, clv=0.6))
    assert not passes("delivery", "pct", _row(deliv_trend_pp=6.0, etf=True)) and passes("delivery", "pct", _row(deliv_trend_pp=5.0))
    assert passes("accumulation", "score", _row(acc_score=60.0)) and not passes("accumulation", "score", _row(acc_score=None), score=0)
    assert passes("movers", "value-up", _row(turnover_cr=6.0)) and not passes("movers", "value-down", _row(turnover_cr=6.0))
    assert lists.find("movers", "gainers", lists.Chosen()) is None and lists.find("sectors", None, lists.Chosen()) is None


def test_the_seven_checks():
    assert lists.checks(_row(), None) == [None] * 7
    full = _row(rs20=1.0, acc_score=60.0, range20_pct=12.0, from_high20_pct=-5.0)
    reading = {"quality": 70.0, "sector_quadrant": "IMPROVING", "tl_d_status": "DEVELOPING", "tl_d_distance": 3.0, "stage": 1, "stage_near_breakout": True}
    assert lists.checks(full, reading) == [True] * 7
    assert lists.checks(full | {"acc_score": None, "consolidating": False, "from_high20_pct": 0.1}, reading | {"quality": 69.9, "tl_d_distance": -0.1, "stage": 2, "sub_stage": "Late Stage 2"}) == [False, True, True, False, False, False, False]
    assert set(lists.checked([full, _row(stock_id=None), _row(stock_id="NSE:E", etf=True)], {})) == {"NSE:A"}


def test_the_shortlist_counts_and_names_the_check_met_least():
    met = [[True] * 4 + [False] * 3, [True] * 7, [None] * 7]
    r = run(m.shortlist, met, [c[0] for c in lists.CHECKS.values()], 4, [])
    assert told(r.findings[0]) == "2 of the 3 shares after filters meet at least 4 of the seven checks. The one met least often is “Tightening near resistance”."
    assert run(m.shortlist, met, [c[0] for c in lists.CHECKS.values()], 4, [6]).findings[0].values["count"] == "1"
    assert classes(run(m.shortlist, met[2:], ["x"] * 7, 4, [])) == ["NONE"] and run(m.shortlist, [], [], 4, []).gaps


def test_what_the_list_holds():
    assert classes(run(m.passing, "L", "limits", [1.0, -1.0], 5)) == ["SOME"]
    assert classes(run(m.passing, "L", "limits", [1.0, 2.0], 5)) == ["ALL_ROSE"] and classes(run(m.passing, "L", "limits", [-1.0], 5)) == ["ALL_FELL"]
    assert classes(run(m.passing, "L", "limits", [], 5)) == ["NONE"]


def _session(rows, **k):
    return {"session": "2026-12-23", "rows": rows, "indices": {"Nifty 50": {"available": True, "change_pct": 0.1}, "Nifty 500": {"available": True, "change_pct": 0.2}}, "breadth": {}, "sector_indices": {}} | k


def test_an_open_session_has_no_delivery_and_says_the_volume_is_part_of_a_day(db, monkeypatch):
    rows = [_row(rvol=3.0, deliv_trend_pp=9.0), _row(symbol="B", stock_id="NSE:B", rvol=1.0, change_pct=-1.0)]
    live = _session(rows, session="2026-12-24", provisional=True, market_open=True, live_as_of="2026-12-24T11:30:00+05:30")
    monkeypatch.setattr(session, "get", lambda *_: live)
    monkeypatch.setattr(session, "sessions", lambda _: [date(2026, 12, 23)])
    got = explain.daily(db, explain.DailyIn(part="delivery"), NOW)
    assert not [f for f in got["findings"] if f["part"] == "list"] and [g for g in got["not_said"] if g["part"] == "delivery"] and got["live"]
    got = explain.daily(db, explain.DailyIn(part="unusual"), NOW)
    assert [f["class"] for f in got["findings"] if f["part"] == "list"] == ["ALL_ROSE"] and any("only part of a day" in x for x in got["limits"])
    monkeypatch.setattr(session, "get", lambda *_: _session(rows))
    assert [f for f in explain.daily(db, explain.DailyIn(part="delivery", list={"id": "pct"}), NOW)["findings"] if f["part"] == "list"]


def test_filters_are_the_pages_own():
    rows = [_row(), _row(symbol="B", sector="Oil"), _row(symbol="C", avg_turnover20_cr=0.5), _row(symbol="D", etf=True), _row(symbol="E", close=5.0)]
    names = lambda **k: "".join(x["symbol"] for x in explain._filtered(explain.DailyIn(**k), rows))  # noqa: E731
    assert names() == "ABE" and names(min_turnover=0) == "ABCE" and names(etfs=True) == "ABDE" and names(sector="Oil") == "B" and names(min_price=50, max_price=100) == "AB" and names(q=" b ") == "B" and names(mcap="Small Cap") == ""
    for wrong in ({"part": "nothing"}, {"rows": rows}, {"on": "24-12-2026"}, {"list": {"count": 5}}):
        with pytest.raises(ValidationError):
            explain.DailyIn(**wrong)


# ── Structure ──

def _index(label, quadrant, rank, state="Uptrend", weakening=None):
    return {"label": label, "quadrant": quadrant, "rank": rank, "price_state": state, "weakening": weakening, "rs_ratio": 101.0, "rs_momentum": 100.0}


def test_every_condition_says_which_rule_gave_it():
    breadth = {"above_fast": 30.0, "highs": 10, "lows": 5}
    said = {label: structure.decided_by(label, breadth, LIVE) for label in (structure.STRONG_BULLISH, structure.BULLISH, structure.MARKET_WEAKENING, structure.BEARISH, structure.MARKET_CONSOLIDATION)}
    assert all(said.values()) and len(set(said.values())) == 5 and "new lows" not in said[structure.MARKET_WEAKENING]
    both = structure.decided_by(structure.MARKET_WEAKENING, breadth | {"lows": 11}, LIVE)
    assert "under 40% of stocks" in both and "new lows outnumber new highs over 10 days" in both
    assert "under" not in structure.decided_by(structure.MARKET_WEAKENING, {"above_fast": 40.0, "highs": 1, "lows": 2}, LIVE)
    assert structure.decided_by(structure.MARKET_WEAKENING, {"above_fast": 40.0, "highs": 2, "lows": 2}, LIVE) == ""
    assert classes(run(m.condition, "Weakening", "2026-12-14", both, ["a", "b"])) == ["NAMED"] and classes(run(m.condition, "Weakening", None, "", [])) == ["NAMED_ONLY"]


def test_an_index_ahead_with_a_falling_price_is_not_called_close_to_the_benchmark():
    label, why = structure.opportunity(rs.LEADING, structure.DOWNTREND, 103, True, LIVE)
    assert label == structure.CONSOLIDATING and why == "Ahead of the benchmark, but its own price is in downtrend."
    assert "Slightly behind" in structure.opportunity(rs.LAGGING, structure.UPTREND, 99, False, LIVE)[1]


def test_rotation_counts_and_the_index_that_falls():
    rows = [_index("Pharma", "LEADING", 1, "Downtrend"), _index("Bank", "WEAKENING", 2, weakening="NEW"), _index("IT", "LAGGING", 3), _index("Auto", "IMPROVING", 4), _index("Nifty 50", "BENCHMARK", None)]
    r = run(m.rotation, rows, "sectors and themes", "Nifty 50", "1W", 10)
    assert classes(r) == ["COUNTS", "TOP", "NEW_WEAKENING", "AHEAD_FALLING"]
    assert told(r.findings[0]) == "Against the Nifty 50, 1 of 4 sectors and themes are leading, 1 improving, 1 weakening and 1 lagging." and "10 weeks" in told(r.findings[2]) and r.findings[3].part == "conflicts"
    assert classes(run(m.one_index, rows[0], "2026-12-01", 4, "Nifty 50")) == ["ONE", "ONE_FALLING"] and not run(m.one_index, rows[4], None, 4, "Nifty 50").findings


@pytest.mark.parametrize("n, ahead, cls", [(9, 9, "FEW_MEMBERS"), (10, 6, "BROAD"), (10, 4, "MIXED"), (10, 3, "NARROW")])
def test_how_many_members_go_with_the_index(n, ahead, cls):
    r = run(m.members, "Nifty IT", [1.0] * ahead + [-1.0] * (n - ahead) + [None])
    assert classes(r) == [cls] and r.findings[0].values["members"] == str(n)


def test_runs_in_a_quadrant_and_the_week_that_is_not_over(monkeypatch):
    x = lambda q, d: {"quadrant": q, "median_bars": d, "spells": 10, "reversed_in_5": 70.0}  # noqa: E731
    assert classes(run(m.spells, [x("LEADING", 3.0), x("LAGGING", 2.5)])) == ["SHORT"] and classes(run(m.spells, [x("LEADING", 9.0), x("LAGGING", 2.0)])) == ["VARIED"]
    monkeypatch.setattr(explain, "closed_days", lambda: {"2026-12-25"})
    assert explain._unfinished("2026-12-23", "1W") and not explain._unfinished("2026-12-24", "1W") and explain._unfinished("2026-12-24", "1M")


# ── Macro and results ──

def _series(**k):
    return {i: m.Series(i, v, "2026-12-01", i in k.get("old", ())) for i, v in (("repo", 6.0), ("cpi_inflation", 6.17), ("gsec_10y", 7.23), ("us_10y", 5.01))}


def test_rates_are_differences_and_an_old_series_gives_none():
    r = run(m.rates, _series())
    assert classes(r) == ["REPO_BELOW", "BOND_ABOVE", "US_ABOVE"] and r.findings[0].values["gap"] == "0.17"
    r = run(m.rates, _series(old=("cpi_inflation",)))
    assert classes(r) == ["BOND_ABOVE", "US_ABOVE"] and "too old" in r.gaps[0].reason
    same = _series() | {"cpi_inflation": m.Series("CPI", 6.001, "2026-12-01", False)}
    assert classes(run(m.rates, same))[0] == "REPO_SAME"


def test_foreign_money_needs_five_days_and_counts_the_run():
    days = [(f"2026-12-{i:02d}", v) for i, v in enumerate([-100.0, 10, 20, 30, 40, 50], 1)]
    r = run(m.flows, "shares", days, False, [], CFG)
    assert classes(r) == ["NET_IN", "RUN_IN"] and r.findings[0].values["amount"] == "₹50 crore" and r.findings[1].values["run"] == "5"
    assert classes(run(m.flows, "bonds", [(d, -v) for d, v in days], False, [], CFG)) == ["NET_OUT", "RUN_OUT"]
    assert run(m.flows, "shares", days[:4], False, [], CFG).gaps and run(m.flows, "shares", days, True, [], CFG).gaps[0].reason == "the last stored day is too old"
    assert classes(run(m.rupee, [("2026-11-30", 80.0), ("2026-12-01", 90.0), ("2026-12-06", 91.0)], "2026-12-01", False)) == ["RUPEE_WEAKER"] and not run(m.rupee, [("2026-12-01", 90.0), ("2026-12-06", 90.001)], "2026-12-01", False).findings


def _due(**k):
    return {"symbol": "SECRETCO", "company_name": "Secret Co", "held": True, "group": "held", "status": "DONE", "actual_eps": 5.0, "eps_estimate": 4.0, "eps_surprise_pct": 25.0} | k


def test_results_count_only_comparable_estimates():
    day = lambda stocks, on="2026-12-19": run(m.results, on, stocks, "2026-12-24")  # noqa: E731
    r = day([_due(), _due(eps_surprise_pct=None), _due(eps_surprise_pct=-3.0), _due(status="PENDING", actual_eps=None, eps_surprise_pct=None)])
    assert told(r.findings[0]) == "Results of 19 Dec 2026: 3 of 4 are in. Of 2 with a comparable estimate, 1 had earnings a share above it."
    assert classes(day([_due(eps_surprise_pct=None)])) == ["REPORTED_ONLY"] and classes(day([_due(status="PENDING", actual_eps=None)])) == ["WAITING"]
    assert told(day([_due()], "2027-01-22").findings[0]) == "1 company is to report on 22 Jan 2027." and not day([]).gaps[0].missing


def test_what_a_person_holds_is_never_in_the_record(db, monkeypatch):
    asked = []
    monkeypatch.setattr(results, "day", lambda db, on, held=(): asked.append(held) or [_due()])
    monkeypatch.setattr(macro, "overview", lambda _: {"groups": [{"series": [{"id": "repo", "label": "Repo", "value": 6.0, "date": "2026-12-21", "stale": False}]}], "sector_flows": []})
    got = explain.macro_page(db, explain.MacroIn(on="2026-12-19"), NOW)
    assert asked == [()] and got["scope"] == "public" and not re.search(r"SECRETCO|Secret Co|\bheld\b", str({k: v for k, v in got.items() if k != "findings"} | {"f": [(f["text"], f["evidence"], f["values"], f["words"]) for f in got["findings"]]}))


def test_no_stored_readings_is_an_answer_and_not_an_error(db, monkeypatch):
    monkeypatch.setattr(session, "get", lambda *_: {"session": None, "rows": [], "reason": "No file yet"})
    with pytest.raises(LookupError, match="No file yet"):
        explain.daily(db, explain.DailyIn(), NOW)
    with pytest.raises(LookupError):
        explain.index(db, explain.IndexIn(name="Not an index"), NOW)
