"""Accounts: nobody gets in without approval, and the admin's switches apply on the next request."""
import secrets

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.auth import core, policy
from app.infrastructure.database.client import get_db
from app.infrastructure.database.models import AuthUser
from app.main import app


def test_policy_says_who_may_do_what():
    assert policy.needs("GET", "/api/stocks") == "user"
    assert policy.needs("POST", "/api/technical/screens/run") == "user"
    assert policy.needs("PUT", "/api/market/settings") == "admin"
    assert policy.needs("POST", "/api/stages/recalculate") == "admin"
    assert policy.needs("GET", "/api/admin/users") == "admin"
    assert policy.needs("GET", "/mcp/") == "admin"
    assert policy.needs("POST", "/api/fundamental/analyses") == "ai"
    assert policy.needs("POST", "/api/technical/chat/sessions/abc/messages") == "ai"
    assert policy.needs("GET", "/api/fundamental/analyses") == "user"
    assert not policy.guarded("/api/auth/signin") and not policy.guarded("/assets/index.js")
    assert policy.guarded("/api/stocks") and policy.guarded("/openapi.json")


def test_passwords_are_hashed_and_checked():
    h = core.hash_password("correct horse battery")
    assert h.startswith("$argon2") and "correct" not in h
    user = AuthUser(password_hash=h)
    assert core.check_password(user, "correct horse battery")
    assert not core.check_password(user, "wrong one entirely")
    assert not core.check_password(None, "anything at all")
    assert core.password_problem("short") and not core.password_problem("long enough pw")


@pytest.fixture()
def people():
    """Two throwaway accounts made through the real app, removed afterwards with everything they left."""
    tag = secrets.token_hex(4)
    emails = [f"auth-test-{tag}-member@example.com", f"auth-test-{tag}-admin@example.com"]
    db = get_db()
    admin = AuthUser(email=emails[1], name="Test admin", password_hash=core.hash_password("admin password 1"), role="admin",
                     status="active", can_use_ai=True, signup_method="admin", created_at=core.now())
    db.add(admin)
    db.commit()
    lockdown_before = core.switch(db, "lockdown")
    try:
        yield emails
    finally:
        core.set_switch(db, "lockdown", lockdown_before, None)
        ids = [i for (i,) in db.execute(text("select id from auth_users where email = any(:e)"), {"e": emails})]
        db.execute(text("delete from auth_events where email = any(:e) or actor_id = any(:i) or user_id = any(:i)"), {"e": emails, "i": ids})
        db.execute(text("delete from auth_users where email = any(:e)"), {"e": emails})
        db.commit()
        db.close()
        core.forget()


def _client() -> TestClient:
    c = TestClient(app)
    c.headers.pop("Authorization", None)
    return c


def test_a_new_account_waits_for_approval_and_switches_apply_at_once(people):
    member_email, admin_email = people
    member, admin = _client(), _client()

    assert member.get("/api/stocks?limit=1").status_code == 401
    assert member.get("/api/auth/config").status_code == 200

    r = member.post("/api/auth/signup", json={"name": "Test member", "email": member_email, "password": "member password 1"})
    assert r.status_code == 202
    r = member.post("/api/auth/signin", json={"email": member_email, "password": "member password 1"})
    assert r.status_code == 403 and r.json()["detail"]["error"] == "PENDING"

    assert admin.post("/api/auth/signin", json={"email": admin_email, "password": "admin password 1"}).status_code == 200
    uid = next(u["id"] for u in admin.get("/api/admin/users").json()["users"] if u["email"] == member_email)
    assert admin.post(f"/api/admin/users/{uid}/approve", json={"role": "member", "can_use_ai": False}).status_code == 200

    assert member.post("/api/auth/signin", json={"email": member_email, "password": "member password 1"}).status_code == 200
    assert member.get("/api/auth/me").json()["user"]["role"] == "member"
    assert member.get("/api/stocks?limit=1").status_code == 200
    assert member.get("/api/admin/users").status_code == 403                     # admin pages
    assert member.put("/api/market/settings", json={}).status_code == 403       # shared settings
    assert member.post("/api/fundamental/analyses", json={}).json()["error"] == "AI_OFF"

    admin.put("/api/admin/switches", json={"lockdown": True})
    assert member.get("/api/stocks?limit=1").json()["error"] == "LOCKED"
    assert admin.get("/api/stocks?limit=1").status_code == 200                  # admins keep working
    admin.put("/api/admin/switches", json={"lockdown": False})
    assert member.get("/api/stocks?limit=1").status_code == 200

    admin.post(f"/api/admin/users/{uid}/disable")
    assert member.get("/api/stocks?limit=1").status_code == 401                 # signed out on the next request
    assert member.post("/api/auth/signin", json={"email": member_email, "password": "member password 1"}).json()["detail"]["error"] == "BLOCKED"


def test_the_last_admin_cannot_be_removed_and_requests_from_other_sites_are_refused(people):
    _, admin_email = people
    admin = _client()
    admin.post("/api/auth/signin", json={"email": admin_email, "password": "admin password 1"})
    me = admin.get("/api/auth/me").json()["user"]["id"]
    assert admin.post(f"/api/admin/users/{me}/disable").status_code == 409
    assert admin.delete(f"/api/admin/users/{me}").status_code == 409
    r = admin.put("/api/admin/switches", json={"signups_open": True}, headers={"Origin": "https://evil.example"})
    assert r.status_code == 403 and r.json()["error"] == "BAD_ORIGIN"


def test_a_wrong_password_is_throttled():
    c = _client()
    email = f"nobody-{secrets.token_hex(4)}@example.com"
    for _ in range(8):
        assert c.post("/api/auth/signin", json={"email": email, "password": "wrong password"}).status_code == 401
    assert c.post("/api/auth/signin", json={"email": email, "password": "wrong password"}).status_code == 429
    core.cleared(f"email:{email}", "ip:testclient")
    db = get_db()
    db.execute(text("delete from auth_events where email = :e"), {"e": email})
    db.commit()
    db.close()
