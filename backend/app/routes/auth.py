"""Sign in, sign up, sign out, change password; Google sign-in. New accounts wait for an admin."""
from __future__ import annotations

import re
import secrets

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.responses import JSONResponse, RedirectResponse
from pydantic import BaseModel, Field

from app.auth import CurrentUser, core, current_user, google
from app.auth.middleware import client_ip
from app.config import config
from app.infrastructure.database.client import get_db
from app.infrastructure.database.models import AuthUser

router = APIRouter(prefix="/api/auth")

_EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_STATE_COOKIE = "kss_google_state"


class SignIn(BaseModel):
    email: str = Field(..., max_length=254)
    password: str = Field(..., max_length=256)


class SignUp(SignIn):
    name: str = Field(..., min_length=1, max_length=100)


class Activity(BaseModel):
    seconds: int = Field(..., ge=0, le=600)
    section: str = Field("other", max_length=40)


class NewPassword(BaseModel):
    current: str = Field(..., max_length=256)
    new: str = Field(..., max_length=256)


def _secure() -> bool:
    return config.public_url.startswith("https://")


def _set_cookie(response: Response, token: str) -> None:
    response.set_cookie(core.COOKIE, token, max_age=config.session_days * 86400, httponly=True, secure=_secure(), samesite="lax", path="/")


def _ip(request: Request) -> str | None:
    return client_ip(request.scope)


def _deny(status: int, code: str, message: str) -> HTTPException:
    return HTTPException(status, {"error": code, "message": message})


@router.get("/config")
def auth_config():
    db = get_db()
    try:
        return {"google": google.configured(), "signups_open": core.switch(db, "signups_open"), "lockdown": core.switch(db, "lockdown"),
                "has_admin": core.active_admins(db) > 0}
    finally:
        db.close()


@router.get("/me")
def me(request: Request):
    user = getattr(request.state, "user", None)
    if user is None:
        return JSONResponse({"error": "UNAUTHENTICATED", "message": "Sign in first"}, status_code=401)
    db = get_db()
    try:
        locked = core.switch(db, "lockdown")
    finally:
        db.close()
    return {"user": user.public(), "locked": locked and not user.is_admin}


@router.post("/signin")
def signin(body: SignIn, request: Request, response: Response):
    email, ip = body.email.strip().lower(), _ip(request)
    keys = (f"email:{email}", f"ip:{ip}")
    if core.throttled(*keys):
        raise _deny(429, "THROTTLED", "Too many failed attempts. Try again in 15 minutes.")
    db = get_db()
    try:
        user = db.query(AuthUser).filter(AuthUser.email == email).first()
        if not core.check_password(user, body.password):
            core.failed(*keys)
            core.record(db, "signin_failed", user_id=user.id if user else None, email=email, ip=ip)
            raise _deny(401, "BAD_CREDENTIALS", "That email and password don't match.")
        core.cleared(*keys)
        if user.status == "pending":
            raise _deny(403, "PENDING", "Your account is waiting for the admin's approval.")
        if user.status != "active":
            raise _deny(403, "BLOCKED", "This account has been switched off. Contact the admin.")
        if core.switch(db, "lockdown") and user.role != "admin":
            raise _deny(403, "LOCKED", "The app is locked by the admin right now.")
        token = core.start_session(db, user, ip, request.headers.get("user-agent"))
        core.record(db, "signin", user_id=user.id, email=email, ip=ip, method="password")
        _set_cookie(response, token)
        return {"user": core.as_current(user).public()}
    finally:
        db.close()


@router.post("/signup", status_code=202)
def signup(body: SignUp, request: Request):
    """Always the same answer whether or not the email exists, so this cannot be used to find out who has an account."""
    email, ip = body.email.strip().lower(), _ip(request)
    if not _EMAIL.match(email):
        raise _deny(422, "BAD_EMAIL", "Enter a valid email address.")
    problem = core.password_problem(body.password)
    if problem:
        raise _deny(422, "WEAK_PASSWORD", problem)
    if core.throttled(f"signup:{ip}"):
        raise _deny(429, "THROTTLED", "Too many sign-ups from here. Try again later.")
    db = get_db()
    try:
        if not core.switch(db, "signups_open"):
            raise _deny(403, "SIGNUPS_CLOSED", "New sign-ups are paused by the admin.")
        core.failed(f"signup:{ip}")   # counts sign-ups per address, not failures
        if db.query(AuthUser).filter(AuthUser.email == email).first() is None:
            user = AuthUser(email=email, name=body.name.strip(), password_hash=core.hash_password(body.password), role="member",
                            status="pending", can_use_ai=True, signup_method="password", created_at=core.now())
            db.add(user)
            db.commit()
            core.record(db, "signup", user_id=user.id, email=email, ip=ip, method="password")
        return {"status": "pending", "message": "Request sent. You can sign in once the admin approves it."}
    finally:
        db.close()


@router.post("/signout")
def signout(request: Request, response: Response):
    token = request.cookies.get(core.COOKIE)
    if token:
        db = get_db()
        try:
            user = getattr(request.state, "user", None)
            core.end_session(db, token)
            if user:
                core.record(db, "signout", user_id=user.id, email=user.email, ip=_ip(request))
        finally:
            db.close()
    response.delete_cookie(core.COOKIE, path="/")
    return {"signed_out": True}


@router.post("/password")
def change_password(body: NewPassword, request: Request, user: CurrentUser = Depends(current_user)):
    problem = core.password_problem(body.new)
    if problem:
        raise _deny(422, "WEAK_PASSWORD", problem)
    db = get_db()
    try:
        row = db.get(AuthUser, user.id)
        if row is None or (row.password_hash and not core.check_password(row, body.current)):
            raise _deny(401, "BAD_CREDENTIALS", "Your current password is not right.")
        row.password_hash, row.must_change_password = core.hash_password(body.new), False
        db.commit()
        ended = core.end_sessions(db, user.id, keep_token=request.cookies.get(core.COOKIE))
        core.record(db, "password_changed", user_id=user.id, email=user.email, ip=_ip(request), other_sessions_ended=ended)
        return {"changed": True, "other_sessions_ended": ended}
    finally:
        db.close()


@router.post("/activity")
def activity(body: Activity, user: CurrentUser = Depends(current_user)):
    """Active time from the browser (see app/auth/usage.py); the server caps it by the time that has really passed."""
    from app.auth import usage

    if not user.id:
        return {"credited": 0}
    db = get_db()
    try:
        return {"credited": usage.credit(db, user.id, body.seconds, body.section)}
    finally:
        db.close()


# ── Google ────────────────────────────────────────────────────────────────────

def _back(outcome: str | None = None) -> RedirectResponse:
    target = config.public_url.rstrip("/") + "/" + (f"?auth={outcome}" if outcome else "")
    return RedirectResponse(target, status_code=303)


@router.get("/google/start")
def google_start():
    if not google.configured():
        raise HTTPException(404, "Google sign-in is not set up")
    state = secrets.token_urlsafe(24)
    response = RedirectResponse(google.login_url(state), status_code=303)
    response.set_cookie(_STATE_COOKIE, state, max_age=600, httponly=True, secure=_secure(), samesite="lax", path="/api/auth/google")
    return response


@router.get("/google/callback")
def google_callback(request: Request, code: str | None = None, state: str | None = None, error: str | None = None):
    expected = request.cookies.get(_STATE_COOKIE)
    if error or not code or not state or not expected or not secrets.compare_digest(state, expected):
        return _back("google_failed")
    ip = _ip(request)
    try:
        p = google.profile(code)
    except (google.GoogleError, Exception):  # noqa: BLE001 — any failure sends the person back to the sign-in page
        return _back("google_failed")
    db = get_db()
    try:
        user = db.query(AuthUser).filter(AuthUser.google_sub == p["sub"]).first() or \
            db.query(AuthUser).filter(AuthUser.email == p["email"]).first()
        is_admin_email = p["email"] in core.admin_emails()
        if user is None:
            if not core.switch(db, "signups_open") and not is_admin_email:
                return _back("signups_closed")
            user = AuthUser(email=p["email"], name=p["name"], google_sub=p["sub"], avatar_url=p["picture"], created_at=core.now(),
                            role="admin" if is_admin_email else "member", status="active" if is_admin_email else "pending",
                            can_use_ai=True, signup_method="google")
            if is_admin_email:
                user.approved_at = core.now()
            db.add(user)
            db.commit()
            core.record(db, "signup", user_id=user.id, email=user.email, ip=ip, method="google", admin_email=is_admin_email)
        elif user.google_sub is None:
            # Google has proved this person owns the address. A password set by someone else
            # on an account the admin never approved is dropped.
            user.google_sub = p["sub"]
            if user.status != "active":
                user.password_hash = None
            db.commit()
            core.record(db, "google_linked", user_id=user.id, email=user.email, ip=ip)
        if user.avatar_url != p["picture"] or (not user.name and p["name"]):
            user.avatar_url, user.name = p["picture"], user.name or p["name"]
            db.commit()
        if user.status == "pending":
            return _back("pending")
        if user.status != "active":
            return _back("blocked")
        if core.switch(db, "lockdown") and user.role != "admin":
            return _back("locked")
        token = core.start_session(db, user, ip, request.headers.get("user-agent"))
        core.record(db, "signin", user_id=user.id, email=user.email, ip=ip, method="google")
        response = _back()
        _set_cookie(response, token)
        response.delete_cookie(_STATE_COOKIE, path="/api/auth/google")
        return response
    finally:
        db.close()
