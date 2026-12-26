"""Everything the app asks of Zerodha goes by app/portfolio/kite_rules.py: three modules, reads only, within Zerodha's limits."""
from __future__ import annotations

import ast
import logging
import re
from datetime import date, datetime
from pathlib import Path

import httpx
import pytest

import app.logger  # noqa: F401  sets the levels
from app.fno.marketdata import kite as fno_kite
from app.fno.marketdata.http import Response, Throttle
from app.fno.marketdata.models import DataUnavailable, Login
from app.portfolio import connections, kite_connect, kite_rules
from app.prices import live

APP = Path(__file__).resolve().parents[2] / "app"
READERS = {"portfolio/kite_connect.py", "fno/marketdata/kite.py", "fno/marketdata/ticker.py"}
SOURCES = {p.relative_to(APP).as_posix(): p.read_text() for p in APP.rglob("*.py")}


def _code(source: str) -> str:
    """The module without its docstrings and comments."""
    tree = ast.parse(source)
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)) and ast.get_docstring(node) is not None:
            node.body = node.body[1:] or [ast.Pass()]
    return ast.unparse(tree)


def test_only_three_modules_talk_to_kite():
    addressed = {n for n, s in SOURCES.items() if re.search(r"(api|ws)\.kite\.trade|kite\.zerodha\.com", s) and re.search(r"(api|ws)\.kite\.trade|kite\.zerodha\.com", _code(s))}
    assert addressed == {"portfolio/kite_rules.py"}, "take the address from app/portfolio/kite_rules.py, in one of its three readers"
    assert {n for n, s in SOURCES.items() if "kite_rules" in s and "kite_rules" in _code(s)} == READERS
    assert not [n for n, s in SOURCES.items() if re.search(r"^\s*(from|import) kiteconnect\b", s, re.M)]


def test_nothing_that_trades_can_be_asked_for():
    assert set(kite_connect.READS) == {"/user/profile", "/portfolio/holdings", "/portfolio/positions", "/user/margins", "/mf/holdings", "/trades", "/quote"}
    assert set(fno_kite.READ_PATHS) == {"/quote", "/instruments/NFO", "/instruments/BFO", "/user/margins/equity", "/portfolio/positions", "/orders", "/gtt/triggers", "/alerts"}
    assert fno_kite.SEND_PATHS == ("/margins/basket",)  # a calculator
    # the two requests that are not GET: making the day's session and ending it
    code = _code(SOURCES["portfolio/kite_connect.py"])
    assert re.findall(r"httpx\.(post|put|patch|delete|request|Client)\(f'\{API\}([^']*)'", code) == [("post", "/session/token"), ("delete", "/session/token")]
    assert len(re.findall(r"httpx\.(post|put|patch|delete|request|Client)\(", code)) == 2
    # the live feed only says which contracts it wants
    assert set(re.findall(r"'a': '(\w+)'", _code(SOURCES["fno/marketdata/ticker.py"]))) == {"subscribe", "unsubscribe", "mode"}
    # one connection for the whole backend; a key may have three
    assert [n for n, s in SOURCES.items() if n.startswith("fno/") and re.search(r"(?<!class )\bTicker\(", s)] == ["fno/mount.py"]
    assert not [n for n, s in SOURCES.items() if "marketdata.ticker" in s and n != "fno/mount.py"]


def test_the_limits_are_zerodhas():
    assert kite_rules.SPACING["quote"] >= 1 and kite_rules.SPACING["history"] >= 1 / 3 and kite_rules.SPACING["other"] >= 1 / 10
    assert kite_rules.QUOTE_MOST == 500 and fno_kite.BATCH <= 500
    assert kite_rules.HISTORY_DAYS == {1: 60, 5: 100, 15: 200, 30: 200, 60: 400}
    assert list(kite_rules.spans(1, date(2026, 1, 1), date(2026, 3, 1))) == [(date(2026, 1, 1), date(2026, 3, 1))]  # 60 days
    assert len(list(kite_rules.spans(1, date(2026, 1, 1), date(2026, 3, 2)))) == 2
    assert kite_rules.list_day(datetime(2026, 12, 26, 8, 29)) == date(2026, 12, 25) and kite_rules.list_day(datetime(2026, 12, 26, 8, 30)) == date(2026, 12, 26)


@pytest.fixture
def lanes(monkeypatch):
    """The queues of this test alone, noting instead of waiting."""
    monkeypatch.setattr(kite_rules, "_lanes", {})
    seen = []
    monkeypatch.setattr(Throttle, "wait", lambda self: seen.append(("wait", self.gap)))
    monkeypatch.setattr(Throttle, "hold", lambda self, s: seen.append(("hold", self.gap, s)))
    return seen


def _answers(status, body):
    return lambda *a, **k: httpx.Response(status, json=body)


def test_portfolio_and_fno_wait_in_one_queue(lanes, monkeypatch, tmp_path):
    monkeypatch.setattr(kite_connect.httpx, "get", _answers(200, {"status": "success", "data": {}}))
    k = kite_connect.Kite("key", "tok")
    k.quotes([f"NSE:S{i}" for i in range(1001)])
    f = fno_kite.KiteData(lambda: Login(True, "key", "tok"), tmp_path, lambda *a, **k: Response(200, b'{"data":{"candles":[]}}'))
    f._quotes(["NSE:A"])
    f.past(7, 1, date(2026, 12, 23), date(2026, 12, 23))
    k.holdings()
    quote, history, other = (("wait", kite_rules.SPACING[x]) for x in ("quote", "history", "other"))
    assert lanes == [quote, quote, quote, quote, history, other]
    assert set(kite_rules._lanes) == {("key", "quote"), ("key", "history"), ("key", "other")}


def test_too_many_requests_makes_everyone_wait(lanes, monkeypatch, tmp_path):
    monkeypatch.setattr(kite_connect.httpx, "get", _answers(429, {"status": "error", "error_type": "NetworkException", "message": "Too many requests"}))
    with pytest.raises(kite_connect.KiteError) as e:
        kite_connect.Kite("key", "tok").quotes(["NSE:A"])
    assert not e.value.expired and not e.value.refused
    with pytest.raises(DataUnavailable):
        fno_kite.KiteData(lambda: Login(True, "key", "tok"), tmp_path, lambda *a, **k: Response(429, b"{}"))._quotes(["NSE:A"])
    assert [x[0] for x in lanes] == ["wait", "hold", "wait", "hold"]


def test_a_hold_delays_the_next_request():
    t = Throttle(0)
    t.hold(5)
    assert t._next > 0
    later = t._next
    t.hold(1)
    assert t._next == later


@pytest.mark.parametrize("status,body,expired,refused", [
    (403, {"status": "error", "error_type": "TokenException", "message": "Incorrect `api_key` or `access_token`."}, True, False),
    (403, {"status": "error", "error_type": "PermissionException", "message": "Insufficient permission for that call."}, False, True),
    (502, {"status": "error", "error_type": "DataException", "message": "x"}, False, False),
    (503, {"status": "error", "error_type": "NetworkException", "message": "x"}, False, False),
])
def test_only_a_token_error_logs_the_person_out(lanes, monkeypatch, status, body, expired, refused):
    monkeypatch.setattr(kite_connect.httpx, "get", _answers(status, body))
    with pytest.raises(kite_connect.KiteError) as e:
        kite_connect.Kite("key", "tok").mf_holdings()
    assert (e.value.expired, e.value.refused) == (expired, refused)


def test_live_prices_give_up_only_on_a_login_that_gets_no_quotes(monkeypatch):
    class Row:
        user_id, token = 1, "first"

    class Db:
        query = join = filter = lambda self, *a, **k: self
        first = lambda self: Row  # noqa: E731
        close = lambda self: None  # noqa: E731

    class Client:
        asked, error = 0, None

        def quotes(self, keys):
            Client.asked += 1
            if Client.error:
                raise Client.error
            return {k: {"last_price": 10, "ohlc": {"close": 9}} for k in keys}

    monkeypatch.setattr("app.infrastructure.database.client.get_db", Db)
    monkeypatch.setattr(connections, "kite_client", lambda db, user: Client())
    monkeypatch.setattr(live, "_kite_refused", None)
    Client.error = kite_connect.KiteError("busy")
    with pytest.raises(kite_connect.KiteError):
        live.kite_quotes(["A"])
    Client.error = None
    assert live.kite_quotes(["A"])["A"]["last"] == 10  # the next minute asks again
    Client.error = kite_connect.KiteError("no plan", refused=True)
    with pytest.raises(kite_connect.KiteError):
        live.kite_quotes(["A"])
    asked, Client.error = Client.asked, None
    assert live.kite_quotes(["A"]) is None and Client.asked == asked
    Row.token = "second"
    assert live.kite_quotes(["A"])


def test_addresses_with_a_login_in_them_are_not_logged():
    assert logging.getLogger("httpx").getEffectiveLevel() >= logging.WARNING
