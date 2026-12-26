"""Per-person broker connections, the tradebook, and active-time tracking. Offline except the database."""
import hashlib
import json
from datetime import date, datetime, timezone
from zoneinfo import ZoneInfo

import httpx
import pytest

from app.auth import core, usage, vault
from app.infrastructure.database.models import AuthUser, PortfolioConnection
from app.portfolio import connections, kite_connect, tradebook

IST = ZoneInfo("Asia/Kolkata")

TRADEBOOK = """symbol,isin,trade_date,exchange,segment,series,trade_type,auction,quantity,price,trade_id,order_id,order_execution_time
ITC,INE154A01025,2024-03-06,NSE,EQ,EQ,buy,false,10.000000,410.50,11111,1300000000000001,2024-03-06T09:20:11
ITC,INE154A01025,2024-03-07,NSE,EQ,EQ,sell,false,4.000000,415.00,22222,1300000000000002,2024-03-07T10:01:00
TCS,INE467B01029,07-03-2024,BSE,EQ,A,BUY,false,1,3990.1,33333,1300000000000003,2024-03-07 11:00:00
BAD,,not a date,NSE,EQ,EQ,buy,false,1,1,44444,1,
"""


def person(db, email="connections-test@example.com") -> int:
    u = AuthUser(email=email, name="Test", role="member", status="active", can_use_ai=True, signup_method="admin", created_at=core.now())
    db.add(u)
    db.flush()
    return u.id


def test_console_tradebook_is_read():
    rows, bad = tradebook.parse_csv(TRADEBOOK)
    assert bad == 1 and [r["symbol"] for r in rows] == ["ITC", "ITC", "TCS"]
    assert rows[0]["trade_type"] == "BUY" and rows[1]["trade_type"] == "SELL" and rows[2]["trade_date"] == date(2024, 3, 7)
    assert rows[0]["executed_at"] == datetime(2024, 3, 6, 9, 20, 11, tzinfo=IST)
    with pytest.raises(tradebook.TradebookError):
        tradebook.parse_csv("a,b\n1,2\n")


def test_a_trade_is_stored_once_whichever_source_brings_it(db):
    me = person(db)
    rows, _ = tradebook.parse_csv(TRADEBOOK)
    first = tradebook.store(db, me, rows, "TRADEBOOK_CSV")
    assert first["added"] == 3 and first["total_trades"] == 3
    assert tradebook.store(db, me, rows, "GSHEET")["added"] == 0
    kite_day = [{"trade_id": "11111", "order_id": "1300000000000001", "exchange": "NSE", "tradingsymbol": "ITC", "transaction_type": "BUY",
                 "quantity": 10, "average_price": 410.5, "fill_timestamp": "2024-03-06 09:20:11", "product": "CNC"}]
    assert tradebook.store(db, me, tradebook.from_kite(kite_day), "KITE")["added"] == 0
    # Kite's API gives its own order number and fill time; the exchange's ones (as in Console's tradebook) win
    read = tradebook.from_kite([{**kite_day[0], "order_id": "2121139678257541120", "exchange_order_id": "1300000061812298",
                                 "fill_timestamp": "2026-11-13 12:49:22", "exchange_timestamp": "2026-11-13 12:44:42"}])[0]
    assert read["order_id"] == "1300000061812298" and read["executed_at"] == datetime(2026, 11, 13, 12, 44, 42, tzinfo=IST)
    other = person(db, "connections-test-2@example.com")
    assert tradebook.store(db, other, rows, "TRADEBOOK_CSV")["added"] == 3   # another person's book is separate


def test_kite_sessions_end_at_six_in_the_morning():
    evening = datetime(2026, 11, 6, 21, 0, tzinfo=IST)
    dawn = datetime(2026, 11, 6, 5, 30, tzinfo=IST)
    assert kite_connect.session_ends(evening) == datetime(2026, 11, 7, 6, 0, tzinfo=IST).astimezone(timezone.utc)
    assert kite_connect.session_ends(dawn) == datetime(2026, 11, 6, 6, 0, tzinfo=IST).astimezone(timezone.utc)


def test_kite_login_and_session_exchange(monkeypatch):
    url = kite_connect.login_url("abc123", "xyz")
    assert url.startswith("https://kite.zerodha.com/connect/login?") and "api_key=abc123" in url and "state%3Dxyz" in url
    sent = {}

    def post(u, data, headers, timeout):
        sent.update(data)
        return httpx.Response(200, json={"status": "success", "data": {"access_token": "tok", "user_id": "AB1234", "user_name": "K"}})

    monkeypatch.setattr(kite_connect.httpx, "post", post)
    out = kite_connect.create_session("abc123", "secret", "req")
    assert out["access_token"] == "tok"
    assert sent["checksum"] == hashlib.sha256(b"abc123reqsecret").hexdigest()
    monkeypatch.setattr(kite_connect.httpx, "get", lambda *a, **k: httpx.Response(403, json={"status": "error", "error_type": "TokenException", "message": "expired"}))
    with pytest.raises(kite_connect.KiteError) as err:
        kite_connect.Kite("abc123", "tok").holdings()
    assert err.value.expired


def test_keys_are_sealed_and_never_shown(db):
    me = person(db)
    connections.save_kite_keys(db, me, "kitekey9w64f", "very-secret-value")
    row = db.get(PortfolioConnection, (me, "KITE"))
    assert "very-secret-value" not in row.api_secret and "kitekey9w64f" not in row.api_key
    assert vault.unseal(row.api_secret) == "very-secret-value"
    shown = json.dumps(connections.describe(row, "KITE"), ensure_ascii=False)
    assert "very-secret-value" not in shown and "kitekey9w64f" not in shown and "…w64f" in shown
    with pytest.raises(connections.ConnectError, match="log in with Kite"):
        connections.kite_client(db, me)


def test_the_owners_keys_come_from_env(db, monkeypatch):
    me, ended = person(db), []
    monkeypatch.setattr(db, "commit", db.flush)
    monkeypatch.setattr(connections, "owner_id", lambda _: me)
    monkeypatch.setattr(connections.kite_connect, "end_session", lambda key, token: ended.append(key))
    monkeypatch.setattr(connections.config, "kite_api_key", "")
    monkeypatch.setattr(connections.config, "kite_api_secret", "")
    connections.save_kite_keys(db, me, "old-key", "old-secret")
    row = connections.get(db, me, "KITE")
    row.token, row.token_expires_at = vault.seal("day-session"), datetime(2099, 1, 1, tzinfo=timezone.utc)
    assert not connections.use_env_keys(db) and not connections.describe(row, "KITE")["from_env"]     # nothing in .env: the saved pair stays

    monkeypatch.setattr(connections.config, "kite_api_key", " new-key ")
    monkeypatch.setattr(connections.config, "kite_api_secret", "new-secret")
    assert connections.use_env_keys(db)
    assert (vault.unseal(row.api_key), vault.unseal(row.api_secret), row.token, ended) == ("new-key", "new-secret", None, ["old-key"])
    assert connections.describe(row, "KITE")["from_env"]

    row.token, row.token_expires_at = vault.seal("day-session"), datetime(2099, 1, 1, tzinfo=timezone.utc)
    assert connections.use_env_keys(db) and row.token and ended == ["old-key"]                       # a restart keeps the day's login
    with pytest.raises(connections.ConnectError, match="backend/.env"):
        connections.save_kite_keys(db, me, "typed", "typed")


def test_google_sheet_links():
    assert tradebook.sheet_csv_url("https://docs.google.com/spreadsheets/d/AbC_1-x/edit#gid=42") == \
        "https://docs.google.com/spreadsheets/d/AbC_1-x/export?format=csv&gid=42"
    assert "sheet=Tradebook" in tradebook.sheet_csv_url("https://docs.google.com/spreadsheets/d/AbC_1-x/edit", "Tradebook")
    with pytest.raises(tradebook.TradebookError):
        tradebook.sheet_csv_url("https://example.com/sheet")


def test_active_time_is_capped_by_the_clock(db):
    me = person(db)
    usage._last.pop(me, None)
    assert usage.credit(db, me, 600, "portfolio") == 60          # a first report counts at most a minute
    assert usage.credit(db, me, 90, "portfolio") <= usage._SLACK  # an immediate second one cannot add a minute
    assert usage.credit(db, me, 30, "unknown-page") <= usage._SLACK
    people = {p["id"]: p for p in usage.report(db, 7)["people"]}
    assert people[me]["today"] >= 60 and people[me]["sections"][0]["section"] == "Portfolio"
