import json
import urllib.parse
from datetime import date, datetime

import pytest

from app.fno.analysis.pricing import IST
from app.fno.marketdata.dhan import DhanData, session_time
from app.fno.marketdata.eod import EodStore, read_session
from app.fno.marketdata.http import Response, Throttle
from app.fno.marketdata.kite import KiteData
from app.fno.marketdata.models import DataUnavailable, Login
from app.fno.marketdata.service import MarketService
from tests.fno.test_eod import session_rows

NOW = datetime(2026, 12, 23, 13, 30, tzinfo=IST)
EXP = date(2026, 12, 29)
NO_WAIT = Throttle(0)
HEAD = "instrument_token,exchange_token,tradingsymbol,name,last_price,expiry,strike,tick_size,lot_size,instrument_type,segment,exchange\n"
NFO = HEAD + "\n".join([
    "1,1,NIFTY26DEC25400CE,NIFTY,0,2026-12-29,25400,0.05,65,CE,NFO-OPT,NFO",
    "2,2,NIFTY26DEC25400PE,NIFTY,0,2026-12-29,25400,0.05,65,PE,NFO-OPT,NFO",
    "3,3,NIFTY26DEC30000CE,NIFTY,0,2026-12-29,30000,0.05,65,CE,NFO-OPT,NFO",
    "4,4,NIFTY26DECFUT,NIFTY,0,2026-12-29,0,0.05,65,FUT,NFO-FUT,NFO",
    "5,5,NIFTY26NOV25400CE,NIFTY,0,2026-11-24,25400,0.05,65,CE,NFO-OPT,NFO",
    "6,6,M&M26DEC3000CE,M&M,0,2026-12-29,3000,0.05,200,CE,NFO-OPT,NFO",
    "7,7,FINNIFTY26DEC27000CE,FINNIFTY,0,2026-12-29,27000,0.05,60,CE,NFO-OPT,NFO",
]) + "\n"


def q(price, bid=None, ask=None, oi=0, stamp="2026-12-23 13:29:58"):
    side = lambda p: [{"price": p or 0, "quantity": 0, "orders": 0}]  # noqa: E731
    return {"last_price": price, "timestamp": stamp, "last_trade_time": "2026-12-23 13:29:50", "oi": oi,
            "volume": 10, "ohlc": {"open": 1, "high": 1, "low": 1, "close": 200}, "depth": {"buy": side(bid), "sell": side(ask)}}


QUOTES = {"NSE:NIFTY 50": q(25410), "NFO:NIFTY26DEC25400CE": q(160, 159.9, 160.1, 500),
          "NFO:NIFTY26DEC25400PE": q(115, 114.9, 115.1, 900), "NFO:NIFTY26DECFUT": q(25444), "NSE:INDIA VIX": q(13.2)}


class FakeKite:
    def __init__(self):
        self.calls, self.fail = [], None

    def __call__(self, method, url, headers, body=None, timeout=20):
        path = urllib.parse.urlparse(url)
        self.calls.append((method, path.path, headers, body, path.query))
        if self.fail:
            return Response(*self.fail)
        if path.path == "/session/token":
            return Response(200, b'{"status":"success","data":{"access_token":"tok"}}')
        if path.path.startswith("/instruments/"):
            return Response(200, (NFO if path.path.endswith("NFO") else HEAD).encode())
        keys = [v for _, v in urllib.parse.parse_qsl(path.query)]
        assert len(keys) <= 500
        return Response(200, json.dumps({"status": "success", "data": {k: QUOTES[k] for k in keys if k in QUOTES}}).encode())


@pytest.fixture
def kite(tmp_path):
    fake = FakeKite()
    held = [Login(True, "key")]
    k = KiteData(lambda: held[0], tmp_path / "cache", fake, lambda: NOW, NO_WAIT)
    k.fake = fake
    k.log_in = lambda token="tok": held.__setitem__(0, Login(True, "key", token))
    return k


def test_kite_uses_the_login_it_is_given(kite):
    assert kite.configured and not kite.connected and not kite.gives_prices and not kite.fake.calls
    kite.log_in()
    assert kite.connected and kite.gives_prices
    assert kite.fake.calls[-1][2]["Authorization"] == "token key:tok"


def test_a_key_without_the_data_plan_is_an_account_but_not_a_source_of_prices(kite):
    kite.log_in()
    kite.fake.fail = (403, b'{"status":"error","error_type":"PermissionException","message":"Insufficient permission for that call."}')
    assert not kite.gives_prices and kite.connected
    kite.fake.fail = None
    n = len(kite.fake.calls)
    assert not kite.gives_prices and len(kite.fake.calls) == n  # asked once for each login
    kite.log_in("next")
    assert kite.gives_prices


def test_kite_being_busy_says_nothing_about_the_plan(kite):
    kite.log_in()
    kite.fake.fail = (429, b"{}")
    assert kite.gives_prices
    kite.fake.fail = None
    assert kite.gives_prices


def test_kite_chain(kite):
    kite.log_in()
    c = kite.chain("NIFTY", EXP)
    assert (c.spot, c.vix, c.prev_close, c.vix_prev, c.today) == (25410, 13.2, 200, 200, (1, 1, 1))
    assert c.future.ltp == 25444 and c.future.expiry == EXP
    assert [x.symbol for x in c.quotes] == ["NIFTY26DEC25400CE", "NIFTY26DEC25400PE"]  # 30000CE had no quote
    assert (c.quotes[0].bid, c.quotes[0].ask, c.quotes[0].oi, c.quotes[0].lot_size) == (159.9, 160.1, 500, 65)
    assert c.captured_at == datetime(2026, 12, 23, 13, 29, 58, tzinfo=IST)
    assert c.live and c.expiries == (EXP,)  # November contract is gone


def test_kite_lists_our_indices_and_stocks_only(kite):
    kite.log_in()
    assert [u.symbol for u in kite.underlyings()] == ["NIFTY", "BANKNIFTY", "SENSEX", "M&M"]


def test_kite_instruments_downloaded_once_a_day(kite):
    kite.log_in()
    for _ in range(3):
        kite.expiries("NIFTY")
    assert sum("/instruments/" in c[1] for c in kite.fake.calls) == 1


def test_kites_list_of_contracts_is_the_day_befores_until_half_past_eight(kite, monkeypatch):
    kite.log_in()
    lists = lambda: sum("/instruments/" in c[1] for c in kite.fake.calls)  # noqa: E731
    for hour, minute, files, asked in ((1, 0, "2026-12-22", 1), (8, 29, "2026-12-22", 1), (8, 30, "2026-12-23", 2), (13, 0, "2026-12-23", 2)):
        monkeypatch.setattr(kite, "_now", lambda h=hour, m=minute: datetime(2026, 12, 23, h, m, tzinfo=IST))
        assert kite.expiries("NIFTY") == [EXP]
        assert [p.name for p in kite.cache_dir.glob("kite_NFO_*")] == [f"kite_NFO_{files}.csv"] and lists() == asked


def test_kite_candles_of_every_length_stay_within_the_days_of_one_request(kite, monkeypatch):
    kite.log_in()
    asked = []
    monkeypatch.setattr(kite, "_http", lambda m, url, *a, **k: asked.append(dict(urllib.parse.parse_qsl(urllib.parse.urlparse(url).query))) or Response(200, b'{"data":{"candles":[]}}'))
    for minutes, most in ((1, 60), (5, 100), (15, 200), (30, 200), (60, 400)):
        asked.clear()
        kite.past(7, minutes, date(2025, 1, 1), date(2026, 12, 23))
        days = [(date.fromisoformat(q["from"][:10]), date.fromisoformat(q["to"][:10])) for q in asked]
        assert all((b - a).days < most for a, b in days) and days[0][0] == date(2025, 1, 1) and days[-1][1] == date(2026, 12, 23)
        assert all((b[0] - a[1]).days == 1 for a, b in zip(days, days[1:]))


def test_a_firewall_page_does_not_end_the_kite_login(kite):
    kite.log_in()
    kite.fake.fail = (403, b"<html>Just a moment</html>")
    with pytest.raises(DataUnavailable):
        kite.chain("NIFTY", EXP)
    assert kite.connected


def test_kite_expired_login_is_forgotten(kite):
    kite.log_in()
    kite.fake.fail = (403, b'{"status":"error","error_type":"TokenException","message":"bad"}')
    with pytest.raises(DataUnavailable, match="Log in again"):
        kite.chain("NIFTY", EXP)
    assert not kite.connected


@pytest.mark.parametrize("path", ["/orders/regular", "/orders/regular/123", "/orders/123", "/trades", "/gtt/triggers/123", "/alerts/abc", "/alerts/abc/history", "/portfolio/holdings", "/user/margins"])
def test_no_client_can_reach_trading_endpoints(kite, tmp_path, path):
    kite.log_in()
    n = len(kite.fake.calls)
    with pytest.raises(ValueError, match="not a market-data endpoint"):
        kite._raw("POST", path)
    with pytest.raises(ValueError, match="not a market-data endpoint"):
        DhanData(lambda: Login(True, "c", "t"), tmp_path, kite.fake, lambda: NOW, NO_WAIT)._post(path, {})
    with pytest.raises(ValueError, match="not a market-data endpoint"):
        kite._raw("POST", "/instruments/historical/256265/minute")
    with pytest.raises(ValueError, match="not a market-data endpoint"):
        kite._raw("GET", "/instruments/historical/256265/minute/../../../orders")
    with pytest.raises(ValueError, match="not a market-data endpoint"):
        kite._raw("GET", path)
    with pytest.raises(ValueError, match="not a market-data endpoint"):
        kite._raw("POST", "/user/margins/equity")  # reading the free funds is the only thing allowed there
    for method in ("POST", "PUT", "DELETE", "PATCH", "get"):  # these can be looked at but not changed
        for seen in ("/portfolio/positions", "/orders", "/gtt/triggers", "/alerts"):
            with pytest.raises(ValueError, match="not a market-data endpoint"):
                kite._raw(method, seen)
    for tail in ("/orders?variety=regular", "/orders/", "/orders/../portfolio/holdings", "/alerts#x"):
        with pytest.raises(ValueError, match="not a market-data endpoint"):
            kite._raw("GET", tail)
    assert len(kite.fake.calls) == n


def test_kite_funds_keep_only_the_free_amount(kite, monkeypatch):
    kite.log_in()
    reply = {"data": {"enabled": True, "net": 99725.05, "available": {"cash": 245431.6}, "utilised": {"debits": 145706.55}}}
    monkeypatch.setattr(kite, "_http", lambda m, url, *a, **k: Response(200, json.dumps(reply).encode()) if (m, url) == ("GET", "https://api.kite.trade/user/margins/equity") else None)
    assert kite.funds() == {"available": 99725.05}
    reply["data"] = {}
    with pytest.raises(DataUnavailable, match="free funds"):
        kite.funds()


def answers(kite, monkeypatch, **replies):
    """Kite with invented replies for some paths, given by their last part. Returns every request made."""
    kite.log_in()
    fake, asked = kite._http, []
    def http(method, url, *a, **k):
        asked.append((method, url))
        name = urllib.parse.urlparse(url).path.rsplit("/", 1)[-1]
        return Response(200, json.dumps({"data": replies[name]}).encode()) if name in replies else fake(method, url, *a, **k)
    monkeypatch.setattr(kite, "_http", http)
    return asked


def test_kite_orders_of_the_day(kite, monkeypatch):
    def order(n, name="NIFTY26DEC25400CE", status="COMPLETE", x="NFO", **kw):
        return {"placed_by": "AB1234", "account_id": "AB1234", "order_id": str(n), "exchange": x, "tradingsymbol": name, "status": status, "order_timestamp": f"2026-12-23 10:0{n}:00", "transaction_type": "BUY",
                "product": "NRML", "order_type": "LIMIT", "variety": "regular", "quantity": 195, "filled_quantity": 195, "price": 134, "trigger_price": 0, "average_price": 133.5, "status_message": None, **kw}
    rows = [order(1), order(2, status="CANCELLED", filled_quantity=0, average_price=0), order(3, status="TRIGGER PENDING", order_type="SL", trigger_price=120, filled_quantity=0, average_price=0),
            order(4, status="PUT ORDER REQ RECEIVED", filled_quantity=0), order(5, "INFY", "REJECTED", "NSE", status_message="Not enough funds"), order(6, "FINNIFTY26DEC27000CE")]
    asked = answers(kite, monkeypatch, orders=rows, quote={"NFO:NIFTY26DEC25400CE": {"last_price": 197.5}})
    got = kite.day_orders()
    assert [r["state"] for r in got] == ["done", "rejected", "open", "waiting", "cancelled", "done"] and got[0]["id"] == "6"
    first = got[-1]
    assert (first["symbol"], first["right"], first["strike"], first["expiry"], first["lot_size"], first["last"], first["average"]) == ("NIFTY", "CE", 25_400, EXP, 65, 197.5, 133.5)
    assert got[1]["symbol"] == "INFY" and got[1]["right"] is None and got[1]["message"] == "Not enough funds" and got[3]["trigger"] == 120
    assert "AB1234" not in str(got) and {m for m, url in asked if "orders" in url} == {"GET"}
    from app.fno.analysis.daybook import priced
    from app.fno.config import CostConfig
    costs = priced([first, got[1], got[4]], NOW.date(), CostConfig())
    assert costs[0]["parts"]["brokerage"] == 20 and costs[1]["parts"] is None and costs[2]["parts"] is None


def test_charges_of_the_saved_day_book():
    """Sensibull showed 218.99 for these four orders on 23 December 2026."""
    from app.fno.analysis.daybook import priced
    from app.fno.config import CostConfig
    fill = lambda side, price: {"exchange": "NFO", "right": "CE", "side": side, "filled": 195, "average": price}  # noqa: E731
    costs = [r["parts"] for r in priced([fill("SELL", 152), fill("BUY", 134), fill("SELL", 117.45), fill("BUY", 130.5)], date(2026, 12, 23), CostConfig())]
    assert sum(sum(c.values()) for c in costs) == pytest.approx(218.99, abs=0.01) and sum(c["stt"] for c in costs) == pytest.approx(78.81, abs=0.01)


def test_kite_stops_and_alerts(kite, monkeypatch):
    leg = {"exchange": "NFO", "tradingsymbol": "NIFTY26DEC25400CE", "product": "NRML", "order_type": "LIMIT", "transaction_type": "SELL", "quantity": 65, "price": 90, "result": None}
    stop = {"id": 7, "user_id": "AB1234", "type": "two-leg", "status": "active", "created_at": "2026-12-22 10:00:00", "expires_at": "2027-12-22 00:00:00", "meta": None,
            "condition": {"exchange": "NFO", "tradingsymbol": "NIFTY26DEC25400CE", "last_price": 130, "trigger_values": [91, 210]}, "orders": [leg, {**leg, "price": 209}]}
    alert = {"uuid": "a", "user_id": "AB1234", "name": "HCLTECH", "type": "simple", "status": "enabled", "disabled_reason": "", "lhs_exchange": "NSE", "lhs_tradingsymbol": "HCLTECH", "lhs_attribute": "LastTradedPrice", "operator": ">=",
             "rhs_type": "constant", "rhs_constant": 1500, "alert_count": 2, "created_at": "2026-12-01 10:00:00", "updated_at": "2026-12-02 10:00:00"}
    ato = {**alert, "uuid": "b", "type": "ato", "status": "disabled", "rhs_type": "instrument", "rhs_exchange": "INDICES", "rhs_tradingsymbol": "NIFTY 50", "rhs_attribute": "DayOpen",
           "basket": {"items": [{"exchange": "NFO", "tradingsymbol": "NIFTY26DEC25400CE", "params": {"transaction_type": "SELL", "quantity": 65, "price": 0, "order_type": "MARKET", "product": "NRML"}}]}}
    asked = answers(kite, monkeypatch, triggers=[{**stop, "id": 6, "status": "cancelled"}, stop], alerts=[alert, ato, {**alert, "uuid": "c", "status": "deleted"}], quote={"NFO:NIFTY26DEC25400CE": {"last_price": 131}})
    active, old = kite.stops()
    assert (active["id"], active["status"], active["strike"], active["last"], active["triggers"], [x["price"] for x in active["legs"]]) == ("7", "active", 25_400, 131, [91, 210], [90, 209]) and old["status"] == "cancelled"
    one, two = kite.price_alerts()
    assert (one["value"], one["right"], one["acts"], one["enabled"], one["count"], one["legs"]) == (1500, None, False, True, 2, []) and one["left"]["of"] == "LastTradedPrice"
    assert two["acts"] and not two["enabled"] and two["value"] is None and two["right"]["symbol"] == "NIFTY 50" and two["legs"][0]["strike"] == 25_400 and two["legs"][0]["side"] == "SELL"
    assert "AB1234" not in str([active, old, one, two]) and {m for m, url in asked if "gtt" in url or "alerts" in url} == {"GET"}


def test_kite_positions_are_matched_to_contracts_we_cover(kite, monkeypatch):
    kite.log_in()
    held = lambda name, n, x="NFO", **kw: {"tradingsymbol": name, "exchange": x, "quantity": n, "average_price": 110.5, "last_price": 120, "pnl": n * 9.5, "product": "NRML", "buy_value": 1, **kw}  # noqa: E731
    reply = {"data": {"day": [], "net": [held("NIFTY26DEC25400PE", -130), held("NIFTY26DEC25400CE", 65), held("NIFTY26DECFUT", 65, last_price=0), held("FINNIFTY26DEC27000CE", 60),
                                         held("NIFTY26DEC25400CE", 0), held("INFY", 10, "NSE")]}}
    fake, asked = kite._http, []
    def http(method, url, *a, **k):
        asked.append((method, url))
        return Response(200, json.dumps(reply).encode()) if "portfolio" in url else fake(method, url, *a, **k)
    monkeypatch.setattr(kite, "_http", http)
    got = kite.positions()
    assert ("GET", "https://api.kite.trade/portfolio/positions") in asked and got["others"] == 1  # FINNIFTY; shares and closed ones are not counted
    assert [(p["right"], p["strike"], p["quantity"], p["last"]) for p in got["rows"]] == [("FUT", 0, 65, None), ("CE", 25_400, 65, 120), ("PE", 25_400, -130, 120)]
    assert set(got["rows"][0]) == {"symbol", "right", "strike", "expiry", "lot_size", "quantity", "average", "last", "pnl", "product"}
    traded = {"day_buy_quantity": 65, "day_buy_value": 5_000, "day_sell_quantity": 0, "day_sell_value": 0}
    reply["data"]["net"] = [held("NIFTY26DEC25400CE", 0, average_price=0, buy_value=5_000, sell_value=6_300, **traded), held("NIFTY26DEC25400PE", 65, average_price=100, buy_value=13_000, sell_value=7_800)]
    ce, pe = kite.positions(closed=True)["rows"]
    assert kite.positions(closed=True)["shares"] == []
    reply["data"]["net"] += [held("INFY", 0, "NSE", product="MIS", average_price=0, buy_value=15_000, sell_value=15_400), held("SBIN", 10, "NSE", product="CNC")]
    assert kite.positions(closed=True)["shares"] == [{"symbol": "INFY", "quantity": 0, "average": 0, "last": 120, "booked": 400}] and kite.positions()["shares"] == []  # shares kept overnight are not read
    del reply["data"]["net"][-2:]
    assert (ce["quantity"], ce["booked"], ce["today"]) == (0, 1_300, {"buy": (65, 5_000), "sell": (0, 0)})
    assert pe["booked"] == 1_300  # sold 65 of 130 bought at 100, for 120 each
    assert kite.positions()["others"] == 0 and len(kite.positions()["rows"]) == 1
    reply["data"] = {}
    with pytest.raises(DataUnavailable, match="open positions"):
        kite.positions()


def test_kite_past_candles_with_open_interest(kite, monkeypatch):
    kite.log_in()
    asked = []
    monkeypatch.setattr(kite, "_http", lambda m, url, *a, **k: asked.append(url) or Response(200, json.dumps({"data": {"candles": [["2026-12-23T09:15:00+0530", 1, 3, 0.5, 2, 650, 9100]]}}).encode()))
    assert kite.past(7, 5, date(2026, 12, 21), date(2026, 12, 23)) == [(datetime(2026, 12, 23, 9, 15, tzinfo=IST), 2, 650, 9100)]
    kite.past(7, 1, date(2026, 12, 23), date(2026, 12, 23))
    assert "/historical/7/5minute?" in asked[0] and "oi=1" in asked[0] and "/historical/7/minute?" in asked[1]


def test_kite_margin_is_a_calculation_on_exact_contracts(kite, monkeypatch):
    kite.log_in()
    sent = []

    def http(method, url, headers, body=None, timeout=20):
        if "/margins/basket" in url:
            sent.append((method, url, headers, json.loads(body)))
            return Response(200, b'{"data":{"initial":{"total":181000.5},"final":{"total":172000}}}')
        return kite.fake(method, url, headers, body, timeout)

    monkeypatch.setattr(kite, "_http", http)
    legs = [("CE", 25_400, EXP, "SELL", 130), ("FUT", 0, EXP, "BUY", 65)]
    assert kite.margin("NIFTY", legs) == {"final": 172000, "initial": 181000.5}
    method, url, headers, basket = sent[0]
    assert method == "POST" and "consider_positions=false" in url and headers["Content-Type"] == "application/json"
    assert [(b["tradingsymbol"], b["transaction_type"], b["quantity"]) for b in basket] == [("NIFTY26DEC25400CE", "SELL", 130), ("NIFTY26DECFUT", "BUY", 65)]
    with pytest.raises(DataUnavailable, match="does not list"):
        kite.margin("NIFTY", [("CE", 99_999, EXP, "SELL", 65)])


def test_kite_contract_closes(kite, monkeypatch):
    kite.log_in()
    asked = []
    real = kite._call

    def call(method, path, query="", body=None, auth=True):
        if "historical" not in path:
            return real(method, path, query, body, auth)
        asked.append(path)
        return {"data": {"candles": [["2026-12-23T09:15:00+0530", 1, 2, 0.5, 1.5, 900, 0]]}}

    monkeypatch.setattr(kite, "_call", call)
    out = kite.contract_closes("NIFTY", "CE", 25_400, EXP, date(2026, 11, 23), NOW.date())
    assert out == [(datetime(2026, 12, 23, 9, 15, tzinfo=IST), 1.5)] and asked == ["/instruments/historical/1/15minute"]


def test_kite_candles_are_asked_for_60_days_at_a_time(kite, monkeypatch):
    asked = []

    def call(method, path, query="", body=None, auth=True):
        if path == "/quote":
            return {"data": {"NSE:NIFTY 50": {"instrument_token": 256265}}}
        q = dict(urllib.parse.parse_qsl(query))
        asked.append((path, q["from"][:10], q["to"][:10]))
        return {"data": {"candles": [[f"{q['from'][:10]}T09:15:00+0530", 1, 3, 0.5, 2, 0]]}}

    monkeypatch.setattr(kite, "_call", call)
    rows = kite.candles("NIFTY", date(2026, 9, 1), date(2026, 12, 23))
    path = "/instruments/historical/256265/minute"
    assert asked == [(path, "2026-09-01", "2026-10-30"), (path, "2026-10-31", "2026-12-23")]
    assert rows[0][0].isoformat() == "2026-09-01T09:15:00+05:30" and rows[0][1:] == (1, 3, 0.5, 2, 0)


# ---------- Dhan ----------

DHAN_CSV = (
    "EXCH_ID,SEGMENT,SECURITY_ID,ISIN,INSTRUMENT,UNDERLYING_SECURITY_ID,UNDERLYING_SYMBOL,LOT_SIZE,SM_EXPIRY_DATE\n"
    "NSE,D,1,NA,OPTIDX,26000,NIFTY,65.0,2026-12-29\n"
    "NSE,D,2,NA,OPTSTK,2885,RELIANCE,500.0,2026-12-29\n"
    "BSE,D,3,NA,OPTSTK,500325,RELIANCE,999.0,2026-12-31\n")
OC = {"status": "success", "data": {"last_price": 25410.0, "oc": {"25400.000000": {
    "ce": {"last_price": 160, "oi": 500, "previous_oi": 450, "previous_close_price": 200, "top_bid_price": 159.9,
           "top_ask_price": 160.1, "volume": 10, "implied_volatility": 10.4},
    "pe": {"last_price": 115, "oi": 900, "previous_oi": 1000, "top_bid_price": 0, "top_ask_price": 0, "volume": 3}}}}}


class FakeDhan:
    def __init__(self):
        self.calls, self.fail = [], None

    def __call__(self, method, url, headers, body=None, timeout=20):
        self.calls.append((method, url, json.loads(body) if body else None))
        if url.endswith(".csv"):
            return Response(200, DHAN_CSV.encode())
        if self.fail:
            return Response(*self.fail)
        if url.endswith("expirylist"):
            return Response(200, b'{"status":"success","data":["2026-12-22","2026-12-29"]}')
        return Response(200, json.dumps(OC).encode())


@pytest.fixture
def dhan(tmp_path):
    fake = FakeDhan()
    d = DhanData(lambda: Login(True, "cid", "tok"), tmp_path / "cache", fake, lambda: NOW, NO_WAIT)
    d.fake = fake
    return d


def test_dhan_chain(dhan):
    c = dhan.chain("NIFTY", EXP)
    # the option-chain id for NIFTY is 13, not the 26000 in the option rows of the file
    assert dhan.fake.calls[1][2] == {"UnderlyingScrip": 13, "UnderlyingSeg": "IDX_I", "Expiry": "2026-12-29"}
    ce, pe = c.quotes
    assert (ce.bid, ce.prev_oi, ce.lot_size, ce.strike) == (159.9, 450, 65, 25400)
    assert pe.bid is None and pe.ask is None
    assert c.expiries == (EXP,)


def test_dhan_stocks_use_the_nse_listing(dhan):
    dhan.chain("RELIANCE", EXP)
    assert dhan.fake.calls[1][2]["UnderlyingScrip"] == 2885
    assert dhan.fake.calls[1][2]["UnderlyingSeg"] == "NSE_EQ"


@pytest.mark.parametrize("fail,text", [
    ((401, b'{"errorCode":"DH-901"}'), "expired"),
    ((400, b'{"data":{"806":"Data APIs not Subscribed"},"status":"failed"}'), "subscription"),
    ((429, b""), "limiting"),
])
def test_dhan_errors_are_explained(dhan, fail, text):
    dhan.fake.fail = fail
    with pytest.raises(DataUnavailable, match=text):
        dhan.chain("NIFTY", EXP)


def test_dhan_after_hours_prices_are_dated_to_the_close():
    at = lambda *a: session_time(datetime(*a, tzinfo=IST))  # noqa: E731
    assert at(2026, 12, 23, 13, 0) == datetime(2026, 12, 23, 13, 0, tzinfo=IST)
    assert at(2026, 12, 23, 21, 0) == datetime(2026, 12, 23, 15, 30, tzinfo=IST)
    assert at(2026, 12, 23, 8, 0) == datetime(2026, 12, 22, 15, 30, tzinfo=IST)
    assert at(2026, 12, 27, 12, 0) == datetime(2026, 12, 25, 15, 30, tzinfo=IST)  # Sunday -> Friday


# ---------- choosing a source ----------

@pytest.fixture
def closes(tmp_path):
    return EodStore(tmp_path / "eod.sqlite")


def add_close(store, day, oi=5200):
    store.add("NSE", day, read_session(session_rows(day, oi=oi), "NSE", day))


def test_closes_used_only_when_no_broker_is_connected(kite, closes):
    add_close(closes, date(2026, 12, 22))
    c = MarketService(kite, None, closes).chain("NIFTY", EXP).chain
    assert not c.live and c.source == "Exchange closing prices"
    kite.log_in()
    kite.fake.fail = (500, b"{}")
    with pytest.raises(DataUnavailable):  # a broken live feed must not fall back to old prices
        MarketService(kite, None, closes).chain("NIFTY", EXP)


def test_dhan_takes_over_when_kite_fails(kite, dhan, closes):
    kite.log_in()
    s = MarketService(kite, dhan, closes, ttl=0)
    assert s.chain("NIFTY", EXP).chain.source == "Zerodha Kite"
    kite.fake.fail = (500, b"{}")
    r = s.chain("NIFTY", EXP)
    assert r.chain.source == "Dhan" and "Kite returned an error" in r.notes[0]
    dhan.fake.fail = (429, b"")
    with pytest.raises(DataUnavailable, match="Kite.*Dhan"):
        s.chain("NIFTY", EXP)


def test_chain_is_cached_briefly_and_oi_change_starts_from_the_first_look(kite, closes):
    kite.log_in()
    clock = [0.0]
    s = MarketService(kite, None, closes, ttl=3, monotonic=lambda: clock[0])
    s.chain("NIFTY", EXP)
    n = len(kite.fake.calls)
    s.chain("NIFTY", EXP)
    assert len(kite.fake.calls) == n
    clock[0] = 4
    r = s.chain("NIFTY", EXP)
    assert len(kite.fake.calls) == n + 1
    assert r.oi_baseline["NIFTY26DEC25400CE"] == 500 and r.oi_basis == "13:29 today"


def test_kite_gets_the_previous_oi_from_the_exchange_files(kite, closes):
    add_close(closes, date(2026, 12, 22))
    kite.log_in()
    r = MarketService(kite, None, closes).chain("NIFTY", EXP)
    assert r.oi_basis == "the previous close" and {q.prev_oi for q in r.chain.quotes} == {5200}


def test_without_the_data_plan_prices_come_from_dhan_and_futures_from_the_close(kite, dhan, closes):
    add_close(closes, date(2026, 12, 22))
    kite.log_in()
    kite.fake.fail = (403, b'{"status":"error","error_type":"PermissionException","message":"no"}')
    s = MarketService(kite, dhan, closes, ttl=0)
    r = s.chain("NIFTY", EXP)
    assert r.chain.source == "Dhan" and r.notes == ()  # nothing broke, so there is nothing to say
    f, = s.futures("NIFTY")
    assert f.note.startswith("Last close")
    assert MarketService(kite, None, closes).chain("NIFTY", EXP).chain.source == "Exchange closing prices"


def test_a_dhan_token_that_ends_gives_way_to_closing_prices(dhan, closes):
    add_close(closes, date(2026, 12, 22))
    s = MarketService(None, dhan, closes, ttl=0)
    assert s.chain("NIFTY", EXP).chain.live
    dhan.fake.fail = (401, b'{"errorCode":"DH-901"}')
    assert s.chain("NIFTY", EXP).chain.source == "Exchange closing prices"
    assert "expired" in dhan.problem and not dhan.gives_prices


def test_kite_todays_candle_and_month(kite, monkeypatch):
    kite.log_in()
    today = {**q(25_410), "instrument_token": 256265, "volume": 0, "ohlc": {"open": 25_450, "high": 25_400, "low": 25_300, "close": 25_465.2}}
    monkeypatch.setitem(QUOTES, "NSE:NIFTY 50", today)
    d = kite.days(["NIFTY", "GONE"])
    assert d == {"NIFTY": {"day": "2026-12-23", "bar": (25_450, 25_410, 25_300, 25_410), "before": 25_465.2, "volume": 0, "token": 256265}}  # the high is at least the price
    m = kite.month(["NIFTY", "M&M"], "2026-12")["NIFTY"]
    assert (m["expiry"], m["price"], m["before"], m["strike"]) == ("2026-12-29", 25_444, 200, 25_400) and (m["CE"], m["PE"]) == (pytest.approx(160), pytest.approx(115))
    assert m["ois"] == {"2026-12-29": m["oi"]}  # the only future it has here
    assert kite.month(["NIFTY"], "2027-03") == {}


def test_kite_hours(kite, monkeypatch):
    kite.log_in()
    asked = []
    monkeypatch.setattr(kite, "_call", lambda method, path, query="", *a, **k: asked.append((method, path, query)) or {"data": {"candles": [["2026-12-23T09:15:00+05:30", 1, 4, 0.5, 2, 99]]}})
    assert kite.hours(256265, date(2026, 12, 1), date(2026, 12, 23)) == [(datetime(2026, 12, 23, 9, 15, tzinfo=IST), 1, 4, 0.5, 2)]
    assert asked[0][:2] == ("GET", "/instruments/historical/256265/60minute") and "2026-12-01" in asked[0][2]
