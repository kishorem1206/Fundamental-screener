"""The Portfolio pages: private and fixed text, gaps lower what comes from trades, booked and open are never added, one person never reads another's
figures, and nothing leaves the computer."""
import re
import socket
from datetime import date, datetime

import pytest
from pydantic import ValidationError

from app.insights import registry_portfolio, settings
from app.insights import render as say
from app.insights.contract import Reading
from app.insights.registry import RULES, SECTIONS, problems
from app.insights.rules import portfolio as p
from app.portfolio import analysis, explain, global_assets, importers
from app.portfolio import trade_engine as te
from app.technical.bollinger.sessions import IST
from tests.portfolio.test_portfolio import ZERODHA_CSV, person

CFG, NOW = settings.defaults(), datetime(2026, 12, 24, 18, 0, tzinfo=IST)
MINE = {"max_stock_pct": 10.0, "max_sector_pct": 25.0, "max_correlation": 0.8, "drawdown_tolerance_pct": 25.0}
told = lambda x: say.fill(RULES[x.rule].say[x.cls], x, {"instrument": "", "window": ""})  # noqa: E731
classes = lambda r: [x.cls for x in r.findings]  # noqa: E731


def run(rule, *a, **k) -> Reading:
    r = Reading()
    rule(r, *a, **k)
    assert not [t for t in map(told, r.findings) if re.search(r"\{|\bNone\b(?! of)|\bnan\b", t)]
    return r


def held(symbol: str, value: float, cost: float = 100, priced: bool = True) -> dict:
    return {"symbol": symbol, "current_value": value, "invested_value": cost, "total_pnl": value - cost, "priced": priced}


def test_every_rule_is_complete_private_and_gives_no_advice():
    assert [x for r in registry_portfolio.RULES for x in problems(r)] == []
    assert all(r.private for r in registry_portfolio.RULES)
    for r in registry_portfolio.RULES:
        for text in r.say.values():
            assert not [w for w in ("buy ", "sell ", "reduce", "replace", "avoid", "alpha", "bullish", "bearish", "support", "resistance", "expect", "because of", "due to", "your ") if w in text.lower()], (r.id, text)
            assert not re.search(r"\d", re.sub(r"\{\w+\}", "", text)), (r.id, text)


def test_every_page_has_a_reader_a_title_and_sections():
    named = {s[3:] for s in SECTIONS if s.startswith("pf.")}
    assert named == set(explain.TITLES) == set(explain.READ) | {"tax", "projections"}


# ── The trade record ──────────────────────────────────────────────────────────

NO_GAP = {"count": 0, "days": [], "first": None, "last": None}


def test_a_gap_lowers_what_comes_from_trades_and_nothing_else():
    def both(missing, exceptions=()):
        r = Reading()
        p.booked(r, 500, 3, "since the first trade")
        p.open_result(r, -20, 100, "2026-12-23")
        p.record(r, missing, list(exceptions), 0)
        return r
    whole, one = both(NO_GAP), both({"count": 1, "first": "2026-12-22", "last": "2026-12-22"})
    assert [x.grade for x in whole.findings] == ["A", "A", "A"] and classes(whole)[-1] == "COMPLETE"
    assert [x.grade for x in one.findings] == ["B", "A", "A"]
    assert told(one.findings[-1]).startswith("Still open: 1 trading day not read")
    uncosted = both(NO_GAP, [{"kind": "PENDING_COST", "symbol": "ABC"}, {"kind": "UNMATCHED_SELL", "symbol": "X"}, {"kind": "UNMATCHED_SELL", "symbol": "Y"}])
    assert "2 stocks sold without a recorded purchase and 1 opening lot without a cost" in told(uncosted.findings[-1])


def test_price_jumps():
    assert classes(run(p.jumps, [])) == ["NO_JUMPS"]
    r = run(p.jumps, [{"type": "stock_split", "symbol": "C", "description": "Large price change for C: ₹1,000 to ₹90 (-91.0%), with none"}, {"type": "negative_inventory", "symbol": "D", "description": ""}])
    assert told(r.findings[0]).startswith("1 large price jump between")


# ── What is held ──────────────────────────────────────────────────────────────

def test_one_stock_in_two_accounts_is_one_holding():
    r = run(p.concentration, [held("AAA", 60), held("AAA", 60), *[held(f"S{i}", 88) for i in range(10)]], MINE)
    assert classes(r) == ["ABOVE_LIMIT", "TOP"] and told(r.findings[0]).startswith("AAA is the largest holding at 12.0%")
    assert classes(run(p.concentration, [held(f"S{i}", 10) for i in range(10)], MINE)) == ["WITHIN_LIMIT"]  # exactly at the limit


def test_a_holding_without_a_price_is_left_out_of_weights_and_counted_apart():
    rows = [held("A", 50), held("B", 50), held("C", 900, priced=False)]
    assert run(p.concentration, rows, MINE).findings[0].values["weight"] == "50.0%"
    r = run(p.breadth, [held("A", 150), held("B", 100), held("C", 100, priced=False)])
    assert told(r.findings[0]) == "1 of 2 holdings with a price are above their cost."
    assert {"At cost": "1", "Without a price": "1"}.items() <= {x.label: x.value for x in r.findings[0].evidence}.items()
    assert run(p.concentration, [rows[2]], MINE).gaps and not run(p.concentration, [], MINE).asked


def test_one_stock_chosen_on_the_page():
    rows = [held("A", 50), held("B", 50)]
    assert told(run(p.concentration, rows, MINE, "A").findings[0]) == "A is 50.0% of the shares held."
    assert classes(run(p.concentration, rows, MINE, "Z")) == ["NOT_HELD"]


def test_sectors_leave_funds_out_and_name_what_has_no_sector():
    r = run(p.sectors, [("ETF", 40), ("Banks", 26), ("Metals", 4), ("Others", 30)], MINE, "the shares held")
    assert classes(r) == ["ABOVE_LIMIT", "UNCLASSIFIED_LARGE"] and r.findings[0].words["sector"] == "Banks"
    assert classes(run(p.sectors, [("Equity funds (diversified)", 75), ("Banks", 25)], MINE, "equity")) == ["WITHIN_LIMIT"]


def test_gains_and_losses_are_taken_apart():
    six = [(f"G{i}", 10.0) for i in range(6)]
    assert not run(p.contribution, six).findings  # three of six are half anyway
    r = run(p.contribution, [("BIG", 100.0), *six, *[(f"L{i}", -22.9) for i in range(7)]])  # net close to zero
    assert classes(r) == ["GAINS_FEW", "LOSSES_SPREAD"] and r.findings[0].values["share"] == "75.0%"


@pytest.mark.parametrize("mine,nifty,undated,cls", [(1.0, 0.5, 0, "AHEAD"), (-1.0, 0.5, 20, "BEHIND"), (0.55, 0.5, 0, "SAME"), (1.0, 0.5, 60, "DATES_DIFFER")])
def test_the_day_against_the_nifty(mine, nifty, undated, cls):
    assert classes(run(p.day, mine, nifty, "2026-12-23", CFG, undated)) == [cls]


def test_a_day_without_a_change_is_a_gap():
    assert run(p.day, None, 0.5, "2026-12-23", CFG).gaps and run(p.day, 0.4, None, "2026-12-23", CFG).gaps


# ── Closed trades ─────────────────────────────────────────────────────────────

def test_booked_and_open_are_two_facts():
    r = run(p.booked, -1234, 5, "since the first trade")
    p.open_result(r, 150_000, 1_000_000, "2026-12-23")
    assert [told(x) for x in r.findings] == ["Booked since the first trade: a loss of ₹1,234.", "Still open on 23 Dec 2026: a gain of ₹1.50L, 15.0% of its cost."]
    assert classes(run(p.booked, 0, 0, "between 1 Apr 2026 and 24 Dec 2026")) == ["NO_SALES"]


def test_wins_against_break_even():
    pay = lambda n, rate, win, loss: classes(run(p.payoff, n, rate, win, loss, CFG))  # noqa: E731
    assert pay(19, 50, 100, 100) == ["TOO_FEW"] and pay(20, 50, 100, 100) == ["ABOVE_BREAKEVEN"] and pay(20, 45, 100, 100) == ["BELOW_BREAKEVEN"]
    assert pay(30, 100, 100, 0) == ["NO_LOSSES"] and pay(30, 0, 0, 100) == ["NO_WINS"] and pay(0, 0, 0, 0) == []
    r = run(p.payoff, 40, 40, 200, 100, CFG)
    assert r.findings[0].values["even"] == "33.3%" and not re.search("999|sentinel", told(r.findings[0]))


def index(xirr, **start) -> dict:
    return {"portfolio_xirr": xirr, "benchmarks": [{"name": n, "xirr": v, "from": start.get(k, "2024-03-06")} for n, k, v in (("Nifty 50", "n50", 10.0), ("Nifty Next 50", "nx", 14.0))]}


def test_the_index_is_compared_only_when_its_prices_reach_back_far_enough():
    r = run(p.index, index(12.0), "2024-03-06", CFG)
    assert classes(r) == ["AHEAD", "COUNT"] and "2.00 points less" in told(r.findings[0])
    assert classes(run(p.index, index(10.4), "2024-03-06", CFG)) == ["SAME", "COUNT"]
    assert classes(run(p.index, index(3.0), "2024-03-06", CFG)) == ["BEHIND", "LESS_THAN_ALL"] and "MORE_THAN_ALL" in classes(run(p.index, index(30.0), "2024-03-06", CFG))
    assert classes(run(p.index, index(12.0, n50="2025-01-01"), "2024-03-06", CFG)) == ["NOT_COMPARABLE"]
    assert run(p.index, index(None), "2024-03-06", CFG).gaps


def test_falls_and_their_days():
    assert classes(run(p.fall, 25.1, "2025-01-01", "2025-04-07", 25.0)) == ["ABOVE_TOLERANCE"] and classes(run(p.fall, 20.0, "2025-01-01", "2025-04-07", 25.0, mix=True)) == ["MIX_WITHIN"]
    assert classes(run(p.fall, 40.0, "2025-01-01", "2025-04-07", None)) == ["PLAIN"]  # one stock: no limit
    assert run(p.fall, None, None, None, 25.0, "too little stored price history").gaps and not run(p.fall, 0.0, None, None, 25.0).findings
    changes = [0, 10, -20, 5, 30, -10]
    days = [{"date": f"2026-01-0{i + 1}", "day_return_pct": c} for i, c in enumerate(changes)]
    curve = [1.0]
    for c in changes[1:]:
        curve.append(curve[-1] * (1 + c / 100))
    peak, low = explain._fall_days(days)
    at = {d["date"]: v for d, v in zip(days, curve)}
    assert (peak, low) == ("2026-01-02", "2026-01-03") and (1 - at[low] / at[peak]) * 100 == pytest.approx(te.max_drawdown(curve)[0])


def test_charges_against_a_gross_loss():
    parts = {"brokerage": 10.0, "stt": 30.0, "total": 40.0, "transaction": 0, "sebi": 0, "stamp": 0, "gst": 0, "dp": 0}
    assert told(run(p.charges, 400, parts, 100_000, "since the first trade").findings[0]) == "Estimated charges were 10.0% of gross profit and 0.04% of the value traded."
    assert classes(run(p.charges, -400, parts, 100_000, "since the first trade")) == ["NOT_MEANINGFUL"]


def test_the_exemption():
    def year(net_long, set_off=0, waiting=()):
        return {"ltcg_exemption": 125000, "net_ltcg": net_long, "short_term_loss_set_off": set_off, "net_stcg": 0, "financial_year": "FY 2026-27", "pending_cost": list(waiting)}
    assert run(p.exemption, year(25000)).findings[0].values["share"] == "20.0%"
    assert classes(run(p.exemption, year(125000))) == ["ALL"] and classes(run(p.exemption, year(25000, 25000))) == ["UNUSED"] and classes(run(p.exemption, year(-5))) == ["UNUSED"]
    assert told(run(p.exemption, year(0, 0, [{"symbol": "A"}])).findings[1]) == "1 sale without a cost are left out of the gains."


def test_a_group_needs_enough_trades():
    rows = lambda n: [{"label": "<7 Days", "profit": 100.0, "trade_count": n}, {"label": "7-30 Days", "profit": 300.0, "trade_count": 20}, {"label": ">365 Days", "profit": -50.0, "trade_count": 3}]  # noqa: E731
    r = run(p.bucket, "PERIOD", rows(500), CFG, {"7-30 Days": 270.0})
    assert told(r.findings[0]) == "Trades held 7–30 days made the most, 75.0% of what the holding periods in profit made, over 20 trades."
    assert r.findings[0].evidence[-1].value == "90.0%"  # one trade made most of it
    few = [{**x, "trade_count": 19} for x in rows(5)]
    assert "too few to read into" in told(run(p.bucket, "PERIOD", few, CFG).findings[0])
    assert classes(run(p.bucket, "SECTOR", [{"label": x, "profit": -1.0, "trade_count": 30} for x in "AB"], CFG)) == ["NONE"]


# ── The rest ──────────────────────────────────────────────────────────────────

def test_stocks_that_move_together_and_pairs_without_enough_days():
    values = {"A": 10.0, "B": 20.0, "C": 30.0}
    r = run(p.moves_together, [("A", "B", 0.85), ("A", "C", 0.8), ("B", "C", None)], values, 100.0, MINE)
    assert told(r.findings[0]) == "1 pair of stocks moved closely together over the past year. The stocks in them are 30.0% of equity."
    assert run(p.moves_together, [("A", "B", None)], values, 100.0, MINE).gaps and classes(run(p.moves_together, [("A", "B", 0.1)], values, 100.0, MINE)) == ["NONE"]
    day = [date(2026, 1, 1 + i) if i < 31 else date(2026, 2, i - 30) if i < 59 else date(2026, 3, i - 58) for i in range(60)]
    series = {d: (i % 7) / 100 for i, d in enumerate(day)}
    assert analysis._corr(dict(list(series.items())[:59]), series) is None and analysis._corr(series, series) == pytest.approx(1)


def test_the_review_page_is_counted_and_its_action_words_are_not_repeated():
    row = lambda i, **k: {"stock_id": f"S{i}", "symbol": f"S{i}", "asset_class": "EQUITY", "framework": {}, "stock_pct_of_equity": 5, "notes": [], "final_action": "Reduce", "final_reason": "Reduce it"} | k  # noqa: E731
    r = run(p.reviewed, [row(1, stock_pct_of_equity=12), row(1, stock_pct_of_equity=12), row(2, framework=None), row(3, notes=["position is 14% of a typical day's traded value: slow to exit"])], MINE)
    assert told(r.findings[0]) == "Of the 3 stocks reviewed, 1 is above the limit for one stock, 1 is slow to exit and 1 is without a score."
    assert "Reduce" not in str(r.findings) and classes(run(p.reviewed, [row(1)], MINE)) == ["NONE"]


def test_foreign_shares_and_typed_values():
    line = lambda kind, value, typed=False: {"name": kind, "value": value, "as_entered": typed}  # noqa: E731
    d = {"holdings": [line("US", 75), line("CRYPTO", 25, True)], "totals": {"CRYPTO": {"value": 25}}}
    assert [told(x) for x in run(p.foreign, d).findings] == ["25.0% of this page’s value is crypto and the rest foreign shares.", "1 of 2 lines hold a value that was typed in or imported and does not follow prices."]


def test_the_projection_is_the_pages_own_arithmetic():
    r = run(p.projection, 1000, 10.0, 2, 0, [], False)
    assert r.findings[0].values["share"] == "17.4%"  # 1210 against 1000
    assert classes(run(p.projection, 1000, -5.0, 2, 100, [(1, 500)], True)) == ["LOSS", "RATE_ASSUMED"] and not run(p.projection, 0, 10, 5, 0, [], False).findings


def test_positions_of_an_earlier_day():
    assert classes(run(p.positions, [5, 0], "2026-12-24T10:00+05:30", date(2026, 12, 24))) == ["NOW"]
    assert classes(run(p.positions, [5, 0], "2026-12-23T10:00+05:30", date(2026, 12, 24))) == ["OLD_SNAPSHOT"] and classes(run(p.positions, [], None, date(2026, 12, 24))) == ["NONE"]


# ── The request, and whose figures they are ───────────────────────────────────

def test_a_page_sends_choices_only():
    for bad in ({"user_id": 1}, {"value": 5}, {"start": "2026-04-01"}, {"start": "2026-05-01", "end": "2026-04-01"}):
        with pytest.raises(ValidationError):
            explain.PageIn(**bad)
    with pytest.raises(ValidationError):
        explain.ProjectionIn(years=5, monthly=0, start=100)


def test_each_person_reads_their_own_and_nothing_leaves_the_computer(db, monkeypatch):
    me, other = person(db, "explain-1@example.com"), person(db, "explain-2@example.com")
    importers.from_csv(db, me, ZERODHA_CSV, source="CSV_TEST")
    real = socket.socket.connect

    def local_only(self, address):
        assert not isinstance(address, tuple) or address[0] in ("127.0.0.1", "::1", "localhost"), f"a request to {address[0]}"
        return real(self, address)
    monkeypatch.setattr(socket.socket, "connect", local_only)
    monkeypatch.setattr(global_assets, "refresh", lambda *a: pytest.fail("the panel must not fetch prices"))
    for page in explain.READ:
        mine, theirs = (explain.explain(db, who, page, explain.PageIn(), NOW) for who in (me, other))
        assert mine["scope"] == theirs["scope"] == "private"
        assert not [f for f in theirs["findings"] if f["class"] not in ("NONE", "NO_JUMPS")], page
    assert "ITC" in str(explain.explain(db, me, "allocation", explain.PageIn(), NOW)["sections"]) or explain.explain(db, me, "review", explain.PageIn(), NOW)["findings"]
    with pytest.raises(ValueError, match="does not use"):
        explain.explain(db, me, "review", explain.PageIn(symbol="ITC"), NOW)


def test_the_routes_need_someone_signed_in():
    from app.routes import insights
    for route in (r for r in insights.router.routes if "/pf-" in r.path):
        assert [d.call.__name__ for d in route.dependant.dependencies] == ["current_user"], route.path


# ── The faults fixed with this phase ──────────────────────────────────────────

def test_the_limit_for_one_stock_counts_all_accounts(db):
    from app.infrastructure.database.models import PortfolioHolding
    me = person(db, "explain-3@example.com")
    importers.from_csv(db, me, ZERODHA_CSV, source="CSV_TEST")
    itc = db.query(PortfolioHolding).filter_by(user_id=me, symbol="ITC").one()
    rest = analysis.analyse(db, me)["equity_book"] - float(itc.value)
    itc.value = rest * 0.08  # each of the two rows is about 7% of the book, together about 14%
    db.add(PortfolioHolding(**{c.name: getattr(itc, c.name) for c in itc.__table__.columns if c.name != "id"} | {"id": "explain-test-row", "source": "CSV_TEST_2"}))
    db.flush()
    rows = [h for h in analysis.analyse(db, me)["holdings"] if h["symbol"] == "ITC"]
    assert len(rows) == 2 and all(h["pct_of_equity"] < 10 < h["stock_pct_of_equity"] for h in rows)
    if rows[0]["framework"]["classification"] not in ("Replacement Candidate", "Avoid"):
        assert {h["final_action"] for h in rows} == {"Reduce"} and "in all accounts together" in rows[0]["final_reason"]


def test_long_trades_are_said_to_make_the_profit_only_when_they_do():
    def title(long_profit, short_profit):
        t = lambda i, s, d, side, price: te.Trade(i, s, date.fromisoformat(d), side, 1, price)  # noqa: E731
        made = te.realise([t(1, "A", "2025-01-01", "BUY", 1000), t(2, "A", "2025-06-01", "SELL", 1000 + long_profit), t(3, "B", "2025-01-01", "BUY", 1000), t(4, "B", "2025-01-10", "SELL", 1000 + short_profit)])
        return te.insights(made.matches, [])["insights"][0]
    assert title(90, 10)["title"].startswith("Trades held longer") and title(10, 90)["title"].startswith("Trades held up to")
    assert "10% of your net profit" in title(10, 90)["description"] and "pull apart" in title(-50, 90)["description"]
