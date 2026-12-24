"""W12: options (PCR, max pain, ATM by hand on a stubbed NSE answer), ETFs by index membership, bonds by ISIN issuer
code, the option-OI indicator, and private notes. NSE is stubbed: no network."""
import math
from types import SimpleNamespace

import pytest

from app.ingestion import nse_live_pages as nse
from app.technical.chart import candles as ch
from app.technical.chart import screens
from app.technical.chart.sector import resolve


def _leg(oi, ltp=10.0, iv=20.0):
    return {"openInterest": oi, "changeinOpenInterest": 1, "totalTradedVolume": 5, "impliedVolatility": iv, "lastPrice": ltp, "change": 0, "buyPrice1": ltp, "sellPrice1": ltp}


@pytest.fixture
def fake_nse(monkeypatch):
    chain = {"records": {"timestamp": "04-Dec-2026 15:30:00", "underlyingValue": 102.0, "data": [
        {"strikePrice": 90, "CE": _leg(10), "PE": _leg(100)}, {"strikePrice": 100, "CE": _leg(50), "PE": _leg(60)},
        {"strikePrice": 110, "CE": _leg(200), "PE": _leg(5)}]}}
    answers = {"option-chain-contract-info": {"expiryDates": ["29-Dec-2026", "25-Jan-2027"]}, "option-chain-v3": chain,
               "etf": {"data": [{"symbol": "NIFTYBEES", "assets": "NIFTY 50 Index", "ltP": "290"}, {"symbol": "GOLDBEES", "assets": "Gold"}]},
               "liveBonds-traded-on-cm": {"data": [{"symbol": "8RIL30", "isin": "INE002A08534", "coupr": "8"}, {"symbol": "X", "isin": "INE999Z07AA1"}]}}
    seen = []
    monkeypatch.setattr(nse, "_get", lambda path, params=None, ttl=60, page="": seen.append((path, params)) or answers[path])
    return seen


def test_option_chain_maths(db, fake_nse):
    oc = screens.options(resolve(db, "RELIANCE"))
    assert oc["expiry"] == "29-Dec-2026" and oc["atm"] == 100 and oc["spot"] == 102
    assert oc["pcr"] == pytest.approx(165 / 260, abs=1e-3)
    # payout at 100: calls 10×10 + puts 5×10 = 150; at 90: calls 0 + puts 60×10 + 5×20 = 700; at 110: calls 10×20 + 50×10 = 700 → 100
    assert oc["max_pain"] == 100
    assert ("option-chain-v3", {"type": "Equity", "symbol": "RELIANCE", "expiry": "29-Dec-2026"}) in fake_nse
    idx = screens.options(resolve(db, "IDX:Nifty 50"))
    assert ("option-chain-v3", {"type": "Indices", "symbol": "NIFTY", "expiry": "29-Dec-2026"}) in fake_nse and idx["rows"]


def test_historical_volatility_uses_252_trading_days(db, fake_nse, monkeypatch):
    """The user's choice of 24 Dec 2026: the same year as the F&O pages, not TradingView's 365 days."""
    closes = [100 * math.exp(0.01 * (i % 2)) for i in range(80)]     # up 1% and down 1% in turn: a daily deviation of 1%
    monkeypatch.setattr(ch, "series", lambda *a: [SimpleNamespace(close=c) for c in closes])
    assert screens.volatility(db, resolve(db, "RELIANCE"))["hv"] == {20: 15.87, 60: 15.87}      # 1% × √252


def test_etfs_and_bonds(db, fake_nse):
    e = screens.etfs_for(db, resolve(db, "RELIANCE"))
    assert [x["symbol"] for x in e["items"]] == ["NIFTYBEES"] and "Nifty 50" in e["indices"]
    b = screens.bonds_for(db, resolve(db, "RELIANCE"))
    assert [x["symbol"] for x in b["items"]] == ["8RIL30"] and "rating" not in str(b["items"]).lower()


def test_options_oi_indicator(db, fake_nse):
    import numpy as np

    from app.technical.chart.studies import Bars, compute
    st = resolve(db, "RELIANCE")
    b = Bars(np.arange(100) * 86400.0, *([np.full(100, 100.0)] * 4), np.full(100, 1.0), False, ctx={"db": db, "stock": st, "tf": "1D"})
    out = compute("options_oi", b, {"levels": 1})
    texts = [s["text"] for s in out["segments"]]
    assert "call OI 200 @ 110" in texts and "put OI 100 @ 90" in texts and "max pain 100" in texts


def test_nse_unavailable_is_a_message(db, monkeypatch):
    def down(*a, **k):
        raise nse.NseUnavailable("NSE's website could not be reached")
    monkeypatch.setattr(nse, "_get", down)
    assert "could not be reached" in screens.options(resolve(db, "RELIANCE"))["error"]
    assert "error" in screens.etfs_for(db, resolve(db, "RELIANCE"))


def test_notes_private():
    from fastapi.testclient import TestClient

    from app.main import app
    c = TestClient(app)
    r = c.put("/api/technical/chart/notes", json={"symbol": "RELIANCE", "title": "zz test", "body": "my note", "kind": "idea"})
    nid = r.json()["id"]
    try:
        got = c.get("/api/technical/chart/notes", params={"symbol": "RELIANCE"}).json()
        assert any(n["id"] == nid and n["kind"] == "idea" for n in got["notes"]) and "Private" in got["note"]
        assert c.put("/api/technical/chart/notes", json={"symbol": "RELIANCE", "title": "", "body": ""}).status_code == 400
    finally:
        assert c.delete(f"/api/technical/chart/notes/{nid}").json()["deleted"]
