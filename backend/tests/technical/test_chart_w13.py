"""W13: fundamentals. Step series start only after a period's filing deadline, consolidated figures win, pages and the
details panel read the stored data. Read-only."""
from datetime import date, datetime, timezone

import numpy as np
import pytest

from app.technical.chart import fundamentals as F
from app.technical.chart.sector import resolve
from app.technical.chart.studies import STUDIES


def _t(d: date) -> float:
    return datetime(d.year, d.month, d.day, tzinfo=timezone.utc).timestamp()


def test_catalog():
    ids = [s for s in STUDIES if STUDIES[s].tab == "fundamentals"]
    assert "fund_qtr_net_profit" in ids and "fund_pnl_sales" in ids and "price_target" in ids and len(ids) >= 45


def test_step_series_no_lookahead(db):
    st = resolve(db, "RELIANCE")
    h = dict((d, v) for d, v, _ in F.history(db, st.id, "qtr_net_profit"))
    q = max(h)                                        # the latest quarter end
    before, after = F.known_from(q, True) - (F.known_from(q, True) - q) // 2, F.known_from(q, True)
    v = F.step_series(db, st.id, "qtr_net_profit", np.array([_t(q), _t(before), _t(after)]))
    prev = max(d for d in h if d < q)
    assert v[0] == h[prev] and v[1] == h[prev] and v[2] == h[q]          # the new quarter shows only from its deadline


def test_consolidated_first(db):
    st = resolve(db, "RELIANCE")
    h = F.history(db, st.id, "pnl_sales")
    assert all(s == "CONSOLIDATED" for _, _, s in h[-5:])
    from app.infrastructure.database import metric_store
    d, v, _ = h[-1]
    win, _ = metric_store.get_authoritative_value(db, st.id, "pnl_sales", d.isoformat())
    assert float(win.value) == v


def test_pages(db):
    st = resolve(db, "RELIANCE")
    f = F.financials(db, st)
    inc = f["statements"]["Income statement"]
    assert inc["periods"][0] > inc["periods"][-1] and any(r["key"] == "pnl_net_profit" for r in inc["rows"]) and f["not_available"]
    fc = F.forecast(db, st)
    assert "not forecast" in fc["note"].lower() or "does not forecast" in fc["note"]
    d = F.details(db, st)
    assert d["last"] and "1W" in d["performance"] and d["stats"]["pe"] is not None
    assert "error" in F.financials(db, resolve(db, "IDX:Nifty 50"))
