"""Accounts: passwords, sessions, the app-wide switches and the audit log.

A session is a random cookie; only its SHA-256 is stored. Every request looks
the session up, through a cache of a few seconds so the many page polls stay
cheap. Every admin action that takes access away clears that cache, so the
change applies on the next request, not after the cache expires.
"""
from __future__ import annotations

import hashlib
import secrets
import threading
import time
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerifyMismatchError
from sqlalchemy.orm import Session

from app.config import config
from app.infrastructure.database.models import AuthEvent, AuthSession, AuthSetting, AuthUser

COOKIE = "kss_session"
MIN_PASSWORD = 10
_CACHE_SECONDS = 15
_TOUCH_SECONDS = 300   # how often last_seen_at / the sliding expiry is written
_SWITCH_SECONDS = 5

_hasher = PasswordHasher()
_DUMMY_HASH = _hasher.hash("not a real password")


@dataclass(frozen=True)
class CurrentUser:
    id: int
    email: str
    name: str | None
    role: str
    status: str
    can_use_ai: bool
    must_change_password: bool
    avatar_url: str | None = None

    @property
    def is_admin(self) -> bool:
        return self.role == "admin"

    def public(self) -> dict:
        return {"id": self.id, "email": self.email, "name": self.name, "role": self.role, "status": self.status,
                "can_use_ai": self.can_use_ai, "must_change_password": self.must_change_password, "avatar_url": self.avatar_url}


def now() -> datetime:
    return datetime.now(timezone.utc)


def as_current(u: AuthUser) -> CurrentUser:
    return CurrentUser(u.id, u.email, u.name, u.role, u.status, u.can_use_ai, u.must_change_password, u.avatar_url)


# ── Passwords ─────────────────────────────────────────────────────────────────

def hash_password(password: str) -> str:
    return _hasher.hash(password)


def check_password(user: AuthUser | None, password: str) -> bool:
    """Constant work whether or not the account exists, so timing does not reveal which emails are registered."""
    if user is None or not user.password_hash:
        try:
            _hasher.verify(_DUMMY_HASH, password)
        except VerifyMismatchError:
            pass
        return False
    try:
        return _hasher.verify(user.password_hash, password)
    except (VerifyMismatchError, InvalidHashError):
        return False


def password_problem(password: str) -> str | None:
    if len(password) < MIN_PASSWORD:
        return f"Use at least {MIN_PASSWORD} characters."
    if len(password) > 256:
        return "That password is too long."
    return None


def temporary_password() -> str:
    return secrets.token_urlsafe(12)


# ── Sessions ──────────────────────────────────────────────────────────────────

def _digest(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


_cache: dict[str, tuple[float, CurrentUser | None]] = {}
_lock = threading.Lock()


def start_session(db: Session, user: AuthUser, ip: str | None, agent: str | None) -> str:
    token = secrets.token_urlsafe(32)
    t = now()
    db.add(AuthSession(token_hash=_digest(token), user_id=user.id, created_at=t, last_seen_at=t,
                       expires_at=t + timedelta(days=config.session_days), ip=ip, user_agent=(agent or "")[:300]))
    user.last_login_at = t
    db.commit()
    return token


def session_user(db: Session, token: str) -> CurrentUser | None:
    """The signed-in user for a cookie, or None if it is unknown, expired, or the account is no longer active."""
    key = _digest(token)
    hit = _cache.get(key)
    if hit and time.monotonic() - hit[0] < _CACHE_SECONDS:
        return hit[1]
    row = db.get(AuthSession, key)
    user = None
    if row is not None:
        t = now()
        if row.expires_at <= t:
            db.delete(row)
            db.commit()
        else:
            u = db.get(AuthUser, row.user_id)
            if u is not None and u.status == "active":
                user = as_current(u)
                if (t - row.last_seen_at).total_seconds() > _TOUCH_SECONDS:
                    row.last_seen_at = t
                    row.expires_at = t + timedelta(days=config.session_days)
                    db.commit()
    with _lock:
        _cache[key] = (time.monotonic(), user)
    return user


def end_session(db: Session, token: str) -> None:
    key = _digest(token)
    db.query(AuthSession).filter(AuthSession.token_hash == key).delete()
    db.commit()
    with _lock:
        _cache.pop(key, None)


def end_sessions(db: Session, user_id: int | None = None, keep_token: str | None = None) -> int:
    """Sign out one user everywhere, or everyone (user_id None). Returns how many sessions ended."""
    q = db.query(AuthSession)
    if user_id is not None:
        q = q.filter(AuthSession.user_id == user_id)
    if keep_token:
        q = q.filter(AuthSession.token_hash != _digest(keep_token))
    n = q.delete(synchronize_session=False)
    db.commit()
    forget()
    return n


def forget() -> None:
    """Drop every cached session, so status and role changes apply on the next request."""
    with _lock:
        _cache.clear()
    _switches.clear()


# ── App-wide switches ─────────────────────────────────────────────────────────

SWITCHES = {
    "lockdown": False,       # the kill switch: only admins can use the app
    "signups_open": True,    # whether new people can create accounts (they still wait for approval)
}
_switches: dict[str, tuple[float, bool]] = {}


def switch(db: Session, key: str) -> bool:
    hit = _switches.get(key)
    if hit and time.monotonic() - hit[0] < _SWITCH_SECONDS:
        return hit[1]
    row = db.get(AuthSetting, key)
    value = bool(row.value.get("on")) if row else SWITCHES[key]
    _switches[key] = (time.monotonic(), value)
    return value


def set_switch(db: Session, key: str, on: bool, actor: int | None) -> None:
    row = db.get(AuthSetting, key)
    if row is None:
        db.add(AuthSetting(key=key, value={"on": on}, updated_at=now(), updated_by=actor))
    else:
        row.value, row.updated_at, row.updated_by = {"on": on}, now(), actor
    db.commit()
    _switches.pop(key, None)


# ── Audit log ─────────────────────────────────────────────────────────────────

def record(db: Session, event: str, *, user_id: int | None = None, actor_id: int | None = None,
           email: str | None = None, ip: str | None = None, **detail) -> None:
    db.add(AuthEvent(at=now(), event=event, user_id=user_id, actor_id=actor_id, email=email, ip=ip, detail=detail or None))
    db.commit()


# ── Failed sign-in throttle ───────────────────────────────────────────────────

_FAIL_WINDOW = 900
_FAIL_LIMIT = 8
_fails: dict[str, list[float]] = {}


def throttled(*keys: str) -> bool:
    cut = time.monotonic() - _FAIL_WINDOW
    return any(len([t for t in _fails.get(k, []) if t > cut]) >= _FAIL_LIMIT for k in keys)


def failed(*keys: str) -> None:
    cut = time.monotonic() - _FAIL_WINDOW
    for k in keys:
        _fails[k] = [t for t in _fails.get(k, []) if t > cut] + [time.monotonic()]


def cleared(*keys: str) -> None:
    for k in keys:
        _fails.pop(k, None)


def admin_emails() -> set[str]:
    return {e.strip().lower() for e in config.admin_emails.split(",") if e.strip()}


def active_admins(db: Session) -> int:
    return db.query(AuthUser).filter(AuthUser.role == "admin", AuthUser.status == "active").count()
