"""INDmoney, through its official MCP server (https://mcp.indmoney.com/mcp), for each person's
own account: their US shares and crypto, which no Indian broker reports.

Sign-in is the MCP standard (OAuth 2.1): the app registers itself once with INDmoney
(dynamic client registration), each person signs in on INDmoney's own page and approves
read access (scope portfolio:read only; never market or insights:write), and the access and
refresh tokens are sealed per person (app/auth/vault.py). The refresh token keeps the
connection working, so the nightly job re-reads holdings without anyone signing in again.

Only two read tools are ever called: networth_holdings for US_STOCK and for CRYPTO. Indian
stocks and funds are not read from INDmoney, because it also aggregates the Zerodha account
the app already reads from Kite, and taking both would count them twice.
US shares with a ticker and units are valued from Yahoo like the rest of the US & Crypto page,
at the rupee cost INDmoney reports; a line with no units (INDmoney's crypto total names no
coins) is kept at the value INDmoney gives.
"""
from __future__ import annotations

import base64
import hashlib
import json
import secrets
import uuid
from datetime import datetime, timedelta, timezone
from urllib.parse import urlencode

import httpx
from sqlalchemy.orm import Session

from app.auth import vault
from app.config import config
from app.infrastructure.database.models import AuthSetting, PortfolioConnection, PortfolioHolding
from app.infrastructure.redis.client import cache_delete, cache_get_json, cache_set_json
from app.logger import logger
from app.portfolio import global_assets

MCP = "https://mcp.indmoney.com/mcp"
_AUTH = "https://mcp.indmoney.com"
SCOPE = "portfolio:read"
READS = ("networth_holdings",)       # the only tool this code may call
SOURCE = "INDMONEY"
_SETTING = "indmoney_client"
_TIMEOUT = 25.0
_INIT = {"protocolVersion": "2025-03-26", "capabilities": {}, "clientInfo": {"name": "kishore-stock-screener", "version": "1.0"}}


class IndmoneyError(Exception):
    """Something the person can act on: not connected, sign-in refused or expired, INDmoney down."""


def _now() -> datetime:
    return datetime.now(timezone.utc)


def redirect_uri() -> str:
    return f"{config.public_url.rstrip('/')}/api/portfolio/broker/indmoney/callback"


# ── The app's registration with INDmoney (once, or again if the address changes) ──

def _client(db: Session) -> tuple[str, str]:
    row = db.get(AuthSetting, _SETTING)
    if row and row.value.get("redirect_uri") == redirect_uri():
        return row.value["client_id"], vault.unseal(row.value["client_secret"])
    r = httpx.post(f"{_AUTH}/register", timeout=_TIMEOUT, json={
        "client_name": "Kishore Stock Screener", "redirect_uris": [redirect_uri()], "grant_types": ["authorization_code", "refresh_token"],
        "response_types": ["code"], "token_endpoint_auth_method": "client_secret_post", "scope": SCOPE})
    if r.status_code >= 400:
        raise IndmoneyError(f"INDmoney refused to register this app ({r.status_code}): {r.text[:200]}")
    reg = r.json()
    value = {"client_id": reg["client_id"], "client_secret": vault.seal(reg.get("client_secret") or ""), "redirect_uri": redirect_uri()}
    if row is None:
        db.add(AuthSetting(key=_SETTING, value=value, updated_at=_now()))
    else:
        row.value, row.updated_at = value, _now()
    db.commit()
    logger.info("indmoney: app registered", redirect_uri=redirect_uri())
    return value["client_id"], reg.get("client_secret") or ""


# ── Signing in ────────────────────────────────────────────────────────────────

def login_url(db: Session, user_id: int) -> tuple[str, str]:
    """INDmoney's sign-in page for this person, and the state that must come back with them."""
    client_id, _ = _client(db)
    state, verifier = secrets.token_urlsafe(24), secrets.token_urlsafe(48)
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
    cache_set_json(f"indmoney:login:{state}", {"user_id": user_id, "verifier": verifier}, 600)
    query = {"response_type": "code", "client_id": client_id, "redirect_uri": redirect_uri(), "scope": SCOPE, "state": state,
             "code_challenge": challenge, "code_challenge_method": "S256", "resource": MCP}
    return f"{_AUTH}/authorize?{urlencode(query)}", state


def _store_tokens(row: PortfolioConnection, tokens: dict) -> None:
    row.token = vault.seal(tokens["access_token"])
    if tokens.get("refresh_token"):
        row.api_secret = vault.seal(tokens["refresh_token"])
    row.token_expires_at = _now() + timedelta(seconds=int(tokens.get("expires_in") or 3600) - 60)


def _token_call(db: Session, body: dict) -> dict:
    client_id, client_secret = _client(db)
    r = httpx.post(f"{_AUTH}/token", timeout=_TIMEOUT, data={**body, "client_id": client_id, "client_secret": client_secret})
    if r.status_code >= 400:
        raise IndmoneyError(f"INDmoney refused the sign-in ({r.status_code}): {r.text[:200]}")
    return r.json()


def finish_login(db: Session, user_id: int, state: str, code: str) -> dict:
    pending = cache_get_json(f"indmoney:login:{state}")
    if not pending or pending.get("user_id") != user_id:
        raise IndmoneyError("That sign-in link expired; press Connect INDmoney again")
    cache_delete(f"indmoney:login:{state}")
    tokens = _token_call(db, {"grant_type": "authorization_code", "code": code, "redirect_uri": redirect_uri(), "code_verifier": pending["verifier"]})
    row = db.get(PortfolioConnection, (user_id, SOURCE)) or PortfolioConnection(user_id=user_id, kind=SOURCE, saved_at=_now())
    db.add(row)
    _store_tokens(row, tokens)
    row.connected_at, row.saved_at, row.last_error = _now(), _now(), None
    db.commit()
    return import_holdings(db, user_id)


def _access(db: Session, row: PortfolioConnection) -> str:
    if row.token and row.token_expires_at and row.token_expires_at > _now():
        return vault.unseal(row.token)
    refresh = vault.unseal(row.api_secret) if row.api_secret else None
    if not refresh:
        raise IndmoneyError("INDmoney sign-in has ended; press Connect INDmoney again")
    try:
        tokens = _token_call(db, {"grant_type": "refresh_token", "refresh_token": refresh})
    except IndmoneyError:
        row.token, row.api_secret, row.token_expires_at = None, None, None
        db.commit()
        raise IndmoneyError("INDmoney sign-in has ended; press Connect INDmoney again") from None
    _store_tokens(row, tokens)
    db.commit()
    return vault.unseal(row.token)


# ── The MCP call (read tools only) ────────────────────────────────────────────

def _body(r: httpx.Response) -> dict:
    text = r.text
    if r.headers.get("content-type", "").startswith("text/event-stream"):
        text = [line[5:].strip() for line in text.splitlines() if line.startswith("data:")][-1]
    return json.loads(text)


def call(token: str, tool: str, arguments: dict) -> dict:
    if tool not in READS:
        raise IndmoneyError(f"{tool} is not a read the app makes")
    headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json", "Accept": "application/json, text/event-stream"}
    with httpx.Client(timeout=_TIMEOUT, headers=headers) as http:
        r = http.post(MCP, json={"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": _INIT})
        if r.status_code == 401:
            raise IndmoneyError("INDmoney sign-in has ended; press Connect INDmoney again")
        r.raise_for_status()
        sid = r.headers.get("Mcp-Session-Id")
        if sid:
            http.headers["Mcp-Session-Id"] = sid
        http.post(MCP, json={"jsonrpc": "2.0", "method": "notifications/initialized"})
        r = http.post(MCP, json={"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {"name": tool, "arguments": arguments}})
        r.raise_for_status()
    out = _body(r)
    if "error" in out:
        raise IndmoneyError(f"INDmoney: {out['error'].get('message', out['error'])}")
    text = "\n".join(c.get("text", "") for c in out["result"].get("content", []))
    data = json.loads(text)
    if isinstance(data, dict) and isinstance(data.get("result"), str):   # INDmoney wraps its answer as a JSON string
        data = json.loads(data["result"])
    return data


# ── Import ────────────────────────────────────────────────────────────────────

def _rows(user_id: int, kind: str, holdings: list[dict], quotes: dict, usd_inr: float | None) -> tuple[list[PortfolioHolding], list[str]]:
    rows, unpriced = [], []
    for h in holdings:
        units, invested, code = h.get("total_units"), h.get("invested_amount"), h.get("investment_code")
        yt = None
        if code and units:
            try:
                yt = global_assets.yahoo_ticker(kind, code)
            except ValueError:
                yt = None
        extra = {"from": SOURCE, "broker": h.get("broker")}
        if yt and yt in quotes and usd_inr and invested:
            rows.append(global_assets.priced_row(user_id, SOURCE, kind, yt, float(units), float(invested) / float(units), "INR", h.get("investment"),
                                                 quotes[yt], usd_inr, extra))
            continue
        if code and units:
            unpriced.append(code)
        rows.append(PortfolioHolding(id=str(uuid.uuid4()), user_id=user_id, source=SOURCE, symbol=code or h.get("investment"), name=h.get("investment") or code or "INDmoney",
                                     asset_class=global_assets.KINDS[kind], class_basis="INDmoney's value" + ("" if code else "; it names no coins" if kind == "CRYPTO" else ""),
                                     quantity=units, value=round(float(h.get("market_value") or 0), 2), as_of=_now(),
                                     raw={"invested": float(invested) if invested else None, **extra}))
    return rows, unpriced


def import_holdings(db: Session, user_id: int) -> dict:
    row = db.get(PortfolioConnection, (user_id, SOURCE))
    if row is None or not (row.token or row.api_secret):
        raise IndmoneyError("Connect INDmoney first")
    try:
        token = _access(db, row)
        us = call(token, "networth_holdings", {"asset_type": "US_STOCK"}).get("holdings") or []
        crypto = call(token, "networth_holdings", {"asset_type": "CRYPTO"}).get("holdings") or []
    except (IndmoneyError, httpx.HTTPError, ValueError, KeyError) as exc:   # nothing is written before the reads
        row.last_error = str(exc) if isinstance(exc, IndmoneyError) else f"INDmoney did not answer: {exc}"
        db.commit()
        raise IndmoneyError(row.last_error) from exc
    tickers = [global_assets.yahoo_ticker("US", h["investment_code"]) for h in us if h.get("investment_code") and h.get("total_units")]
    quotes = global_assets._quotes(tickers) if tickers else {}
    usd_inr = (quotes.get(global_assets._FX) or {}).get("value")
    us_rows, unpriced = _rows(user_id, "US", us, quotes, usd_inr)
    crypto_rows, _ = _rows(user_id, "CRYPTO", crypto, {}, None)
    mine = db.query(PortfolioHolding).filter(PortfolioHolding.user_id == user_id)
    mine.filter(PortfolioHolding.source == SOURCE).delete(synchronize_session=False)
    # what was loaded by hand from INDmoney before the connection existed is replaced by this
    for h in mine.filter(PortfolioHolding.source.in_(("GLOBAL", "MANUAL"))).all():
        if (h.raw or {}).get("from") == SOURCE:
            db.delete(h)
    db.add_all(us_rows + crypto_rows)
    summary = {"us_shares": len(us_rows), "crypto": len(crypto_rows), "value": round(sum(float(h.value) for h in us_rows + crypto_rows), 2),
               "not_priced_by_yahoo": unpriced}
    row.last_import_at, row.last_import, row.last_error = _now(), summary, None
    db.commit()
    return summary


def disconnect(db: Session, user_id: int) -> bool:
    """Revoke at INDmoney (best effort), forget the tokens and remove the holdings it brought."""
    row = db.get(PortfolioConnection, (user_id, SOURCE))
    if row is None:
        return False
    for token, hint in ((row.api_secret, "refresh_token"), (row.token, "access_token")):
        if not token:
            continue
        try:
            client_id, client_secret = _client(db)
            httpx.post(f"{_AUTH}/revoke", timeout=10, data={"token": vault.unseal(token), "token_type_hint": hint, "client_id": client_id, "client_secret": client_secret})
        except Exception as exc:  # noqa: BLE001 — forgetting locally matters more than the revoke call
            logger.warning("indmoney: revoke failed", error=str(exc))
    db.query(PortfolioHolding).filter(PortfolioHolding.user_id == user_id, PortfolioHolding.source == SOURCE).delete(synchronize_session=False)
    db.delete(row)
    db.commit()
    return True


def import_everyone(db: Session) -> dict:
    """The nightly job: everyone connected re-reads their US shares and crypto."""
    done, failed = 0, 0
    for row in db.query(PortfolioConnection).filter(PortfolioConnection.kind == SOURCE).all():
        if not (row.token or row.api_secret):
            continue
        try:
            import_holdings(db, row.user_id)
            done += 1
        except IndmoneyError:
            failed += 1
    return {"imported": done, "failed": failed}
