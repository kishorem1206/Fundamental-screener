"""Reference counts on real stocks, as the candles stood at the end of 10 Dec 2026 (confirmed by the user, 11 Dec 2026).
Pinned as dates and ratios, not prices, so a later split or bonus adjustment of the history does not break them.
The swing and zone thresholds are validated against these, never fitted to forward returns.

If one of these fails after a deliberate engine change, look at the new reading on the chart before re-pinning it
(`uv run python -m app.technical.elliott.inspect SBIN --tf 4H --as-of 2026-12-10`)."""
from datetime import date

import pytest
from sqlalchemy import text

from app.technical.elliott.inspect import ORDER, read_stock

AS_OF = date(2026, 12, 10)

# symbol, timeframe, setup, pattern, direction, point dates, {ratio: value}, the point whose price is the invalidation
REFERENCE = [
    ("PETRONET", "1W", "C", "flat_regular", "up", ["2025-12-15", "2026-02-23", "2026-07-20", "2026-11-30"],
     {"B/A flat": 0.9388}, 2),
    ("RELIANCE", "1D", "ABC_DONE", "zigzag", "down", ["2026-01-05", "2026-04-06", "2026-05-05", "2026-10-13", "2026-11-26"],
     {"B/A zigzag": 0.5699, "C/A zigzag": 0.9981}, 3),
    ("HDFCBANK", "1W", "C", "flat_regular", "up", ["2024-02-12", "2025-10-20", "2026-10-26", "2026-11-30"],
     {"B/A flat": 1.0371}, 2),
    ("ITC", "1M", "W2", "impulse", "up", ["2020-03-01", "2024-09-01", "2026-10-01"], {}, 0),
    ("SBIN", "4H", "W5", "impulse", "up",
     ["2026-10-26T09:15", "2026-11-03T13:15", "2026-11-04T09:15", "2026-11-23T09:15", "2026-12-04T09:15", "2026-12-10T09:15"],
     {"W2/W1": 0.601, "W3/W1": 3.3966, "W4/W3": 0.3487}, 4),
]


@pytest.mark.parametrize("sym,tf,setup,pattern,direction,dates,ratios,inv_at", REFERENCE, ids=[f"{r[0]}-{r[1]}" for r in REFERENCE])
def test_reference_count(db, sym, tf, setup, pattern, direction, dates, ratios, inv_at):
    if not db.execute(text("select 1 from stocks where id = :s"), {"s": f"NSE:{sym}"}).first():
        pytest.skip(f"{sym} not in this database")
    readings = read_stock(db, f"NSE:{sym}", ORDER[:ORDER.index(tf) + 1], as_of=AS_OF, exploratory=True)
    if tf not in readings:
        pytest.skip(f"no {tf} candles for {sym} in this database")
    r = readings[tf]
    assert r["status"] == "OK"
    p = r["primary"]
    assert (p["setup"], p["pattern"], p["direction"]) == (setup, pattern, direction)
    assert [x["date"][:len(d)] for x, d in zip(p["points"], dates)] == dates and len(p["points"]) == len(dates)
    got = {x["name"]: x["value"] for x in p["ratios"]}
    assert got.keys() == ratios.keys()
    for k, v in ratios.items():
        assert got[k] == pytest.approx(v, rel=0.01), k
    assert all(x["ok"] for x in p["rules"])
    assert p["invalidation"]["price"] == pytest.approx(p["points"][inv_at]["price"])
