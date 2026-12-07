"""NSE's archive bhavcopy (app/markets/daily/bhavcopy_archive.py): the old CM format read into the daily loader's
row shape; a file dated another day is no session. Offline."""
from datetime import date

import pytest

from app.markets.daily import bhavcopy as bc
from app.markets.daily import bhavcopy_archive as arc

OLD = ("SYMBOL,SERIES,OPEN,HIGH,LOW,CLOSE,LAST,PREVCLOSE,TOTTRDQTY,TOTTRDVAL,TIMESTAMP,TOTALTRADES,ISIN,\n"
       "TANLA,EQ,780,808.85,751,800.85,805,761.8,47897,37204813.05,1-JAN-2008,1200,INE483C01032,\n"
       "TANLA,N1,10,10,10,10,10,10,5,50,1-JAN-2008,1,X,\n")


def test_old_format_becomes_the_daily_row_shape():
    rows = arc.parse_old(OLD, date(2008, 1, 1))
    assert len(rows) == 1                                   # share series only
    r = rows[0]
    assert (r["symbol"], r["series"], r["open"], r["close"], r["prev_close"], r["volume"], r["trades"]) == ("TANLA", "EQ", 780.0, 800.85, 761.8, 47897, 1200)
    assert r["turnover_lacs"] == pytest.approx(372.0481, abs=1e-4)           # rupees → lakhs
    assert r["avg_price"] == pytest.approx(37204813.05 / 47897, abs=1e-3)
    assert r["deliv_qty"] is None and r["deliv_pct"] is None                 # the old files have no delivery
    assert set(r) == {"bar_date", "symbol", "series", "prev_close", "open", "high", "low", "close", "avg_price", "volume",
                      "turnover_lacs", "trades", "deliv_qty", "deliv_pct"}


def test_a_file_dated_another_day_is_no_session():
    with pytest.raises(bc.WrongDay):
        arc.parse_old(OLD, date(2008, 1, 2))


def test_cache_marker_means_no_session(tmp_path, monkeypatch):
    monkeypatch.setattr(arc, "CACHE", tmp_path)
    p = arc._cache(date(2015, 1, 26)); p.parent.mkdir(parents=True); p.write_text(arc.NONE)
    assert arc.rows_for(date(2015, 1, 26), client=None) is None
    p2 = arc._cache(date(2008, 1, 1)); p2.parent.mkdir(parents=True, exist_ok=True); p2.write_text("OLD\n" + OLD)
    assert [r["symbol"] for r in arc.rows_for(date(2008, 1, 1), client=None)] == ["TANLA"]
