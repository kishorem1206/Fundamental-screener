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
