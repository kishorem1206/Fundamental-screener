"""8 Dec 2026 price-jump fixes: InvIT/REIT history keeps the units' series; a session file NSE serves for the wrong
day (or as a workbook) falls back to the old-format zip instead of leaving a hole."""
from datetime import date

import httpx

from app.ingestion.nse_mcp.history import one_series
from app.markets.daily import bhavcopy as bc
from app.markets.daily import bhavcopy_archive as arch


def _r(d, s, c, v):
    return {"date": d, "series": s, "close": c, "volume": v}


def test_an_invit_keeps_its_units_not_its_debt_series():
    rows = [_r("2022-11-29", "NJ", 1041.19, 1001), _r("2022-11-29", "IV", 137.2, 300000),
            _r("2022-11-30", "IV", 136.99, 337575), _r("2022-12-01", "NJ", 1049.8, 1350),
            _r("2022-12-02", "BL", 133.0, 90_000_000), _r("2022-12-02", "IV", 137.5, 250000)]
    got = one_series(rows, date(2022, 1, 1))
    assert [(r["date"], r["series"]) for r in got] == [("2022-11-29", "IV"), ("2022-11-30", "IV"), ("2022-12-02", "IV")]  # 1 Dec: no units row, a gap


def test_a_symbol_with_no_unit_series_keeps_its_most_traded_one_but_never_block_deals():
    rows = [_r("2024-01-01", "N3", 410.0, 900), _r("2024-01-02", "N3", 409.0, 800), _r("2024-01-02", "BL", 300.0, 10**9),
            _r("2024-01-03", "N1", 307.0, 20)]
    assert [r["series"] for r in one_series(rows, date(2023, 1, 1))] == ["N3", "N3"]


def _full(day_text: str) -> str:
    return ("SYMBOL, SERIES, DATE1, PREV_CLOSE, OPEN_PRICE, HIGH_PRICE, LOW_PRICE, LAST_PRICE, CLOSE_PRICE, AVG_PRICE, TTL_TRD_QNTY, "
            f"TURNOVER_LACS, NO_OF_TRADES, DELIV_QTY, DELIV_PER\nTCS, EQ, {day_text}, 100, 101, 102, 99, 101, 101, 100.5, 1000, 10, 50, 500, 50\n")


def test_a_full_file_for_another_day_or_a_workbook_is_not_good():
    assert arch.full_is_good(_full("30-Sep-2019"), date(2019, 9, 30))
    assert not arch.full_is_good(_full("27-Jun-2019"), date(2019, 9, 30))          # NSE's 30 Sep 2019 file
    assert not arch.full_is_good("PK\x03\x04[Content_Types].xml", date(2022, 8, 8))  # NSE's 8 Aug 2022 file


def test_the_daily_fetch_falls_back_to_the_old_zip(monkeypatch):
    day = date(2021, 11, 4)

    def handler(request):
        return httpx.Response(200, text=_full("03-Nov-2021"))                     # the Muhurat day's file holds 3 Nov
    client = httpx.Client(transport=httpx.MockTransport(handler))
    monkeypatch.setattr(bc, "_PACE", 0)
    monkeypatch.setattr(arch, "old_rows", lambda d, c: [{"bar_date": d, "symbol": "TCS"}])
    assert bc.fetch(day, client) == [{"bar_date": day, "symbol": "TCS"}]
