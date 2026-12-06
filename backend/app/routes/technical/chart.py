"""The chart workspace's data (docs/specs/tradingview/CONTRACTS.md). Read-only apart from the existing first-open step:
a stock with no intraday candles gets them from Yahoo now and joins the intraday watch list, exactly as the Bollinger
and MTF routes already do."""
from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter, HTTPException, Query

from app.infrastructure.database.client import get_db

router = APIRouter(tags=["chart"])


def _live_state() -> dict:
    try:
        from app.prices.live import feed
        s = feed.state
        return {"running": bool(s.get("running")), "market_open": bool(s.get("market_open")), "updated_at": s.get("updated_at")}
    except Exception:  # noqa: BLE001
        return {"running": False, "market_open": False, "updated_at": None}


@router.get("/chart/{symbol}/candles")
def chart_candles(symbol: str, tf: str = "1D", limit: int = Query(1500, ge=1, le=5000), to: int | None = None,
                  since: int | None = None):
    from app.glance import resolve
    from app.technical.bollinger.sessions import IST
    from app.technical.chart import candles as ch

    if tf not in ch.TIMEFRAMES:
        raise HTTPException(status_code=400, detail=f"tf must be one of {', '.join(ch.TIMEFRAMES)}")
    db = get_db()
    try:
        stock = resolve(db, symbol)
        if stock is None or not stock.id.startswith("NSE:"):
            raise HTTPException(status_code=404, detail=f"{symbol} is not an NSE stock in the app")
        fetched = None
        intraday = ch.has_intraday(db, stock.id)
        if tf in ch.INTRADAY and not intraday:
            from app.technical.bollinger.backfill import backfill
            from app.technical.bollinger.universe import watch
            try:
                fetched = backfill(db, [stock.id])
            except Exception as exc:  # noqa: BLE001 — Yahoo unreachable: show what is stored, say why intraday is missing
                db.rollback()
                fetched = {"error": str(exc)[:200]}
            watch(db, stock.id, "opened")
            intraday = ch.has_intraday(db, stock.id)
        cands, more = ch.window(ch.series(db, stock.id, tf, datetime.now(IST)), limit, to, since)
        sources: dict[str, int] = {}
        for c in cands:
            sources[c.source] = sources.get(c.source, 0) + 1
        return {"stock_id": stock.id, "symbol": stock.symbol, "name": stock.company_name, "tf": tf,
                "adjusted": "split_bonus", "intraday": intraday, "fetched_intraday": fetched,
                "candles": [ch.to_json(c) for c in cands], "sources": sources, "has_more": more,
                "corporate_actions": ch.corporate_actions(db, stock.id), "live": _live_state()}
    finally:
        db.close()
