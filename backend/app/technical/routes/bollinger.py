"""Multi-timeframe Bollinger Bands (app/technical/bollinger): one stock's ten timeframes, and the stored scan."""
from __future__ import annotations

from datetime import datetime

import gzip
import json

from fastapi import APIRouter, HTTPException, Request, Response
from sqlalchemy import text

from app.infrastructure.database.client import get_db

router = APIRouter(tags=["bollinger"])


@router.get("/bollinger/stock/{symbol}")
def stock_bands(symbol: str):
    """All ten timeframes for one stock: bands and the brief's §4 metrics on completed candles, the in-progress
    candle separately. A stock with no intraday candles yet gets them from Yahoo now and is added to the intraday
    watch list, so the NSE recorder keeps it from the next session."""
    from app.technical.bollinger import candles as cd
    from app.technical.bollinger.classify import classify
    from app.technical.bollinger.engine import metrics
    from app.technical.bollinger.sessions import INTRADAY, IST, TIMEFRAMES
    from app.glance import resolve

    db = get_db()
    try:
        stock = resolve(db, symbol)
        if stock is None or not stock.id.startswith("NSE:"):
            raise HTTPException(status_code=404, detail=f"{symbol} is not an NSE stock in the app")
        has_intraday = db.execute(text("select 1 from intraday_bars where stock_id = :s limit 1"), {"s": stock.id}).first()
        fetched = None
        if not has_intraday:
            from app.technical.bollinger.backfill import backfill
            from app.technical.bollinger.universe import watch
            fetched = backfill(db, [stock.id])
            watch(db, stock.id, "opened")
        now = datetime.now(IST)
        from app.technical.bollinger.confluence import score as confluence_score

        frames, cells = {}, {}
        series_by_tf = cd.all_timeframes(db, stock.id, now)
        for tf in TIMEFRAMES:
            m = metrics(series_by_tf[tf], tf in INTRADAY)
            sig = classify(m)
            frames[tf] = {**m, "signal": sig}
            cells[tf] = {"signal": sig["class"], "direction": sig["direction"], "detail": sig["detail"],
                         "metrics": {**{k: v for k, v in m.items() if k != "recent"}, "volume_flag": sig["volume"], "extended": sig["extended"]}}
        from app.technical.bollinger.refine import refine

        conf = confluence_score(cells)
        return {"stock_id": stock.id, "symbol": stock.symbol, "company_name": stock.company_name, "as_of": now.isoformat(timespec="seconds"),
                "fetched_now": fetched, "timeframes": frames, "confluence": conf,
                "refinement": refine(cells, series_by_tf.get("1D"), conf["status"])}
    finally:
        db.close()


@router.get("/bollinger/scan")
def scan_results(timeframe: str = "1D", signal: str | None = None, direction: str | None = None, limit: int = 500, offset: int = 0):
    """Stored scan rows for one timeframe (app/technical/bollinger/scan.py), optionally one signal class or direction."""
    db = get_db()
    try:
        where, params = ["b.timeframe = :tf"], {"tf": timeframe.upper(), "lim": min(limit, 5000), "off": offset}
        if signal:
            where.append("b.signal = :sig")
            params["sig"] = signal.upper()
        if direction:
            where.append("b.direction = :dir")
            params["dir"] = direction.lower()
        rows = db.execute(text(
            "select b.stock_id, s.symbol, s.company_name, s.sector, b.signal, b.direction, b.detail, b.last_completed, b.metrics, b.reasons, b.computed_at "
            f"from bb_scan b join stocks s on s.id = b.stock_id where {' and '.join(where)} "
            "order by b.signal, b.stock_id limit :lim offset :off"), params).all()
        counts = dict(db.execute(text("select signal, count(*) from bb_scan where timeframe = :tf group by signal"), {"tf": params["tf"]}).all())
        return {"timeframe": params["tf"], "counts": counts, "rows": [
            {"stock_id": r.stock_id, "symbol": r.symbol, "company_name": r.company_name, "sector": r.sector, "signal": r.signal,
             "direction": r.direction, "detail": r.detail, "last_completed": r.last_completed, "metrics": r.metrics, "reasons": r.reasons,
             "computed_at": r.computed_at.isoformat() if r.computed_at else None} for r in rows]}
    finally:
        db.close()


# compact per-timeframe cell for the matrix: [signal, direction, detail, bandwidth %, percentile, %B, middle direction,
# extended, volume flag, relative volume, last completed candle]
_CELL = ("bandwidth_pct", "bandwidth_percentile", "percent_b", "middle_direction", "extended", "volume_flag", "relative_volume", "last_completed")


@router.get("/bollinger/matrix")
def matrix_route(request: Request):
    """The matrix, gzipped when the browser accepts it (about 2.5 MB of JSON, a tenth of that compressed)."""
    body = json.dumps(matrix(), separators=(",", ":"), default=str).encode()
    if "gzip" in request.headers.get("accept-encoding", ""):
        return Response(gzip.compress(body, compresslevel=5), media_type="application/json", headers={"Content-Encoding": "gzip", "Vary": "Accept-Encoding"})
    return Response(body, media_type="application/json")


def matrix():
    """Every scanned stock with all ten timeframes, compact, for the screener table (filtered and sorted in the
    browser). Cached until the next scan writes."""
    from app.technical.bollinger.sessions import TIMEFRAMES
    from app.infrastructure.redis.client import cache_get_json, cache_set_json

    db = get_db()
    try:
        stamp = db.execute(text("select max(computed_at) from bb_scan")).scalar()
        key = f"bollinger:matrix:v3:{stamp.isoformat() if stamp else 'none'}"
        try:
            hit = cache_get_json(key)
            if hit:
                return hit
        except Exception:  # noqa: BLE001 — no cache is not a failure
            pass
        members: dict[str, list[str]] = {}
        for sid, idx in db.execute(text("select stock_id, index_id from index_constituents where effective_to is null "
                                        "and index_id in ('nifty-50', 'nifty-100', 'nifty-200', 'nifty-500', 'nifty-total-market')")).all():
            members.setdefault(sid, []).append(idx)
        stocks = {r.id: r for r in db.execute(text("select id, symbol, company_name, sector, market_cap, market_cap_category from stocks "
                                                    "where id in (select distinct stock_id from bb_scan)")).all()}
        rows: dict[str, dict] = {}
        for sid, tf, sig, direction, detail, m, computed in db.execute(text(
                "select stock_id, timeframe, signal, direction, detail, metrics, computed_at from bb_scan")).all():
            st = stocks.get(sid)
            if st is None:
                continue
            row = rows.setdefault(sid, {"id": sid, "sym": st.symbol, "name": st.company_name, "sector": st.sector,
                                        "mcap": float(st.market_cap) if st.market_cap else None, "mcap_cat": st.market_cap_category,
                                        "idx": members.get(sid, []), "tf": {}, "updated": None})
            row["tf"][tf] = [sig, direction, detail, *[m.get(k) for k in _CELL]]
            if tf == "1D":
                row.update(price=m.get("price"), chg=m.get("change_pct"), vol=m.get("volume"), rvol=m.get("relative_volume"))
            if computed and (row["updated"] is None or computed.isoformat() > row["updated"]):
                row["updated"] = computed.isoformat()
        for sid, sc, status, stage, intraday, detail in db.execute(text(
                "select stock_id, score, status, stage, intraday, detail from bb_confluence")).all():
            if sid in rows:
                rows[sid].update(score=float(sc), status=status, status_label=(detail or {}).get("status_label"), stage=stage, intraday=intraday,
                                 limited=bool((detail or {}).get("limited_history")))
        out = {"timeframes": list(TIMEFRAMES), "cell": ["signal", "direction", "detail", *_CELL], "scanned_at": stamp.isoformat() if stamp else None,
               "rows": list(rows.values())}
        try:
            cache_set_json(key, out, ttl_seconds=3600)
        except Exception:  # noqa: BLE001
            pass
        return out
    finally:
        db.close()


@router.get("/bollinger/chart/{symbol}")
def chart(symbol: str, tf: str = "1D", bars: int = 200):
    """Candles with the bands for one timeframe: the bands are computed on the full history (not just the window shown),
    each point from the 20 candles up to it; the in-progress candle is marked and gets no band value."""
    from app.technical.bollinger import candles as cd
    from app.technical.bollinger.engine import bands
    from app.technical.bollinger.sessions import IST, TIMEFRAMES
    from app.glance import resolve

    tf = tf.upper()
    if tf not in TIMEFRAMES:
        raise HTTPException(status_code=400, detail=f"timeframe must be one of {', '.join(TIMEFRAMES)}")
    db = get_db()
    try:
        stock = resolve(db, symbol)
        if stock is None:
            raise HTTPException(status_code=404, detail=f"{symbol} not found")
        series = cd.candles(db, stock.id, tf, datetime.now(IST))
        done = [c for c in series if c.complete]
        b = bands([c.close for c in done])
        band_at = {id(c): x for c, x in zip(done, b)}
        out = []
        for c in series[-min(max(bars, 30), 600):]:
            x = band_at.get(id(c))
            out.append({"t": c.start.isoformat() if hasattr(c.start, "isoformat") else str(c.start), "o": c.open, "h": c.high, "l": c.low, "c": c.close,
                        "v": c.volume, "done": c.complete, "partial": c.partial, "src": c.source,
                        "mid": round(x[0], 4) if x else None, "up": round(x[1], 4) if x else None, "lo": round(x[2], 4) if x else None})
        return {"symbol": stock.symbol, "timeframe": tf, "candles": out}
    finally:
        db.close()
