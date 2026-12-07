"""NSE daily F&O files read on demand: both layouts, the file cache and its missing-day rule, Black-Scholes and
implied volatility, the daily history maths, and the chart mapping. No network: files are built here."""
import io
import zipfile
from datetime import date, timedelta

import numpy as np
import pytest

from app.ingestion import nse_fo_files as fo
from app.technical.chart import fo_history as H

NEW_HEAD = "TradDt,BizDt,Sgmt,Src,FinInstrmTp,FinInstrmId,ISIN,TckrSymb,SctySrs,XpryDt,FininstrmActlXpryDt,StrkPric,OptnTp,FinInstrmNm,OpnPric,HghPric,LwPric,ClsPric,LastPric,PrvsClsgPric,UndrlygPric,SttlmPric,OpnIntrst,ChngInOpnIntrst,TtlTradgVol,TtlTrfVal,TtlNbOfTxsExctd,SsnId,NewBrdLotQty,Rmks,Rsvd1,Rsvd2,Rsvd3,Rsvd4"
OLD_HEAD = "INSTRUMENT,SYMBOL,EXPIRY_DT,STRIKE_PR,OPTION_TYP,OPEN,HIGH,LOW,CLOSE,SETTLE_PR,CONTRACTS,VAL_INLAKH,OPEN_INT,CHG_IN_OI,TIMESTAMP,"


def _zip(text: str) -> bytes:
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        z.writestr("f.csv", text)
    return b.getvalue()


def test_new_layout():
    raw = _zip(NEW_HEAD + "\n"
               "2026-12-04,2026-12-04,FO,NSE,STO,1,,RELIANCE,,2026-12-29,2026-12-29,1400.00,CE,X,10,12,9,11,11,10,1341.60,11.5,1000,100,5,55000,5,F1,500,,,,,\n"
               "2026-12-04,2026-12-04,FO,NSE,STF,2,,RELIANCE,,2026-12-29,2026-12-29,,,Y,1350,1360,1340,1355,1355,1350,1341.60,1355,9000,-50,7,1,7,F1,500,,,,,\n"
               "2026-12-04,2026-12-04,FO,NSE,STO,3,,TCS,,2026-12-29,2026-12-29,3000.00,PE,Z,1,1,1,1,1,1,2546,1,1,1,1,1,1,F1,1,,,,,\n")
    rows = fo.parse_bhavcopy(raw, date(2026, 12, 4), "RELIANCE")
    assert [(r.kind, r.strike, r.opt, r.oi, r.settle, r.underlying) for r in rows] == [("OPT", 1400.0, "CE", 1000, 11.5, 1341.6), ("FUT", None, None, 9000, 1355, 1341.6)]


def test_old_layout():
    raw = _zip(OLD_HEAD + "\nOPTSTK,RELIANCE,28-Dec-2023,2500,CE,10,12,9,11,11.5,20,2.5,4000,200,04-DEC-2023,\n"
                          "FUTIDX,NIFTY,28-Dec-2023,0,XX,20000,20100,19900,20050,20050,100,1000,50000,10,04-DEC-2023,\n")
    rows = fo.parse_bhavcopy(raw, date(2023, 12, 4))
    assert rows[0].expiry == date(2023, 12, 28) and rows[0].value == 2.5e5 and rows[0].underlying is None
    assert rows[1].kind == "FUT" and rows[1].index and rows[1].symbol == "NIFTY"
    assert fo.bhav_path(date(2023, 12, 4)) == "content/historical/DERIVATIVES/2023/DEC/fo04DEC2023bhav.csv.zip"
    assert fo.bhav_path(date(2026, 12, 4)) == "content/fo/BhavCopy_NSE_FO_0_0_0_20261204_F_0000.csv.zip"


def test_cache_and_missing_days(tmp_path, monkeypatch):
    calls = []

    class R:
        def __init__(self, code, content=b"x"):
            self.status_code, self.content, self.ok = code, content, code < 400

    class S:
        def get(self, url, timeout=0):
            calls.append(url)
            return R(404) if "missing" in url else R(200, b"data")
    monkeypatch.setattr(fo, "_http", lambda: S())
    old, recent = date.today() - timedelta(days=10), date.today()
    assert fo._fetch("ok", tmp_path / "a.zip", old) == b"data" and fo._fetch("ok", tmp_path / "a.zip", old) == b"data"
    assert len(calls) == 1                                                      # the second read came from the cache
    assert fo._fetch("missing", tmp_path / "b.zip", old) is None and fo._fetch("missing", tmp_path / "b.zip", old) is None
    assert len(calls) == 2                                                      # an old missing day is not asked again
    fo._fetch("missing", tmp_path / "c.zip", recent); fo._fetch("missing", tmp_path / "c.zip", recent)
    assert len(calls) == 4                                                      # today's file may still come: asked again


def test_black_scholes_textbook():
    assert H.bs_price(100, 100, 1, 0.2, True, 0.05) == pytest.approx(10.4506, abs=1e-3)
    assert H.bs_price(100, 100, 1, 0.2, False, 0.05) == pytest.approx(5.5735, abs=1e-3)
    g = H.greeks(100, 100, 1, 0.2, True, 0.05)
    assert g["delta"] == pytest.approx(0.6368, abs=1e-3) and g["gamma"] == pytest.approx(0.01876, abs=1e-4) and g["vega"] == pytest.approx(0.3752, abs=1e-3)
    assert H.greeks(100, 100, 1, 0.2, False, 0.05)["delta"] == pytest.approx(-0.3632, abs=1e-3)
    for call in (True, False):
        p = H.bs_price(1341.6, 1380, 0.06, 0.24, call)
        assert H.implied_vol(p, 1341.6, 1380, 0.06, call) == pytest.approx(0.24, abs=1e-6)
    assert H.implied_vol(0.01, 100, 50, 0.1, True) is None                     # below intrinsic value


def test_summary_maths(db, monkeypatch):
    from app.technical.chart.sector import resolve
    d = H.trading_days(db, 1)[0]
    exp = d + timedelta(days=20)
    S, t = 100.0, H.years_to(exp, d)
    mk = lambda k, opt, oi, settle: fo.Row("OPT", False, "RELIANCE", exp, k, opt, 0, 0, 0, settle, settle, oi, 0, 10, 0, S)
    rows = (mk(90, "CE", 10, H.bs_price(S, 90, t, 0.3, True)), mk(90, "PE", 100, H.bs_price(S, 90, t, 0.3, False)),
            mk(100, "CE", 50, H.bs_price(S, 100, t, 0.3, True)), mk(100, "PE", 60, H.bs_price(S, 100, t, 0.3, False)),
            mk(110, "CE", 200, 1.0), mk(110, "PE", 5, 10.0),
            fo.Row("FUT", False, "RELIANCE", exp, None, None, 0, 0, 0, 101.0, 101.0, 7000, 0, 3, 0, S))
    monkeypatch.setattr(fo, "rows_for", lambda sym, days: {d: rows})
    s = H.summary(db, resolve(db, "RELIANCE"), 5)["days"][-1]
    assert s["call_oi"] == 260 and s["put_oi"] == 165 and s["pcr"] == pytest.approx(165 / 260, abs=1e-3) and s["max_pain"] == 100
    assert s["fut_oi"] == 7000 and s["basis_pct"] == pytest.approx(1.0) and s["atm_iv"] == pytest.approx(30.0, abs=0.01)


def test_candle_mapping():
    from datetime import datetime, timezone
    ts = lambda d: datetime(d.year, d.month, d.day, tzinfo=timezone.utc).timestamp()
    week = [date(2026, 11, 23), date(2026, 11, 30)]                           # weekly candles (Mondays)
    by = {date(2026, 11, 24): 1.0, date(2026, 11, 27): 2.0, date(2026, 12, 2): 3.0}
    out = H._to_candles(np.array([ts(w) for w in week]), by)
    assert list(out) == [2.0, 3.0]                                             # each week takes its last day
    daily = H._to_candles(np.array([ts(date(2026, 11, 24)), ts(date(2026, 11, 25))]), by)
    assert daily[0] == 1.0 and np.isnan(daily[1])                              # no file for that day: no value
