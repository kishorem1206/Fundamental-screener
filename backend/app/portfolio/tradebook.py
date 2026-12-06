"""A person's executed trades, the input to the trade analytics.

The broker is the first source; a sheet or file fills what the broker cannot give. When a
broker reports a trade already stored from a file or the sheet, the broker's copy replaces it.

Sources, all stored once per exchange trade ID:
  Zerodha console tradebook CSV  symbol, isin, trade_date, exchange, segment, series,
                                 trade_type, auction, quantity, price, trade_id,
                                 order_id, order_execution_time
  Their Google Sheet             the same columns, read through the sheet's CSV export;
                                 the sheet must be shared "Anyone with the link can view"
  Kite /trades                   today's trades (Kite's API keeps only the day), read at
                                 every import and by the nightly job for everyone logged in
                                 to Kite that day, so the history grows on its own
  Dhan / Upstox trade history    the whole history on the first import (Upstox: its last
                                 three financial years), then what is new (brokers.fetch_trades)
"""
from __future__ import annotations

import csv
import io
import re
from datetime import date, datetime, timezone
from zoneinfo import ZoneInfo

import httpx
from sqlalchemy import and_
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.infrastructure.database.models import PortfolioTrade, Stock

IST = ZoneInfo("Asia/Kolkata")
BROKER_SOURCES = ("KITE", "DHAN", "UPSTOX")

_ALIASES = {
    "symbol": ("symbol", "tradingsymbol", "trading symbol", "scrip", "instrument"),
    "isin": ("isin",),
    "trade_date": ("trade_date", "trade date", "date"),
    "exchange": ("exchange",),
    "segment": ("segment",),
    "series": ("series",),
    "trade_type": ("trade_type", "trade type", "type", "transaction_type", "buy/sell"),
    "quantity": ("quantity", "qty", "qty."),
    "price": ("price", "trade price", "average_price"),
    "trade_id": ("trade_id", "trade id"),
    "order_id": ("order_id", "order id"),
    "executed_at": ("order_execution_time", "order execution time", "execution time", "fill_timestamp"),
}
_SHEET = re.compile(r"docs\.google\.com/spreadsheets/d/([A-Za-z0-9_-]+)")
_GID = re.compile(r"[#?&]gid=(\d+)")


class TradebookError(Exception):
    pass


def _date(v: str) -> date:
    v = v.strip()
    for fmt in ("%Y-%m-%d", "%d-%m-%Y", "%d/%m/%Y", "%d-%b-%Y", "%d %b %Y", "%m/%d/%Y"):
        try:
            return datetime.strptime(v[:11].strip(), fmt).date()
        except ValueError:
            continue
    raise ValueError(f"unreadable date '{v}'")


def _when(v: str | None) -> datetime | None:
    if not v or not v.strip():
        return None
    v = v.strip().replace(" ", "T", 1) if "T" not in v else v.strip()
    try:
        t = datetime.fromisoformat(v)
    except ValueError:
        return None
    return t.replace(tzinfo=IST) if t.tzinfo is None else t


def _num(v: str | None) -> float | None:
    if v is None:
        return None
    v = str(v).replace(",", "").replace("₹", "").strip()
    try:
        return float(v) if v else None
    except ValueError:
        return None


def parse_csv(text: str) -> tuple[list[dict], int]:
    """Rows in one shape, and how many lines could not be read."""
    lines = text.lstrip("﻿").splitlines()
    start = next((i for i, line in enumerate(lines) if "symbol" in line.lower() and ("trade" in line.lower() or "quantity" in line.lower())), None)
    if start is None:
        raise TradebookError("no tradebook header found; expected columns such as symbol, trade_date, trade_type, quantity, price")
    reader = csv.DictReader(io.StringIO("\n".join(lines[start:])))
    cols: dict[str, str] = {}
    for field in reader.fieldnames or []:
        key = field.strip().lower()
        for want, names in _ALIASES.items():
            if key in names and want not in cols:
                cols[want] = field
    missing = [c for c in ("symbol", "trade_date", "trade_type", "quantity", "price") if c not in cols]
    if missing:
        raise TradebookError("the tradebook has no " + ", ".join(missing) + " column")
    out, bad = [], 0
    for r in reader:
        get = lambda k: (r.get(cols[k]) or "").strip() if k in cols else ""  # noqa: E731
        side = get("trade_type").upper()
        qty, price = _num(get("quantity")), _num(get("price"))
        try:
            day = _date(get("trade_date"))
        except ValueError:
            bad += 1
            continue
        if side not in ("BUY", "SELL") or not get("symbol") or not qty or price is None:
            bad += 1
            continue
        out.append({"symbol": get("symbol").upper().replace("-EQ", "").replace("-BE", ""), "isin": get("isin").upper() or None,
                    "exchange": get("exchange").upper() or None, "segment": get("segment").upper() or None,
                    "series": get("series").upper() or None, "trade_date": day, "trade_type": side, "quantity": abs(qty), "price": price,
                    "trade_id": get("trade_id") or None, "order_id": get("order_id") or None, "executed_at": _when(get("executed_at"))})
    return out, bad


def from_kite(trades: list[dict]) -> list[dict]:
    out = []
    for t in trades:
        # the exchange's time and order number first, as Console's tradebook gives them, so a trade read
        # from Kite and the same trade in an uploaded tradebook carry the same details
        when = _when(str(t.get("exchange_timestamp") or t.get("fill_timestamp") or t.get("order_timestamp") or ""))
        if not when or t.get("transaction_type") not in ("BUY", "SELL"):
            continue
        out.append({"symbol": str(t.get("tradingsymbol", "")).upper(), "isin": None, "exchange": t.get("exchange"),
                    "segment": "EQ" if t.get("exchange") in ("NSE", "BSE") else t.get("exchange"), "series": None,
                    "trade_date": when.astimezone(IST).date(), "trade_type": t["transaction_type"], "quantity": float(t.get("quantity") or 0),
                    "price": float(t.get("average_price") or 0), "trade_id": str(t.get("trade_id")) if t.get("trade_id") else None,
                    "order_id": str(t.get("exchange_order_id") or t.get("order_id") or "") or None, "executed_at": when,
                    "product": t.get("product")})
    return [t for t in out if t["quantity"] and t["price"]]


def match(symbol: str, isin: str | None, by_symbol: dict[str, str], by_isin: dict[str, str]) -> str | None:
    """The trade's own symbol first: after a demerger both companies' trades can carry the old ISIN
    (TMCV and TMPV after Tata Motors). The ISIN only when the symbol is no longer listed (a rename)."""
    return by_symbol.get(symbol) or by_isin.get(isin or "")


def rematch(db: Session, user_id: int) -> int:
    """Matches a person's stored trades to listed stocks again (after the rules or the stock list change)."""
    by_isin = {s.isin: s.id for s in db.query(Stock.isin, Stock.id).filter(Stock.isin.isnot(None))}
    by_symbol = {s.symbol: s.id for s in db.query(Stock.symbol, Stock.id).filter(Stock.is_active.is_(True))}
    changed = 0
    for t in db.query(PortfolioTrade).filter(PortfolioTrade.user_id == user_id):
        sid = match(t.symbol, t.isin, by_symbol, by_isin)
        if sid != t.stock_id:
            t.stock_id = sid
            changed += 1
    db.commit()
    return changed


def store(db: Session, user_id: int, rows: list[dict], source: str) -> dict:
    """Adds trades not already stored. A trade with an exchange trade ID is matched on it;
    one without is matched on day, symbol, side, quantity, price and order."""
    by_isin = {s.isin: s.id for s in db.query(Stock.isin, Stock.id).filter(Stock.isin.isnot(None))}
    by_symbol = {s.symbol: s.id for s in db.query(Stock.symbol, Stock.id).filter(Stock.is_active.is_(True))}
    now = datetime.now(timezone.utc)
    added = replaced = 0
    for r in rows:
        values = {k: r.get(k) for k in ("symbol", "isin", "exchange", "segment", "series", "trade_date", "trade_type", "quantity", "price",
                                        "trade_id", "order_id", "executed_at")}
        values.update(user_id=user_id, source=source, imported_at=now, stock_id=match(r["symbol"], r.get("isin"), by_symbol, by_isin))
        if values["trade_id"]:
            stmt = insert(PortfolioTrade).values(**values)
            conflict = dict(index_elements=["user_id", "exchange", "trade_id"], index_where=PortfolioTrade.trade_id.isnot(None))
            if source in BROKER_SOURCES:
                # the broker's own record wins over a file's or the sheet's copy of the same trade
                new = PortfolioTrade.source.notin_(BROKER_SOURCES)
                stmt = stmt.on_conflict_do_update(**conflict, set_={k: stmt.excluded[k] for k in (
                    "source", "symbol", "quantity", "price", "trade_date", "order_id", "stock_id", "imported_at")}, where=new)
                before = db.query(PortfolioTrade.id).filter(PortfolioTrade.user_id == user_id, PortfolioTrade.exchange == values["exchange"],
                                                            PortfolioTrade.trade_id == values["trade_id"]).first()
                db.execute(stmt)
                added += before is None
                replaced += before is not None
                continue
            res = db.execute(stmt.on_conflict_do_nothing(**conflict))
            added += res.rowcount or 0
            continue
        order = PortfolioTrade.order_id.is_(None) if values["order_id"] is None else PortfolioTrade.order_id == values["order_id"]
        same = db.query(PortfolioTrade.id).filter(and_(
            PortfolioTrade.user_id == user_id, PortfolioTrade.trade_date == values["trade_date"], PortfolioTrade.symbol == values["symbol"],
            PortfolioTrade.trade_type == values["trade_type"], PortfolioTrade.quantity == values["quantity"],
            PortfolioTrade.price == values["price"], order)).first()
        if same is None:
            db.add(PortfolioTrade(**values))
            added += 1
    db.commit()
    total = db.query(PortfolioTrade).filter(PortfolioTrade.user_id == user_id).count()
    # `confirmed_by_broker`: trades stored from a file or the sheet that the broker has now reported itself
    return {"read": len(rows), "added": added, "already_stored": len(rows) - added, "confirmed_by_broker": replaced, "total_trades": total}


def sheet_csv_url(url: str, tab: str | None = None) -> str:
    m = _SHEET.search(url or "")
    if not m:
        raise TradebookError("that is not a Google Sheets link")
    if tab:
        return f"https://docs.google.com/spreadsheets/d/{m.group(1)}/gviz/tq?" + str(httpx.QueryParams({"tqx": "out:csv", "sheet": tab}))
    gid = _GID.search(url)
    return f"https://docs.google.com/spreadsheets/d/{m.group(1)}/export?format=csv&gid={gid.group(1) if gid else 0}"


def fetch_sheet(url: str, tab: str | None = None) -> str:
    try:
        r = httpx.get(sheet_csv_url(url, tab), follow_redirects=True, timeout=30)
    except httpx.HTTPError as exc:
        raise TradebookError(f"could not reach Google Sheets: {exc}") from exc
    if r.status_code in (401, 403) or "text/html" in r.headers.get("content-type", ""):
        raise TradebookError("Google would not share the sheet: set it to 'Anyone with the link can view'")
    if r.status_code >= 400:
        raise TradebookError(f"Google Sheets answered HTTP {r.status_code}")
    return r.text
