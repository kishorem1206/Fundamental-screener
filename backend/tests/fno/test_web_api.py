import json
import sqlite3
from datetime import date, datetime, timedelta
from pathlib import Path

import pytest

pytest.importorskip("fastapi")
pytest.importorskip("httpx")
from fastapi.testclient import TestClient  # noqa: E402

from app.fno.marketdata.candles import CandleStore  # noqa: E402
from app.fno.marketdata.eod import EodStore, read_session  # noqa: E402
from app.fno.marketdata.models import DataUnavailable, Login  # noqa: E402
from app.fno.marketdata.service import MarketService  # noqa: E402
from app.fno.web.explain_pages import PAGES  # noqa: E402
from tests.fno.site import create_app  # noqa: E402
from tests.fno.test_bigmove import walk  # noqa: E402
from tests.fno.test_eod import session_rows  # noqa: E402


@pytest.fixture
def root(tmp_path):
    store = EodStore(tmp_path / "data" / "eod.sqlite")
    for day, spot in ((date(2026, 12, 21), 25_562.55), (date(2026, 12, 22), 25_465.2)):
        store.add("NSE", day, read_session(session_rows(day, spot=spot), "NSE", day))
    return tmp_path


@pytest.fixture
def client(root):
    return TestClient(create_app(root, MarketService(None, None, EodStore(root / "data" / "eod.sqlite"))))


def leg(**kw):
    return {"right": "CE", "side": "BUY", "strike": 25400, "expiry": "2026-12-29", "lots": 1, "lot_size": 65,
            "entry": 160.5, "iv": 0.105, **kw}


def body(*legs, **kw):
    return {"symbol": "NIFTY", "spot": 25409.55, "now": "2026-12-23T13:32:52+05:30", "atm_iv": 0.105,
            "forwards": {"2026-12-29": 25445}, "legs": list(legs), **kw}


def test_chain_round_trip(client):
    assert client.get("/api/underlyings").json() == [{"symbol": "NIFTY", "kind": "index"}]
    assert client.get("/api/expiries", params={"symbol": "NIFTY"}).json() == ["2026-12-29", "2027-01-25"]
    d = client.get("/api/chain", params={"symbol": "NIFTY", "expiry": "2026-12-29"}).json()
    assert d["live"] is False and d["source"] == "Exchange closing prices" and d["oi_change_basis"] == "the previous close"
    assert 0.11 < d["atm_iv"] < 0.13 and d["rows"][1]["call"]["delta"] > 0.5 and d["rows"][6]["call"]["buildup"] is None


def test_missing_data_is_a_503_with_a_plain_message(client):
    r = client.get("/api/chain", params={"symbol": "TCS", "expiry": "2026-12-29"})
    assert r.status_code == 503 and "no closing prices" in r.json()["detail"]


def test_history_and_screener(client):
    d = client.get("/api/history", params={"symbol": "NIFTY", "expiry": "2026-12-29"}).json()
    assert [x["day"] for x in d["days"]] == ["2026-12-21", "2026-12-22"] and len(d["term"]) == 2 and len(d["expiry_oi"]) == 2
    assert d["standing"] is None and d["scorecard"] == []
    s = client.get("/api/screener").json()
    r, = s["rows"]
    assert (s["month"], s["live"], s["day"], s["liquid"]) == ("2026-12", False, "2026-12-22", 0) and s["month"] in s["months"]
    assert (r["symbol"], r["sector"], r["expiry"], r["result"], r["volume_ratio"]) == ("NIFTY", "Index", "2026-12-29", None, None) and r["liquid"] and not {"ivs", "ois", "turnover"} & set(r)
    assert r["future"] == pytest.approx(25_465.2 * 1.001) and r["future_change"] == pytest.approx(25_465.2 / 25_562.55 - 1) and r["month_pcr"] == 1 and r["near_pcr"] == 1 and r["pcrs"][0][1] == 1
    assert client.get("/api/screener", params={"month": "2031-01"}).json()["month"] == "2026-12"  # a month that has gone
    assert client.get("/api/screener", params={"month": "soon"}).status_code == 422
    assert client.get("/api/history", params={"symbol": "TCS", "expiry": "2026-12-29"}).status_code == 503


def test_payoff_what_if(client):
    now, later = (client.post("/api/payoff", json=body(leg(), **kw)).json() for kw in ({}, {"days_ahead": 3, "iv_shift": -0.02}))
    mid = len(now["curve"]) // 2
    assert later["curve"][mid]["scenario"] < now["curve"][mid]["scenario"] and later["curve"][mid]["at_expiry"] == now["curve"][mid]["at_expiry"]
    assert len(now["grid"]["pnl"]) == len(now["grid"]["moves"]) == 9 and len(now["grid"]["pnl"][0]) == len(now["grid"]["times"])


def test_payoff(client):
    r = client.post("/api/payoff", json=body(leg())).json()
    assert r["max_profit"] is None and r["max_loss"] < -160 * 65 and len(r["breakevens"]) == 1


def test_payoff_at_a_target(client):
    sold = leg(side="SELL")
    d = client.post("/api/payoff", json=body(sold, target=25_300, interval=50, charged=False)).json()
    assert d["target"] == 25_300 and d["target_expiry_pnl"] == pytest.approx(160.5 * 65) and d["max_profit"] == pytest.approx(160.5 * 65)
    assert [r["underlying"] for r in d["table"]] == [25_300 + 50 * i for i in range(-10, 11)]
    assert client.post("/api/payoff", json=body(sold, interval=0.001)).status_code == 422


def test_margin_needs_kite_only_when_something_is_sold(client):
    legs = lambda *x: {"symbol": "NIFTY", "legs": list(x)}  # noqa: E731
    assert client.post("/api/margin", json=legs(leg(lots=2))).json() == {"final": 0.0, "initial": 160.5 * 130, "source": None}
    r = client.post("/api/margin", json=legs(leg(), leg(side="SELL", strike=25500)))
    assert r.status_code == 503 and "Log in to Kite" in r.json()["detail"]


def test_past_price_of_a_set_of_trades(client):
    chain = client.get("/api/chain", params={"symbol": "NIFTY", "expiry": "2026-12-29"}).json()
    at = {r["strike"]: r for r in chain["rows"]}
    d = client.post("/api/strategy-prices", json={"symbol": "NIFTY", "legs": [leg(strike=25400), leg(strike=25500, side="SELL", lots=2)]}).json()
    assert d["every"] == "day" and [p["at"] for p in d["points"]] == ["2026-12-21", "2026-12-22"] and d["future"] == "2026-12-29"
    assert d["points"][-1]["price"] == pytest.approx(at[25400]["call"]["ltp"] - 2 * at[25500]["call"]["ltp"])
    assert d["points"][-1]["future"] == pytest.approx(25_465.2 * 1.001)
    none = client.post("/api/strategy-prices", json={"symbol": "NIFTY", "legs": [leg(strike=40000)]}).json()
    assert none["points"] == []


def test_symbol_info(client, root):
    d = client.get("/api/symbol-info", params={"symbol": "NIFTY"}).json()
    assert (d["day"], d["lot"], d["future_oi"], d["future_oi_before"]) == ("2026-12-22", 65, 1000, 1000)
    assert d["patterns"]["found"] == [] and client.get("/api/symbol-info", params={"symbol": "TCS"}).status_code == 503


def test_history_length(client):
    ask = lambda **kw: client.get("/api/history", params={"symbol": "NIFTY", "expiry": "2026-12-29", **kw})  # noqa: E731
    assert len(ask(years=5).json()["days"]) == 2 and ask(years=9).status_code == 422


@pytest.mark.parametrize("bad", [
    body(), body(*[leg()] * 21), body(leg(lots=0)), body(leg(side="HOLD")), body(leg(expiry="2026-12-01")),
    body(leg(iv=None)), body(leg(), now="2026-12-23T13:32:52"), body(leg(), spot=-1)])
def test_bad_positions_are_rejected(client, bad):
    assert client.post("/api/payoff", json=bad).status_code == 422


def test_signals_and_study(client, root):
    r = client.get("/api/signals", params={"symbol": "NIFTY"})
    assert r.status_code == 503 and "Log in to Kite" in r.json()["detail"]
    assert client.get("/api/signals", params={"symbol": "../x"}).status_code == 503
    CandleStore(root / "data" / "intraday").add("NIFTY", walk(days=12).one)
    d = client.get("/api/signals", params={"symbol": "NIFTY"}).json()
    assert d["live"] is False and d["stored"] == ["NIFTY"] and len(d["candles"]) == 150 and d["closed"].endswith("15:30:00+05:30")
    assert set(d["checks"]["long"]) == {"squeeze", "band", "previous", "rsi", "macd", "histogram"} and d["in_hours"] is False
    assert client.get("/api/study", params={"symbol": "NIFTY"}).status_code == 404
    file = root / "data" / "study" / "big_move.json"
    file.parent.mkdir(parents=True)
    file.write_text(json.dumps({p: {"trades": {"NIFTY": [1], "INFY": [2, 3]}} for p in ("dev", "held")}))
    assert client.get("/api/study", params={"symbol": "INFY"}).json()["held"]["trades"] == [2, 3]
    assert client.get("/api/study", params={"symbol": "TCS"}).json()["dev"]["trades"] == []


def test_there_is_no_route_that_could_trade(client):
    inner = next(r for r in client.app.routes if r.path == "/api").app
    routes = {(m, f"/api{r.path}") for r in inner.routes for m in getattr(r, "methods", None) or ()}
    assert {r for r in routes if r[0] not in ("GET", "HEAD")} == {
        ("POST", "/api/payoff"), ("POST", "/api/margin"), ("POST", "/api/strategy-prices"), ("POST", "/api/live-charts"), *(("POST", f"/api/insights/oi-{x}") for x in ("change", "total", "strikes", "options", "futures")),
        *(("POST", f"/api/insights/{x}") for x in PAGES),  # these only calculate or look up
        ("PUT", "/api/drafts"), ("PUT", "/api/desk")}  # these save a file on this computer
    assert not any(word in path for _, path in routes for word in ("order", "trade", "gtt", "position"))


class FakeKite:
    name, configured, connected = "Zerodha Kite", True, False

    @property
    def gives_prices(self):
        return self.connected

    def underlyings(self):
        raise DataUnavailable("Kite is down.")


def test_a_broken_kite_is_an_error_not_an_old_price(root):
    kite = FakeKite()
    kite.connected = True
    c = TestClient(create_app(root, MarketService(kite, None, EodStore(root / "x.sqlite"))))
    assert c.get("/api/underlyings").json() == {"detail": "Kite is down."}


def test_repo_ships_no_real_keys():
    text = (Path(__file__).parent.parent.parent / "app" / "fno" / "config" / "marketdata.env.example").read_text()
    assert all("=your_" in line for line in text.splitlines() if line and not line.startswith("#"))


def test_backtest_routes(client):
    pytest.importorskip("optopsy")
    known = client.get("/api/strategies").json()
    assert {"id": "long_calls", "name": "Long CE", "view": "Rise", "legs": [{"side": "BUY", "right": "CE", "quantity": 1, "delta": 0.5}]} in known["strategies"]
    q = {"symbol": "NIFTY", "strategy": "long_put_spread", "deltas": [0.25, 0.5]}
    r = client.get("/api/backtest", params=q).json()
    assert r["sessions"] == 2 and r["summary"] is None and r["trades"] == []  # no expiry has passed in two days
    assert client.get("/api/backtest", params={**q, "deltas": [0.5]}).json()["detail"].startswith("Bear PE spread needs 2 deltas")
    assert client.get("/api/backtest", params={**q, "symbol": "TCS"}).status_code == 503
    assert client.get("/api/backtest", params={**q, "exit_days": 5}).status_code == 422
    assert len(client.get("/api/backtest/compare", params={"symbol": "NIFTY", "since": "2026-12-22"}).json()) == len(known["strategies"])
    assert client.get("/api/backtest", params={**q, "since": "2026-12-22"}).json()["first"] == "2026-12-22"


def test_funds_need_a_login(client, root):
    assert client.get("/api/funds").status_code == 503
    kite = FakeKite()
    kite.connected, kite.funds = True, lambda: {"available": 99725.05}
    c = TestClient(create_app(root, MarketService(kite, None, EodStore(root / "data" / "eod.sqlite"))))
    assert c.get("/api/funds").json() == {"available": 99725.05}


def test_time_charts(client):
    e = "2026-12-29"
    legs = [{"right": "CE", "strike": 25450, "expiry": e, "lots": 1}, {"right": "PE", "strike": 25450, "expiry": e, "lots": -1}]
    ask = {"symbol": "NIFTY", "every": "1d", "strategies": [{}, {"expiry": e, "legs": legs}], "oi": {"expiries": [e], "strikes": [25450]}, "oi_change": {"expiries": [e]},
           "pcr": {}, "max_pain": {"expiry": e}, "futures": [], "futures_change": [], "iv": {"strikes": [25450, 25500]}, "ivp": {}, "vix": True,
           "by_strike": {"expiries": [e], "start": "2026-12-21"}}
    d = client.post("/api/live-charts", json=ask).json()
    assert d["at"] == ["2026-12-21", "2026-12-22"] and d["loading"] is None and d["atm"] == 25500 and d["expiries"][0] == e
    moving, fixed = d["strategies"]
    assert moving["strike"] == [25600, 25500] and fixed["price"][1] == pytest.approx(fixed["legs"][0][1] - fixed["legs"][1][1])
    assert d["oi"] == {"ce": [6500, 6500], "pe": [6500, 6500]} and d["oi_change"]["ce"] == [None, 0] and d["pcr"]["pcr"] == [1, 1]
    assert len(d["iv"]) == 2 and d["ivp"] == [None, None] and len(d["vix"]) == 2 and d["futures"] == [1000, 1000]
    assert (d["by_strike"]["start"], d["by_strike"]["end"], len(d["by_strike"]["strikes"])) == ("2026-12-21", "2026-12-22", len(d["by_strike"]["now"]["pe"]))
    assert "Log in to Kite" in client.post("/api/live-charts", json={**ask, "every": "5m"}).json()["detail"]
    assert client.post("/api/live-charts", json={**ask, "every": "2m"}).status_code == 422


def test_rolling_open_interest(client):
    ask = lambda **kw: client.post("/api/live-charts", json={"symbol": "NIFTY", "every": "1d", **kw}).json()  # noqa: E731
    x = ask(rolling={"options": ["week"], "futures": ["month"]}, future_price=True, by_strike={"expiries": None})
    n = len(x["at"])
    assert all(len(x["rolling"][k]) == n for k in ("ce", "pe", "pcr", "futures", "futures_change", "kinds")) and len(x["future_price"]) == n
    assert x["rolling"]["ce"][-1] and x["rolling"]["since"] == x["at"][0] and x["by_strike"]["expiries"] == x["expiries"]
    assert client.post("/api/live-charts", json={"symbol": "NIFTY", "every": "1d", "rolling": {"options": ["year"]}}).status_code == 422


def test_market_analysis(client, root):
    candles(root)
    d = client.get("/api/market-day").json()
    assert d["day"] == "2026-12-22" and d["days"][0]["for"] == "2026-12-23" and d["days"][1]["for"] == "2026-12-22" and d["days"][0]["change"] < 0
    assert [s["key"] for s in d["sections"]] == ["chart", "oi", "pcr", "participants", "futures", "stocks"]
    assert "closed at" in d["sections"][0]["lines"][0] and "not stored" in d["sections"][4]["lines"][0]
    assert client.get("/api/market-day", params={"day": "2026-12-20"}).status_code == 422  # a Sunday
    mine = client.get("/api/desk").json()
    mine["verdicts"] = [{"day": "2026-12-22", "verdict": "Weak below 25,600", "trades": ""}]
    assert client.put("/api/desk", json=mine).status_code == 200 and client.get("/api/desk").json()["verdicts"] == mine["verdicts"]
    mine = client.get("/api/desk").json()
    assert client.put("/api/desk", json={**mine, "verdicts": mine["verdicts"] * 2}).status_code == 422


def test_the_day_book_needs_a_login(client):
    for path in ("day-book", "stops", "alerts"):
        assert "Log in to Kite" in client.get(f"/api/{path}").json()["detail"]


def test_open_legs_need_a_login(client, root):
    assert "Log in to Kite" in client.get("/api/open-legs").json()["detail"]


def test_calendar(client, root):
    assert client.get("/api/calendar").status_code == 503
    at = "2026-12-23T16:00:00+05:30"
    (root / "data" / "calendar.json").write_text(json.dumps({
        "holidays": {"at": at, "data": {"2026-12-25": "Christmas"}},
        "results": {"at": at, "data": [{"day": "2027-01-12", "symbol": "NIFTY", "name": "Any"}]}}))
    page = client.get("/api/calendar").json()
    assert {"day": "2026-12-25", "country": "IN", "name": "Christmas"} in page["holidays"]
    assert page["stocks"][0]["price"] == 25465.2 and page["stocks"][0]["change"] == pytest.approx(25465.2 / 25562.55 - 1)
    assert page["economy_until"] == "2027-12-31" and len(page["economy"]) > 150
    assert client.get("/api/calendar/prices").json() == {}  # not logged in to Kite


def test_calendar_prices_with_kite_undo_a_split_on_its_day(root, monkeypatch):
    from app.fno.analysis.pricing import IST
    from app.fno.marketdata.kite import KiteData
    today = datetime.now(IST).date().isoformat()
    (root / "data" / "calendar.json").write_text(json.dumps({"actions": {"at": today, "data": [
        {"day": today, "symbol": "NIFTY", "name": "Any", "subject": "Bonus 1:1"}]}}))
    kite = KiteData(lambda: Login(True, "k", "t"), root / "cache")
    monkeypatch.setattr(KiteData, "gives_prices", property(lambda self: True))
    monkeypatch.setattr(kite, "_quotes", lambda keys: {"NSE:NIFTY 50": {"last_price": 101.0, "ohlc": {"close": 200.0}}})
    c = TestClient(create_app(root, MarketService(kite, None, EodStore(root / "data" / "eod.sqlite"))))
    assert c.get("/api/calendar/prices").json() == {"NIFTY": {"price": 101.0, "change": pytest.approx(0.01)}}


def test_expiry_ideas(client):
    d = client.get("/api/expiry-ideas", params={"symbol": "NIFTY"}).json()
    assert d["expiry"] == "2026-12-29" and d["days"][0] == "2026-12-22" and d["days"][-1] == "2026-12-29" and set(d["ideas"]) == {"bullish", "bearish", "neutral"}
    assert client.get("/api/expiry-ideas", params={"symbol": "RELIANCE"}).status_code == 503


def test_wizard(client):
    ask = {"symbol": "NIFTY", "view": "above", "low": 1, "day": "2026-12-29"}
    price = client.get("/api/chain", params={"symbol": "NIFTY", "expiry": "2026-12-29"}).json()["spot"]
    d = client.get("/api/wizard", params={**ask, "low": price}).json()
    assert d["expiries"][0] == "2026-12-29" and d["price"] == price and isinstance(d["trades"], list) and all(t["profit"] > 0 for t in d["trades"])
    for wrong in ({"day": "2026-12-22"}, {"day": "2040-01-01"}, {"view": "between"}, {"view": "between", "high": 0.5}, {"high": 5}, {"low": 0}, {"view": "up"}):
        assert client.get("/api/wizard", params={**ask, **wrong}).status_code == 422, wrong


def candles(root, days=260):
    """A year of rising daily NIFTY candles, each spanning 40 points, with one deep fall at the end."""
    day, out = date(2026, 12, 22), []
    while len(out) < days:
        if day.weekday() < 5:
            out.append(day.isoformat())
        day -= timedelta(days=1)
    rows = [("NIFTY", d, x := 20_000 + 10 * i, x + 20, x - 20 if i < days - 1 else x - 400, x + 5 if i < days - 1 else x - 380) for i, d in enumerate(reversed(out))]
    with sqlite3.connect(root / "data" / "eod.sqlite") as db:  # the store itself keeps candles only for days it has a session of
        db.executemany("insert into candles (symbol, day, open, high, low, close) values (?,?,?,?,?,?)", rows)


def test_technical_signals(client, root):
    candles(root)
    d = client.get("/api/technical").json()
    assert d["day"] == "2026-12-22" and d["live"] is False and set(d["symbols"]) == {"NIFTY"} and d["symbols"]["NIFTY"]["sector"] == "Index"
    today = [(r["kind"], r["name"]) for r in d["rows"] if r["frame"] == "D" and r["day"] == "2026-12-22"]
    assert ("ma", "50") in today and ("ma", "200") not in today  # the fall reached the 50-day average only
    ask = {"symbol": "NIFTY", "frame": "D", "kind": "ma", "name": "50"}
    r = client.get("/api/technical/record", params=ask).json()
    assert r["signals"] == ["2026-12-22"] and r["times"] == 0 and r["rose"] is None and len(r["candles"]) == len(r["average"]) == 90
    assert client.get("/api/technical/record", params={**ask, "name": "60"}).status_code == 422
    assert client.get("/api/technical/record", params={**ask, "symbol": "TCS"}).status_code == 503
    assert "Log in to Kite" in client.get("/api/technical/hours").json()["detail"]


def test_todays_candle_from_kite_joins_the_signals(root):
    candles(root)
    kite = FakeKite()
    kite.connected, kite.days = True, lambda names: {"NIFTY": {"day": "2026-12-23", "bar": (22_000, 22_700, 20_000, 22_050), "before": 22_210, "volume": 0, "token": 1}}
    kite.month = lambda names, month: (_ for _ in ()).throw(DataUnavailable("Kite is down."))
    c = TestClient(create_app(root, MarketService(kite, None, EodStore(root / "data" / "eod.sqlite"))))
    d = c.get("/api/technical").json()
    assert d["live"] and d["day"] == "2026-12-23" and {r["name"] for r in d["rows"] if r["day"] == "2026-12-23" and r["frame"] == "D" and r["kind"] == "ma"} == {"50", "100", "200"}
    assert d["symbols"]["NIFTY"]["price"] == 22_050
    s = c.get("/api/screener").json()  # one part failed, so the whole page says it shows closes
    assert s["live"] is False and "Kite is down." in s["note"] and s["rows"][0]["close"] == 25_465.2


def test_desk_is_saved_and_guarded(client, root):
    empty = {"revision": 0, "lists": [{"name": f"Watchlist {n}", "items": []} for n in range(1, 11)], "last": 0, "notes": [], "groups": [], "manual": {}, "verdicts": []}
    name = {"id": "n1", "symbol": "M&M", "name": "", "legs": []}
    pair = {"id": "p1", "symbol": "NIFTY", "name": "Spread", "legs": [{"symbol": "NIFTY", "right": "CE", "strike": 25400.0, "expiry": "2026-12-29", "lots": n, "lot_size": 65} for n in (1, -1)]}
    assert client.get("/api/desk").json() == empty
    d = {**empty, "lists": [{"name": "Mine", "items": [name, pair]}, *empty["lists"][1:]], "last": 3, "notes": [{"id": "a1b2c3d4", "symbol": "NIFTY", "day": "2026-12-23", "text": "Held 25,400"}],
         "groups": [{"id": "g1b2c3d4", "name": "Spread", "keys": ["NIFTY|2026-12-29|CE|25400.0|NRML"]}], "manual": {"NIFTY": -1200.5}}
    assert client.put("/api/desk", json=d).json() == {"revision": 1}
    assert client.get("/api/desk").json() == {**d, "revision": 1} and (root / "data" / "desk.json").exists()
    assert client.put("/api/desk", json=d).status_code == 409  # an older page may not undo it
    cut = {**pair["legs"][0], "right": "FUT"}
    for bad in ({"lists": d["lists"][:9]}, {"last": 10}, {"lists": [d["lists"][0]] * 10}, {"lists": [{"name": "x", "items": [{**pair, "legs": [cut]}]}, *d["lists"][1:]]}, {"watchlist": ["NIFTY"]}, {"manual": {"NIFTY": 1e12}}, {"notes": d["notes"] * 2}, {"extra": 1}):
        assert client.put("/api/desk", json={**d, "revision": 1, **bad}).status_code == 422


def test_the_old_watchlist_becomes_the_first_list(client, root):
    from app.fno.web.desk import DeskStore
    f = root / "data" / "desk.json"
    old = {"revision": 7, "watchlist": ["NIFTY", "M&M", "NIFTY"], "notes": [{"id": "a1", "symbol": "NIFTY", "day": "2026-12-23", "text": "x"}], "groups": [], "manual": {"NIFTY": 5.0}}
    f.write_text(json.dumps(old))
    d = client.get("/api/desk").json()
    assert [i["symbol"] for i in d["lists"][0]["items"]] == ["NIFTY", "M&M"] and len(d["lists"]) == 10 and not any(x["items"] for x in d["lists"][1:])
    assert (d["revision"], d["notes"], d["manual"]) == (7, old["notes"], old["manual"]) and json.loads(f.read_text()) == old  # reading changes nothing
    assert client.put("/api/desk", json=d).json() == {"revision": 8} and json.loads(f.with_suffix(".json.bak").read_text()) == old
    assert DeskStore(f).load().lists[0].items[1].symbol == "M&M"


def test_watchlist_prices(client, root):
    def leg(right, strike, lots, expiry="2026-12-29", size=65):
        return {"symbol": "NIFTY", "right": right, "strike": strike, "expiry": expiry, "lots": lots, "lot_size": size}
    items = [{"id": "n", "symbol": "NIFTY"}, {"id": "x", "symbol": "TCS"}, {"id": "ce", "symbol": "NIFTY", "legs": [leg("CE", 25_400, 1)]},
             {"id": "spread", "symbol": "NIFTY", "name": "Spread", "legs": [leg("CE", 25_400, 1), leg("PE", 25_400, -2)]}, {"id": "gone", "symbol": "NIFTY", "legs": [leg("CE", 99_000, 1)]},
             {"id": "mixed", "symbol": "NIFTY", "legs": [leg("CE", 25_400, 1), leg("PE", 25_400, 1, size=75)]}]
    d = client.get("/api/desk").json()
    d["lists"][1]["items"] = items
    assert client.put("/api/desk", json=d).status_code == 200
    assert client.get("/api/watch").json()["items"] == {} and client.get("/api/watch", params={"list": 11}).status_code == 422
    got = client.get("/api/watch", params={"list": 2}).json()["items"]
    ce, pe = got["ce"]["price"], got["mixed"]["legs"][1]["price"]
    assert ce > 0 and got["ce"]["per_share"] and got["spread"]["price"] == pytest.approx(ce - 2 * pe)
    assert not got["mixed"]["per_share"] and got["mixed"]["price"] == pytest.approx(65 * ce + 75 * pe)
    assert got["gone"]["price"] is None and "No price" in got["gone"]["note"] and got["x"]["price"] is None and "No prices" in got["x"]["note"]


def test_a_watched_name_opened_and_its_candles(client, root):
    candles(root)
    d = client.get("/api/watch/about", params={"symbol": "NIFTY"}).json()
    assert d["expiry"] == "2026-12-29" and d["pcr"] == 1 and d["max_pain"] and {"strike", "ce", "pe"} == set(d["oi"][0])
    days, weeks = (client.get("/api/candles", params={"symbol": "NIFTY", "frame": f}).json() for f in "DW")
    assert days[-1][0] == "2026-12-22" and len(days[-1]) == 5 and len(weeks) < len(days) / 4 and weeks[-1][4] == days[-1][4]
    assert client.get("/api/candles", params={"symbol": "TCS"}).status_code == 503 and client.get("/api/candles", params={"symbol": "NIFTY", "frame": "H"}).status_code == 422


def test_open_legs_are_valued(client, root):
    assert "Log in to Kite" in client.get("/api/open-legs/worth").json()["detail"]
