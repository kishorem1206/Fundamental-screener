"""INDmoney through its MCP server (app/portfolio/indmoney.py). Offline: INDmoney, Redis and Yahoo are fakes."""
import base64
import hashlib
import uuid
from datetime import timedelta
from urllib.parse import parse_qs, urlparse

import pytest

from app.auth import core, vault
from app.infrastructure.database.models import AuthSetting, AuthUser, PortfolioConnection, PortfolioHolding
from app.portfolio import connections, global_assets, indmoney

US = {"holdings": [
    {"investment_code": "IREN", "investment": "IREN", "invested_amount": 36910.35, "market_value": 26183.07, "total_units": 12.9264379, "broker": "Alpaca"},
    {"investment_code": "QQQM", "investment": "Invesco NASDAQ 100 ETF", "invested_amount": 9575.05, "market_value": 8950.08, "total_units": 0.34889292, "broker": "Alpaca"}]}
_REAL_CALL = indmoney.call
CRYPTO = {"holdings": [{"investment_code": None, "investment": "Digital Assets", "invested_amount": 29837.62, "market_value": 30938.34, "total_units": None}]}


class _Resp:
    def __init__(self, status, body):
        self.status_code, self._body, self.text = status, body, str(body)

    def json(self):
        return self._body


@pytest.fixture
def fake(monkeypatch):
    store, posts, calls = {}, [], []
    monkeypatch.setattr(indmoney, "cache_set_json", lambda k, v, ttl=0: store.__setitem__(k, v))
    monkeypatch.setattr(indmoney, "cache_get_json", lambda k: store.get(k))
    monkeypatch.setattr(indmoney, "cache_delete", lambda k: store.pop(k, None))

    def post(url, timeout=None, json=None, data=None):
        posts.append((url, json or data))
        if url.endswith("/register"):
            return _Resp(201, {"client_id": "client-1", "client_secret": "client-secret"})
        if url.endswith("/token"):
            if data.get("code") == "bad":
                return _Resp(400, {"error": "invalid_grant"})
            return _Resp(200, {"access_token": "access-1", "refresh_token": "refresh-1", "expires_in": 3600})
        return _Resp(200, {})
    monkeypatch.setattr(indmoney.httpx, "post", post)

    def call(token, tool, arguments):
        calls.append((token, tool, arguments))
        return US if arguments["asset_type"] == "US_STOCK" else CRYPTO
    monkeypatch.setattr(indmoney, "call", call)
    monkeypatch.setattr(global_assets, "_quotes", lambda tickers: {"IREN": {"value": 18.03, "change_pct": -9.5, "as_of": "2026-11-05"},
                                                                  "USDINR=X": {"value": 94.0, "as_of": "2026-11-06"}})
    return {"store": store, "posts": posts, "calls": calls}


def person(db) -> int:
    u = AuthUser(email=f"indmoney-{uuid.uuid4().hex[:6]}@example.com", name="Test", role="member", status="active", can_use_ai=True,
                 signup_method="admin", created_at=core.now())
    db.add(u)
    db.flush()
    return u.id


def test_sign_in_uses_pkce_and_reads_only_the_portfolio(db, fake):
    db.query(AuthSetting).filter(AuthSetting.key == "indmoney_client").delete()
    uid = person(db)
    url, state = indmoney.login_url(db, uid)
    q = {k: v[0] for k, v in parse_qs(urlparse(url).query).items()}
    assert q["scope"] == "portfolio:read" and q["code_challenge_method"] == "S256" and q["state"] == state and q["client_id"] == "client-1"
    verifier = fake["store"][f"indmoney:login:{state}"]["verifier"]
    assert q["code_challenge"] == base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
    saved = db.get(AuthSetting, "indmoney_client").value
    assert saved["client_secret"] != "client-secret" and vault.unseal(saved["client_secret"]) == "client-secret"   # sealed
    indmoney.login_url(db, uid)
    assert sum(1 for u, _ in fake["posts"] if u.endswith("/register")) == 1   # registered once


def test_connecting_imports_us_shares_and_crypto_and_replaces_the_hand_loaded_copy(db, fake):
    uid = person(db)
    db.add(PortfolioHolding(id=str(uuid.uuid4()), user_id=uid, source="MANUAL", name="Digital Assets", asset_class="CRYPTO", value=1, as_of=core.now(),
                            raw={"from": "INDMONEY"}))
    db.flush()
    _, state = indmoney.login_url(db, uid)
    out = indmoney.finish_login(db, uid, state, "code-1")
    assert out["us_shares"] == 2 and out["crypto"] == 1 and out["not_priced_by_yahoo"] == ["QQQM"]
    row = db.get(PortfolioConnection, (uid, "INDMONEY"))
    assert vault.unseal(row.token) == "access-1" and vault.unseal(row.api_secret) == "refresh-1"
    assert {(tool, args["asset_type"]) for _, tool, args in fake["calls"]} == {("networth_holdings", "US_STOCK"), ("networth_holdings", "CRYPTO")}
    view = {r["symbol"]: r for r in global_assets.view(db, uid)["holdings"]}
    assert view["IREN"]["value"] == pytest.approx(12.9264 * 18.03 * 94, rel=1e-4) and view["IREN"]["invested"] == pytest.approx(36910.35)
    assert view["QQQM"]["as_entered"] and view["QQQM"]["value"] == pytest.approx(8950.08)
    assert view["Digital Assets"]["source"] == "INDMONEY" and view["Digital Assets"]["pnl"] == pytest.approx(30938.34 - 29837.62)
    assert db.query(PortfolioHolding).filter(PortfolioHolding.user_id == uid, PortfolioHolding.source == "MANUAL").count() == 0
    assert connections.describe(row, "INDMONEY")["connected"] and "access-1" not in str(connections.describe(row, "INDMONEY"))


def test_a_used_or_foreign_state_is_refused(db, fake):
    uid, other = person(db), person(db)
    _, state = indmoney.login_url(db, uid)
    with pytest.raises(indmoney.IndmoneyError):
        indmoney.finish_login(db, other, state, "code-1")
    with pytest.raises(indmoney.IndmoneyError):
        indmoney.finish_login(db, uid, "made-up", "code-1")


def test_an_expired_token_is_refreshed_and_a_dead_refresh_asks_to_sign_in(db, fake, monkeypatch):
    uid = person(db)
    _, state = indmoney.login_url(db, uid)
    indmoney.finish_login(db, uid, state, "code-1")
    row = db.get(PortfolioConnection, (uid, "INDMONEY"))
    row.token_expires_at = core.now() - timedelta(minutes=1)
    indmoney.import_holdings(db, uid)
    assert any(isinstance(b, dict) and b.get("grant_type") == "refresh_token" for _, b in fake["posts"])
    row.token_expires_at = core.now() - timedelta(minutes=1)
    monkeypatch.setattr(indmoney.httpx, "post", lambda *a, **k: _Resp(400, {"error": "invalid_grant"}))
    with pytest.raises(indmoney.IndmoneyError, match="Connect INDmoney again"):
        indmoney.import_holdings(db, uid)
    assert db.get(PortfolioConnection, (uid, "INDMONEY")).api_secret is None


def test_only_read_tools_and_disconnect_removes_its_holdings(db, fake):
    with pytest.raises(indmoney.IndmoneyError):
        _REAL_CALL("token", "insights_write", {})       # refused before anything is sent
    uid = person(db)
    db.add(PortfolioConnection(user_id=uid, kind="INDMONEY", saved_at=core.now(), token=vault.seal("a"), api_secret=vault.seal("r")))
    db.add(PortfolioHolding(id=str(uuid.uuid4()), user_id=uid, source="INDMONEY", name="X", asset_class="CRYPTO", value=5, as_of=core.now(), raw={}))
    db.flush()
    assert connections.remove(db, uid, "INDMONEY")
    assert sum(1 for u, _ in fake["posts"] if u.endswith("/revoke")) == 2
    assert db.query(PortfolioHolding).filter(PortfolioHolding.user_id == uid).count() == 0
    assert db.get(PortfolioConnection, (uid, "INDMONEY")) is None
