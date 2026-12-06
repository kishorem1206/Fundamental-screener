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
    saved = store.save_drawing(db, a, _d())
    assert saved["version"] == 1 and saved["points"][1]["p"] == 1350.5
    moved = store.save_drawing(db, a, _d(points=[{"t": 1764892800, "p": 1290}, {"t": 1765497600, "p": 1340}], version=1))
    assert moved["version"] == 2
    with pytest.raises(store.VersionConflict):            # a second tab still holding version 1
        store.save_drawing(db, a, _d(version=1))
    assert [x["id"] for x in store.list_drawings(db, a, "NSE:RELIANCE")] == ["d-test-1"]
    assert store.list_drawings(db, b, "NSE:RELIANCE") == [] or all(x["id"] != "d-test-1" for x in store.list_drawings(db, b, "NSE:RELIANCE"))
    with pytest.raises(ValueError):                       # another user cannot overwrite it
        store.save_drawing(db, b, _d(version=2))
    assert not store.delete_drawing(db, b, "d-test-1") and store.delete_drawing(db, a, "d-test-1")


def test_drawing_validation(db):
    a, _ = _two_users(db)
    for bad in (_d(kind="laser"), _d(points=[]), _d(points=[{"x": 1, "y": 2}]), _d(id="")):
        with pytest.raises(ValueError):
            store.save_drawing(db, a, bad)
