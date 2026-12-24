"""The F&O pages inside the main app: the same sign-in, one owner, the broker logins of Broker settings, and no way to trade."""
import base64
import json
import time
from pathlib import Path

import pytest
from starlette.testclient import TestClient

from app.auth import policy
from app.fno import accounts
from app.main import app


def _token(**claims) -> str:
    part = base64.urlsafe_b64encode(json.dumps(claims).encode()).decode().rstrip("=")
    return f"head.{part}.sign"


def test_the_owner_opens_it_and_nobody_else(monkeypatch):
    c = TestClient(app)
    r = c.get("/api/fno/status")
    assert r.status_code == 200 and {"kite", "dhan", "closes"} <= set(r.json())
    del c.headers["Authorization"]
    assert c.get("/api/fno/status").status_code == 401
    assert policy.needs("GET", "/api/fno/open-legs") == policy.needs("PUT", "/api/fno/desk") == "admin"
    monkeypatch.setattr(accounts, "owner", lambda: -1)      # another admin
    assert TestClient(app).get("/api/fno/drafts").status_code == 403


# The Explain button's pages: each one reads figures again and puts them in words. Written out here, so a new one is looked at first.
EXPLAINED = """oi-change oi-total oi-strikes oi-options oi-futures overview chain stock volatility iv market screener technical live straddles strategy wizard
expiry study backtest flows-summary flows-contracts flows-cash flows-history calendar-economic calendar-results calendar-holidays my-watchlist my-held my-drafts my-day"""


def test_no_f_and_o_route_can_trade():
    inner = next(r for r in app.routes if getattr(r, "path", "") == "/api/fno").app.app
    writes = {(m, r.path) for r in inner.routes for m in getattr(r, "methods", None) or () if m not in ("GET", "HEAD")}
    assert writes == {("POST", "/payoff"), ("POST", "/margin"), ("POST", "/strategy-prices"), ("POST", "/live-charts"), *(("POST", f"/insights/{x}") for x in EXPLAINED.split()), ("PUT", "/drafts"), ("PUT", "/desk")}


def test_nothing_in_the_app_starts_the_paper_trading_bot():
    root = Path(__file__).resolve().parents[2]
    outside = [p for p in (root / "app").rglob("*.py") if "fno" not in p.parts and "fno.paper" in p.read_text()]
    shell = [p for p in (root / "scripts").rglob("*.sh") if "fno.paper" in p.read_text()]
    assert not outside and not shell


def test_dhans_token_names_its_client_and_its_end():
    good = accounts.dhan_login(_token(dhanClientId="1100", exp=time.time() + 3600))
    assert good.configured and good.key == "1100" and good.token
    over = accounts.dhan_login(_token(dhanClientId="1100", exp=time.time() - 1))
    assert over.configured and over.token is None and "expired" in over.problem
    for wrong in ("abc", "a.b.c", _token(exp=1)):
        assert accounts.dhan_login(wrong).token is None and accounts.dhan_login(wrong).problem
    assert accounts.dhan_login(None) == accounts.Login()


@pytest.mark.parametrize("query,kept", [("fno=chain&fno_symbol=NIFTY", "section=fno&fno=chain&fno_symbol=NIFTY"), ("section=admin&next=//evil.example", None),
                                        ("fno=chain&section=admin", "section=fno&fno=chain")])
def test_kites_login_returns_only_to_an_f_and_o_page(query, kept):
    from app.routes.portfolio.portfolio import _fno_page
    assert _fno_page(query) == kept
