"""W11: stock screens. Technicals counts equal the chart's Technical ratings indicator, seasonals by hand, filings
grouped by kind and quarter."""
import math
from datetime import date, datetime

import numpy as np
import pytest

from app.technical.bollinger.sessions import IST
from app.technical.chart import candles as ch
from app.technical.chart import screens
from app.technical.chart.sector import resolve
from app.technical.chart.studies import Bars, compute


def test_technicals_match_the_ratings_indicator(db):
    st = resolve(db, "RELIANCE")
    out = screens.technicals(db, st, ["1D", "1W"])
    for tf in ("1D", "1W"):
        full = ch.series(db, st.id, tf, datetime.now(IST))[-600:]
        b = Bars(np.array([ch.epoch(c.start) for c in full], float), np.array([c.open for c in full]), np.array([c.high for c in full]),
                 np.array([c.low for c in full]), np.array([c.close for c in full]), np.array([math.nan if c.volume is None else c.volume for c in full], float), False)
        hist = compute("ratings", b, {})["histogram"]
        cnt = out["timeframes"][tf]["counts"]
        assert cnt["ma"]["bullish"] - cnt["ma"]["bearish"] == hist["ma_net"][-1]
        assert cnt["oscillators"]["bullish"] - cnt["oscillators"]["bearish"] == hist["osc_net"][-1]
        assert len(out["timeframes"][tf]["mas"]) == 15 and len(out["timeframes"][tf]["oscillators"]) == 11
    text = str(out).lower()
    assert " buy" not in text and " sell" not in text


def test_seasonals_by_hand(db):
    st = resolve(db, "RELIANCE")
    s = screens.seasonals(db, st)
    rows = ch.series(db, st.id, "1D", datetime.now(IST))
    last_by_month = {}
    for c in rows:
        last_by_month[(c.start.year, c.start.month)] = c.close
    y = s["years"][-2]
    for m in (3, 7):
        prev = (y["year"], m - 1)
        want = (last_by_month[(y["year"], m)] / last_by_month[prev] - 1) * 100
        assert y["months"][m - 1] == pytest.approx(want, abs=0.01)
    assert y["return"] == pytest.approx((last_by_month[(y["year"], 12)] / last_by_month[(y["year"] - 1, 12)] - 1) * 100, abs=0.01)


def test_filing_kinds_and_quarters():
    assert screens._kind("INVESTOR_PRESENTATION", "") == ("slides", "earnings")
    assert screens._kind("COMPANY_FILING", "Transcript of the call") == ("transcript", "earnings")
    assert screens._kind("RESULTS_XBRL", "") == ("interim", "earnings")
    assert screens._kind("ANNUAL_REPORT", "") == ("annual", "reports")
    assert screens._kind("ACQUISITION_FILING", "") == ("event", "events")
    assert screens._fq(date(2026, 6, 30)) == "FY27 Q1" and screens._fq(date(2026, 3, 31)) == "FY26 Q4" and screens._fq(date(2026, 12, 31)) == "FY27 Q3"


def test_screen_endpoint():
    from fastapi.testclient import TestClient

    from app.main import app
    c = TestClient(app)
    f = c.get("/api/technical/chart/screen/filings", params={"symbol": "RELIANCE"}).json()
    assert f["items"] and not any(x["type"].startswith("NSE_SYMBOL") for x in f["items"])
    assert c.get("/api/technical/chart/screen/nope", params={"symbol": "RELIANCE"}).status_code == 404
