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


@router.get("/chart/indicators/catalog")
def chart_indicator_catalog():
    from app.technical.chart.studies import catalog
    return {"indicators": catalog()}


@router.get("/chart/{symbol}/indicators")
def chart_indicators(symbol: str, tf: str = "1D", specs: str = "[]", limit: int = Query(1500, ge=1, le=5000),
                     to: int | None = None, since: int | None = None):
    """Each requested indicator computed on request over the timeframe's whole stored history (so its warm-up is
    right), then cut to the same window as /candles. `specs`: [{"key", "id", "params"}]. Nothing is stored."""
    import json
    import math

    import numpy as np

    from app.glance import resolve
    from app.technical.bollinger.sessions import IST
    from app.technical.chart import candles as ch
    from app.technical.chart.studies import STUDIES, Bars, compute

    if tf not in ch.TIMEFRAMES:
        raise HTTPException(status_code=400, detail=f"tf must be one of {', '.join(ch.TIMEFRAMES)}")
    try:
        wanted = json.loads(specs)
        assert isinstance(wanted, list)
    except Exception:  # noqa: BLE001
        raise HTTPException(status_code=400, detail="specs must be a JSON list of {key, id, params}")
    db = get_db()
    try:
        stock = resolve(db, symbol)
        if stock is None:
            raise HTTPException(status_code=404, detail=f"{symbol} not found")
        full = ch.series(db, stock.id, tf, datetime.now(IST))
        shown, _ = ch.window(full, limit, to, since)
        first = ch.epoch(shown[0].start) if shown else None
        last = ch.epoch(shown[-1].start) if shown else None
        bars = Bars(np.array([ch.epoch(c.start) for c in full], dtype=float), np.array([c.open for c in full]), np.array([c.high for c in full]),
                    np.array([c.low for c in full]), np.array([c.close for c in full]),
                    np.array([math.nan if c.volume is None else c.volume for c in full], dtype=float), tf in ch.INTRADAY)

        def points(arr):
            return [{"t": int(t), "v": round(float(v), 6)} for t, v in zip(bars.t, arr)
                    if first is not None and first <= t <= last and not math.isnan(float(v)) and not math.isinf(float(v))]

        series, errors = {}, {}
        for spec in wanted[:20]:
            key, sid = str(spec.get("key")), spec.get("id")
            if sid not in STUDIES:
                errors[key] = "unknown indicator"
                continue
            try:
                got = compute(sid, bars, spec.get("params") or {})
            except Exception as exc:  # noqa: BLE001
                errors[key] = str(exc)[:200]
                continue
            series[key] = {"id": sid, "pane": got["pane"], "levels": got["levels"], "params": got["params"],
                           "lines": {k: points(v) for k, v in got.get("lines", {}).items()},
                           "histogram": {k: points(v) for k, v in got.get("histogram", {}).items()}}
        return {"tf": tf, "series": series, "errors": errors}
    finally:
        db.close()



@router.get("/chart/{symbol}/mtf")
def chart_mtf(symbol: str):
    """Multi-timeframe matrix: trend, momentum, RSI, MACD, Bollinger %B, Supertrend, ADX, volume, breakout and levels
    for 1M … 5M, on completed candles, computed now from the stored candles (nothing stored)."""
    from app.glance import resolve
    from app.technical.chart.mtf_matrix import matrix
    db = get_db()
    try:
        stock = resolve(db, symbol)
        if stock is None:
            raise HTTPException(status_code=404, detail=f"{symbol} not found")
        return {"stock_id": stock.id, "live": _live_state(), **matrix(db, stock.id)}
    finally:
        db.close()

# ── per-user content: indicator templates ──────────────────────────────────────────────────────────────────────────
from fastapi import Body, Depends  # noqa: E402

from app.auth import CurrentUser, current_user  # noqa: E402


@router.get("/chart/templates")
def list_chart_templates(user: CurrentUser = Depends(current_user)):
    from app.technical.chart import store
    db = get_db()
    try:
        return {"templates": store.list_templates(db, user.id)}
    finally:
        db.close()


@router.put("/chart/templates")
def save_chart_template(body: dict = Body(...), user: CurrentUser = Depends(current_user)):
    from app.technical.chart import store
    db = get_db()
    try:
        out = store.save_template(db, user.id, str(body.get("name", "")), body.get("specs"))
        db.commit()
        return out
    except ValueError as exc:
        db.rollback()
        raise HTTPException(status_code=400, detail=str(exc))
    finally:
        db.close()


@router.delete("/chart/templates/{name}")
def delete_chart_template(name: str, user: CurrentUser = Depends(current_user)):
    from app.technical.chart import store
    db = get_db()
    try:
        gone = store.delete_template(db, user.id, name)
        db.commit()
        return {"deleted": gone}
    finally:
        db.close()


# ── per-user content: drawings (Phase 6) ───────────────────────────────────────────────────────────────────────────
@router.get("/chart/drawings")
def list_chart_drawings(symbol: str, user: CurrentUser = Depends(current_user)):
    from app.glance import resolve
    from app.technical.chart import store
    db = get_db()
    try:
        stock = resolve(db, symbol)
        if stock is None:
            raise HTTPException(status_code=404, detail=f"{symbol} not found")
        return {"stock_id": stock.id, "drawings": store.list_drawings(db, user.id, stock.id)}
    finally:
        db.close()


@router.put("/chart/drawings")
def save_chart_drawing(body: dict = Body(...), user: CurrentUser = Depends(current_user)):
    from fastapi.responses import JSONResponse

    from app.technical.chart import store
    db = get_db()
    try:
        out = store.save_drawing(db, user.id, body)
        db.commit()
        return out
    except store.VersionConflict as exc:
        db.rollback()
        return JSONResponse(status_code=409, content={"detail": "changed elsewhere", "current": exc.args[0]})
    except ValueError as exc:
        db.rollback()
        raise HTTPException(status_code=400, detail=str(exc))
    finally:
        db.close()


@router.delete("/chart/drawings/{drawing_id}")
def delete_chart_drawing(drawing_id: str, user: CurrentUser = Depends(current_user)):
    from app.technical.chart import store
    db = get_db()
    try:
        gone = store.delete_drawing(db, user.id, drawing_id)
        db.commit()
        return {"deleted": gone}
    finally:
        db.close()
