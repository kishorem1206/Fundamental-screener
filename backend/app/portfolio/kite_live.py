"""Kite's own prices for what the person holds and their open positions, while they are logged in to Kite.

Kite's quote API needs a paid market-data plan (the app's key is refused it), but its holdings and positions
answers carry each instrument's last price and previous close. Kite refreshes those about every 30 seconds
(measured 18 Dec 2026), so they are read at most every few seconds per person and kept in memory; the
Holdings and Positions pages poll this and update prices, values and P&L in place. Read only.
"""
from __future__ import annotations

import threading
import time
from datetime import datetime
from zoneinfo import ZoneInfo

from sqlalchemy.orm import Session

from app.logger import logger
from app.portfolio import connections
from app.portfolio.trade_analytics import broker_symbol

MAX_AGE = 8.0   # seconds: one Kite read serves every page and tab asking within this time
_cache: dict[int, tuple[float, dict]] = {}
_lock = threading.Lock()


def _num(v) -> float | None:
    try:
        return float(v) if v is not None else None
    except (TypeError, ValueError):
        return None


def prices(db: Session, user_id: int) -> dict:
    """{source: "Kite" | None, at, prices: {symbol: {ltp, close}}, positions: {key: {last_price, close_price, pnl, …}}}.
    source None (and nothing else) when not logged in to Kite or Kite did not answer."""
    now = time.monotonic()
    with _lock:
        hit = _cache.get(user_id)
        if hit and now - hit[0] < MAX_AGE:
            return hit[1]
    out: dict = {"source": None}
    if connections.session_live(connections.get(db, user_id, "KITE")):
        try:
            client = connections.kite_client(db, user_id)
            holdings, positions = client.holdings(), client.positions()
            out = {"source": "Kite", "at": datetime.now(ZoneInfo("Asia/Kolkata")).isoformat(timespec="seconds"),
                   "prices": {broker_symbol(h["tradingsymbol"]): {"ltp": _num(h.get("last_price")), "close": _num(h.get("close_price"))}
                              for h in holdings if h.get("tradingsymbol") and _num(h.get("last_price"))},
                   "positions": {f'{p["tradingsymbol"]}:{p.get("product") or ""}': {
                       "last_price": _num(p.get("last_price")), "close_price": _num(p.get("close_price")), "pnl": _num(p.get("pnl")),
                       "unrealised": _num(p.get("unrealised")), "realised": _num(p.get("realised")), "quantity": _num(p.get("quantity"))}
                       for p in positions.get("net") or [] if p.get("tradingsymbol")}}
        except Exception as exc:  # noqa: BLE001 — the pages keep the stored and NSE prices
            logger.warning("kite live prices failed", error=str(exc)[:200])
            out = {"source": None, "error": str(exc)[:200]}
    with _lock:
        _cache[user_id] = (time.monotonic(), out)
    return out
