"""The Kite and Dhan logins of the app's Broker settings (app/portfolio/connections.py), as the F&O pages use them.

There is one set of keys and one Kite login a day for the whole app. Nothing is stored here, and a token is never logged
or sent to the browser.
"""
from __future__ import annotations

import base64
import json
import threading
import time
from collections.abc import Callable
from datetime import datetime, timezone

from app.auth import vault
from app.infrastructure.database.client import get_db
from app.infrastructure.database.models import AuthUser
from app.portfolio import connections

from .marketdata.models import Login

KEEP = 5.0  # seconds one reading of the settings serves; a page asks for many figures at once


def owner() -> int | None:
    """The account the F&O pages belong to: they show one person's positions, so nobody else may open them."""
    db = get_db()
    try:
        u = db.query(AuthUser.id).filter(AuthUser.role == "admin", AuthUser.status == "active").order_by(AuthUser.id).first()
        return u[0] if u else None
    finally:
        db.close()


def _read(kind: str) -> Login:
    who = owner()
    db = get_db()
    try:
        row = connections.get(db, who, kind) if who is not None else None
        if row is None:
            return Login()
        if kind == "KITE":
            live = connections.session_live(row)
            return Login(bool(row.api_key and row.api_secret), vault.unseal(row.api_key) or "", vault.unseal(row.token) if live else None)
        return dhan_login(vault.unseal(row.token))
    except vault.VaultError:
        return Login(problem="The saved broker keys cannot be read. Save them again in Broker settings.")
    finally:
        db.close()


def dhan_login(token: str | None) -> Login:
    """Dhan's token names the client it belongs to and when it ends, so neither has to be typed in."""
    if not token:
        return Login()
    try:
        part = token.split(".")[1]
        claims = json.loads(base64.urlsafe_b64decode(part + "=" * (-len(part) % 4)))
        client, ends = str(claims.get("dhanClientId") or ""), float(claims.get("exp") or 0)
    except (IndexError, ValueError, AttributeError, TypeError):
        client, ends = "", 0.0
    if not client:
        return Login(True, problem="The saved Dhan token is not one of Dhan's access tokens. Paste a new one in Broker settings.")
    if ends and datetime.fromtimestamp(ends, timezone.utc) <= datetime.now(timezone.utc):
        return Login(True, client, problem="The Dhan token has expired. Paste a new one in Broker settings.")
    return Login(True, client, token)


def saved(kind: str) -> Callable[[], Login]:
    """A function that gives the login as it is now."""
    lock, held = threading.Lock(), [0.0, Login()]

    def login() -> Login:
        with lock:
            if not held[0] or time.monotonic() - held[0] > KEEP:
                held[:] = time.monotonic(), _read(kind)
            return held[1]

    return login
