"""Sign in with Google (OAuth 2.0 authorization code flow, server side).

Needs GOOGLE_CLIENT_ID and GOOGLE_CLIENT_SECRET from a Google Cloud OAuth
client of type "Web application" whose authorised redirect URI is
{PUBLIC_URL}/api/auth/google/callback. Only addresses Google has verified are accepted.
"""
from __future__ import annotations

from urllib.parse import urlencode

import httpx

from app.config import config

_AUTH = "https://accounts.google.com/o/oauth2/v2/auth"
_TOKEN = "https://oauth2.googleapis.com/token"
_USERINFO = "https://openidconnect.googleapis.com/v1/userinfo"


class GoogleError(Exception):
    pass


def configured() -> bool:
    return bool(config.google_client_id and config.google_client_secret)


def redirect_uri() -> str:
    return f"{config.public_url.rstrip('/')}/api/auth/google/callback"


def login_url(state: str) -> str:
    return _AUTH + "?" + urlencode({"client_id": config.google_client_id, "redirect_uri": redirect_uri(), "response_type": "code",
                                    "scope": "openid email profile", "state": state, "prompt": "select_account"})


def profile(code: str) -> dict:
    """Swap the one-time code for the person's verified Google profile: sub, email, name, picture."""
    with httpx.Client(timeout=20) as client:
        token = client.post(_TOKEN, data={"code": code, "client_id": config.google_client_id, "client_secret": config.google_client_secret,
                                          "redirect_uri": redirect_uri(), "grant_type": "authorization_code"})
        if token.status_code != 200:
            raise GoogleError(f"Google refused the sign-in code ({token.status_code})")
        info = client.get(_USERINFO, headers={"Authorization": f"Bearer {token.json()['access_token']}"})
        if info.status_code != 200:
            raise GoogleError(f"Google did not return the profile ({info.status_code})")
    p = info.json()
    if not p.get("email") or not p.get("email_verified"):
        raise GoogleError("Google has not verified this email address")
    return {"sub": str(p["sub"]), "email": p["email"].lower(), "name": p.get("name"), "picture": p.get("picture")}
