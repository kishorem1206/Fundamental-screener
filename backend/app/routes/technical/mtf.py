"""Multi-timeframe RSI and MACD screeners (app/technical/mtf): the stored matrix, one stock's ten timeframes, and chart series."""
from __future__ import annotations

import gzip
import json
from datetime import datetime

from fastapi import APIRouter, HTTPException, Request, Response
from sqlalchemy import text

from app.infrastructure.database.client import get_db

router = APIRouter(tags=["mtf"])

# compact cell per timeframe for the matrix (the frontend reads these positions)
CELL = {
    "RSI": ("rsi", "direction", "momentum", "last_completed"),
    "MACD": ("histogram", "histogram_direction", "above_zero", "above_signal", "macd_pct_of_price", "last_completed",
             "histogram_rising_candles", "last_cross_ago"),
}


def _indicator(name: str) -> str:
    n = name.upper()
    if n not in CELL:
        raise HTTPException(status_code=404, detail="indicator must be rsi or macd")
    return n


def matrix(indicator: str) -> dict:
    from app.technical.bollinger.sessions import TIMEFRAMES
    from app.infrastructure.redis.client import cache_get_json, cache_set_json

    db = get_db()
    try:
        stamp = db.execute(text("select max(computed_at) from mtf_scan where indicator = :i"), {"i": indicator}).scalar()
        key = f"mtf:matrix:v2:{indicator}:{stamp.isoformat() if stamp else 'none'}"
        try:
            hit = cache_get_json(key)
            if hit:
                return hit
        except Exception:  # noqa: BLE001
            pass
        members: dict[str, list[str]] = {}
        for sid, idx in db.execute(text("select stock_id, index_id from index_constituents where effective_to is null "
                                        "and index_id in ('nifty-50', 'nifty-100', 'nifty-200', 'nifty-500', 'nifty-total-market')")).all():
            members.setdefault(sid, []).append(idx)
        stocks = {r.id: r for r in db.execute(text("select id, symbol, company_name, sector, market_cap, market_cap_category from stocks "
                                                    "where id in (select distinct stock_id from mtf_scan where indicator = :i)"), {"i": indicator}).all()}
        daily = {sid: m for sid, m in db.execute(text("select stock_id, metrics from bb_scan where timeframe = '1D'")).all()}
        rows: dict[str, dict] = {}
        for sid, tf, sig, direction, detail, m, computed in db.execute(text(
                "select stock_id, timeframe, signal, direction, detail, metrics, computed_at from mtf_scan where indicator = :i"), {"i": indicator}).all():
            st = stocks.get(sid)
            if st is None:
                continue
            d = daily.get(sid) or {}
            row = rows.setdefault(sid, {"id": sid, "sym": st.symbol, "name": st.company_name, "sector": st.sector,
                                        "mcap": float(st.market_cap) if st.market_cap else None, "mcap_cat": st.market_cap_category,
                                        "idx": members.get(sid, []), "price": d.get("price"), "chg": d.get("change_pct"), "vol": d.get("volume"),
                                        "rvol": d.get("relative_volume"), "tf": {}, "updated": None})
            row["tf"][tf] = [sig, direction, detail, *[m.get(k) for k in CELL[indicator]], [x["type"] for x in m.get("divergences") or []]]
            if computed and (row["updated"] is None or computed.isoformat() > row["updated"]):
                row["updated"] = computed.isoformat()
        for sid, sc, status, stage, intraday, det in db.execute(text(
                "select stock_id, score, status, stage, intraday, detail from mtf_confluence where indicator = :i"), {"i": indicator}).all():
            if sid in rows:
                rows[sid].update(score=float(sc), status=status, status_label=(det or {}).get("status_label"), stage=stage,
                                 intraday=intraday, limited=bool((det or {}).get("limited_history")))
        out = {"indicator": indicator, "timeframes": list(TIMEFRAMES), "cell": ["signal", "direction", "detail", *CELL[indicator], "divergences"],
               "scanned_at": stamp.isoformat() if stamp else None, "rows": list(rows.values())}
        try:
            cache_set_json(key, out, ttl_seconds=3600)
        except Exception:  # noqa: BLE001
            pass
        return out
    finally:
        db.close()


@router.get("/mtf/{indicator}/matrix")
def matrix_route(indicator: str, request: Request):
    """Every scanned stock with all ten timeframes for one indicator, gzipped when the browser accepts it."""
    body = json.dumps(matrix(_indicator(indicator)), separators=(",", ":"), default=str).encode()
    if "gzip" in request.headers.get("accept-encoding", ""):
        return Response(gzip.compress(body, compresslevel=5), media_type="application/json", headers={"Content-Encoding": "gzip", "Vary": "Accept-Encoding"})
    return Response(body, media_type="application/json")


@router.get("/mtf/{indicator}/stock/{symbol}")
def stock(indicator: str, symbol: str):
    """One stock's ten timeframes for one indicator, computed now, with the score and readiness. A stock with no
    intraday candles gets them from Yahoo and joins the intraday list (as on the Bollinger page)."""
    from app.technical.bollinger import candles as cd
    from app.technical.bollinger.sessions import IST, TIMEFRAMES
    from app.glance import resolve
    from app.technical.mtf import confluence
    from app.technical.mtf.scan import INDICATORS

    name = _indicator(indicator)
    ind = INDICATORS[name]
    db = get_db()
    try:
        st = resolve(db, symbol)
        if st is None or not st.id.startswith("NSE:"):
            raise HTTPException(status_code=404, detail=f"{symbol} is not an NSE stock in the app")
        if not db.execute(text("select 1 from intraday_bars where stock_id = :s limit 1"), {"s": st.id}).first():
            from app.technical.bollinger.backfill import backfill
            from app.technical.bollinger.universe import watch
            backfill(db, [st.id])
            watch(db, st.id, "opened")
        now = datetime.now(IST)
        frames = cd.all_timeframes(db, st.id, now)
        cells = {tf: ind.analyse(frames[tf]) for tf in TIMEFRAMES}
        return {"indicator": name, "stock_id": st.id, "symbol": st.symbol, "company_name": st.company_name,
                "as_of": now.isoformat(timespec="seconds"), "timeframes": cells, "confluence": confluence.score(ind, cells)}
    finally:
        db.close()


@router.get("/mtf/{indicator}/chart/{symbol}")
def chart(indicator: str, symbol: str, tf: str = "1D", bars: int = 200):
    """Candles and the indicator's series for one timeframe (completed candles; the forming candle is marked and has no
    indicator value). RSI also returns the divergence pivots to draw."""
    from app.technical.bollinger import candles as cd
    from app.technical.bollinger.sessions import IST, TIMEFRAMES
    from app.glance import resolve
    from app.technical.mtf import macd, rsi

    name = _indicator(indicator)
    tf = tf.upper()
    if tf not in TIMEFRAMES:
        raise HTTPException(status_code=400, detail=f"timeframe must be one of {', '.join(TIMEFRAMES)}")
    db = get_db()
    try:
        st = resolve(db, symbol)
        if st is None:
            raise HTTPException(status_code=404, detail=f"{symbol} not found")
        series = cd.candles(db, st.id, tf, datetime.now(IST))
        done = [c for c in series if c.complete]
        values: dict[int, dict] = {}
        extra: dict = {}
        if name == "RSI":
            for c, v in zip(done, rsi.rsi_series([c.close for c in done])):
                values[id(c)] = {"rsi": round(v, 2) if v is not None else None}
            extra["divergences"] = rsi.analyse(series).get("divergences", [])
            extra["lines"] = [70, 60, 50, 30]
        else:
            got = macd.series(done)
            if got:
                m, s, h = got
                for c, a, b, x in zip(done[-len(m):], m, s, h):
                    values[id(c)] = {"macd": a, "signal": b, "hist": x}
        out = []
        for c in series[-min(max(bars, 30), 600):]:
            out.append({"t": c.start.isoformat() if hasattr(c.start, "isoformat") else str(c.start), "o": c.open, "h": c.high, "l": c.low, "c": c.close,
                        "v": c.volume, "done": c.complete, "partial": c.partial, "src": c.source, **values.get(id(c), {})})
        return {"indicator": name, "symbol": st.symbol, "timeframe": tf, "candles": out, **extra}
    finally:
        db.close()
