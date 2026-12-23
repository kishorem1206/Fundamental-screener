"""Daily candles from the exchanges' cash files, and the IV chart built from them."""
import io
import zipfile
from datetime import date

import pytest
from fastapi.testclient import TestClient

from app.fno.analysis.history import iv_chart
from app.fno.data.bhavcopy import NoDataForDate
from app.fno.marketdata import ohlc
from app.fno.marketdata.eod import EodStore, read_session
from app.fno.marketdata.service import MarketService
from tests.fno.site import create_app
from tests.fno.test_eod import EXP, MON, NEXT, TUE, session_rows

NIFTY = ("NIFTY", 25570.9, 25609.55, 25247.85, 25465.2)
INDICES = ("Index Name,Index Date,Open Index Value,High Index Value,Low Index Value,Closing Index Value,Points Change\n"
           "Nifty 50,22-12-2026,25570.9,25609.55,25247.85,25465.2,-97.35\n"
           "Nifty Bank,22-12-2026,62877.5,63053.55,61822.9,62739.0,-167.95\nNifty Smallcap 50,22-12-2026,-,-,-,9000,1\n").encode()
SENSEX = (b"IndexCode,IndexID,IndexName,PreviousClose,OpenPrice,HighPrice,LowPrice,ClosePrice\n"
          b"1,SENSEX,BSE SENSEX,83277.82,83191.16,83375.72,82152.71,82831.56\n2,BSE100,BSE 100,1,1,1,1,1\n")
HEAD = "TradDt,TckrSymb,SctySrs,OpnPric,HghPric,LwPric,ClsPric\n"


def zipped(text):
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        z.writestr("prices.csv", text)
    return b.getvalue()


@pytest.fixture
def store(tmp_path):
    s = EodStore(tmp_path / "data" / "eod.sqlite")
    s.add("NSE", MON, read_session(session_rows(MON, spot=25_562.55), "NSE", MON))
    s.add("NSE", TUE, read_session(session_rows(TUE) + session_rows(TUE, "RELIANCE", 1235, 500, step=10), "NSE", TUE))
    return s


def test_index_files():
    assert ohlc.read_nse_indices(INDICES, TUE) == [NIFTY, ("BANKNIFTY", 62877.5, 63053.55, 61822.9, 62739.0)]
    assert ohlc.read_nse_indices(INDICES, MON) == []  # a file for another day is not used
    assert ohlc.read_bse_indices(SENSEX, TUE) == [("SENSEX", 83191.16, 83375.72, 82152.71, 82831.56)]


def test_share_file_keeps_ordinary_shares_and_drops_impossible_prices():
    text = HEAD + ("2026-12-22,RELIANCE,EQ,1234.60,1237.50,1219.20,1235.00\n2026-12-22,RELIANCE,BL,1,1,1,1\n"
                   "2026-12-22,MOVED,BE,10,12,9,11\n2026-12-22,ODD,EQ,10,9,8,10\n2026-12-22,GOLDBOND,GB,10,12,9,11\n")
    assert ohlc.read_nse_shares(zipped(text), TUE) == [("RELIANCE", 1234.6, 1237.5, 1219.2, 1235.0), ("MOVED", 10, 12, 9, 11)]


@pytest.mark.parametrize("read", ohlc.READERS.values())
def test_a_web_page_instead_of_a_file_is_no_data(read):
    with pytest.raises(NoDataForDate):
        read(b"<!doctype html>\n<html>\n<body>not here</body></html>", TUE)


def test_fill_asks_once_for_each_trading_day(store):
    asked = []

    def get(job):
        asked.append(job)
        return True, [NIFTY, ("UNLISTED", 1, 1, 1, 1)] if job == ("NSE indices", TUE) else [("RELIANCE", 900), ("UNLISTED", 5)] if job == ("NSE volumes", TUE) else []

    assert ohlc.fill(store, get=get) == 2
    assert sorted(asked) == [(s, d) for s in ("NSE indices", "NSE shares", "NSE volumes") for d in (MON, TUE)]  # BSE has no stored day
    assert store.candles("NIFTY") == {"2026-12-22": NIFTY[1:]} and store.candles("UNLISTED") == {}
    assert store.volumes() == {"RELIANCE": {"2026-12-22": 900}} and store.volumes(since="2026-12-23") == {} and store.all_candles() == {"NIFTY": store.candles("NIFTY")}
    assert ("NSE indices", TUE) not in ohlc.missing(store) and ("NSE indices", MON) in ohlc.missing(store)


def test_a_file_missing_for_over_a_week_is_not_asked_for_again(store):
    old = date(2026, 12, 1)
    store.add("NSE", old, read_session(session_rows(old), "NSE", old))
    store.add_candles("NSE indices", old, [])
    assert ("NSE indices", old) not in ohlc.missing(store) and ("NSE shares", old) in ohlc.missing(store)


def test_fill_stops_when_the_exchanges_stop_answering(store):
    for n in range(1, 19):
        day = date(2026, 11, n)
        store.add("NSE", day, read_session(session_rows(day), "NSE", day))
    said = []
    assert ohlc.fill(store, said.append, get=lambda job: (False, [])) == 0
    assert said == ["The exchanges stopped answering. Run this again later to fetch the rest."] and store.candle_files() == {}


def test_chart_uses_the_next_expiry_and_leaves_gaps():
    d1, d2, d3 = "2026-12-21", "2026-12-22", "2026-12-23"
    daily = [(d1, 100.0, 0), (d2, 102.0, 0), (d3, 101.0, 0)]
    expiries = [(d1, d2, 65, 100, 0.14, 1, 0, 0, 0), (d1, "2026-12-29", 65, 100, 0.11, 1, 0, 0, 0),
                (d2, d2, 65, 100, 0.90, 1, 0, 0, 0), (d2, "2026-12-29", 65, 100, 0.12, 1, 0, 0, 0),  # d2 is an expiry day
                (d3, "2026-12-29", 65, None, None, None, 0, 0, 0), (d3, "2027-01-05", 65, 100, 0.13, 1, 0, 0, 0)]
    a, b, c = iv_chart(daily, expiries, {d1: (99, 103, 98, 100), d3: (102, 104, 100, 101)})
    assert (a["iv"], a["expiry"], a["open"], a["high"], a["low"], a["close"]) == (0.14, d2, 99, 103, 98, 100)
    assert (b["iv"], b["expiry"], b["open"], b["close"]) == (0.12, "2026-12-29", None, 102)
    assert c["iv"] is None  # the nearest expiry had no price at the money; another expiry's IV would mislead


def test_the_close_is_the_candles_own():
    day = iv_chart([("2026-12-21", 27.0, 0)], [], {"2026-12-21": (25, 26.9, 24, 26.8)})[0]
    assert day["close"] == 26.8 and day["iv"] is None


def test_a_share_leaving_derivatives_keeps_its_last_day(tmp_path):
    store = EodStore(tmp_path / "eod.sqlite")
    store.add("NSE", EXP, read_session(session_rows(EXP, "RELIANCE", 1235, 500, expiries=(EXP,), step=10), "NSE", EXP))
    store.add_candles("NSE shares", EXP, [("RELIANCE", 1234.6, 1237.5, 1219.2, 1235.0)])
    assert list(store.candles("RELIANCE")) == [EXP.isoformat()]


def test_a_split_is_not_a_crash():
    d1, d2, e = "2026-12-21", "2026-12-22", "2026-12-29"
    days = iv_chart([(d1, 1000.0, 0), (d2, 202.0, 0)], [(d1, e, 100, 1000, 0.3, 1, 0, 0, 0), (d2, e, 500, 200, 0.3, 1, 0, 0, 0)],
                    {d1: (990, 1010, 980, 1000), d2: (200, 205, 199, 202)})
    assert [days[0][k] for k in ("open", "high", "low", "close")] == pytest.approx([198, 202, 196, 200]) and days[1]["close"] == 202


def test_route(store, tmp_path):
    store.add_candles("NSE indices", TUE, [NIFTY])
    client = TestClient(create_app(tmp_path, MarketService(None, None, store)))
    d = client.get("/api/iv-chart", params={"symbol": "NIFTY"}).json()
    assert d["lot"] == 65 and [x["day"] for x in d["days"]] == [MON.isoformat(), TUE.isoformat()]
    assert d["days"][0]["open"] is None and d["days"][1]["high"] == 25609.55
    assert d["days"][1]["expiry"] == EXP.isoformat() < NEXT.isoformat() and d["days"][1]["iv"] == pytest.approx(0.12, abs=1e-3)
    assert client.get("/api/iv-chart", params={"symbol": "TCS"}).status_code == 503


def test_shares_traded_add_up_over_both_kinds_of_share():
    text = HEAD.replace("ClsPric", "ClsPric,TtlTradgVol") + ("2026-12-22,RELIANCE,EQ,1,1,1,1,700\n2026-12-22,RELIANCE,BE,1,1,1,1,50\n2026-12-22,RELIANCE,BL,1,1,1,1,9\n"
                                                             "2026-12-21,TCS,EQ,1,1,1,1,3\n")
    assert ohlc.read_nse_volumes(zipped(text), TUE) == [("RELIANCE", 750)]


def test_volumes_are_fetched_for_a_year_only(store, monkeypatch):
    monkeypatch.setattr(ohlc, "VOLUME_SESSIONS", 1)
    assert [d for s, d in ohlc.missing(store) if s == "NSE volumes"] == [TUE] and len([1 for s, _ in ohlc.missing(store) if s == "NSE shares"]) == 2
