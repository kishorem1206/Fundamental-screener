"""W7: alerts on price, indicators and drawings, checked on a simulated feed; frequencies, expiry, delivery; the
"Alert me when…" parser uses the free models only. Rolled-back transactions only; no email is sent."""
from datetime import datetime, timedelta, timezone

import numpy as np
import pytest

from app.infrastructure.database.models import ChartAlert, ChartDrawing
from app.technical.chart import alerts
from app.technical.chart.studies import Bars

NOW = datetime(2026, 12, 7, 6, 0, tzinfo=timezone.utc)


def _bars(closes):
    c = np.asarray(closes, float)
    n = len(c)
    return Bars(1.7e9 + np.arange(n) * 86400.0, c, c + 0.5, c - 0.5, c, np.full(n, 1000.0), False)


def _alert(db, user, cond, freq="once", **kw):
    v = alerts.check({"tf": "1D", "condition": cond, "frequency": freq, **kw})
    a = ChartAlert(user_id=user, stock_id="NSE:RELIANCE", status="active", created_at=NOW, updated_at=NOW, **v)
    db.add(a); db.flush()
    return a


@pytest.fixture
def user(db):
    from tests.technical.test_chart_store import _two_users
    return _two_users(db)[0]


@pytest.fixture(autouse=True)
def no_email(monkeypatch):
    sent = []
    monkeypatch.setattr(alerts, "send_email", lambda s, b: sent.append(s) or "sent (test)")
    return sent


def test_validation():
    for bad in ({"op": "nope"}, {"op": "crossing", "target": {"type": "x"}}, {"op": "moving_up_pct", "pct": 0, "bars": 5},
                {"op": "entering_channel", "target": {"type": "value", "value": 1}}, {"op": "greater", "source": {"type": "indicator", "id": "zz"}, "target": {"type": "value", "value": 1}}):
        with pytest.raises((ValueError, TypeError)):
            alerts.check({"tf": "1D", "condition": bad})
    with pytest.raises(ValueError):
        alerts.check({"tf": "1D", "condition": {"op": "greater", "target": {"type": "value", "value": 1}}, "frequency": "hourly"})


def test_price_crossing_up_once(db, user, no_email):
    a = _alert(db, user, {"op": "crossing_up", "target": {"type": "value", "value": 105}}, notify={"email": True})
    assert alerts.check_one(db, a, NOW, _bars([100, 101, 104])) is None
    ev = alerts.check_one(db, a, NOW, _bars([100, 101, 104, 106]))
    assert ev is not None and a.status == "triggered" and "crossing up 105" in ev.text and ev.delivery["email"] == "sent (test)" and no_email


def test_frequencies(db, user):
    per_bar = _alert(db, user, {"op": "greater", "target": {"type": "value", "value": 100}}, "once_per_bar")
    b = _bars([99, 101, 102])
    assert alerts.check_one(db, per_bar, NOW, b) is not None
    assert alerts.check_one(db, per_bar, NOW, b) is None          # same candle: not again
    assert alerts.check_one(db, per_bar, NOW, _bars([99, 101, 102, 103])) is not None and per_bar.status == "active"
    every = _alert(db, user, {"op": "greater", "target": {"type": "value", "value": 100}}, "every_time")
    assert alerts.check_one(db, every, NOW, b) and alerts.check_one(db, every, NOW, b)
    close = _alert(db, user, {"op": "crossing_up", "target": {"type": "value", "value": 100}}, "once_per_bar_close")
    assert alerts.check_one(db, close, NOW, _bars([98, 99, 101])) is None        # the forming candle crossed; not yet closed
    assert alerts.check_one(db, close, NOW, _bars([98, 99, 101, 100.5])) is not None


def test_expiry(db, user):
    a = _alert(db, user, {"op": "greater", "target": {"type": "value", "value": 1}}, expires_at=(NOW - timedelta(minutes=1)).isoformat())
    assert alerts.check_one(db, a, NOW, _bars([5, 6])) is None and a.status == "expired"


def test_indicator_and_moving(db, user):
    a = _alert(db, user, {"source": {"type": "price"}, "op": "crossing_up", "target": {"type": "indicator", "id": "sma", "params": {"length": 3}}})
    closes = [10, 10, 10, 9, 8, 8, 12]
    assert alerts.check_one(db, a, NOW, _bars(closes)) is not None
    m = _alert(db, user, {"op": "moving_up_pct", "pct": 5, "bars": 2})
    assert alerts.check_one(db, m, NOW, _bars([100, 100, 104])) is None
    assert alerts.check_one(db, m, NOW, _bars([100, 100, 106])) is not None


def test_drawings(db, user):
    t0 = 1.7e9
    line = ChartDrawing(id="d-alert-1", user_id=user, stock_id="NSE:RELIANCE", tf_scope="all", kind="trendline",
                        points=[{"t": t0, "p": 100}, {"t": t0 + 86400 * 4, "p": 104}], style={}, text=None, locked=False, version=1, updated_at=NOW)
    box = ChartDrawing(id="d-alert-2", user_id=user, stock_id="NSE:RELIANCE", tf_scope="all", kind="rect",
                       points=[{"t": t0, "p": 110}, {"t": t0 + 86400, "p": 100}], style={}, text=None, locked=False, version=1, updated_at=NOW)
    db.add_all([line, box]); db.flush()
    # the line rises 1 a day: 104 on day 4, 105 on day 5
    a = _alert(db, user, {"op": "crossing_down", "target": {"type": "drawing", "drawing_id": "d-alert-1"}})
    assert alerts.check_one(db, a, NOW, _bars([101, 102, 103, 105, 104.5, 104.8])) is not None
    e = _alert(db, user, {"op": "entering_channel", "target": {"type": "drawing", "drawing_id": "d-alert-2"}})
    assert alerts.check_one(db, e, NOW, _bars([95, 96, 99, 101])) is not None
    x = _alert(db, user, {"op": "exiting_channel", "target": {"type": "drawing", "drawing_id": "d-alert-2"}})
    assert alerts.check_one(db, x, NOW, _bars([105, 106, 109, 111])) is not None
    db.delete(line); db.flush()
    assert alerts.check_one(db, a.__class__(**{**{k: getattr(a, k) for k in ("user_id", "stock_id", "tf", "condition", "frequency", "notify", "created_at", "updated_at")},
                                               "status": "active"}), NOW, _bars([1, 2])) is None


def test_parser_uses_free_models_only(monkeypatch):
    import app.llm.client as client

    def no_claude(*a, **k):
        raise AssertionError("Claude must not be called")
    monkeypatch.setattr(client, "_ask_claude", no_claude)
    monkeypatch.setattr(client.config, "llm_primary", "claude", raising=False)

    def fake_groq(result, system, user, **k):
        result.text = '{"source": {"type": "price"}, "op": "crossing_up", "target": {"type": "value", "value": 1500}, "frequency": "once", "tf": "1D", "explain": "Price crosses up 1500."}'
        result.provider = "groq"
    monkeypatch.setattr(client, "_ask_groq", fake_groq)
    got = alerts.parse_request("tell me when reliance goes above 1500")
    assert got["condition"]["op"] == "crossing_up" and got["condition"]["target"]["value"] == 1500 and got["provider"] == "groq"


def test_email_not_set_up(monkeypatch):
    import importlib
    real = importlib.reload(alerts).send_email
    from app.config import config
    monkeypatch.setattr(config, "smtp_user", "")
    assert real("x", "y").startswith("not set up")


def test_alert_endpoints():
    from fastapi.testclient import TestClient

    from app.main import app
    c = TestClient(app)
    r = c.post("/api/technical/chart/alerts", json={"symbol": "RELIANCE", "tf": "1D", "condition": {"op": "greater", "target": {"type": "value", "value": 999999}},
                                                   "frequency": "once", "notify": {"email": False}})
    assert r.status_code == 200, r.text
    aid = r.json()["id"]
    try:
        assert any(x["id"] == aid for x in c.get("/api/technical/chart/alerts").json()["alerts"])
        assert c.patch(f"/api/technical/chart/alerts/{aid}", json={"status": "paused"}).json()["status"] == "paused"
        assert c.post("/api/technical/chart/alerts", json={"symbol": "RELIANCE", "condition": {"op": "bad"}}).status_code == 400
        assert "events" in c.get("/api/technical/chart/alert-events").json()
    finally:
        assert c.delete(f"/api/technical/chart/alerts/{aid}").json()["deleted"]


def test_parser_copes_with_odd_answers(monkeypatch):
    import app.llm.client as client
    answers = iter(['{"op": "greater", "target": 1500, "frequency": "once"}', '{"op": "greater", "target": {"type": "zz"}}', "no json here"])

    def fake(result, system, user, **k):
        result.text, result.provider = next(answers), "groq"
    monkeypatch.setattr(client, "_ask_groq", fake)
    assert alerts.parse_request("above 1500")["condition"]["target"] == {"type": "value", "value": 1500.0}
    for _ in range(2):
        with pytest.raises(ValueError, match="by hand"):
            alerts.parse_request("x")
