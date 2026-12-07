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


def test_deadlines():
    assert F.deadline(date(2026, 6, 30)) == date(2026, 8, 14) and F.deadline(date(2026, 3, 31)) == date(2026, 5, 30)
    assert F.known_from(date(2026, 3, 31)) == date(2026, 5, 31)                                # no date known: after the deadline
    assert F.known_from(date(2026, 3, 31), {date(2026, 3, 31): date(2026, 4, 24)}) == date(2026, 4, 25)


def test_step_series_uses_the_real_filing_date(db):
    st = resolve(db, "RELIANCE")
    h = dict((d, v) for d, v, _ in F.history(db, st.id, "qtr_net_profit"))
    pub = F.published_dates(db, st.id)
    q = max(d for d in h if d in pub)                 # the latest quarter with a known results date
    prev = max(d for d in h if d < q)
    day = pub[q]
    v = F.step_series(db, st.id, "qtr_net_profit", np.array([_t(day), _t(day + (date(2000, 1, 2) - date(2000, 1, 1)))]))
    assert v[0] == h[prev] and v[1] == h[q]          # the results day still shows the old figure; the next day the new one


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
