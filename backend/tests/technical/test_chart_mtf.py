"""Multi-timeframe matrix (app/technical/chart/mtf_matrix.py)."""
from datetime import datetime

import pytest
from fastapi.testclient import TestClient

from app.technical.bollinger.sessions import IST
from app.technical.chart import mtf_matrix as mx
from app.technical.chart import candles as ch
from app.technical.mtf.rsi import rsi_series


def test_matrix_rows_follow_the_rules(db):
    m = mx.matrix(db, "NSE:RELIANCE", datetime(2026, 12, 4, 16, 0, tzinfo=IST))
    rows = {r["tf"]: r for r in m["rows"]}
    assert list(rows) == list(mx.ROWS)
    d = rows["1D"]
    assert d["status"] == "ok"
    want = "up" if d["close"] > d["ema20"] > d["ema50"] else "down" if d["close"] < d["ema20"] < d["ema50"] else "mixed"
    assert d["trend"] == want
    done = [c for c in ch.series(db, "NSE:RELIANCE", "1D", datetime(2026, 12, 4, 16, 0, tzinfo=IST)) if c.complete]
    assert abs(d["rsi"] - rsi_series([c.close for c in done])[-1]) < 1e-3          # the RSI screener's own value
    assert d["support"] is None or d["support"] < d["close"]
    assert d["resistance"] is None or d["resistance"] > d["close"]
    assert m["agreement"]["timeframes"] == sum(r.get("status") == "ok" for r in m["rows"])


def test_mtf_endpoint():
    from app.main import app
    r = TestClient(app).get("/api/technical/chart/RELIANCE/mtf")
    assert r.status_code == 200 and len(r.json()["rows"]) == 7 and "trend" in r.json()["rows"][2]
