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


# ── 7 Dec 2026: combined actions, rights issues, residual jumps ─────────────────────────────────────────────────
def test_a_combined_bonus_and_split_line_gives_both_factors():
    from app.ingestion.nse_mcp.corporate_actions import classify
    assert classify("Bonus 1:1/Face Value Split (Sub-Division) - From Rs 10/- Per Share To Rs 2/- Per Share") == ("BONUS", 0.1)
    assert classify("Bonus 1:1") == ("BONUS", 0.5)
    assert classify("Face Value Split (Sub-Division) - From Rs 10/- Per Share To Rs 2/- Per Share") == ("SPLIT", 0.2)


def test_rights_terms_are_read_from_nse_text():
    from app.ingestion.nse_mcp.corporate_actions import rights_terms
    assert rights_terms("Rights-Eq 1:5@Prem Rs1580") == (1.0, 5.0, 1580.0)
    assert rights_terms("Rights 1:14 @ Premium Rs 534/-") == (1.0, 14.0, 534.0)
    assert rights_terms("Rights 1:4 @ Rs 535") == (1.0, 4.0, 535.0)
    assert rights_terms("Rights 1:1 At Par") == (1.0, 1.0, 0.0)
    assert rights_terms("Rights Equity/Warrant") is None and rights_terms("Dividend - Rs 5 Per Share") is None


def test_rights_factor_is_the_theoretical_ex_rights_price_over_the_last_close():
    from datetime import date
    from types import SimpleNamespace
    from app.prices.nse_stocks import factors
    raw = [{"date": date(2008, 1, 25), "open": 2000.0, "close": 2100.0, "prev_close": 2050.0},
           {"date": date(2008, 1, 28), "open": 2000.0, "close": 2010.0, "prev_close": 2100.0}]
    acts = [SimpleNamespace(ex_date=date(2008, 1, 28), action_type="OTHER", adjustment_factor=1, purpose="Rights-Eq 1:5@Prem Rs1580"),
            SimpleNamespace(ex_date=date(2008, 1, 28), action_type="OTHER", adjustment_factor=1, purpose="Rights-Eq 1:5@Prem Rs1580 ")]
    f = factors(raw, acts)[date(2008, 1, 28)]
    assert abs(f - (5 * 2100 + 1 * 1580) / (6 * 2100)) < 1e-12          # counted once although stored twice


def test_a_listed_split_is_not_inferred_again_from_the_raw_jump():
    """Bajaj Finance 8 Sep 2016: NSE's line holds bonus and split (0.1); nothing more is inferred on that day."""
    from datetime import date, timedelta
    from types import SimpleNamespace
    from app.prices.nse_stocks import _resolve, adjusted, unexplained_jumps
    d0 = date(2016, 9, 1)
    raw = [{"date": d0 + timedelta(days=i), "open": 10000.0, "high": 10100.0, "low": 9900.0, "close": 10000.0, "prev_close": 10000.0, "volume": 100} for i in range(7)]
    raw += [{"date": d0 + timedelta(days=7 + i), "open": 1013.0, "high": 1020.0, "low": 1000.0, "close": 1013.0, "prev_close": 1013.0, "volume": 1000} for i in range(5)]
    acts = [SimpleNamespace(ex_date=d0 + timedelta(days=7), action_type="BONUS", adjustment_factor=0.5,
                            purpose="Bonus 1:1/Face Value Split (Sub-Division) - From Rs 10/- Per Share To Rs 2/- Per Share")]
    rows = adjusted("NSE:X", raw, acts)
    assert not unexplained_jumps(rows)                                    # the text's 0.1 explains the 10× drop
    _, acts2, notes = _resolve("NSE:X", raw, acts, [{"date": (d0 + timedelta(days=7)).isoformat()}])
    assert not [n for n in notes if n["kind"] == "INFERRED"]              # and no second factor is inferred
