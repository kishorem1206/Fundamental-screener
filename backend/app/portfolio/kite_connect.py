"""Kite Connect, read only, with each person's own app (api.kite.trade, version 3).

Login: the person opens Zerodha's login page for their app; Zerodha sends them back to
{PUBLIC_URL}/api/portfolio/broker/kite/callback with a one-time request_token, which is
swapped for the day's access token using SHA-256(api_key + request_token + api_secret).
Kite ends every session at 6 am the next morning.

Only GET endpoints that read are here, plus creating and ending the session. There is no
code path that places, modifies or cancels an order ("V1 is read-only").
"""
from __future__ import annotations

import hashlib
from datetime import datetime, time, timedelta, timezone
from urllib.parse import urlencode
from zoneinfo import ZoneInfo

import httpx

from app.portfolio import kite_rules
from app.portfolio.kite_rules import API, LOGIN

IST = ZoneInfo("Asia/Kolkata")
_HEADERS = kite_rules.HEADERS
READS = ("/user/profile", "/portfolio/holdings", "/portfolio/positions", "/user/margins", "/mf/holdings", "/trades", "/quote")


class KiteError(Exception):
    def __init__(self, message: str, expired: bool = False, refused: bool = False):
        super().__init__(message)
        self.expired = expired    # the session is over: log in again
        self.refused = refused    # still logged in, but this key may not have that data (Zerodha's plan)


def login_url(api_key: str, state: str) -> str:
    return LOGIN + "?" + urlencode({"v": 3, "api_key": api_key, "redirect_params": urlencode({"state": state})})


def session_ends(login_at: datetime) -> datetime:
    """Kite's sessions end at 6 am IST the morning after login (or this morning's 6 am is still ahead)."""
    local = login_at.astimezone(IST)
    six = datetime.combine(local.date(), time(6), IST)
    return (six if local < six else six + timedelta(days=1)).astimezone(timezone.utc)


def _answer(r: httpx.Response) -> object:
    try:
        body = r.json()
    except ValueError:
        raise KiteError(f"Kite answered HTTP {r.status_code} without JSON") from None
    if not isinstance(body, dict):
        raise KiteError(f"Kite answered HTTP {r.status_code} in an unknown form")
    kind = body.get("error_type")
    if kite_rules.ended(kind):
        raise KiteError(body.get("message") or "Kite session expired; log in with Kite again", expired=True)
    if r.status_code == 429:
        raise KiteError("Kite is limiting requests; try again in a few seconds")
    if r.status_code >= 400 or body.get("status") != "success":
        raise KiteError(body.get("message") or f"Kite answered HTTP {r.status_code}", refused=kind == "PermissionException")
    return body.get("data")


def create_session(api_key: str, api_secret: str, request_token: str) -> dict:
    checksum = hashlib.sha256(f"{api_key}{request_token}{api_secret}".encode()).hexdigest()
    try:
        r = httpx.post(f"{API}/session/token", data={"api_key": api_key, "request_token": request_token, "checksum": checksum},
                       headers=_HEADERS, timeout=20)
    except httpx.HTTPError as exc:
        raise KiteError(f"could not reach Kite: {exc}") from exc
    data = _answer(r)
    if not isinstance(data, dict) or not data.get("access_token"):
        raise KiteError("Kite did not return a session")
    return data


def end_session(api_key: str, access_token: str) -> None:
    """Asks Kite to end the session now; a session that already ended is fine."""
    try:
        httpx.delete(f"{API}/session/token", params={"api_key": api_key, "access_token": access_token}, headers=_HEADERS, timeout=15)
    except httpx.HTTPError:
        pass


class Kite:
    def __init__(self, api_key: str, access_token: str):
        self._key = api_key
        self._headers = {**_HEADERS, "Authorization": f"token {api_key}:{access_token}"}

    def get(self, path: str, params: list[tuple[str, str]] | None = None) -> object:
        if path not in READS:
            raise KiteError(f"{path} is not a read this app makes")
        kite_rules.wait(self._key, path)
        try:
            r = httpx.get(f"{API}{path}", params=params, headers=self._headers, timeout=30)
        except httpx.HTTPError as exc:
            raise KiteError(f"could not reach Kite: {exc}") from exc
        if r.status_code == 429:
            kite_rules.busy(self._key, path)
        return _answer(r)

    def profile(self) -> dict:
        return self.get("/user/profile")

    def holdings(self) -> list[dict]:
        return self.get("/portfolio/holdings") or []

    def positions(self) -> dict:
        return self.get("/portfolio/positions") or {}

    def margins(self) -> dict:
        return self.get("/user/margins") or {}

    def mf_holdings(self) -> list[dict]:
        return self.get("/mf/holdings") or []

    def trades(self) -> list[dict]:
        """Today's executed trades (Kite keeps only the current day; the tradebook CSV has the rest)."""
        return self.get("/trades") or []

    def quotes(self, instruments: list[str]) -> dict:
        out: dict = {}
        for i in range(0, len(instruments), kite_rules.QUOTE_MOST):
            out.update(self.get("/quote", [("i", s) for s in instruments[i:i + kite_rules.QUOTE_MOST]]) or {})
        return out
