"""Explain on the F&O pages other than Open interest: what each rule says at its edges, and that every page answers with its own figures."""
from datetime import date
from types import SimpleNamespace

import pytest

from app.fno.analysis import verdicts
from app.fno.web import explain_pages as pages
from app.insights import build, registry, render, settings
from app.insights.contract import Reading
from app.insights.rules import derivatives as dv
from app.insights.rules import flows as fl
from tests.fno.test_drafts import NOW, service  # noqa: F401
from tests.fno.test_drafts import doc as drafts_doc
from tests.fno.test_web_api import client, leg, root  # noqa: F401

CFG, EXPIRY = settings.defaults(), "2026-12-29"  # of the chain stored by `root`


def say(f) -> str:
    text = registry.RULES[f.rule].say[f.cls]
    for k, v in {"instrument": "NIFTY", "window": "today", **f.values, **f.words}.items():
        text = text.replace("{" + k + "}", str(v))
    return text


def only(r: Reading, about: str | None = None):
    found = [f for f in r.findings if about is None or f.about == about]
    assert len(found) == 1, [f.cls for f in r.findings]
    return found[0]


def standing(**kw):
    return {"day": "2026-12-23", "iv": 0.12, "percentile": 0.5, "place": "USUAL", "days": 252, "low": 0.08, "high": 0.2, "rank": 0.3, "rv": 0.12} | kw


# ── what the pages and the panel must agree on ──

@pytest.mark.parametrize("percentile, place", [(0.2499, "LOW"), (0.25, "USUAL"), (0.75, "USUAL"), (0.7501, "HIGH")])
def test_volatility_is_low_or_high_only_in_the_outer_quarters(percentile, place):
    assert verdicts.volatility(percentile) == place


@pytest.mark.parametrize("trades, spread, told", [(19, (1, 2), "TOO_FEW"), (20, (1, 2), "MADE_MONEY"), (20, (-2, -1), "LOST_MONEY"), (20, (0, 2), "COULD_BE_LUCK"), (20, (-2, 0), "COULD_BE_LUCK"), (20, None, "TOO_FEW")])
def test_a_backtest_is_judged_only_on_twenty_trades_and_a_range_clear_of_zero(trades, spread, told):
    assert verdicts.backtest({"trades": trades, "range": spread}) == told


def test_a_backtest_without_trades_is_not_judged():
    assert verdicts.backtest(None) == "NONE"


def study(first, held, n=50):
    return {"dev": {"NIFTY": {"base": {"n": n, "mean": first[0], "range": first[1]}}}, "held": {"NIFTY": {"base": {"n": n, "mean": held[0], "range": held[1]}}}}


def test_the_big_moves_test_is_read_from_its_own_figures():
    assert verdicts.study(study((-8, (-12, -4)), (-5, (-9, -1))), "NIFTY") == {"verdict": "LOST", "average": "BELOW"}
    assert verdicts.study(study((8, (4, 12)), (5, (-1, 9))), "NIFTY") == {"verdict": "PASSED", "average": "ABOVE"}
    assert verdicts.study(study((8, (-4, 12)), (-5, (-9, 1))), "NIFTY") == {"verdict": "NO_EDGE", "average": "MIXED"}
    assert verdicts.study(study((8, (4, 12)), (5, (1, 9))), "stocks") is None and verdicts.study(study((8, (4, 12)), (5, (1, 9)), n=0), "NIFTY") is None


# ── volatility and straddles ──

def test_a_move_needs_a_price_at_the_money():
    r = Reading()
    dv.expected_move(r, None, 25_000, None, "2026-12-29")
    assert not r.findings and r.gaps[0].missing
    dv.expected_move(r, 266.4, 25_277, 0.09, "2026-12-29")
    assert "about 266 by 29 Dec, from 25,011 to 25,543" in say(only(r))
    small = Reading()
    dv.expected_move(small, 19.24, 1_225.3, 0.2, "2026-12-29")
    assert only(small).values["move"] == "19.2"


@pytest.mark.parametrize("rv, cls", [(0.1251, "IV_BELOW"), (0.1249, "ABOUT_THE_SAME"), (0.114, "IV_ABOVE"), (0.126, "IV_BELOW"), (None, None)])
def test_a_difference_of_half_a_point_is_none(rv, cls):
    r = Reading()
    dv.gap(r, standing(rv=rv))
    assert (r.findings[0].cls if r.findings else None) == cls and bool(r.gaps) == (cls is None)


def test_no_place_among_past_closes_without_enough_of_them():
    r = Reading()
    dv.standing(r, None)
    assert not r.findings and "60 closes" in r.gaps[0].reason


def test_the_last_two_days_before_an_expiry_are_not_compared():
    r = Reading()
    dv.term(r, [("2026-12-24", 1, 0.4), ("2026-12-29", 5, 0.10), ("2027-01-26", 33, 0.12)])
    f = only(r)
    assert f.cls == "FAR_HIGHER" and f.values["near"] == "29 Dec"
    r = Reading()
    dv.term(r, [("2026-12-24", 1, 0.4), ("2026-12-29", 5, 0.10)])
    assert not r.findings and not r.gaps[0].missing


@pytest.mark.parametrize("n, cls", [(19, "TOO_FEW"), (20, "COUNT")])
def test_a_straddle_record_needs_twenty_expiries(n, cls):
    r = Reading()
    dv.straddle_record(r, [{"move": 2, "cost": 1}] * n)
    assert only(r).cls == cls


def test_a_moving_straddle_that_changed_strike_says_so():
    r = Reading()
    dv.straddle_price(r, dv.Watched("The straddle", 221.1, 321.4, None, 400, 200, (25_350, 25_300)))
    assert only(r, "The straddle").cls == "FELL" and only(r, "The straddle strike").part == "conflicts"
    r = Reading()
    dv.straddle_price(r, dv.Watched("The straddle", 221.1, None, None, 400, 200, (25_300, 25_300)))
    assert only(r).cls == "NO_CLOSE"


@pytest.mark.parametrize("poor, cls", [(5, "THIN"), (4, "GOOD")])
def test_quotes_are_thin_from_a_quarter(poor, cls):
    r = Reading()
    dv.quality(r, dv.Quotes(True, "NSE", "2026-12-24T15:30:00+05:30", poor, 0, poor, 20, 0.02), CFG)
    assert only(r).cls == cls


# ── lists ──

@pytest.mark.parametrize("times, cls", [(9, "TOO_FEW"), (10, "ABOVE_USUAL")])
def test_a_signal_is_compared_only_from_ten_cases(times, cls):
    r = Reading()
    dv.signal_record(r, "TCS", "Hammer", "days", {"rose": 0.95, "usual": 0.5, "times": times, "after": 5}, CFG)
    assert only(r).cls == cls


def test_a_name_without_a_price_is_counted_apart():
    r = Reading()
    dv.moves(r, [0.01, -0.02, None, 0.0])
    f = only(r)
    assert (f.values["up"], f.values["down"], f.values["shown"]) == ("1", "1", "3") and r.gaps[0].reason.startswith("1 has no price")


# ── payoffs, tests and the person's own ──

def payoff(**kw):
    return SimpleNamespace(**{"horizon": date(2026, 12, 29), "breakevens": [], "max_profit": 100.0, "max_loss": -50.0, "net_premium": 10.0, "prob_profit": 0.4, "sd": 200.0, "warnings": ()} | kw)


@pytest.mark.parametrize("profit, loss, cls", [(100, -50, "LIMITED"), (None, -50, "OPEN_PROFIT"), (100, None, "OPEN_LOSS"), (None, None, "OPEN_BOTH")])
def test_a_side_without_a_limit_says_so(profit, loss, cls):
    r = Reading()
    dv.payoff(r, payoff(max_profit=profit, max_loss=loss), 25_000)
    assert r.findings[0].cls == cls and r.findings[-1].cls == "NEVER_EVEN"


def test_a_leg_without_a_price_gives_no_total_and_no_payoff():
    r = Reading()
    dv.book(r, 2, 1, None, 500.0, None)
    dv.held(r, dv.Held("NIFTY", 25_000, None), date(2026, 12, 24))
    assert only(r).cls == "BOOK_NO_TOTAL" and len(r.gaps) == 2 and all(g.missing for g in r.gaps)


@pytest.mark.parametrize("today, words", [(date(2026, 12, 29), "today"), (date(2026, 12, 28), "tomorrow"), (date(2026, 12, 24), "in 5 days")])
def test_the_days_to_an_expiry(today, words):
    r = Reading()
    dv.held(r, dv.Held("NIFTY", 25_000, payoff(breakevens=[25_200.0])), today)
    assert r.findings[0].values["days"] == words


def summary(**kw):
    return {"trades": 40, "average": 100.0, "range": (50.0, 150.0), "total": 4_000.0, "charges": 100.0, "win_rate": 0.6, "worst": -300.0, "best": 1_999.0, "drawdown": -500.0} | kw


@pytest.mark.parametrize("best, told", [(1_999.0, False), (2_000.0, True)])
def test_one_trade_that_made_half_the_total_is_named(best, told):
    r = Reading()
    dv.backtest(r, summary(best=best), "MADE_MONEY", CFG)
    assert any(f.cls == "ONE_TRADE" for f in r.findings) == told


# ── FII and DII ──

def side(net, change, view="Bullish", strength="Strong"):
    return {"net": net, "change": change, "view": view, "strength": strength}


@pytest.mark.parametrize("net, change, cls", [(100, None, "NO_EARLIER"), (100, 0, "SAME"), (100, 20, "GREW"), (100, -20, "SHRANK"), (-100, -20, "GREW"), (100, 150, "TURNED")])
def test_a_gap_grows_shrinks_or_turns(net, change, cls):
    r = Reading()
    fl.one(r, {"who": {"fii": {"index_futures": side(net, change)}}}, "fii", "index_futures")
    assert only(r).cls == cls


def test_nobody_holding_more_on_either_side_is_silent():
    r = Reading()
    fl.one(r, {"who": {"fii": {"index_futures": side(0, 5)}}}, "fii", "index_futures")
    assert not r.findings


def test_mild_views_are_not_set_against_each_other():
    d = lambda strength: {"who": {"fii": {"index_futures": side(1, 1)}, "client": {"index_futures": side(-1, -1, "Bearish", strength)}}}  # noqa: E731
    for strength, n in (("Medium", 1), ("Mild", 0)):
        r = Reading()
        fl.opposite(r, d(strength), ["fii", "client"], ["index_futures"])
        assert len(r.findings) == n


def test_days_without_cash_figures_are_left_out_and_counted():
    day = lambda i, fii, dii: {"day": f"2026-12-{i:02d}", "cash": None if fii is None else {"fii": {"net": fii}, "dii": {"net": dii}}}  # noqa: E731
    r = Reading()
    fl.cash(r, [day(1, -2_000, 900), day(2, None, None), day(3, -500, 300), day(4, 10, 10), day(7, -10, 10), day(8, -10, 10)], "in December")
    assert r.gaps[0].reason == "1 of 6 days have no figures" and only(r, "fii").cls == "OUT" and only(r, "dii").cls == "IN" and only(r, "opposite")
    assert [f.about for f in r.findings if f.about.endswith("run")] == ["dii run"]


# ── the pages through their routes ──

CHAIN = {"symbol": "NIFTY", "expiry": EXPIRY}
CHOICES = {
    "overview": CHAIN, "chain": CHAIN, "stock": CHAIN, "volatility": CHAIN | {"years": 1}, "iv": {"symbol": "NIFTY", "start": "2020-01-01", "end": "2030-01-01"}, "market": {}, "screener": {},
    "technical": {"frames": ["D"], "ma": True, "candles": True, "up": True, "down": True, "more": False}, "live": {"symbol": "NIFTY", "every": "1d", "strategies": [{}], "autos": 1, "size": 30, "vix": True},
    "straddles": {"symbol": "NIFTY", "every": "1d", "strategies": [{}], "size": 30}, "wizard": {"symbol": "NIFTY", "view": "above", "low": 1, "day": EXPIRY}, "expiry": {"symbol": "NIFTY", "view": "bullish", "risk": "Moderate"},
    "study": {"symbol": "NIFTY"}, "backtest": {"symbol": "NIFTY", "strategy": "iron_condor", "deltas": [0.15, 0.3, 0.3, 0.15]}, "flows-summary": {"day": "2026-12-23", "who": ["fii"], "segments": ["index_futures"]},
    "flows-contracts": {"day": "2026-12-23", "who": "fii"}, "flows-cash": {"start": "2020-01-01", "end": "2030-01-01"}, "flows-history": {"start": "2020-01-01", "end": "2030-01-01"},
    "calendar-economic": {"start": "2020-01-01", "end": "2030-01-01", "countries": ["IN"], "impacts": ["High"]}, "calendar-results": {"start": "2020-01-01", "end": "2030-01-01", "kinds": ["Results"]}, "calendar-holidays": {},
    "my-watchlist": {"list": 1}, "my-held": {}, "my-drafts": {}, "my-day": {},
}



def test_every_page_answers_or_says_plainly_why_not(client):  # noqa: F811
    answered = []
    for name, choices in CHOICES.items():
        r = client.post(f"/api/insights/{name}", json=choices)
        assert r.status_code in (200, 503), (name, r.status_code, r.text[:300])
        if r.status_code == 503:
            assert len(r.json()["detail"]) > 10 and "Traceback" not in r.text
            continue
        answered.append(name)
        s = r.json()
        assert s["page"] in registry.SECTIONS and not any("{" in f["text"] for f in s["findings"]), name
        assert (s["scope"] == "private") == s["page"].startswith(build.PRIVATE)
    assert {"overview", "chain", "volatility"} <= set(answered)


def test_a_page_sends_choices_and_never_a_figure(client):  # noqa: F811
    assert client.post("/api/insights/overview", json={"symbol": "NIFTY", "expiry": EXPIRY, "spot": 1}).status_code == 422
    assert set(CHOICES) | {"strategy"} == set(pages.PAGES)


def test_the_strategy_page_reads_the_price_itself(client):  # noqa: F811
    x = leg()
    mine = {k: x[k] for k in ("right", "side", "strike", "lots", "lot_size", "entry")} | {"expiry": EXPIRY}
    s = client.post("/api/insights/strategy", json={"symbol": "NIFTY", "expiry": EXPIRY, "legs": [mine]})
    assert s.status_code == 200 and s.json()["scope"] == "private" and s.json()["findings"][0]["rule"] == "DV_STRATEGY_001"
    assert client.post("/api/insights/strategy", json={"symbol": "NIFTY", "expiry": EXPIRY, "legs": [mine | {"iv": 0.2}]}).status_code == 422


# ── the person's own pages, with made-up holdings ──

def test_drafts_leave_out_what_is_not_ticked(client):  # noqa: F811
    assert client.put("/api/drafts", json=drafts_doc()).status_code == 200
    rows = client.get("/api/drafts/values").json()["positions"]["s1"]
    book = lambda s: next(f for f in s["findings"] if f["rule"] == "DK_POSITIONS_001" and f["about"] == "")  # noqa: E731
    pid = client.get("/api/drafts").json()["portfolios"][0]["id"]
    for ask in ({}, {"portfolio": pid}):
        s = client.post("/api/insights/my-drafts", json=ask).json()
        assert s["scope"] == "private" and dv.money(sum(x["unbooked"] for x in rows)) in book(s)["text"]
    one = client.post("/api/insights/my-drafts", json={"portfolio": pid}).json()
    assert any("payoff" not in f["text"] and f["class"] in ("EVEN", "NO_EVEN") for f in one["findings"])
    none = client.post("/api/insights/my-drafts", json={"portfolio": pid, "off": [f"s1|{x['key']}" for x in rows]}).json()
    assert book(none)["class"] == "CLOSED" and any("tick is off" in x for x in none["limits"])


def position(quantity, average, strike=25_400, booked=0.0, last=250.0):
    return {"symbol": "NIFTY", "expiry": date(2026, 12, 29), "right": "CE", "strike": strike, "lot_size": 65, "quantity": quantity, "average": average or 0.0, "booked": booked, "last": last, "product": "NRML",
            "today": {"buy": (0, 0.0), "sell": (0, 0.0)}}


def test_positions_are_read_as_the_page_adds_them_up(service):  # noqa: F811
    from app.fno.analysis.drafts import held
    from app.fno.config import CostConfig
    worth = held({"others": 2, "shares": [], "rows": [position(-65, 300.0), position(0, None, strike=25_500, booked=500.0, last=None)]}, service, NOW, CostConfig())
    calls = []
    reads = SimpleNamespace(held=lambda: worth, payoff=lambda ask: calls.append(ask) or payoff(breakevens=[25_700.0], max_loss=None), now=lambda: NOW, closed=lambda: ())
    s = pages.explain("my-held", pages.HeldIn(), reads)
    first, hidden = worth["rows"]
    text = next(f["text"] for f in s["findings"] if f["class"] == "BOOK")
    assert s["scope"] == "private" and dv.money(first["unbooked"]) in text and "₹500" in text
    assert [f["class"] for f in s["findings"]].count("OPEN_LOSS") == 1 and any("2 open positions in other instruments" in x for x in s["limits"])
    assert calls[0].legs[0].side == "SELL" and calls[0].legs[0].lot_size == 65 and calls[0].booked == 500
    s = pages.explain("my-held", pages.HeldIn(off=[hidden["key"]]), reads)
    assert "₹500" not in next(f["text"] for f in s["findings"] if f["class"] == "BOOK")


def test_orders_are_counted_and_refusals_named():
    row = lambda state, **kw: {"state": state, "symbol": "NIFTY", "filled": 0, "quantity": 65, "message": None} | kw  # noqa: E731
    r = Reading()
    dv.orders(r, [row("done", filled=65), row("open", filled=30), row("rejected", message="Not enough margin")])
    counts, partly = r.findings
    assert (counts.values["all"], counts.values["open"], counts.values["rejected"]) == ("3", "1", "1") and counts.evidence[0].note == "Not enough margin" and partly.cls == "PARTLY"
    r = Reading()
    dv.orders(r, [])
    assert only(r).cls == "NONE"


def test_the_screeners_figures_of_one_name_say_which_day_they_are_of():
    """On 24 Dec 2026 the page's price was of that day and these figures of the close before: "fell 0.96%" beside "the price +0.01%"."""
    row = {"day": "2026-12-23", "volume_ratio": 0.33, "sector": "Metals", "oi_change": 0.037, "future_change": 0.0001, "oi_action": None, "oi_live": False}
    told = lambda x: render.fill(registry.RULES[x.rule].say[x.cls], x, {"instrument": "", "window": ""})  # noqa: E731
    r = Reading()
    dv.one_name(r, row)
    assert [told(x) for x in r.findings] == ["Shares traded on 23 Dec were 0.3 times the usual number.",
                                             "Open interest of the first three futures together changed +3.7% on 23 Dec, and the futures price +0.01%."]
    r = Reading()
    dv.one_name(r, row | {"oi_live": True}, "2026-12-24T11:05:00+05:30")
    assert all("up to 24 Dec, 11:05 am" in told(x) for x in r.findings)
