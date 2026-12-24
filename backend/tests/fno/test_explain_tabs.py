"""Explain on the other Open interest tabs: the figures are the page's own for the choices sent, and nothing is compared with a day unlike it."""
from datetime import date, datetime, timedelta
from types import SimpleNamespace

import numpy as np
import pytest

from app.fno.analysis import timecharts as tc
from app.fno.analysis import usual
from app.fno.analysis.pricing import IST
from app.fno.marketdata.models import DataUnavailable
from app.fno.web import explain as ex
from app.insights import render as say
from tests.fno.test_explain import BODY, NOW, STRIKES, at, boards, client, found  # noqa: F401
from tests.fno.test_minutes import EXP
from app.insights.rules.oi_held import Option

NOW_1D = datetime(2026, 12, 22, 20, 0, tzinfo=IST)


def total(boards, every="1m", **kw):
    b, daily = boards
    return ex.oi_total(ex.OiTotalIn(**{"symbol": "NIFTY", "every": every, "expiries": [EXP], "each": 2} | kw), b if every == "1m" else daily, daily, {}, (), NOW)


def test_one_option_says_its_figures_can_be_newer(boards):  # noqa: F811
    b, daily = boards
    ask = ex.OiTotalIn(symbol="NIFTY", every="1m", expiries=[EXP], each=2)
    made = lambda options: ex.oi_total(ask, b, daily, {}, (), NOW, options)  # noqa: E731
    told = lambda r: any("latest option chain" in x for x in r["limits"])  # noqa: E731
    assert told(made([Option("CE", 100, 50, 100, 2000, 1000)])) and not told(made([Option("CE", 100, 100, 100, 1001, 1000)])) and not told(made(None))


def over(boards, page, every="1m", **kw):
    b, daily = boards
    ask, make = {"strikes": (ex.OiStrikesIn, ex.oi_strikes), "options": (ex.OiOptionsIn, ex.oi_options), "futures": (ex.OiFuturesIn, ex.oi_futures)}[page]
    return make(ask(**{"symbol": "NIFTY", "every": every, "size": 60} | kw), b if every != "1d" else daily, daily, (), NOW)


# Open interest ------------------------------------------------------------------------------

def test_the_totals_cover_every_strike_whatever_is_shown(boards):  # noqa: F811
    b = boards[0]
    x = tc.by_strike(b, [EXP], None, None)
    for each in (1, 5):
        r = total(boards, each=each)
        level = {e["label"]: e["value"] for e in found(r, "OI_PCR_LEVEL_001")["evidence"]}
        assert level["PE open interest"] == say.grouped(sum(x["now"]["pe"])) and level["CE open interest"] == say.grouped(sum(x["now"]["ce"]))
        assert f"all {len(x['strikes'])} strikes" in r["limits"][0] and f"the {2 * each + 1} strikes shown" in r["limits"][0]


def test_changes_are_told_only_when_the_page_shows_them(boards):  # noqa: F811
    shown, hidden = total(boards), total(boards, show_change=False)
    assert found(shown, "OI_NET_CHANGE_001", "CE") and not found(hidden, "OI_NET_CHANGE_001", "CE") and found(hidden, "OI_LARGEST_TOTAL_001")
    assert "strikes shown" not in hidden["limits"][0]


def test_an_earlier_day_is_read_as_it_was(boards):  # noqa: F811
    r = total(boards, "1d", on="2026-12-22")
    assert r["head"][1] == "At the close of 22 Dec 2026" and not r["live"]


def test_a_chain_that_cannot_be_read_is_said(boards):  # noqa: F811
    b, daily = boards
    r = ex.oi_total(ex.OiTotalIn(symbol="NIFTY", every="1m", expiries=[EXP]), b, daily, {}, (), NOW, None, "the option chain could not be read")
    assert any("price and open interest of single options" in t for t in r["limits"])


# Over time ----------------------------------------------------------------------------------

def test_a_line_is_the_one_the_chart_draws(boards):  # noqa: F811
    b, k = boards[0], float(STRIKES[0])
    r = over(boards, "strikes", lines=[{"legs": [{"right": "CE", "strike": k, "expiry": EXP}]}, {"name": "mine", "legs": [{"right": s, "strike": k, "expiry": EXP} for s in ("CE", "PE")]}])
    drawn = tc.strategy(b, [("CE", k, EXP, 1)], None)["ce_oi"][-60:]
    rows = {e["label"]: e["value"] for e in found(r, "OI_STRIKE_LINES_001")["evidence"]}
    assert rows[next(n for n in rows if n != "“mine”")] == say.signed(drawn[-1] - drawn[0]) and "“mine”" in rows and r["head"][0] == "NIFTY · 2 lines ticked"


def test_a_line_with_nothing_is_named_and_left_out(boards):  # noqa: F811
    r = over(boards, "strikes", lines=[{"legs": [{"right": "CE", "strike": 99_000, "expiry": EXP}]}])
    assert not found(r, "OI_STRIKE_LINES_001") and any(t.startswith("99,000 CE") and "left out" in t for t in r["limits"])


def test_the_period_is_the_one_in_view(boards):  # noqa: F811
    last, earlier = (over(boards, "options", expiries=[EXP], **kw) for kw in ({}, {"end": at(12, 0).isoformat()}))
    assert last["head"][1] == "In the last 59 minutes" and earlier["head"][1] == "Between 11:01 am and 12:00 pm"
    assert over(boards, "options", expiries=[EXP], size=50_000)["findings"]  # more points than there are


def test_strikes_chosen_are_not_called_all_strikes(boards):  # noqa: F811
    r = over(boards, "options", expiries=[EXP], strikes=[float(STRIKES[0])])
    assert "over the strikes chosen" in found(r, "OI_PCR_LEVEL_001")["text"] and "Totals cover 1 chosen strike, in shares." in r["limits"]


@pytest.mark.parametrize("page,kw", [("options", {}), ("futures", {}), ("futures", {"every": "1d"})])
def test_nothing_chosen_is_said_in_words(boards, page, kw):  # noqa: F811
    with pytest.raises(DataUnavailable):
        over(boards, page, **kw)


# Futures around a monthly expiry --------------------------------------------------------------

def futures_board(until=date(2026, 11, 30)):
    """Flat price moves of 2% a day; all of the November future moves to December in its last days."""
    days = [d for i in range(90) if (d := date(2026, 9, 28) + timedelta(days=i)).weekday() < 5 and d <= until]
    nov, dec, jan = "2026-11-24", "2026-12-29", "2027-01-25"
    months = []
    for i, d in enumerate(days):
        left = max(min((date.fromisoformat(nov) - d).days, 7), 0) / 7
        months.append({e: v for e, v in ((nov, 1e6 * left + 1), (dec, 1e6 * (1 - left) + 1e5), (jan, 1e4)) if e >= d.isoformat()})
    iso = [d.isoformat() for d in days]
    return tc.Board(at=iso, day=iso, spot=[102.0] * len(iso), spot_before=[None, *[100.0] * (len(iso) - 1)], vix=[13.0] * len(iso), nearest=[None] * len(iso), slice=lambda t, e: None, before=lambda t, e: None,
                    years=lambda t, e: 0.1, futures={"all": [1e6] * len(iso)}, listed=[[] for _ in iso], months=months)


def test_moving_to_the_next_month_is_not_called_unwinding():
    b = futures_board()
    one, _ = ex._futures_days(b, ["month"], 0, len(b) - 1)
    both, _ = ex._futures_days(b, ["month", "next_month"], 0, len(b) - 1)
    assert "2026-11-24" not in {d.day for d in both} and "2026-11-23" in {d.day for d in both} and all(abs(d.oi) < 0.03 for d in both)
    assert not {"2026-11-17", "2026-11-23", "2026-11-24"} & {d.day for d in one} and {"2026-11-16", "2026-11-25"} <= {d.day for d in one}
    assert next(d for d in both if d.day == "2026-11-23").near_expiry and not next(d for d in both if d.day == "2026-11-16").near_expiry


def test_a_last_day_that_cannot_be_read_is_explained():
    b = futures_board(date(2026, 11, 24))
    r = ex.oi_futures(ex.OiFuturesIn(symbol="NIFTY", every="1d", size=40, rolls=["month", "next_month"]), b, b, (), NOW)
    assert not found(r, "OI_FUTURES_ACTION_001") and any("a monthly contract ended that day" in t for t in r["limits"])


# Days that are alike ------------------------------------------------------------------------

def test_only_days_as_far_from_expiry_are_compared():
    assert [usual.alike(n) for n in (0, 1, 2, 3, 7, 8, 12)] == [(0, 0), (1, 2), (1, 2), (3, 4), (5, 7), (8, 11), (9, 15)]


def test_the_past_stops_before_the_day_and_at_its_length():
    days = [(date(2026, 1, 1) + timedelta(days=i)).isoformat() for i in range(300)]
    ends = [(date.fromisoformat(d) + timedelta(days=(3 - date.fromisoformat(d).weekday()) % 7)).isoformat() for d in days]  # every Thursday
    held_ = tc.Slice(np.array([100.0, 110.0]), np.zeros((2, 2)), np.zeros((2, 2)), np.array([[4.0, 1.0], [6.0, 1.0]]))
    b = SimpleNamespace(day=days, listed=[[e] for e in ends], months=[None] * 300, slice=lambda t, e: held_)
    found_ = usual.past(b, days[200], 0, 100)
    assert {b.day[t] for t, _ in found_} == {d for d in days[100:200] if date.fromisoformat(d).weekday() == 3}
    assert usual.totals(b, found_)[0] == (10.0, 2.0) and usual.top_share([4, 3, 2, 1]) == 0.9 and usual.top_share([0]) is None


# The addresses ------------------------------------------------------------------------------

BODIES = {
    "oi-total": {"symbol": "NIFTY", "every": "1d", "expiries": [EXP], "each": 5},
    "oi-strikes": {"symbol": "NIFTY", "every": "1d", "size": 30, "lines": [{"legs": [{"right": "CE", "strike": 25_500, "expiry": EXP}]}]},
    "oi-options": {"symbol": "NIFTY", "every": "1d", "size": 30, "rolls": ["week"]},
    "oi-futures": {"symbol": "NIFTY", "every": "1d", "size": 30, "rolls": ["month"]},
}


@pytest.mark.parametrize("name", BODIES)
def test_each_address_answers_and_takes_no_figures(client, name):  # noqa: F811
    r = client.post(f"/api/insights/{name}", json=BODIES[name])
    assert r.status_code == 200 and r.json()["page"] == "fno." + name.replace("-", ".") and not any("{" in t for t in [*r.json()["limits"], *(f["text"] for f in r.json()["findings"])])
    assert client.post(f"/api/insights/{name}", json=BODIES[name] | {"oi": 5}).status_code == 422
    assert client.post(f"/api/insights/{name}", json=BODIES[name] | {"symbol": "TCS"}).status_code == 503
