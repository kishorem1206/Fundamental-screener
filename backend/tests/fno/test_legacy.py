"""The exchanges' closing files from before 2024."""
from datetime import date

import pytest

from app.fno.data.bhavcopy import NoDataForDate
from app.fno.marketdata import eod, legacy, ohlc
from app.fno.marketdata.eod import VIX, EodStore, read_session
from tests.fno.test_eod import session_rows

DAY = date(2022, 3, 10)
NSE_HEAD = "INSTRUMENT,SYMBOL,EXPIRY_DT,STRIKE_PR,OPTION_TYP,OPEN,HIGH,LOW,CLOSE,SETTLE_PR,CONTRACTS,VAL_INLAKH,OPEN_INT,CHG_IN_OI,TIMESTAMP,\n"
BSE_HEAD = "Contract Type,Symbol,Expiry,Strike,Option Type,Open,High,Low,Close,Contracts Traded,Turnover(Rs Lakhs),Open Interest\n"


def nse(kind, symbol, strike, side, price, contracts, lot, oi, stamp="10-MAR-2022"):
    value = contracts * lot * (strike + price) / 1e5
    return f"{kind},{symbol},31-Mar-2022,{strike},{side},{price},{price},{price},{price},{price},{contracts},{value:.2f},{oi},0,{stamp},\n"


def test_lot_size_from_turnover_and_open_interest():
    row = lambda contracts, oi, lot=50: (contracts * lot * 16_600.0, contracts, 16_590.0, 16_610.0, oi)  # noqa: E731
    assert legacy.lot_size([row(100, 5_000), row(7, 350)]) == 50
    # 16,600 a share with a wide range fits several numbers, but only 250 divides the open interest
    assert legacy.lot_size([(10 * 250 * 100.0, 10, 98.0, 102.0, 1_250), (20 * 250 * 100.0, 20, 98.0, 102.0, 2_000)]) == 250
    assert legacy.lot_size([(0, 0, 0, 0, 100)]) is None  # nothing traded


def test_nse_rows_read_like_the_new_layout():
    text = NSE_HEAD + "".join([
        nse("FUTIDX", "NIFTY", 0, "XX", 16_600, 100, 50, 10_000), nse("OPTIDX", "NIFTY", 16_600, "CE", 300, 40, 50, 2_000),
        nse("OPTIDX", "NIFTY", 16_600, "PE", 290, 30, 50, 1_500), nse("OPTSTK", "GONE", 100, "CE", 5, 1, 500, 500),
        nse("OPTIDX", "NIFTY", 16_700, "CE", 200, 1, 50, 50, stamp="09-MAR-2022")])
    rows = legacy.read_nse(text.encode(), DAY, {"NIFTY": 16_594.9})
    assert len(rows) == 3 and {r["NewBrdLotQty"] for r in rows} == {"50"}  # no price for GONE, and one row of another day
    s = read_session(rows, "NSE", DAY)
    assert s.daily == [("NIFTY", "2022-03-10", 16_594.9, 16_600.0, "2022-03-31", 10_000, pytest.approx(16_594.9), pytest.approx(16_594.9))]
    assert [(c[3], c[4], c[5], c[6], c[7], c[8]) for c in s.contracts] == [(16_600, "CE", 300, 2_000, 2_000, 50), (16_600, "PE", 290, 1_500, 1_500, 50)]


@pytest.mark.parametrize("expiry", ["28 Jul 2023", "28-Jul-23"])
def test_bse_rows(expiry):
    row = lambda k, s, p: f"IO,SENSEX23JUL{k}{s},{expiry},{k},x,{p},{p},{p},{p},200,{200 * 10 * (k + p) / 1e5 / 10:.2f},500\n"  # noqa: E731
    text = BSE_HEAD + row(66_000, "CE", 300) + row(66_000, "PE", 250) + "IO,BANKEX23JUL50000CE,28 Jul 2023,50000,x,1,1,1,1,1,1,1\n"
    rows = legacy.read_bse(text.encode(), date(2023, 7, 25), 66_100)
    assert len(rows) == 2 and {r["XpryDt"] for r in rows} == {"2023-07-28"} and {r["OptnTp"] for r in rows} == {"CE", "PE"}


def test_bse_holiday_and_half_answers(monkeypatch):
    monkeypatch.setattr(legacy, "sensex_candles", lambda: {"2024-03-28": (1, 2, 0.5, 1.5), "2024-03-27": (1, 2, 0.5, 1.5)})
    monkeypatch.setattr(legacy, "_fetch", lambda url, timeout: b"PK-zip" if url.endswith(("26-03-24.zip",)) else b"<!DOCTYPE html>")
    with pytest.raises(NoDataForDate):
        legacy.rows("BSE", date(2024, 3, 29))  # closed: no file and no price
    for day in (28, 26):  # a price without a file, and a file without a price
        with pytest.raises(ConnectionError):
            legacy.rows("BSE", date(2024, 3, day))
    with pytest.raises(NoDataForDate):
        legacy.rows("BSE", date(2022, 3, 10))


def test_a_missing_share_file_is_a_failure_and_not_a_holiday(monkeypatch):
    def fetch(url, timeout):
        if "DERIVATIVES" in url:
            return (NSE_HEAD + nse("FUTIDX", "NIFTY", 0, "XX", 16_600, 100, 50, 10_000)).encode()
        raise NoDataForDate(url)
    monkeypatch.setattr(legacy, "_fetch", fetch)
    with pytest.raises(ConnectionError):
        legacy.rows("NSE", DAY)
    assert eod.download(("NSE", DAY)) == (False, None)


def test_old_share_candles():
    text = "SYMBOL,SERIES,OPEN,HIGH,LOW,CLOSE,LAST,TIMESTAMP\nTCS,EQ,10,12,9,11,11,10-MAR-2022\nTCS,BL,1,1,1,1,1,10-MAR-2022\nINFY,EQ,5,6,4,5,5,09-MAR-2022\n"
    assert ohlc.read_nse_shares_old(text.encode(), DAY) == [("TCS", 10, 12, 9, 11)]


def test_renamed_shares_keep_one_history(tmp_path):
    store = EodStore(tmp_path / "eod.sqlite")
    before, after = date(2026, 12, 21), date(2026, 12, 22)
    store.add("NSE", before, read_session(session_rows(before, "OLDCO", 500, 100, step=10), "NSE", before))
    store.add("NSE", after, read_session(session_rows(after, "NEWCO", 500, 100, step=10), "NSE", after))
    store.add_candles("NSE shares", before, [("OLDCO", 499, 505, 495, 500), ("OTHER", 1, 1, 1, 1)])
    changes = ohlc.symbol_changes(b"SYMB_COMPANY_NAME,OLD SYMBOL,NEW SYMBOL,EFFECTIVE DATE\nNew Company,OLDCO,NEWCO,22-DEC-2026\nx,A,B,bad\n")
    assert changes == [("OLDCO", "NEWCO", "2026-12-22")]
    assert store.rename(changes) > 0 and store.rename(changes) == 0
    assert [d[0] for d in store.daily("NEWCO")["NEWCO"]] == ["2026-12-21", "2026-12-22"] and not store.daily("OLDCO")
    assert list(store.candles("NEWCO")) == ["2026-12-21"] and len(store.contracts("NEWCO")) == 2
    assert [d[0] for d in store.daily("NEWCO", since="2026-12-22")["NEWCO"]] == ["2026-12-22"] and list(store.contracts("NEWCO", "2026-12-22")) == ["2026-12-22"]


def test_the_volatility_index_is_kept(tmp_path):
    store = EodStore(tmp_path / "eod.sqlite")
    for day, spot, vix in ((date(2026, 12, 21), 25_562.55, 13.62), (date(2026, 12, 22), 25_465.2, 13.38)):
        store.add("NSE", day, read_session(session_rows(day, spot=spot), "NSE", day))
        store.add_candles("NSE indices", day, [("NIFTY", spot, spot + 9, spot - 9, spot), (VIX, 13.5, 14, 13, vix)])
    c = store.chain("NIFTY", date(2026, 12, 29))
    assert (c.vix, c.vix_prev) == (13.38, 13.62) and c.today == (25_465.2, 25_474.2, 25_456.2)
    assert c.before[0] == date(2026, 12, 21) and all(c.before[1].values())
