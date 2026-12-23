"""FII, DII, Pro and Client figures: reading NSE's files, storing them, and the bullish or bearish reading."""
import json
from datetime import date, datetime

import pytest

from app.fno.analysis import flows as a
from app.fno.analysis.pricing import IST
from app.fno.data.bhavcopy import NoDataForDate
from app.fno.marketdata import flows as m
from app.fno.marketdata.flows import FlowStore

MON, TUE, WED = date(2026, 12, 21), date(2026, 12, 22), date(2026, 12, 23)
HEAD = ('""Participant wise Open Interest (no. of contracts) in Equity Derivatives as on Dec 21, 2026"",,,,,,,,,,,,,,\n'
        "Client Type,Future Index Long,Future Index Short,Future Stock Long,Future Stock Short       ,Option Index Call Long,"
        "Option Index Put Long,Option Index Call Short,Option Index Put Short,Option Stock Call Long,Option Stock Put Long,"
        "Option Stock Call Short,Option Stock Put Short,Total Long Contracts      ,Total Short Contracts\n")
# NSE's own figures for two days in a row.
OI = {
    MON: HEAD + """Client,183229,71151,3416299,294819,4999810,3113689,4721636,3613097,2911388,896803,1426869,1066631,15521218,11194202
DII,42095,28926,371554,4514869,8699,51434,2188,1274,37444,43844,543334,30520,555070,5121111
FII,45190,145279,3483973,2781522,741505,906571,963839,612605,282780,389440,498168,304535,5849459,5305948
Pro,27227,52385,851727,532343,1458374,1019072,1520725,863790,1153277,1130272,1916518,1058673,5639949,5944435
TOTAL,297741,297741,8123553,8123553,7208388,5090766,7208388,5090766,4384889,2460359,4384889,2460359,27565696,27565696
""",
    TUE: HEAD + """Client,184249,63886,3416832,290968,2846431,2042225,2665128,2500822,2772921,841875,1367837,1039118,12104533,7927759
DII,37519,29006,369250,4549565,7399,49720,1422,1279,37936,43562,550932,30032,545386,5162236
FII,46137,150807,3521748,2797342,505023,723925,671523,391618,286786,405588,509901,305123,5489207,4826314
Pro,32085,56291,876568,546523,821294,678870,842074,601021,1175872,1158915,1844845,1075667,4743604,4966420
TOTAL,299990,299990,8184398,8184398,4180147,3494739,4180147,3494739,4273515,2449940,4273515,2449940,22882729,22882729
"""}
TRADES = [("INDEX FUTURES", 13283, 2295.77, 17864, 3091.75), ("BANKNIFTY FUTURES", 3807, 716.27, 5328, 1004.04),
          ("NIFTY FUTURES", 8011, 1328.30, 11161, 1851.75), ("INDEX OPTIONS", 32035019, 5319497.21, 31921858, 5299833.92)]
CASH = json.dumps([
    {"buyValue": "15436.64", "category": "DII", "date": "22-Dec-2026", "netValue": "3331.44", "sellValue": "12105.2"},
    {"buyValue": "11542.58", "category": "FII/FPI", "date": "22-Dec-2026", "netValue": "-2534.31", "sellValue": "14076.89"}]).encode()
ROW = (1.0, 2.0, -1.0, 4.0, 3.0, 1.0)


@pytest.fixture
def store(tmp_path):
    s = FlowStore(tmp_path / "data" / "flows.sqlite")
    for day, text in OI.items():
        s.add(day, m.read_oi(text.encode()), TRADES)
    s.add_cash({TUE: (m.read_cash(CASH)[1], "NSE")})
    return s


def latest(store):
    closes = {"NIFTY": [("2026-12-21", 25562.55, 1), ("2026-12-22", 25465.2, 1)]}
    return a.days(store.read(), closes)[-1]


def test_figures_match_the_published_page(store):
    d = latest(store)
    fii = d["who"]["fii"]
    assert (fii["index_futures"]["net"], fii["index_futures"]["change"]) == (-104_670, -4_581)
    assert (fii["stock_futures"]["net"], fii["stock_futures"]["change"]) == (724_406, 21_955)
    assert (fii["index_options"]["net"], fii["index_options"]["change"]) == (-498_807, 17_493)
    assert (fii["index_options"]["ce"]["change"], fii["index_options"]["pe"]["change"]) == (55_834, 38_341)
    assert d["who"]["client"]["stock_futures"]["net"] == 3_125_864
    assert round(d["fii_futures"]["amount"]) == -796 and d["fii_futures"]["change"] == fii["index_futures"]["change"]
    assert [s["name"] for s in d["fii_futures"]["split"]] == ["NIFTY", "BANKNIFTY"]
    assert round(d["nifty"]["change"] * 100, 2) == -0.38 and d["banknifty"] is None


def test_labels_match_the_published_page(store):
    d = latest(store)
    label = lambda x: " ".join(filter(None, (x["strength"], x["view"])))
    got = {w: [label(p[s]) for s in ("index_futures", "stock_futures", "index_options")] for w, p in d["who"].items()}
    assert got == {"fii": ["Medium Bearish", "Medium Bullish", "Medium Bearish"], "pro": ["Indecisive", "Mild Bullish", "Indecisive"],
                   "client": ["Medium Bullish", "Strong Bullish", "Indecisive"], "dii": ["Indecisive", "Strong Bearish", "Indecisive"]}
    assert [label(d["cash"][w]) for w in ("fii", "dii")] == ["Medium Bearish", "Medium Bullish"]


@pytest.mark.parametrize("ce, pe, view", [
    ((5, 5), (5, 5), "Volatile"), ((-5, -5), (-5, -5), "Neutral"), ((5, 5), (-5, -5), "Bullish"), ((-5, -5), (5, 5), "Bearish"),
    ((5, 5), (5, -5), "Bullish"), ((5, -5), (5, 5), "Bearish"), ((5, -5), (-5, 5), "Indecisive"), ((5, None), (5, None), None)])
def test_ce_and_pe_together(ce, pe, view):
    bands = a.BANDS["index_options"]
    both = a.options(a.side(*ce, 0.1, bands), a.side(*pe, 0.1, bands, True), 0.1, 0.1)
    assert both["view"] == view and (both["strength"] is not None) == (view in ("Bullish", "Bearish"))


def test_no_change_is_shown_across_a_day_that_was_never_fetched(tmp_path):
    def change(asked):
        s = FlowStore(tmp_path / f"{asked}.sqlite")
        s.add(date(2026, 12, 18), m.read_oi(OI[MON].encode()), TRADES)
        for day in asked:
            s.add(day, [], [])
        s.add(MON, m.read_oi(OI[TUE].encode()), TRADES)
        return a.days(s.read(), {})[-1]["who"]["fii"]["index_futures"]["change"]
    assert change([date(2026, 12, 19)]) is None
    assert change([date(2026, 12, 19), date(2026, 12, 20)]) == -4_581


def test_files_that_are_not_what_was_asked_for():
    for bad in (b"<html>Access denied</html>", OI[MON].replace("Pro,", "Other,").encode()):
        with pytest.raises(ValueError):
            m.read_oi(bad)
    mixed = json.loads(CASH)
    mixed[0]["date"] = "21-Dec-2026"
    with pytest.raises(ValueError):
        m.read_cash(json.dumps(mixed).encode())


def test_trades_file(monkeypatch):
    xlrd = pytest.importorskip("xlrd")
    cells = [["FII DERIVATIVES STATISTICS FOR 22-Dec-2026", "", "", "", "", "", ""], ["", "BUY", "BUY", "SELL", "SELL", "", ""],
             ["INDEX FUTURES", "13283", "2,295.77", "17864", "3091.75", "196944", "33731.97"], ["", "", "", "", "", "", ""],
             ["NIFTY  FUTURES ", 8011.0, 1328.3, 11161.0, 1851.75, 1, 1], ["Notes:", "", "", "", "", "", ""]]

    class Sheet:
        nrows = len(cells)
        row_values = staticmethod(lambda r: cells[r])
    monkeypatch.setattr(xlrd, "open_workbook", lambda file_contents: type("Book", (), {"sheet_by_index": staticmethod(lambda i: Sheet)}))
    assert m.read_trades(b"") == [TRADES[0], TRADES[2]]
    cells[2][0] = "SOMETHING ELSE"
    with pytest.raises(ValueError):
        m.read_trades(b"")


def test_archives_are_read_and_incomplete_days_left_out():
    row = dict(zip(("fii_buy", "fii_sell", "fii_net", "dii_buy", "dii_sell", "dii_net"), ROW))
    rows = [{"date": "18-Dec-2026", **row}, {"date": "17-Dec-2026", **row, "fii_buy": 0}, {"date": "16-Dec-2026", **row, "dii_net": None}]
    assert m.read_mit_archive(json.dumps(rows).encode()) == {date(2026, 12, 18): ROW}
    text = "date,fii_buy_cr,fii_sell_cr,fii_net_cr,dii_buy_cr,dii_sell_cr,dii_net_cr\n2026-11-20,1,2,-1,4,3,1\n2026-11-19,1,2,,4,3,1\n"
    assert m.read_cc_by_archive(text.encode()) == {date(2026, 11, 20): ROW}


def test_nse_replaces_an_archive_figure_but_not_the_other_way(store):
    store.add_cash({MON: (ROW, "archive"), TUE: (ROW, "archive")})
    assert store.read()["cash"]["2026-12-21"][-1] == "archive" and store.read()["cash"]["2026-12-22"][2] == -2534.31
    store.add_cash({MON: ((9.0,) * 6, "NSE")})
    assert store.read()["cash"]["2026-12-21"] == ((9.0,) * 6 + ("NSE",))


def at(day, hour):
    return datetime(day.year, day.month, day.day, hour, tzinfo=IST)


def test_missing_days(store):
    assert store.missing(at(TUE, 20), 2) == [] and store.missing(at(WED, 12), 2) == []
    assert store.missing(at(WED, 20), 3) == [WED]
    store.add(date(2026, 12, 19), [], [])  # a Saturday is asked for once
    store.add(date(2026, 12, 18), [], [])  # a weekday again, in case NSE was late
    store.add(date(2026, 12, 14), [], [])  # but not after a week
    asked = store.missing(at(TUE, 20), 10)
    assert date(2026, 12, 19) not in asked and date(2026, 12, 18) in asked and date(2026, 12, 14) not in asked


def test_fill(tmp_path, monkeypatch):
    seen = []

    def fetch(url, timeout):
        seen.append(url)
        if url == m.CASH_URL:
            return CASH
        for day, text in OI.items():
            if url == m.OI_URL.format(day):
                return text.encode()
            if url == m.TRADES_URL.format(day):
                return b"xls"
        raise NoDataForDate(url)
    monkeypatch.setattr(m, "_fetch", fetch)
    monkeypatch.setattr(m, "read_trades", lambda blob: TRADES)
    monkeypatch.setattr(m, "archived_cash", lambda deep: {MON: (ROW, "archive")})
    s = FlowStore(tmp_path / "flows.sqlite")
    assert s.fill(at(WED, 20), 5) == 2
    held = s.read()
    assert list(held["oi"]) == ["2026-12-21", "2026-12-22"] and "2026-12-23" not in held["asked"]  # today's may still come
    assert {d: r[-1] for d, r in held["cash"].items()} == {"2026-12-21": "archive", "2026-12-22": "NSE"}
    seen.clear()
    s.fill(at(TUE, 20), 2)
    assert seen == []


def test_a_day_without_its_trades_file_is_asked_for_again(tmp_path):
    s = FlowStore(tmp_path / "flows.sqlite")
    s.add(TUE, m.read_oi(OI[TUE].encode()), [])
    assert s.missing(at(TUE, 20), 1) == [TUE] and a.days(s.read(), {})[0]["fii_futures"] is None


def test_download_tells_no_trading_from_no_answer(monkeypatch):
    def gone(url, timeout):
        raise NoDataForDate(url)

    def down(url, timeout):
        raise TimeoutError
    monkeypatch.setattr(m, "_fetch", gone)
    assert m.download(TUE) == (True, [], [])
    monkeypatch.setattr(m, "_fetch", down)
    assert m.download(TUE) == (False, [], [])


def test_route(tmp_path, store):
    pytest.importorskip("fastapi")
    pytest.importorskip("httpx")
    from fastapi.testclient import TestClient

    from app.fno.marketdata.eod import EodStore
    from app.fno.marketdata.service import MarketService
    from tests.fno.site import create_app
    open_app = lambda root: TestClient(create_app(root, MarketService(None, None, EodStore(root / "data" / "eod.sqlite"))))
    assert [d["day"] for d in open_app(tmp_path).get("/api/flows").json()] == ["2026-12-21", "2026-12-22"]
    empty = open_app(tmp_path / "new").get("/api/flows")
    assert empty.status_code == 503 and "still being downloaded" in empty.json()["detail"]


def test_bought_and_sold_contracts_add_up_to_the_net(store):
    fii = latest(store)["who"]["fii"]
    for x in (fii["index_futures"], fii["index_options"]["ce"], fii["index_options"]["pe"]):
        assert x["bought"] - x["sold"] == x["net"] and x["bought_change"] - x["sold_change"] == x["change"]
