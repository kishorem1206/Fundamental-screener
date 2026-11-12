"""Keeping Kite trades every day (app/portfolio/connections.py): the trading day a Kite read belongs
to, the days with no trades stored, and when the page asks for a login. Offline except the database."""
import uuid
from datetime import date, datetime, timedelta, timezone

from sqlalchemy import text

from app.auth import core, vault
from app.infrastructure.database.models import AuthUser, PortfolioConnection, PortfolioKiteDay, PortfolioTrade
from app.portfolio import connections


def person(db) -> int:
    u = AuthUser(email=f"kite-daily-{uuid.uuid4().hex[:6]}@example.com", name="Test", role="member", status="active", can_use_ai=True,
                 signup_method="admin", created_at=core.now())
    db.add(u)
    db.flush()
    return u.id


def trade(db, uid, day, source):
    db.add(PortfolioTrade(user_id=uid, symbol="ITC", trade_date=day, trade_type="BUY", quantity=1, price=400, source=source, imported_at=core.now()))


def test_before_six_in_the_morning_a_kite_read_belongs_to_yesterday():
    ist_5am = datetime(2026, 11, 10, 23, 30, tzinfo=timezone.utc)      # 05:00 IST on the 11th
    ist_7am = datetime(2026, 11, 11, 1, 30, tzinfo=timezone.utc)       # 07:00 IST on the 11th
    assert connections.kite_day(ist_5am) == date(2026, 11, 10) and connections.kite_day(ist_7am) == date(2026, 11, 11)


def test_missing_days_are_trading_days_after_the_files_that_kite_did_not_cover(db):
    trading = [r[0] for r in db.execute(text("select bar_date from price_bars_daily where stock_id = 'NSE:RELIANCE' "
                                             "order by bar_date desc limit 8"))][::-1]
    assert len(trading) == 8
    uid = person(db)
    trade(db, uid, trading[0], "TRADEBOOK_CSV")                    # the file reaches day 0
    db.add(PortfolioKiteDay(user_id=uid, day=trading[2], trades=0, read_at=core.now()))   # logged in, no trades
    trade(db, uid, trading[4], "KITE")                             # a Kite trade covers day 4
    db.flush()
    out = connections.missing_trade_days(db, uid)
    expected = [d for d in trading[1:] if d not in (trading[2], trading[4]) and d < connections.kite_day()]
    assert out["days"] == [d.isoformat() for d in expected] and out["files_to"] == trading[0].isoformat()


def test_no_trades_means_nothing_missing(db):
    assert connections.missing_trade_days(db, person(db))["count"] == 0


def test_a_login_is_asked_for_only_with_saved_keys_and_no_session(db, monkeypatch):
    uid = person(db)
    assert connections.keep_kite_fresh(db, uid)["login_needed"] is False          # no keys: nothing to ask
    row = PortfolioConnection(user_id=uid, kind="KITE", saved_at=core.now(), api_key=vault.seal("k"), api_secret=vault.seal("s"))
    db.add(row)
    db.flush()
    out = connections.keep_kite_fresh(db, uid)
    assert out["login_needed"] is out["weekday"] and out["imported"] is False
    calls = []
    monkeypatch.setattr(connections, "import_kite", lambda db, uid: calls.append(uid) or {"trades_today": 2, "trades_added": 1})
    row.token, row.token_expires_at = vault.seal("t"), core.now() + timedelta(hours=5)
    row.last_import_at = core.now() - timedelta(minutes=5)
    db.flush()
    assert connections.keep_kite_fresh(db, uid)["imported"] is False and not calls  # imported 5 minutes ago
    row.last_import_at = core.now() - timedelta(minutes=45)
    db.flush()
    out = connections.keep_kite_fresh(db, uid)
    assert out["imported"] and out["trades_added"] == 1 and calls == [uid] and out["login_needed"] is False
