"""Draft portfolios: average-cost accounting, valuing, saving, and futures in the payoff."""
import json
from datetime import date, datetime, timedelta

import pytest

from app.fno.analysis.drafts import Order, net_positions, value
from app.fno.analysis.payoff import Leg, analyse_payoff
from app.fno.analysis.pricing import IST
from app.fno.config import CostConfig
from app.fno.costs import Fill, futures_costs
from app.fno.instruments import Side
from app.fno.marketdata.eod import EodStore, read_session
from app.fno.marketdata.models import DataUnavailable
from app.fno.marketdata.service import MarketService
from tests.fno.test_eod import session_rows

CFG = CostConfig()
NOW = datetime(2026, 12, 23, 13, 30, tzinfo=IST)
EXP, NEXT, PAST = date(2026, 12, 29), date(2027, 1, 25), date(2026, 12, 22)


def order(side, lots, price, minute=0, right="CE", strike=25_400, expiry=EXP, symbol="NIFTY", lot=65):
    return Order(symbol, right, strike, expiry, side, lots, lot, price, NOW + timedelta(minutes=minute))


@pytest.fixture
def service(tmp_path):
    store = EodStore(tmp_path / "eod.sqlite")
    for day, spot in ((date(2026, 12, 21), 25_562.55), (PAST, 25_465.2)):
        store.add("NSE", day, read_session(session_rows(day, spot=spot), "NSE", day))
    return MarketService(None, None, store)


@pytest.mark.parametrize("orders, qty, avg, booked", [
    ([order("SELL", 1, 100), order("SELL", 1, 200, 1)], -130, 150, 0),
    ([order("SELL", 2, 100), order("BUY", 1, 60, 1)], -65, 100, 40 * 65),  # part exit keeps the average
    ([order("BUY", 1, 100), order("SELL", 1, 130, 1)], 0, 0, 30 * 65),
    ([order("BUY", 1, 100), order("SELL", 3, 130, 1)], -130, 130, 30 * 65),  # flips to sold at the new price
    ([order("BUY", 1, 60, 5), order("SELL", 1, 100, 0)], 0, 0, 40 * 65),  # by time, not by place in the list
])
def test_average_cost(orders, qty, avg, booked):
    n, = net_positions(orders, CFG)
    assert (n.qty, pytest.approx(n.booked)) == (qty, booked) and n.avg == pytest.approx(avg if qty else n.avg)
    assert n.charges > 20 * len(orders)


def test_values_match_the_chain(service):
    r = value({"s": [order("SELL", 2, 300)]}, service, NOW, CFG)
    p, = r["positions"]["s"]
    ltp = next(q.ltp for q in service.chain("NIFTY", EXP).chain.quotes if (q.strike, q.right) == (25_400, "CE"))
    assert p["price"] == ltp and p["unbooked"] == pytest.approx((300 - ltp) * 130) and p["booked"] == 0
    assert p["delta"] < 0 < p["theta"] and p["vega"] < 0 and not p["expired"]  # a seller gains from time
    u = r["underlyings"]["NIFTY"]
    assert u["spot"] == 25_465.2 and u["live"] is False and EXP in u["forwards"] and r["errors"] == []


def test_expired_contracts_settle_at_the_exchange_close(service):
    r = value({"s": [order("SELL", 1, 50, right="PE", strike=25_600, expiry=PAST), order("BUY", 1, 9, strike=25_600, expiry=PAST),
                     order("BUY", 1, 25_000, right="FUT", strike=0, expiry=PAST), order("BUY", 1, 5, expiry=date(2026, 12, 15))]},
              service, NOW, CFG)
    by = {(p["right"], str(p["expiry"])): p for p in r["positions"]["s"]}
    assert by["PE", "2026-12-22"]["price"] == pytest.approx(134.8) and by["PE", "2026-12-22"]["expired"]
    assert by["CE", "2026-12-22"]["price"] == 0 and by["FUT", "2026-12-22"]["unbooked"] == pytest.approx(465.2 * 65)
    assert by["CE", "2026-12-15"]["unbooked"] is None and "No closing price" in by["CE", "2026-12-15"]["note"]


def test_one_missing_name_does_not_hide_the_rest(service):
    r = value({"a": [order("BUY", 1, 5, symbol="TCS")], "b": [order("BUY", 1, 5)], "c": []}, service, NOW, CFG)
    assert r["positions"]["a"][0]["price"] is None and r["positions"]["b"][0]["price"] and r["positions"]["c"] == []
    assert "TCS" in r["errors"][0] and "TCS" not in r["underlyings"]


def test_futures_prices(service):
    f, = service.futures("NIFTY")
    assert (f.expiry, f.lot_size) == (EXP, 65) and f.ltp == pytest.approx(25_465.2 * 1.001) and f.prev_close == pytest.approx(25_562.55 * 1.001)
    p, = value({"s": [order("SELL", 1, 25_600, right="FUT", strike=0)]}, service, NOW, CFG)["positions"]["s"]
    assert p["delta"] == -65 and p["theta"] == 0 and p["unbooked"] == pytest.approx((25_600 - f.ltp) * 65)
    with pytest.raises(DataUnavailable):
        service.futures("TCS")


def test_futures_costs_by_hand():
    sell, buy = (futures_costs(Fill(NOW.date(), s, 25_000, 65), CFG) for s in (Side.SELL, Side.BUY))
    assert sell.stt == pytest.approx(1_625_000 * 0.0005) and buy.stt == 0 and buy.stamp == 33  # 32.50 to the nearest rupee
    assert futures_costs(Fill(date(2026, 3, 31), Side.SELL, 25_000, 65), CFG).stt == pytest.approx(325)


def fut(side, entry=25_440):
    return Leg("FUT", side, 0, EXP, 1, 65, entry)


def test_futures_payoff():
    long, short = (analyse_payoff([fut(s)], 25_410, NOW, atm_iv=0.12) for s in ("BUY", "SELL"))
    assert long.max_profit is None and long.max_loss < -25_000 * 65 and short.max_loss is None and short.max_profit > 0
    assert 25_440 < long.breakevens[0] < 25_460 and long.net_premium == 0 and long.delta == pytest.approx(65, rel=0.01)
    assert any("futures" in w for w in short.warnings)


def test_covered_call_caps_the_gain():
    r = analyse_payoff([fut("BUY"), Leg("CE", "SELL", 25_600, EXP, 1, 65, 80, 0.12)], 25_410, NOW, atm_iv=0.12)
    assert 0 < r.max_profit < (160 + 80) * 65 and r.max_loss < 0


# ---------- saving ----------

@pytest.fixture
def client(tmp_path, service):
    pytest.importorskip("httpx")
    from fastapi.testclient import TestClient

    from tests.fno.site import create_app
    return TestClient(create_app(tmp_path, service))


def doc(revision=0, **kw):
    o = {"id": "o1", "symbol": "NIFTY", "right": "CE", "strike": 25400, "expiry": "2026-12-29", "side": "SELL", "lots": 2,
         "lot_size": 65, "price": 193.5, "at": "2026-12-22T10:00:00+05:30", **kw}
    stamp = "2026-12-22T10:00:00+05:30"
    return {"revision": revision, "portfolios": [{"id": "p1", "name": "Options", "created": stamp, "updated": stamp,
                                                  "strategies": [{"id": "s1", "name": "Selling CE", "notes": "", "orders": [o]}]}]}


def test_save_and_value(client, tmp_path):
    assert client.get("/api/drafts").json() == {"revision": 0, "portfolios": []}
    assert client.put("/api/drafts", json=doc()).json() == {"revision": 1}
    assert client.get("/api/drafts").json()["portfolios"][0]["strategies"][0]["orders"][0]["price"] == 193.5
    assert client.get("/api/drafts/values").json()["positions"]["s1"][0]["qty"] == -130
    assert client.get("/api/drafts/values", params={"portfolio": "other"}).json()["positions"] == {}
    assert client.put("/api/drafts", json=doc()).status_code == 409  # a stale tab cannot overwrite
    assert client.put("/api/drafts", json=doc(1, lots=5)).json() == {"revision": 2}
    assert json.loads((tmp_path / "data" / "drafts.json.bak").read_text())["revision"] == 1
    assert client.get("/api/futures", params={"symbol": "NIFTY"}).json()[0]["lot_size"] == 65


@pytest.mark.parametrize("bad", [{"strike": 0}, {"right": "FUT"}, {"lots": 0}, {"side": "HOLD"}, {"symbol": "a b"},
                                 {"at": "2026-12-22T10:00:00"}, {"at": "2024-01-01T10:00:00+05:30"}, {"extra": 1}, {"id": "<x>"}])
def test_bad_orders_are_refused(client, bad):
    assert client.put("/api/drafts", json=doc(**bad)).status_code == 422


def test_a_damaged_file_is_kept(client, tmp_path):
    f = tmp_path / "data" / "drafts.json"
    f.parent.mkdir(exist_ok=True)
    f.write_text("{oops")
    assert client.get("/api/drafts").status_code == 503 and client.put("/api/drafts", json=doc()).status_code == 503
    assert f.read_text() == "{oops"


def test_broker_positions_are_valued_with_todays_charges(service):
    from app.fno.analysis.drafts import held
    p = {"symbol": "NIFTY", "right": "CE", "strike": 25_400.0, "expiry": EXP, "lot_size": 65, "quantity": -65, "average": 300.0, "last": 160.0, "pnl": 0, "product": "NRML",
         "booked": 0.0, "today": {"buy": (0, 0.0), "sell": (65, 19_500.0)}}
    shut = {**p, "right": "PE", "quantity": 0, "average": 0.0, "last": None, "booked": -975.0, "product": "MIS", "today": {"buy": (0, 0.0), "sell": (0, 0.0)}}
    d = held({"rows": [p, shut], "others": 3, "shares": [{"symbol": "INFY"}]}, service, NOW, CFG)
    sold, gone = d["rows"]
    assert sold["unbooked"] == pytest.approx(140 * 65) and sold["price"] == 160 and sold["key"].endswith("|CE|25400|NRML") and sold["charges"] > 20 and sold["theta"] > 0
    assert (gone["qty"], gone["booked"], gone["unbooked"], gone["charges"], gone["product"]) == (0, -975, 0, 0, "MIS")
    assert sold["parts"]["brokerage"] == 20 and sum(sold["parts"].values()) == pytest.approx(sold["charges"]) and not any(gone["parts"].values()) and d["shares"] == [{"symbol": "INFY"}]
    assert d["others"] == 3 and d["underlyings"]["NIFTY"]["spot"] == 25_465.2
