"""W9: watchlists (per user), quotes, hotlists, calendar and news panels. Rolled-back transactions only."""
import pytest
from fastapi.testclient import TestClient

from app.technical.chart import panels, store


def test_watchlists_per_user(db):
    from tests.technical.test_chart_store import _two_users
    a, b = _two_users(db)
    w = store.save_watchlist(db, a, "zz list", [{"symbol": "reliance", "flag": "red"}, "TCS", {"symbol": "RELIANCE"}, {"symbol": "IDX:Nifty 50"}, {"symbol": "X", "flag": "pink"}])
    assert [x["symbol"] for x in w["items"]] == ["RELIANCE", "TCS", "IDX:Nifty 50"] and w["items"][0]["flag"] == "red"
    assert any(x["id"] == w["id"] for x in store.list_watchlists(db, a)) and not any(x["id"] == w["id"] for x in store.list_watchlists(db, b))
    with pytest.raises(ValueError):
        store.save_watchlist(db, b, "steal", [], w["id"])
    assert not store.delete_watchlist(db, b, w["id"]) and store.delete_watchlist(db, a, w["id"])


def test_quotes_and_hotlists(db):
    q = panels.quotes(db, ["RELIANCE", "IDX:Nifty 50", "NOPE123"])
    assert q["RELIANCE"]["last"] > 0 and "IDX:Nifty 50" in q and "NOPE123" not in q
    r = q["RELIANCE"]
    if r["chg"] is not None:
        assert r["chg_pct"] == pytest.approx(r["chg"] / (r["last"] - r["chg"]) * 100, abs=0.01)
    h = panels.hotlists(db, 5)
    assert h["date"] and len(h["gainers"]) == 5 and h["gainers"][0]["chg_pct"] >= h["gainers"][-1]["chg_pct"]
    assert h["losers"][0]["chg_pct"] <= h["losers"][-1]["chg_pct"] and h["active"][0]["value_cr"] >= h["active"][-1]["value_cr"]
    assert all(x["high52"] for x in h["highs"]) and all(x["low52"] for x in h["lows"])


def test_calendar_and_news(db):
    c = panels.calendar(db, 14, "RELIANCE")
    assert "economic_note" in c and isinstance(c["results"], list)
    n = panels.news(db, "INFY", 3)
    assert len(n["market"]) <= 3 and all("headline" in x for x in n["company"])


def test_endpoints():
    from app.main import app
    c = TestClient(app)
    r = c.put("/api/technical/chart/watchlists", json={"name": "zz-endpoint", "items": [{"symbol": "RELIANCE", "flag": ""}]})
    assert r.status_code == 200
    wid = r.json()["id"]
    try:
        assert c.put("/api/technical/chart/watchlists", json={"name": "zz-endpoint", "items": []}).status_code == 400   # same name
        assert "RELIANCE" in c.get("/api/technical/chart/quotes", params={"symbols": "RELIANCE"}).json()["quotes"]
        assert c.get("/api/technical/chart/hotlists").json()["date"]
        assert "results" in c.get("/api/technical/chart/calendar").json() and "market" in c.get("/api/technical/chart/news").json()
    finally:
        assert c.delete(f"/api/technical/chart/watchlists/{wid}").json()["deleted"]
