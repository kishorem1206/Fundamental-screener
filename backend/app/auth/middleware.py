"""Signs every request in and applies app/auth/policy.py before any route runs.

Plain ASGI rather than BaseHTTPMiddleware, so streamed responses and the
mounted MCP app pass through untouched.
"""
from __future__ import annotations

import json
import secrets
from http.cookies import SimpleCookie

from starlette.concurrency import run_in_threadpool

from app.auth import policy
from app.auth.core import COOKIE, CurrentUser, session_user, switch
from app.config import config
from app.logger import logger
from app.infrastructure.database.client import get_db
from app.infrastructure.database.models import AuthUser

_REFUSALS = {
    401: ("UNAUTHENTICATED", "Sign in first"),
    "password": ("CHANGE_PASSWORD", "Choose a new password first"),
    "locked": ("LOCKED", "The app is locked by the admin"),
    "admin": ("FORBIDDEN", "Only an admin can do this"),
    "ai": ("AI_OFF", "AI features are switched off for your account. Ask the admin"),
    "origin": ("BAD_ORIGIN", "Request from another site refused"),
}


def allowed_origins() -> set[str]:
    return {o.strip().rstrip("/") for o in f"{config.public_url},{config.cors_origins}".split(",") if o.strip()}


def client_ip(scope) -> str | None:
    headers = dict(scope.get("headers") or [])
    peer = (scope.get("client") or (None,))[0]
    forwarded = headers.get(b"x-forwarded-for")
    # Only a proxy on this machine (Vite, Tailscale serve) is trusted to say who the real client is.
    if forwarded and peer in ("127.0.0.1", "::1"):
        return forwarded.decode().split(",")[0].strip()
    return peer


def _token_user() -> CurrentUser:
    db = get_db()
    try:
        u = db.query(AuthUser).filter(AuthUser.role == "admin", AuthUser.status == "active").order_by(AuthUser.id).first()
    finally:
        db.close()
    if u is None:
        return CurrentUser(0, "api-token", "API token", "admin", "active", True, False)
    return CurrentUser(u.id, u.email, u.name, "admin", "active", True, False, u.avatar_url)


def _resolve(cookie: str | None) -> tuple[CurrentUser | None, bool]:
    db = get_db()
    try:
        user = session_user(db, cookie) if cookie else None
        return user, switch(db, "lockdown")
    finally:
        db.close()


class AuthMiddleware:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        path, method = scope["path"], scope["method"]
        if not (path.startswith(policy.GUARDED_ROOTS) or path == "/health"):
            return await self.app(scope, receive, send)

        headers = dict(scope.get("headers") or [])
        origin = headers.get(b"origin", b"").decode().rstrip("/")
        if method not in policy.SAFE_METHODS and origin and origin not in allowed_origins():
            logger.warning("auth: write refused from another address", origin=origin, path=path)
            return await _refuse(send, 403, "origin", f"This page is open at {origin}. Open the app at {config.public_url} to save changes")

        user, locked = None, False
        bearer = headers.get(b"authorization", b"").decode()
        if config.api_token and bearer.startswith("Bearer ") and secrets.compare_digest(bearer[7:], config.api_token):
            user = await run_in_threadpool(_token_user)
        else:
            jar = SimpleCookie()
            try:
                jar.load(headers.get(b"cookie", b"").decode())
            except Exception:  # noqa: BLE001 — a malformed cookie header just means no session
                pass
            cookie = jar[COOKIE].value if COOKIE in jar else None
            user, locked = await run_in_threadpool(_resolve, cookie)
        scope.setdefault("state", {})["user"] = user

        if not policy.guarded(path):
            return await self.app(scope, receive, send)
        if user is None:
            return await _refuse(send, 401, 401)
        if user.must_change_password and not path.startswith("/api/auth/"):
            return await _refuse(send, 403, "password")
        if locked and not user.is_admin:
            return await _refuse(send, 403, "locked")
        need = policy.needs(method, path)
        if need == "admin" and not user.is_admin:
            return await _refuse(send, 403, "admin")
        if need == "ai" and not (user.is_admin or user.can_use_ai):
            return await _refuse(send, 403, "ai")
        return await self.app(scope, receive, send)


async def _refuse(send, status: int, why, message: str | None = None) -> None:
    code, default = _REFUSALS[why]
    message = message or default
    body = json.dumps({"error": code, "message": message, "detail": message}).encode()
    await send({"type": "http.response.start", "status": status,
                "headers": [(b"content-type", b"application/json"), (b"content-length", str(len(body)).encode())]})
    await send({"type": "http.response.body", "body": body})
