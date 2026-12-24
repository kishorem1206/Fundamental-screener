"""Unexplained price breaks (app/prices/breaks.py): found by the opening gap, and nothing before one is used."""
from datetime import date, timedelta

import pandas as pd
import pytest
from sqlalchemy import text

from app.prices import breaks
from app.prices.breaks import Break

SID = "NSE:ZZBREAK"
D0 = date(2026, 6, 1)


@pytest.fixture()
def stock(db):
    db.execute(text("insert into stocks (id, symbol, exchange, company_name, is_active, created_at, updated_at) values (:s, 'ZZBREAK', 'NSE', 'Break Test', true, now(), now())"), {"s": SID})
    breaks.forget()
    yield SID
    breaks.forget()


def put(db, bars, step=1):
    """bars: (open, close) a day"""
    for i, (o, c) in enumerate(bars):
        db.execute(text("insert into price_bars_daily (stock_id, bar_date, open, high, low, close, adj_close, volume, source) "
                        "values (:s, :d, :o, :h, :l, :c, :c, 1000, 'NSE')"), {"s": SID, "d": D0 + timedelta(days=i * step), "o": o, "h": max(o, c), "l": min(o, c), "c": c})


@pytest.mark.parametrize("bars, step, found", [
    ([(700, 728.25), (260, 272.2), (265, 258)], 1, True),              # H.E.G., 7 Sep 2026
    ([(1500, 1568.3), (291.5, 289.85)], 1, True),                      # V-Marc, 7 Jul 2026
    ([(100, 100), (140, 145)], 1, True),                               # upwards: a consolidation
    ([(1800, 1886.3), (1697.7, 1207.2)], 1, False),                    # PB Fintech, 24 Sep 2026: a crash after the open
    ([(66, 66.4), (347, 66.4)], 1, False),                             # one wrong opening price
    ([(1.5, 1.5), (0.9, 0.9)], 1, False),                              # penny ticks
    ([(100, 100), (60, 60)], 30, False),                               # back from a suspension
    ([(100, 100), (80, 80)], 1, False),                                # the widest price band
])
def test_what_counts_as_a_break(db, stock, bars, step, found):
    put(db, bars, step)
    got = breaks.find(db, SID)
    assert [b.day for b in got] == ([D0 + timedelta(days=step)] if found else [])


def test_only_the_days_after_the_last_break_are_used(db, stock):
    put(db, [(100, 100), (100, 100), (50, 50), (51, 51), (20, 20), (21, 21)])
    rows = db.execute(text("select bar_date, close from price_bars_daily where stock_id = :s order by bar_date"), {"s": SID}).all()
    assert breaks.start(db, SID) == D0 + timedelta(days=4)
    assert [float(r.close) for r in breaks.clean(db, SID, rows)] == [20, 21]


def test_a_listed_action_is_named(db, stock):
    put(db, [(28, 28.62), (15.93, 15.93)])
    db.execute(text("insert into nse_corporate_actions (stock_id, ex_date, purpose, action_type, adjustment_factor, retrieved_at) "
                    "values (:s, :d, 'Interim Dividend - Rs 13 Per Share', 'DIVIDEND', 1, now())"), {"s": SID, "d": D0 + timedelta(days=1)})
    b = breaks.find(db, SID)[0]
    assert "Interim Dividend - Rs 13" in b.text and b.move_pct == -44.3


def test_clean_frame_touches_only_the_stock_with_the_break(db, monkeypatch):
    monkeypatch.setattr(breaks, "starts", lambda db: {"A": date(2026, 1, 3)})
    df = pd.DataFrame([(s, date(2026, 1, d)) for s in "AB" for d in range(1, 5)], columns=["stock_id", "bar_date"])
    out = breaks.clean_frame(db, df)
    assert list(out.groupby("stock_id").size()) == [2, 4]


def test_sme_actions_are_asked_for_as_well(monkeypatch):
    from app.ingestion.nse_mcp import corporate_actions as ca

    class Site:
        def _json(self, path):
            return [{"exDate": "07-Jul-2026", "subject": "BONUS 5:1"}] if "index=sme" in path else []
    monkeypatch.setattr(ca, "_website", Site())
    assert ca._from_website("X", D0, D0) == []
    a = ca._from_website("X", D0, D0, sme=True)[0]
    assert a["actionType"] == "BONUS" and a["adjustmentFactor"] == pytest.approx(1 / 6)


def test_a_break_nse_has_since_explained_is_rebuilt(db, stock, monkeypatch):
    from app.ingestion.nse_mcp import corporate_actions as ca
    from app.prices import nse_stocks
    day = date.today() - timedelta(days=10)
    monkeypatch.setattr(breaks, "latest", lambda db: {SID: Break(SID, day - timedelta(days=1), day, 600.0, 100.0, 101.0, None)})
    monkeypatch.setattr(ca, "ingest", lambda *a, **k: {})
    monkeypatch.setattr(nse_stocks, "_raw", lambda *a: {SID: []})
    monkeypatch.setattr(db, "commit", lambda: None)
    s = type("S", (), {"id": SID})()
    from types import SimpleNamespace as N
    acts = []
    monkeypatch.setattr(ca, "for_stock", lambda *a: acts)
    assert nse_stocks._now_explained(db, [s]) == []
    acts.append(N(ex_date=day, purpose="BONUS 5:1", action_type="BONUS", adjustment_factor=1 / 6))
    assert nse_stocks._now_explained(db, [s]) == [SID]
    acts[0] = N(ex_date=day, purpose="BONUS 1:3", action_type="BONUS", adjustment_factor=0.75)     # does not account for the fall
    assert nse_stocks._now_explained(db, [s]) == []
