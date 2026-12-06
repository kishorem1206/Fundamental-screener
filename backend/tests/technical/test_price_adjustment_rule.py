"""The chart workspace's price-adjustment rule (docs/specs/tradingview/TRADINGVIEW_CHARTING_ARCHITECTURE.md §3.5).

Rule:
- Daily prices are the stored open/high/low/close of price_bars_daily, already split- and bonus-adjusted by
  app/prices/nse_stocks.py.
- Intraday bars are scaled by NSE split/bonus factors at read time (app/technical/bollinger/candles.py::_adjust).
- Dividends are never adjusted.
- The chart never reads adj_close and never uses app/technical/data/market_data.py, whose Yahoo calls adjust for
  dividends.

Stage, opportunity structure, breadth, portfolio and price_stats read adj_close. They agree with the charts only while
adj_close equals close, which holds today for every row. The first test fails the day a row breaks that, for example
one written by the MCP gap-fill path (ingestion/nse_mcp/history.py::adjust), which folds dividends into adj_close.
"""
import pathlib
from datetime import date

import pytest
from sqlalchemy import text

BACKEND = pathlib.Path(__file__).resolve().parents[2]
CHART_BACKEND = BACKEND / "app" / "technical" / "chart"
CHART_FRONTEND = BACKEND.parent / "frontend" / "src" / "pages" / "technical" / "chart"

_MISMATCH = text("select stock_id, bar_date, source, close, adj_close from price_bars_daily "
                 "where adj_close is distinct from close and (source = 'NSE' or source like 'live%') limit 20")


def mismatches(db) -> list:
    return list(db.execute(_MISMATCH).all())


def test_every_nse_and_live_row_has_adj_close_equal_close(db):
    rows = mismatches(db)
    assert not rows, ("dividend-adjusted (or otherwise different) adj_close found; the screens that read adj_close now "
                      f"disagree with the charts that read close: {rows}")


def test_guard_detects_a_dividend_adjusted_row(db):
    """The guard above must fail on the row it exists to catch (inserted in this test's rolled-back transaction)."""
    sid = db.execute(text("select stock_id from price_bars_daily where source = 'NSE' limit 1")).scalar()
    if sid is None:
        pytest.skip("no NSE daily rows in this database")
    db.execute(text("insert into price_bars_daily (stock_id, bar_date, open, high, low, close, adj_close, volume, source) "
                    "values (:s, :d, 100, 101, 99, 100, 98.5, 1, 'NSE')"), {"s": sid, "d": date(1990, 1, 2)})
    assert any(r.bar_date == date(1990, 1, 2) for r in mismatches(db))


def _chart_sources():
    for root in (CHART_BACKEND, CHART_FRONTEND):
        if root.exists():
            yield from (p for p in root.rglob("*") if p.suffix in (".py", ".ts", ".tsx"))


def test_chart_code_never_reads_adj_close():
    offenders = [str(p) for p in _chart_sources() if "adj_close" in p.read_text() or "adjClose" in p.read_text()]
    assert not offenders, offenders


def test_chart_code_never_uses_yahoo_auto_adjusted_market_data():
    offenders = [str(p) for p in _chart_sources()
                 if "technical.data.market_data" in p.read_text() or "get_ohlcv" in p.read_text()]
    assert not offenders, offenders


def test_bollinger_daily_candles_read_close_not_adj_close():
    """The chart reuses bollinger/candles.py; its daily read must stay on `close`."""
    from app.technical.bollinger import candles
    src = pathlib.Path(candles.__file__).read_text()
    assert "adj_close" not in src
