"""The Explain panel of the OI change page: its figures are the page's own, for the choices the page sent."""
from datetime import date, datetime, timedelta

import pytest
from fastapi.testclient import TestClient

from app.fno.analysis import timecharts as tc
from app.fno.analysis.pricing import IST
from app.fno.marketdata import minutes as m
from app.fno.marketdata.eod import EodStore, read_session
from app.fno.marketdata.live import daily_board
from app.fno.marketdata.models import DataUnavailable
from app.fno.marketdata.service import MarketService
from app.fno.web.explain import OiChangeIn, in_reach, oi_change
from app.insights import render as say
from tests.fno.site import create_app
from tests.fno.test_eod import session_rows
from tests.fno.test_minutes import EXP, at, market

MON, TUE, WED = date(2026, 12, 21), date(2026, 12, 22), date(2026, 12, 23)
NOW = datetime(2026, 12, 23, 15, 31, tzinfo=IST)
STRIKES = range(25_150, 25_800, 50)  # those of the stored closes


@pytest.fixture
def boards(tmp_path):
    """Two closes, then a day of minutes from 9:16 in which CE open interest rises to 2 pm and then falls."""
    eod, store = EodStore(tmp_path / "eod.sqlite"), m.MinuteStore(tmp_path / "minutes.sqlite")
    for day in (MON, TUE):
        eod.add("NSE", day, read_session(session_rows(day), "NSE", day))
    for i in range(375):
        when = at(9, 15, 30) + timedelta(minutes=i)
        ce = 6500 + 65 * min(i, 285) - 65 * 2 * max(i - 285, 0)
        held = {(float(k), r): (100, 65 * (i + 1), ce + 65 * j if r == "CE" else 6500) for j, k in enumerate(STRIKES) for r in ("CE", "PE")}
        store.add([("NIFTY", m.MARKET, market(when, 25_450 - i / 10)), ("NIFTY", EXP, m.Block.of(when, 65, held))])
    daily = daily_board(eod, "NIFTY")
    return m.SavedCharts(store, eod).board("NIFTY", "1m", daily), daily


def ask(boards, every="1m", now=NOW, closed=(), **kw):
    b, daily = boards
    q = OiChangeIn(**{"symbol": "NIFTY", "every": every, "expiries": [EXP], "each": 10} | kw)
    return oi_change(q, b if every == "1m" else daily, daily, {}, closed, now)


def found(r, rule, about=""):
    return next((f for f in r["findings"] if f["rule"] == rule and f["about"] == about), None)


@pytest.mark.parametrize("each,start,end", [(10, None, None), (1, None, None), (None, None, None), (2, at(13, 0), None), (10, at(10, 0), at(12, 0))])
def test_the_totals_are_those_the_page_adds_up(boards, each, start, end):
    b, moments = boards[0], {"start": start and start.isoformat(), "end": end and end.isoformat()}
    r, x = ask(boards, each=each, **moments), tc.by_strike(b, [EXP], *moments.values())
    centre = b.money(len(b) - 1, b.nearest[-1]).strike
    shown = in_reach(x["strikes"], centre, OiChangeIn(symbol="NIFTY", every="1m", expiries=[EXP], each=each))
    places = [x["strikes"].index(k) for k in shown]
    for side in ("ce", "pe"):
        net = sum(x["now"][side][i] - x["was"][side][i] for i in places)
        assert {e["label"]: e["value"] for e in found(r, "OI_NET_CHANGE_001", side.upper())["evidence"]}["Net change"] == say.signed(net)
    assert str(len(shown)) in r["limits"][0] and r["live"]


def test_a_part_of_the_day_is_not_told_as_the_whole_day(boards):
    whole, part = ask(boards), ask(boards, start=at(15, 0).isoformat())
    assert whole["head"][1] == "Since the previous close, to 23 Dec, 3:29 pm" and part["head"][1] == "In the last 29 minutes, 23 Dec"
    assert found(whole, "OI_NET_CHANGE_001", "CE")["class"].startswith("ROSE") and found(part, "OI_NET_CHANGE_001", "CE")["class"] == "FELL"
    turned = found(whole, "OI_WINDOW_COMPARE_001", "CE")
    assert turned["class"] == "REVERSED_FELL" and turned["part"] == "conflicts" and "in the last 15 minutes" in turned["text"]
    assert whole["fingerprint"] != part["fingerprint"]


def test_an_end_in_the_past_is_named_by_its_times(boards):
    r = ask(boards, start=at(10, 0).isoformat(), end=at(11, 0).isoformat())
    assert r["ctx"]["window"] == "between 10:00 am and 11:00 am" and r["data_time"] == "23 Dec, 11:00 am"


def test_stored_closes_are_final_and_a_range_names_its_days(boards):
    last, ranged = ask(boards, "1d"), ask(boards, "1d", mode="range", start="2026-12-21", end="2026-12-22")
    assert not last["live"] and last["head"][1] == "Since the previous close, to 22 Dec 2026" and any("final figures of 22 Dec 2026" in t for t in last["limits"])
    assert ranged["ctx"]["window"] == "from the close of 21 Dec to the close of 22 Dec" and last["findings"][0]["grade"] == "A"


def test_old_closes_are_called_old_unless_that_day_was_chosen(boards):
    later = datetime(2026, 12, 28, 10, 0, tzinfo=IST)
    old = lambda **kw: any("sessions have finished since" in t for t in ask(boards, "1d", now=later, **kw)["limits"])  # noqa: E731
    assert old() and not old(end="2026-12-22") and not old(closed=("2026-12-23", "2026-12-24"))


def test_an_expiry_without_positions_at_the_start(boards):
    with pytest.raises(DataUnavailable):
        ask(boards, expiries=[date(2027, 6, 29)])


def test_strikes_are_chosen_as_on_the_page():
    pick = lambda **kw: in_reach([float(k) for k in range(100, 200, 10)], 144, OiChangeIn(symbol="X", every="1d", expiries=[EXP], **kw))  # noqa: E731
    assert pick(each=1) == [130, 140, 150] and pick(each=1, low=180) == [180, 190] and pick(high=110) == [100, 110] and len(pick()) == 10


@pytest.fixture
def client(tmp_path):
    eod = EodStore(tmp_path / "data" / "eod.sqlite")
    for day in (MON, TUE):
        eod.add("NSE", day, read_session(session_rows(day), "NSE", day))
    return TestClient(create_app(tmp_path, MarketService(None, None, eod)))


BODY = {"symbol": "NIFTY", "every": "1d", "expiries": [EXP], "each": 5}


def test_the_address_answers_with_a_record(client):
    r = client.post("/api/insights/oi-change", json=BODY)
    assert r.status_code == 200 and r.json()["page"] == "fno.oi.change" and r.json()["findings"] and r.json()["limits"][0].startswith("Totals cover the 11 strikes")


@pytest.mark.parametrize("extra", [{"oi": [1, 2]}, {"net": 5}, {"every": "5m"}, {"expiries": []}, {"each": 0}, {"low": -1}])
def test_a_browser_cannot_send_a_figure_or_an_unknown_choice(client, extra):
    assert client.post("/api/insights/oi-change", json=BODY | extra).status_code == 422


def test_no_data_is_said_in_words(client):
    r = client.post("/api/insights/oi-change", json=BODY | {"symbol": "TCS"})
    assert r.status_code == 503 and isinstance(r.json()["detail"], str)
    assert client.post("/api/insights/oi-change", json=BODY | {"every": "1m"}).status_code == 503


def test_the_page_works_when_the_summary_fails(client, monkeypatch):
    monkeypatch.setattr("app.fno.web.app.oi_change", lambda *_: 1 / 0)
    with pytest.raises(ZeroDivisionError):
        client.post("/api/insights/oi-change", json=BODY)
    assert client.post("/api/live-charts", json={"symbol": "NIFTY", "every": "1d", "by_strike": {"expiries": [EXP]}}).status_code == 200

