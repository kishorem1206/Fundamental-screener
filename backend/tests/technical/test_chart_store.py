"""Per-user chart content (app/technical/chart/store.py). Rolled-back transactions only."""
from datetime import datetime, timezone

import pytest
from sqlalchemy import text

from app.technical.chart import store


def _two_users(db):
    ids = [r[0] for r in db.execute(text("select id from auth_users order by id limit 2")).all()]
    while len(ids) < 2:
        ids.append(db.execute(text("insert into auth_users (email, role, status, can_use_ai, must_change_password, signup_method, created_at) "
                                   "values (:e, 'member', 'active', true, false, 'admin', :t) returning id"),
                              {"e": f"chart-test-{len(ids)}@example.invalid", "t": datetime.now(timezone.utc)}).scalar())
    return ids


def test_templates_are_per_user_and_replace_by_name(db):
    a, b = _two_users(db)
    store.save_template(db, a, "Swing", [{"id": "ema", "params": {"length": 20}}])
    store.save_template(db, a, "Swing", [{"id": "ema", "params": {"length": 50}}])
    store.save_template(db, b, "Mine", [{"id": "rsi", "params": {}}])
    mine = [t for t in store.list_templates(db, a) if t["name"] == "Swing"]
    assert len(mine) == 1 and mine[0]["specs"][0]["params"]["length"] == 50
    assert all(t["name"] != "Mine" for t in store.list_templates(db, a))
    assert store.delete_template(db, a, "Swing") and not store.delete_template(db, a, "Swing")
    assert any(t["name"] == "Mine" for t in store.list_templates(db, b))


def test_template_needs_a_name_and_a_list(db):
    a, _ = _two_users(db)
    with pytest.raises(ValueError):
        store.save_template(db, a, "  ", [])
    with pytest.raises(ValueError):
        store.save_template(db, a, "x", "not a list")


def _d(**kw):
    base = {"id": "d-test-1", "stock_id": "NSE:RELIANCE", "kind": "trendline", "points": [{"t": 1764892800, "p": 1300.0}, {"t": 1765497600, "p": 1350.5}],
            "style": {"color": "#f5b942", "width": 2}, "tf_scope": "all"}
    base.update(kw)
    return base


def test_drawings_round_trip_per_user_with_versions(db):
    a, b = _two_users(db)
    before = {x["id"] for x in store.list_drawings(db, a, "NSE:RELIANCE")}      # the user's own drawings, if any
    saved = store.save_drawing(db, a, _d())
    assert saved["version"] == 1 and saved["points"][1]["p"] == 1350.5
    moved = store.save_drawing(db, a, _d(points=[{"t": 1764892800, "p": 1290}, {"t": 1765497600, "p": 1340}], version=1))
    assert moved["version"] == 2
    with pytest.raises(store.VersionConflict):            # a second tab still holding version 1
        store.save_drawing(db, a, _d(version=1))
    assert [x["id"] for x in store.list_drawings(db, a, "NSE:RELIANCE") if x["id"] not in before] == ["d-test-1"]
    assert store.list_drawings(db, b, "NSE:RELIANCE") == [] or all(x["id"] != "d-test-1" for x in store.list_drawings(db, b, "NSE:RELIANCE"))
    with pytest.raises(ValueError):                       # another user cannot overwrite it
        store.save_drawing(db, b, _d(version=2))
    assert not store.delete_drawing(db, b, "d-test-1") and store.delete_drawing(db, a, "d-test-1")


def test_drawing_validation(db):
    a, _ = _two_users(db)
    for bad in (_d(kind="laser"), _d(points=[]), _d(points=[{"x": 1, "y": 2}]), _d(id="")):
        with pytest.raises(ValueError):
            store.save_drawing(db, a, bad)


# ── layouts (Phase 10) ──────────────────────────────────────────────────────────────────────────────────────────────
def _layout(grid=2, **kw):
    charts = [{"symbol": "RELIANCE", "tf": "1D", "type": "candles", "specs": [{"key": "e1", "id": "ema", "params": {"length": 20}, "color": "#f5b942", "visible": True}], "compare": None},
              {"symbol": "IDX:Nifty Bank", "tf": "1W", "type": "heikin", "specs": [], "compare": "Nifty 50"},
              {"symbol": "INFY", "tf": "15M", "type": "line", "specs": [], "compare": None},
              {"symbol": "TCS", "tf": "1H", "type": "bars", "specs": [], "compare": None}][:grid]
    return {"grid": grid, "sync": {"symbol": False, "tf": True, "crosshair": True}, "active": 0, "charts": charts, **kw}


def test_layouts_restore_exactly_per_user(db):
    a, b = _two_users(db)
    lay = _layout(4, active=3)
    store.save_layout(db, a, "Four", lay)
    store.save_layout(db, b, "Theirs", _layout(1))
    got = [x for x in store.list_layouts(db, a) if x["name"] == "Four"]
    assert len(got) == 1 and got[0]["layout"] == lay                     # exactly what was saved
    assert all(x["name"] != "Theirs" for x in store.list_layouts(db, a))
    store.save_layout(db, a, "Four", _layout(2))                          # same name replaces
    assert [x["layout"]["grid"] for x in store.list_layouts(db, a) if x["name"] == "Four"] == [2]
    assert store.delete_layout(db, a, "Four") and not store.delete_layout(db, a, "Four")


@pytest.mark.parametrize("bad", [
    {"grid": 3, "charts": []},
    {**_layout(2), "charts": _layout(1)["charts"]},
    {**_layout(1), "charts": [{**_layout(1)["charts"][0], "tf": "7M"}]},
    {**_layout(1), "charts": [{**_layout(1)["charts"][0], "type": "footprint"}]},
    {**_layout(1), "charts": [{**_layout(1)["charts"][0], "symbol": " "}]},
    {**_layout(1), "active": 1},
    {**_layout(1), "sync": {"symbol": "yes"}},
    {**_layout(1), "charts": [{**_layout(1)["charts"][0], "specs": [{}] * 21}]},
    "not a layout",
])
def test_layout_validation(db, bad):
    a, _ = _two_users(db)
    with pytest.raises(ValueError):
        store.save_layout(db, a, "Bad", bad)
    with pytest.raises(ValueError):
        store.save_layout(db, a, "  ", _layout(1))


def test_layout_endpoints():
    from fastapi.testclient import TestClient
    from app.main import app
    c = TestClient(app)
    r = c.put("/api/technical/chart/layouts", json={"name": "zz-test-layout", "layout": _layout(2)})
    try:
        assert r.status_code == 200 and r.json()["layout"]["grid"] == 2
        assert any(x["name"] == "zz-test-layout" for x in c.get("/api/technical/chart/layouts").json()["layouts"])
        assert c.put("/api/technical/chart/layouts", json={"name": "zz-bad", "layout": {"grid": 3}}).status_code == 400
    finally:
        assert c.delete("/api/technical/chart/layouts/zz-test-layout").json()["deleted"]
