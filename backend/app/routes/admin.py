"""Admin: approve, create, switch off and remove accounts; the kill switches; the audit log.

Safeguards: an admin cannot switch off, demote or delete their own account, and
the last active admin can never be removed, so the app cannot be locked out of itself.
"""
from __future__ import annotations

import re
from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy import func

from app.auth import CurrentUser, admin_user, core
from app.auth.middleware import client_ip
from app.infrastructure.database.client import get_db
from app.infrastructure.database.models import AuthEvent, AuthSession, AuthUser, PortfolioConnection

router = APIRouter(prefix="/api/admin")

_EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_ROLES = {"admin", "member"}


class NewUser(BaseModel):
    email: str = Field(..., max_length=254)
    name: str = Field(..., min_length=1, max_length=100)
    role: str = "member"
    can_use_ai: bool = True


class Approval(BaseModel):
    role: str = "member"
    can_use_ai: bool = True


class Changes(BaseModel):
    name: str | None = Field(None, max_length=100)
    role: str | None = None
    can_use_ai: bool | None = None


class Switches(BaseModel):
    lockdown: bool | None = None
    signups_open: bool | None = None


def _row(u: AuthUser, sessions: dict[int, tuple[int, object]], linked: dict[int, list[str]] | None = None) -> dict:
    count, seen = sessions.get(u.id, (0, None))
    return {"id": u.id, "email": u.email, "name": u.name, "avatar_url": u.avatar_url, "role": u.role, "status": u.status,
            "can_use_ai": u.can_use_ai, "must_change_password": u.must_change_password, "signup_method": u.signup_method,
            "email_verified": u.google_sub is not None or u.signup_method == "admin",
            "created_at": u.created_at.isoformat(), "approved_at": u.approved_at.isoformat() if u.approved_at else None,
            "last_login_at": u.last_login_at.isoformat() if u.last_login_at else None,
            "sessions": count, "last_seen_at": seen.isoformat() if seen else None, "brokers": (linked or {}).get(u.id, [])}


def _target(db, user_id: int) -> AuthUser:
    u = db.get(AuthUser, user_id)
    if u is None:
        raise HTTPException(404, "No such account")
    return u


def _not_self(admin: CurrentUser, u: AuthUser, what: str) -> None:
    if u.id == admin.id:
        raise HTTPException(409, f"You cannot {what} your own account")


def _keeps_an_admin(db, u: AuthUser) -> None:
    if u.role == "admin" and u.status == "active" and core.active_admins(db) <= 1:
        raise HTTPException(409, "This is the last active admin; make someone else an admin first")


@router.get("/users")
def users(admin: CurrentUser = Depends(admin_user)):
    db = get_db()
    try:
        live = db.query(AuthSession.user_id, func.count(), func.max(AuthSession.last_seen_at)) \
            .filter(AuthSession.expires_at > core.now()).group_by(AuthSession.user_id).all()
        sessions = {uid: (n, seen) for uid, n, seen in live}
        order = {"pending": 0, "active": 1, "disabled": 2, "rejected": 3}
        rows = sorted(db.query(AuthUser).all(), key=lambda u: (order.get(u.status, 9), u.created_at))
        linked: dict[int, list[str]] = {}
        for c in db.query(PortfolioConnection):   # which sources are linked; never a key or token
            live = c.kind == "KITE" and c.token is not None and c.token_expires_at and c.token_expires_at > core.now()
            name = {"GSHEET": "Google Sheet"}.get(c.kind, c.kind.title())
            linked.setdefault(c.user_id, []).append(f"{name}{' (logged in today)' if live else ''}")
        return {"users": [_row(u, sessions, linked) for u in rows], "me": admin.id}
    finally:
        db.close()


@router.post("/users", status_code=201)
def create_user(body: NewUser, request: Request, admin: CurrentUser = Depends(admin_user)):
    """An account the admin makes directly: active at once, with a one-time password to hand over."""
    email = body.email.strip().lower()
    if not _EMAIL.match(email):
        raise HTTPException(422, "Enter a valid email address")
    if body.role not in _ROLES:
        raise HTTPException(422, "Role must be admin or member")
    db = get_db()
    try:
        if db.query(AuthUser).filter(AuthUser.email == email).first():
            raise HTTPException(409, "An account with this email already exists")
        password = core.temporary_password()
        t = core.now()
        u = AuthUser(email=email, name=body.name.strip(), password_hash=core.hash_password(password), role=body.role, status="active",
                     can_use_ai=body.can_use_ai, must_change_password=True, signup_method="admin", created_at=t, approved_at=t, approved_by=admin.id)
        db.add(u)
        db.commit()
        core.record(db, "user_created", user_id=u.id, actor_id=admin.id, email=email, ip=client_ip(request.scope), role=body.role)
        return {"user": _row(u, {}), "temporary_password": password}
    finally:
        db.close()


@router.post("/users/{user_id}/approve")
def approve(user_id: int, body: Approval, request: Request, admin: CurrentUser = Depends(admin_user)):
    if body.role not in _ROLES:
        raise HTTPException(422, "Role must be admin or member")
    db = get_db()
    try:
        u = _target(db, user_id)
        u.status, u.role, u.can_use_ai, u.approved_at, u.approved_by = "active", body.role, body.can_use_ai, core.now(), admin.id
        db.commit()
        core.forget()
        core.record(db, "user_approved", user_id=u.id, actor_id=admin.id, email=u.email, ip=client_ip(request.scope), role=body.role, can_use_ai=body.can_use_ai)
        return _row(u, {})
    finally:
        db.close()


def _set_status(user_id: int, status: str, event: str, request: Request, admin: CurrentUser) -> dict:
    db = get_db()
    try:
        u = _target(db, user_id)
        if status != "active":
            _not_self(admin, u, "switch off")
            _keeps_an_admin(db, u)
        u.status = status
        db.commit()
        ended = core.end_sessions(db, u.id) if status != "active" else 0
        if status != "active":
            from app.portfolio.connections import end_kite_session
            end_kite_session(db, u.id)
        core.forget()
        core.record(db, event, user_id=u.id, actor_id=admin.id, email=u.email, ip=client_ip(request.scope), sessions_ended=ended)
        return _row(u, {})
    finally:
        db.close()


@router.post("/users/{user_id}/reject")
def reject(user_id: int, request: Request, admin: CurrentUser = Depends(admin_user)):
    return _set_status(user_id, "rejected", "user_rejected", request, admin)


@router.post("/users/{user_id}/disable")
def disable(user_id: int, request: Request, admin: CurrentUser = Depends(admin_user)):
    return _set_status(user_id, "disabled", "user_disabled", request, admin)


@router.post("/users/{user_id}/enable")
def enable(user_id: int, request: Request, admin: CurrentUser = Depends(admin_user)):
    return _set_status(user_id, "active", "user_enabled", request, admin)


@router.patch("/users/{user_id}")
def change(user_id: int, body: Changes, request: Request, admin: CurrentUser = Depends(admin_user)):
    db = get_db()
    try:
        u = _target(db, user_id)
        changed = {}
        if body.role is not None and body.role != u.role:
            if body.role not in _ROLES:
                raise HTTPException(422, "Role must be admin or member")
            if body.role == "member":
                _not_self(admin, u, "demote")
                _keeps_an_admin(db, u)
            u.role = changed["role"] = body.role
        if body.can_use_ai is not None and body.can_use_ai != u.can_use_ai:
            u.can_use_ai = changed["can_use_ai"] = body.can_use_ai
        if body.name is not None and body.name.strip() and body.name.strip() != u.name:
            u.name = changed["name"] = body.name.strip()
        db.commit()
        core.forget()
        if changed:
            core.record(db, "user_changed", user_id=u.id, actor_id=admin.id, email=u.email, ip=client_ip(request.scope), **changed)
        return _row(u, {})
    finally:
        db.close()


@router.post("/users/{user_id}/signout")
def sign_out_user(user_id: int, request: Request, admin: CurrentUser = Depends(admin_user)):
    db = get_db()
    try:
        u = _target(db, user_id)
        keep = request.cookies.get(core.COOKIE) if u.id == admin.id else None
        ended = core.end_sessions(db, u.id, keep_token=keep)
        core.record(db, "user_signed_out", user_id=u.id, actor_id=admin.id, email=u.email, ip=client_ip(request.scope), sessions_ended=ended)
        return {"sessions_ended": ended}
    finally:
        db.close()


@router.post("/users/{user_id}/reset-password")
def reset_password(user_id: int, request: Request, admin: CurrentUser = Depends(admin_user)):
    """A one-time password to hand over; the person must choose a new one when they sign in. Ends their sessions."""
    db = get_db()
    try:
        u = _target(db, user_id)
        password = core.temporary_password()
        u.password_hash, u.must_change_password = core.hash_password(password), True
        db.commit()
        keep = request.cookies.get(core.COOKIE) if u.id == admin.id else None
        core.end_sessions(db, u.id, keep_token=keep)
        core.record(db, "password_reset", user_id=u.id, actor_id=admin.id, email=u.email, ip=client_ip(request.scope))
        return {"temporary_password": password}
    finally:
        db.close()


@router.delete("/users/{user_id}")
def delete_user(user_id: int, request: Request, admin: CurrentUser = Depends(admin_user)):
    """Removes the account, its sessions and everything private to it: chats, holdings, trades, broker keys, usage."""
    db = get_db()
    try:
        u = _target(db, user_id)
        _not_self(admin, u, "delete")
        _keeps_an_admin(db, u)
        email = u.email
        from app.portfolio.connections import end_kite_session
        end_kite_session(db, u.id)   # tell Kite too; the rows themselves go with the account
        db.delete(u)
        db.commit()
        core.forget()
        core.record(db, "user_deleted", user_id=user_id, actor_id=admin.id, email=email, ip=client_ip(request.scope))
        return {"deleted": True}
    finally:
        db.close()


# ── Kill switches ─────────────────────────────────────────────────────────────

@router.get("/switches")
def switches(admin: CurrentUser = Depends(admin_user)):
    db = get_db()
    try:
        live = db.query(func.count()).select_from(AuthSession).filter(AuthSession.expires_at > core.now()).scalar()
        return {key: core.switch(db, key) for key in core.SWITCHES} | {"active_sessions": live}
    finally:
        db.close()


@router.put("/switches")
def set_switches(body: Switches, request: Request, admin: CurrentUser = Depends(admin_user)):
    db = get_db()
    try:
        for key, on in body.model_dump(exclude_none=True).items():
            core.set_switch(db, key, on, admin.id)
            core.record(db, f"{key}_{'on' if on else 'off'}", actor_id=admin.id, ip=client_ip(request.scope))
        core.forget()
        return {key: core.switch(db, key) for key in core.SWITCHES}
    finally:
        db.close()


@router.post("/signout-everyone")
def sign_out_everyone(request: Request, admin: CurrentUser = Depends(admin_user)):
    """Ends every session except the admin's own browser."""
    db = get_db()
    try:
        ended = core.end_sessions(db, keep_token=request.cookies.get(core.COOKIE))
        core.record(db, "everyone_signed_out", actor_id=admin.id, ip=client_ip(request.scope), sessions_ended=ended)
        return {"sessions_ended": ended}
    finally:
        db.close()


@router.post("/end-broker-sessions")
def end_broker_sessions(request: Request, admin: CurrentUser = Depends(admin_user)):
    """Ends every person's Kite session for the day (their saved keys stay; they can log in to Kite again)."""
    from app.portfolio.connections import end_every_kite_session

    db = get_db()
    try:
        ended = end_every_kite_session(db)
        core.record(db, "broker_sessions_ended", actor_id=admin.id, ip=client_ip(request.scope), sessions_ended=ended)
        return {"sessions_ended": ended}
    finally:
        db.close()


@router.post("/users/{user_id}/end-broker-session")
def end_user_broker_session(user_id: int, request: Request, admin: CurrentUser = Depends(admin_user)):
    from app.portfolio.connections import end_kite_session

    db = get_db()
    try:
        u = _target(db, user_id)
        ended = end_kite_session(db, u.id)
        core.record(db, "broker_session_ended", user_id=u.id, actor_id=admin.id, email=u.email, ip=client_ip(request.scope))
        return {"ended": ended}
    finally:
        db.close()


@router.get("/usage")
def usage_report(days: int = 30, admin: CurrentUser = Depends(admin_user)):
    """Active time per person: today, this week, the period, all time, by day, by hour and by page."""
    from app.auth import usage

    db = get_db()
    try:
        return usage.report(db, max(1, min(days, 365)))
    finally:
        db.close()


@router.get("/events")
def events(limit: int = 200, days: int = 90, admin: CurrentUser = Depends(admin_user)):
    db = get_db()
    try:
        names = {u.id: u.email for u in db.query(AuthUser.id, AuthUser.email)}
        rows = db.query(AuthEvent).filter(AuthEvent.at >= core.now() - timedelta(days=days)) \
            .order_by(AuthEvent.at.desc()).limit(min(limit, 1000)).all()
        return {"events": [{"at": e.at.isoformat(), "event": e.event, "email": e.email or names.get(e.user_id),
                            "actor": names.get(e.actor_id) if e.actor_id else None, "ip": e.ip, "detail": e.detail} for e in rows]}
    finally:
        db.close()
