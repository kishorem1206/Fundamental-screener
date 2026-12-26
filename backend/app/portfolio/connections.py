"""A person's broker connections and the imports they drive.

Kite: the person's own Kite Connect app key and secret, sealed (the owner's come from
KITE_API_KEY and KITE_API_SECRET in backend/.env when they are set there); after they log in on
Zerodha's page, the day's session is kept sealed until Kite ends it at 6 am, so imports
during the day need no new login. Dhan / Upstox / Groww: the person's own access token,
sealed. Google Sheet: a tradebook shared by link. Only what may be shown leaves here:
the last four characters of a key, account IDs, times and import counts.
"""
from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

from sqlalchemy.orm import Session

from app.auth import vault
from app.config import config
from app.infrastructure.database.models import AuthUser, PortfolioConnection, PortfolioPosition, Stock
from app.portfolio import brokers, importers, kite_connect, tradebook

KINDS = ("KITE", "DHAN", "UPSTOX", "GROWW", "GSHEET", "INDMONEY")


class ConnectError(Exception):
    """Something the person can act on (missing key, expired session, refused token)."""


def _now() -> datetime:
    return datetime.now(timezone.utc)


def get(db: Session, user_id: int, kind: str) -> PortfolioConnection | None:
    return db.get(PortfolioConnection, (user_id, kind))


def _ensure(db: Session, user_id: int, kind: str) -> PortfolioConnection:
    row = get(db, user_id, kind)
    if row is None:
        row = PortfolioConnection(user_id=user_id, kind=kind, saved_at=_now())
        db.add(row)
    return row


def session_live(row: PortfolioConnection | None) -> bool:
    return bool(row and row.token and row.token_expires_at and row.token_expires_at > _now())


def describe(row: PortfolioConnection | None, kind: str) -> dict:
    """What the browser may see about a connection: never a secret, only its last characters."""
    if row is None:
        return {"kind": kind, "saved": False}
    out = {"kind": kind, "saved": True, "saved_at": row.saved_at.isoformat(),
           "last_import_at": row.last_import_at.isoformat() if row.last_import_at else None,
           "last_import": row.last_import, "last_error": row.last_error}
    if kind == "KITE":
        out.update(api_key=vault.tail(vault.unseal(row.api_key)), from_env=from_env(row), secret_saved=bool(row.api_secret), session_live=session_live(row),
                   session_ends_at=row.token_expires_at.isoformat() if session_live(row) else None,
                   account_id=row.account_id, account_name=row.account_name,
                   connected_at=row.connected_at.isoformat() if row.connected_at else None)
    elif kind == "GSHEET":
        out.update(url=row.url, tab=row.account_name)
    elif kind == "INDMONEY":   # signed in on INDmoney's page; the tokens never leave the server
        out.update(connected=bool(row.token or row.api_secret), connected_at=row.connected_at.isoformat() if row.connected_at else None)
    else:
        out.update(token=vault.tail(vault.unseal(row.token)))
    return out


def overview(db: Session, user_id: int) -> list[dict]:
    rows = {r.kind: r for r in db.query(PortfolioConnection).filter(PortfolioConnection.user_id == user_id)}
    return [describe(rows.get(k), k) for k in KINDS]


# ── The owner's Kite keys from backend/.env ───────────────────────────────────

def env_keys() -> tuple[str, str] | None:
    key, secret = config.kite_api_key.strip(), config.kite_api_secret.strip()
    return (key, secret) if key and secret else None


def owner_id(db: Session) -> int | None:
    """The first active admin: the account the F&O pages and the app's own prices belong to."""
    u = db.query(AuthUser.id).filter(AuthUser.role == "admin", AuthUser.status == "active").order_by(AuthUser.id).first()
    return u[0] if u else None


def from_env(row: PortfolioConnection | None) -> bool:
    """Whether this Kite connection runs on the pair in backend/.env, so the page has nothing to save or remove."""
    keys = env_keys()
    return bool(keys and row and row.api_key and vault.unseal(row.api_key) == keys[0])


def use_env_keys(db: Session) -> bool:
    """At start-up: the pair in backend/.env becomes the owner's, for everything that uses Kite. A session made with another key
    is ended, as it cannot be used with this one. Does nothing when either is blank."""
    keys, me = env_keys(), owner_id(db)
    if keys is None or me is None:
        return False
    row = _ensure(db, me, "KITE")
    try:
        saved = (vault.unseal(row.api_key), vault.unseal(row.api_secret))
    except vault.VaultError:        # sealed under an older APP_ENCRYPTION_KEY: replaced
        saved, row.token, row.token_expires_at = (None, None), None, None
    if saved == keys:
        return True
    if saved[0] != keys[0]:
        end_kite_session(db, me, commit=False)
    row.api_key, row.api_secret, row.saved_at, row.last_error = vault.seal(keys[0]), vault.seal(keys[1]), _now(), None
    db.commit()
    return True


# ── Saving and removing ───────────────────────────────────────────────────────

def save_kite_keys(db: Session, user_id: int, api_key: str | None, api_secret: str | None) -> None:
    row = _ensure(db, user_id, "KITE")
    if from_env(row):
        db.rollback()
        raise ConnectError("Your Kite key comes from backend/.env. Change KITE_API_KEY and KITE_API_SECRET there and restart the backend")
    old_key = vault.unseal(row.api_key)
    if api_key and api_key != old_key:
        end_kite_session(db, user_id, commit=False)   # a session belongs to the key that made it
        row.api_key = vault.seal(api_key)
    if api_secret:
        row.api_secret = vault.seal(api_secret)
    if not row.api_key or not row.api_secret:
        db.rollback()
        raise ConnectError("Enter both the API key and the API secret")
    row.saved_at = _now()
    db.commit()


def save_token(db: Session, user_id: int, kind: str, token: str) -> None:
    if kind not in brokers.BROKERS:
        raise ConnectError(f"unknown broker {kind}")
    row = _ensure(db, user_id, kind)
    row.token, row.saved_at, row.last_error = vault.seal(token.strip()), _now(), None
    db.commit()


def save_sheet(db: Session, user_id: int, url: str, tab: str | None) -> None:
    tradebook.sheet_csv_url(url)   # refuses a link that is not a Google Sheet
    row = _ensure(db, user_id, "GSHEET")
    row.url, row.account_name, row.saved_at, row.last_error = url.strip(), (tab or "").strip() or None, _now(), None
    db.commit()


def end_kite_session(db: Session, user_id: int, commit: bool = True) -> bool:
    row = get(db, user_id, "KITE")
    if row is None or not row.token:
        return False
    key, token = vault.unseal(row.api_key), vault.unseal(row.token)
    if key and token and session_live(row):
        kite_connect.end_session(key, token)
    row.token, row.token_expires_at = None, None
    if commit:
        db.commit()
    return True


def remove(db: Session, user_id: int, kind: str) -> bool:
    row = get(db, user_id, kind)
    if row is None:
        return False
    if kind == "INDMONEY":
        from app.portfolio import indmoney

        return indmoney.disconnect(db, user_id)
    if kind == "KITE":
        end_kite_session(db, user_id, commit=False)
    db.delete(row)
    db.commit()
    return True


def end_every_kite_session(db: Session) -> int:
    """The admin's kill switch for brokers: ends every person's Kite session (keys stay saved)."""
    rows = db.query(PortfolioConnection).filter(PortfolioConnection.kind == "KITE", PortfolioConnection.token.isnot(None)).all()
    for row in rows:
        end_kite_session(db, row.user_id, commit=False)
    db.commit()
    return len(rows)


# ── Kite login ────────────────────────────────────────────────────────────────

def kite_login_url(db: Session, user_id: int, state: str) -> str:
    row = get(db, user_id, "KITE")
    key = vault.unseal(row.api_key) if row else None
    if not key or not row.api_secret:
        raise ConnectError("Save your Kite API key and secret first")
    return kite_connect.login_url(key, state)


def finish_kite_login(db: Session, user_id: int, request_token: str) -> dict:
    row = get(db, user_id, "KITE")
    if row is None or not row.api_key or not row.api_secret:
        raise ConnectError("Save your Kite API key and secret first")
    data = kite_connect.create_session(vault.unseal(row.api_key), vault.unseal(row.api_secret), request_token)
    now = _now()
    row.token, row.token_expires_at = vault.seal(data["access_token"]), kite_connect.session_ends(now)
    row.account_id, row.account_name, row.connected_at, row.last_error = data.get("user_id"), data.get("user_name"), now, None
    db.commit()
    return import_kite(db, user_id)


def kite_client(db: Session, user_id: int) -> kite_connect.Kite:
    row = get(db, user_id, "KITE")
    if not session_live(row):
        raise ConnectError("Your Kite session has ended; log in with Kite again")
    return kite_connect.Kite(vault.unseal(row.api_key), vault.unseal(row.token))


# ── Imports ───────────────────────────────────────────────────────────────────

def _done(db: Session, row: PortfolioConnection, summary: dict) -> dict:
    row.last_import_at, row.last_import, row.last_error = _now(), summary, None
    db.commit()
    if summary.get("trades_added") or summary.get("added"):   # new trades: rematch the FIFO ledger
        from app.portfolio import fifo_ledger

        fifo_ledger.rebuild_quietly(db, row.user_id, f"{row.kind.lower()} import")
    return summary


def _failed(db: Session, user_id: int, kind: str, message: str, expired: bool = False) -> None:
    db.rollback()
    row = get(db, user_id, kind)
    if row is not None:
        row.last_error = message
        if expired:
            row.token, row.token_expires_at = None, None
        db.commit()


def _fresh_navs(db: Session) -> None:
    from app.portfolio import amfi

    try:
        amfi.ensure_fresh(db)
    except Exception:  # noqa: BLE001 — funds then fall back to the name
        db.rollback()


def import_kite(db: Session, user_id: int) -> dict:
    """Holdings, mutual funds, cash, open positions and today's trades, in one go."""
    client = kite_client(db, user_id)
    try:
        holdings, mf, margins = client.holdings(), client.mf_holdings(), client.margins()
        positions, trades = client.positions(), client.trades()
    except kite_connect.KiteError as exc:
        _failed(db, user_id, "KITE", str(exc), expired=exc.expired)
        raise ConnectError(str(exc)) from exc
    _fresh_navs(db)
    held = importers.from_kite(db, user_id, holdings, mf, margins if isinstance(margins, dict) else None)
    open_positions = _store_positions(db, user_id, positions)
    traded = tradebook.store(db, user_id, tradebook.from_kite(trades), "KITE")
    _covered(db, user_id, traded["read"])
    summary = {"holdings": len(holdings), "funds": len(mf or []), "positions": open_positions, "trades_today": traded["read"],
               "trades_added": traded["added"], "unmatched": held["unmatched"]}
    return _done(db, get(db, user_id, "KITE"), summary)


def kite_day(now: datetime | None = None) -> date:
    """The trading day Kite's trades belong to: before 6 am IST (when Kite ends sessions) it is still yesterday's."""
    from zoneinfo import ZoneInfo

    ist = (now or _now()).astimezone(ZoneInfo("Asia/Kolkata"))
    return (ist - timedelta(hours=6)).date()


def _covered(db: Session, user_id: int, trades: int) -> None:
    from sqlalchemy.dialects.postgresql import insert

    from app.infrastructure.database.models import PortfolioKiteDay

    stmt = insert(PortfolioKiteDay).values(user_id=user_id, day=kite_day(), trades=trades, read_at=_now())
    db.execute(stmt.on_conflict_do_update(index_elements=["user_id", "day"], set_={"trades": stmt.excluded.trades, "read_at": stmt.excluded.read_at}))


def missing_trade_days(db: Session, user_id: int, limit: int = 400) -> dict:
    """Past trading days whose trades the app does not have: after the last day an uploaded tradebook
    (Console CSV, Google Sheet, the earlier dashboard) reaches, not read from Kite, up to yesterday.
    Trading days are the days NSE prices were stored. Days before the person's first stored trade are
    not counted."""
    from sqlalchemy import func, text

    from app.infrastructure.database.models import PortfolioKiteDay, PortfolioTrade

    files_to = db.query(func.max(PortfolioTrade.trade_date)).filter(PortfolioTrade.user_id == user_id,
                                                                    PortfolioTrade.source.notin_(tradebook.BROKER_SOURCES)).scalar()
    first = db.query(func.min(PortfolioTrade.trade_date)).filter(PortfolioTrade.user_id == user_id).scalar()
    start = files_to or first
    if start is None:
        return {"count": 0, "days": [], "files_to": None}
    today = kite_day()
    trading = [r[0] for r in db.execute(text("select distinct bar_date from price_bars_daily where stock_id = 'NSE:RELIANCE' "
                                             "and bar_date > :s and bar_date < :t order by bar_date"), {"s": start, "t": today})]
    kite = {d for (d,) in db.query(PortfolioKiteDay.day).filter(PortfolioKiteDay.user_id == user_id, PortfolioKiteDay.day > start)}
    broker = {d for (d,) in db.query(PortfolioTrade.trade_date).filter(PortfolioTrade.user_id == user_id, PortfolioTrade.trade_date > start,
                                                                     PortfolioTrade.source.in_(tradebook.BROKER_SOURCES)).distinct()}
    missing = [d for d in trading if d not in kite and d not in broker]
    return {"count": len(missing), "days": [d.isoformat() for d in missing[:limit]], "files_to": start.isoformat(),
            "first": missing[0].isoformat() if missing else None, "last": missing[-1].isoformat() if missing else None}


def _store_positions(db: Session, user_id: int, positions: dict) -> int:
    from sqlalchemy import text

    db.execute(text("select pg_advisory_xact_lock(7302, :u)"), {"u": user_id})   # one replacement at a time, as for holdings
    db.query(PortfolioPosition).filter(PortfolioPosition.user_id == user_id).delete(synchronize_session=False)
    by_symbol = {s.symbol: s.id for s in db.query(Stock.symbol, Stock.id).filter(Stock.is_active.is_(True))}
    now, n = _now(), 0
    for p in (positions or {}).get("net") or []:
        if not p.get("quantity") and not p.get("day_buy_quantity") and not p.get("day_sell_quantity"):
            continue
        db.add(PortfolioPosition(
            user_id=user_id, stock_id=by_symbol.get(str(p.get("tradingsymbol", "")).upper()), symbol=p.get("tradingsymbol") or "?",
            exchange=p.get("exchange"), product=p.get("product"), quantity=p.get("quantity") or 0, overnight_quantity=p.get("overnight_quantity"),
            average_price=p.get("average_price"), last_price=p.get("last_price"), close_price=p.get("close_price"), pnl=p.get("pnl"),
            realised=p.get("realised"), unrealised=p.get("unrealised"), day_buy_quantity=p.get("day_buy_quantity"),
            day_sell_quantity=p.get("day_sell_quantity"), as_of=now, raw=p))
        n += 1
    db.commit()
    return n


def import_broker(db: Session, user_id: int, kind: str) -> dict:
    """Holdings, and for Dhan and Upstox the trade history: everything the broker keeps on the
    first import, then from a week before the last trade it sent (late fills are picked up)."""
    from sqlalchemy import func

    from app.infrastructure.database.models import PortfolioTrade

    row = get(db, user_id, kind)
    token = vault.unseal(row.token) if row else None
    since = None
    if kind in brokers.HISTORY:
        last = db.query(func.max(PortfolioTrade.trade_date)).filter(PortfolioTrade.user_id == user_id, PortfolioTrade.source == kind).scalar()
        since = last - timedelta(days=7) if last else None
    try:
        holdings = brokers.fetch(kind, token)
        trades = brokers.fetch_trades(kind, token, since) if kind in brokers.HISTORY else []
    except brokers.BrokerError as exc:
        _failed(db, user_id, kind, str(exc))
        raise ConnectError(str(exc)) from exc
    _fresh_navs(db)
    summary = importers.from_broker(db, user_id, kind, holdings)
    if kind in brokers.HISTORY:
        stored = tradebook.store(db, user_id, trades, kind)
        summary.update(trades_read=stored["read"], trades_added=stored["added"], history_from=since.isoformat() if since else "the start")
    return _done(db, row, summary)


def _claim(user_id: int) -> bool:
    """Only one automatic refresh per person at a time (each open portfolio tab asks): the first to claim
    it imports, the others skip. Kept two minutes, longer than an import takes."""
    from app.infrastructure.redis.client import _get_client

    client = _get_client()
    if client is None:
        return True   # without Redis the database lock in the import still keeps the rows single
    try:
        from app.config import config

        return bool(client.set(f"{config.redis_key_prefix}pf:kite:refreshing:{user_id}", "1", nx=True, ex=120))
    except Exception:  # noqa: BLE001
        return True


def keep_kite_fresh(db: Session, user_id: int, stale_minutes: int = 30) -> dict:
    """Called while the person has the portfolio open: if they are logged in to Kite today and the
    last import is older than `stale_minutes`, import again, so the day's trades are kept even if the
    nightly run misses (Mac off at 20:30). Kite's API gives only the current day's trades, so a trading
    day without a login loses them: `login_needed` tells the page to ask for one."""
    from zoneinfo import ZoneInfo

    row = get(db, user_id, "KITE")
    keys = bool(row and row.api_key and row.api_secret)
    live = session_live(row)
    out = {"keys_saved": keys, "session_live": live, "imported": False,
           "weekday": datetime.now(ZoneInfo("Asia/Kolkata")).weekday() < 5,
           "last_import_at": row.last_import_at.isoformat() if row and row.last_import_at else None}
    out["login_needed"] = keys and not live and out["weekday"]
    if live and (row.last_import_at is None or row.last_import_at < _now() - timedelta(minutes=stale_minutes)) and _claim(user_id):
        try:
            summary = import_kite(db, user_id)
            out.update(imported=True, trades_today=summary.get("trades_today"), trades_added=summary.get("trades_added"),
                       last_import_at=_now().isoformat())
        except ConnectError as exc:
            out.update(error=str(exc), session_live=session_live(get(db, user_id, "KITE")))
    return out


def import_every_live_session(db: Session) -> dict:
    """The nightly job: every person logged in to Kite today, and every saved Dhan / Upstox / Groww
    token, imports again, so the day's trades are kept without anyone pressing a button."""
    done, failed = 0, 0
    for row in db.query(PortfolioConnection).filter(PortfolioConnection.kind.in_(("KITE", *brokers.BROKERS))).all():
        if row.kind == "KITE" and not session_live(row):
            continue
        if row.kind != "KITE" and not row.token:
            continue
        try:
            import_kite(db, row.user_id) if row.kind == "KITE" else import_broker(db, row.user_id, row.kind)
            done += 1
        except ConnectError:
            failed += 1
    return {"imported": done, "failed": failed}


def import_sheet(db: Session, user_id: int) -> dict:
    row = get(db, user_id, "GSHEET")
    if row is None or not row.url:
        raise ConnectError("Save your Google Sheet link first")
    try:
        rows, unreadable = tradebook.parse_csv(tradebook.fetch_sheet(row.url, row.account_name))
    except tradebook.TradebookError as exc:
        _failed(db, user_id, "GSHEET", str(exc))
        raise ConnectError(str(exc)) from exc
    return _done(db, row, {**tradebook.store(db, user_id, rows, "GSHEET"), "unreadable": unreadable})
