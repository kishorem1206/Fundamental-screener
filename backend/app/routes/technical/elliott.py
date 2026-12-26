"""Elliott Wave screener (app/technical/elliott): the stored matrix, one stock's timeframes, a timeframe's count in
chart time, and candles with the Elliott wave oscillator. Research display only: one reading of the swings, not a
fact; zones and projections are reference levels, not targets or stops."""
from __future__ import annotations

import gzip
import json
from datetime import date, datetime

from fastapi import APIRouter, HTTPException, Request, Response
from sqlalchemy import text

from app.infrastructure.database.client import get_db
from app.technical.elliott.strict import CURRENT, VERSION

router = APIRouter(tags=["elliott"])

TIMEFRAMES = ("1M", "1W", "1D", "4H", "1H")
# compact cell per timeframe for the matrix (the frontend reads these positions)
# (the projection, the fit and the agreement share are in the detail and the parts; a timeframe without a count is its status)
CELL = ("status", "setup", "direction", "pattern", "state", "zone_low", "zone_high", "zone_n", "invalidation",
        "inval_pct", "inval_atr", "zone_pct", "total", "close_call", "alt_setup", "alt_direction")
PARTS = ("structure", "confluence", "confirmation", "agreement", "room")
# decimals per cell field (prices to the paisa, distances to a tenth); the rest are sent as they are
ROUND = {"zone_low": 2, "zone_high": 2, "invalidation": 2, "inval_pct": 1, "inval_atr": 1, "zone_pct": 1, "total": 1}


def _cell(m) -> list:
    """A timeframe's compact cell: only the status when there is no count."""
    if m["status"] != "OK":            # (a count that broke and has no successor yet still says so, in the state's place)
        return [m["status"], None, None, None, "INVALIDATED"] if m["state"] == "INVALIDATED" else [m["status"]]
    out = []
    for c in CELL:
        v = m[c]
        if c in ROUND and v is not None:
            v = round(float(v), ROUND[c]) if ROUND[c] else int(round(float(v)))
        out.append(v)
    parts = (m["parts"] or {}).get("parts") or {}
    return out + [[parts.get(p) for p in PARTS] if parts else None]


def _tf(tf: str) -> str:
    t = tf.upper()
    if t not in TIMEFRAMES:
        raise HTTPException(status_code=400, detail=f"timeframe must be one of {', '.join(TIMEFRAMES)}")
    return t


def _disclaimer() -> str:
    from app.technical.elliott.settings import DISCLAIMER
    return DISCLAIMER


def matrix(include_pending: bool = False) -> dict:
    from app.infrastructure.redis.client import cache_get_json, cache_set_json

    db = get_db()
    try:
        stamp = db.execute(text(f"select max(computed_at) from elliott_scan where {CURRENT}")).scalar()
        key = f"elliott:matrix:{VERSION}:{include_pending}:{stamp.isoformat() if stamp else 'none'}"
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
                                                    "where id in (select stock_id from elliott_summary)")).all()}
        daily = {sid: m for sid, m in db.execute(text("select stock_id, metrics from bb_scan where timeframe = '1D'")).all()}
        rows: dict[str, dict] = {}
        for r in db.execute(text("select stock_id, best_tf, setup, direction, state, total, intraday, limited from elliott_summary")).all():
            st = stocks.get(r.stock_id)
            if st is None:
                continue
            d = daily.get(r.stock_id) or {}
            price, vol = d.get("price"), d.get("volume")
            rows[r.stock_id] = {"id": r.stock_id, "sym": st.symbol, "name": st.company_name, "sector": st.sector,
                                "mcap": float(st.market_cap) if st.market_cap else None, "mcap_cat": st.market_cap_category,
                                "idx": members.get(r.stock_id, []), "price": price, "chg": d.get("change_pct"),
                                "traded": round(price * vol) if price and vol else None,
                                "best": r.best_tf, "total": r.total, "intraday": r.intraday, "limited": r.limited, "tf": {}}
        cols = ", ".join(CELL)          # (stock, timeframe) rows
        statuses = ["OK", "REVIEW", "DEVELOPING"] if include_pending else ["OK"]
        query = f"select stock_id, timeframe, {cols}, parts from elliott_scan where {CURRENT} and status = any(:statuses)"
        for r in db.execute(text(query), {"statuses": statuses}).all():
            row = rows.get(r.stock_id)
            if row is None:
                continue
            row["tf"][r.timeframe] = _cell(r._mapping)
        out = {"timeframes": list(TIMEFRAMES), "cell": [*CELL, "parts"], "parts": list(PARTS), "scanned_at": stamp.isoformat() if stamp else None,
               "disclaimer": _disclaimer(), "rows": [row for row in rows.values() if row["tf"]]}
        try:
            cache_set_json(key, out, ttl_seconds=3600)
        except Exception:  # noqa: BLE001
            pass
        return out
    finally:
        db.close()


@router.get("/elliott/matrix")
def matrix_route(request: Request, include_pending: bool = False):
    """Strict results by default. The UI requests unranked watch/review cells for separate tabs."""
    body = json.dumps(matrix(include_pending), separators=(",", ":"), default=str).encode()
    if "gzip" in request.headers.get("accept-encoding", ""):
        return Response(gzip.compress(body, compresslevel=5), media_type="application/json", headers={"Content-Encoding": "gzip", "Vary": "Accept-Encoding"})
    return Response(body, media_type="application/json")


def _resolve(db, symbol: str):
    from app.glance import resolve
    st = resolve(db, symbol)
    if st is None:
        raise HTTPException(status_code=404, detail=f"{symbol} not found")
    return st


@router.get("/elliott/stock/{symbol}")
def stock(symbol: str):
    """One stock's stored readings on every scanned timeframe, with the ranking parts, the count-change log and the
    summary line."""
    db = get_db()
    try:
        st = _resolve(db, symbol)
        tfs = {}
        for r in db.execute(text(f"select * from elliott_scan where stock_id = :s and {CURRENT}"), {"s": st.id}).all():
            m = dict(r._mapping)
            m["computed_at"] = m["computed_at"].isoformat() if m.get("computed_at") else None
            tfs[m.pop("timeframe")] = m
        s = db.execute(text("select best_tf, setup, direction, state, total, timeframes, intraday, limited, computed_at "
                            "from elliott_summary where stock_id = :s"), {"s": st.id}).first()
        return {"stock_id": st.id, "symbol": st.symbol, "company_name": st.company_name, "disclaimer": _disclaimer(),
                "summary": dict(s._mapping) if s and s.best_tf in tfs else None,
                "timeframes": {tf: tfs[tf] for tf in TIMEFRAMES if tf in tfs}}
    finally:
        db.close()


def epoch_of(iso: str) -> int:
    """A stored candle start (ISO date or IST datetime) in chart time: the IST wall clock written as UTC seconds."""
    from app.technical.chart.candles import epoch
    return epoch(datetime.fromisoformat(iso) if "T" in iso else date.fromisoformat(iso[:10]))


def _points(points: list[dict]) -> list[dict]:
    return [{**p, "t": epoch_of(p["date"])} for p in points]


def chart_count(reading: dict) -> dict:
    """A stored reading with every point in chart time."""
    out = {k: reading.get(k) for k in ("profile", "tf", "as_of", "status", "reason", "price", "atr", "live_price", "ewo")}
    if reading.get("primary"):
        p = reading["primary"]
        out["primary"] = {**p, "points": _points(p["points"]),
                          "segments": [{**x, "children": _points(x["children"])} for x in p.get("segments", [])]}
        out["alternates"] = [{**a, "points": _points(a["points"])} for a in reading.get("alternates") or []]
        out["rejected"] = [{**x, "points": _points(x["points"])} for x in reading.get("rejected") or []]
    out["as_of_t"] = epoch_of(reading["as_of"]) if reading.get("as_of") else None
    return out


@router.get("/elliott/chart/{symbol}")
def chart(symbol: str, tf: str = "1D"):
    """The stored count of one timeframe in chart time (points, zone, levels, projection, invalidation, alternates).
    `available: false` when the timeframe was not scanned for this stock (1H/4H: the intraday universe only)."""
    t = _tf(tf)
    db = get_db()
    try:
        st = _resolve(db, symbol)
        r = db.execute(text("select reading, state, invalidated, history, parts, computed_at from elliott_scan "
                            f"where stock_id = :s and timeframe = :tf and {CURRENT}"), {"s": st.id, "tf": t}).first()
        if r is None or not r.reading:
            return {"symbol": st.symbol, "timeframe": t, "available": False, "disclaimer": _disclaimer()}
        return {"symbol": st.symbol, "timeframe": t, "available": True, "disclaimer": _disclaimer(), "state": r.state,
                "invalidated": r.invalidated, "history": r.history, "parts": r.parts,
                "computed_at": r.computed_at.isoformat() if r.computed_at else None, **chart_count(r.reading)}
    finally:
        db.close()


@router.get("/elliott/candles/{symbol}")
def candles(symbol: str, tf: str = "1D", bars: int = 300):
    """Candles of one timeframe (the scan's window) with the Elliott wave oscillator on completed candles; the forming
    candle is marked and has no oscillator value."""
    import numpy as np

    from app.technical.bollinger import candles as cd
    from app.technical.bollinger.sessions import IST
    from app.technical.elliott.momentum import ewo
    from app.technical.elliott.scan import DAYS, INTRADAY

    t = _tf(tf)
    db = get_db()
    try:
        st = _resolve(db, symbol)
        series = cd.all_timeframes(db, st.id, datetime.now(IST), with_intraday=t in INTRADAY, tfs={t}, days=DAYS).get(t) or []
        done = [c for c in series if c.complete]
        e = ewo(np.array([c.high for c in done], dtype=float), np.array([c.low for c in done], dtype=float)) if done else []
        val = {id(c): (None if np.isnan(x) else round(float(x), 4)) for c, x in zip(done, e)}
        out = []
        for c in series[-min(max(bars, 30), 1500):]:
            iso = c.start.isoformat() if hasattr(c.start, "isoformat") else str(c.start)
            out.append({"t": epoch_of(iso), "date": iso, "o": c.open, "h": c.high, "l": c.low, "c": c.close, "v": c.volume,
                        "done": c.complete, "partial": c.partial, "ewo": val.get(id(c))})
        return {"symbol": st.symbol, "timeframe": t, "candles": out}
    finally:
        db.close()


@router.get("/chart/{symbol:path}/elliott")
def chart_elliott(symbol: str, tf: str = "1D"):
    """The Elliott count for the chart workspace (E4). A scanned timeframe (1M/1W/1D, and 4H/1H for the intraday
    universe) serves the stored reading, so the chart and the screener show the same count; any other chart timeframe
    (5m … 2H, 2D, 3M …) is counted now by the same engine on its completed candles and nothing is stored. Times are
    chart time (IST wall clock as UTC seconds)."""
    from app.technical.bollinger.sessions import IST
    from app.technical.chart import candles as ch
    from app.technical.elliott.engine import analyse

    canon = ch.canonical(tf)
    if canon is None:
        raise HTTPException(status_code=400, detail=f"unknown timeframe {tf}")
    db = get_db()
    try:
        st = _resolve(db, symbol)
        base = {"symbol": st.symbol, "timeframe": canon, "disclaimer": _disclaimer()}
        if canon in TIMEFRAMES:
            r = db.execute(text("select reading, state, invalidated, history, parts, computed_at from elliott_scan "
                                f"where stock_id = :s and timeframe = :tf and {CURRENT}"), {"s": st.id, "tf": canon}).first()
            if r is not None and r.reading:
                return {**base, "available": True, "source": "stored", "state": r.state, "invalidated": r.invalidated,
                        "history": r.history, "parts": r.parts, "computed_at": r.computed_at.isoformat() if r.computed_at else None,
                        **chart_count(r.reading)}
            return {**base, "available": False, "source": "stored", "reason": "No current strict scan for this timeframe"}
        full = ch.series(db, st.id, canon, datetime.now(IST))
        done = [c for c in full if c.complete]
        if not done:
            return {**base, "available": False, "source": "computed", "reason": "no completed candles on this timeframe"}
        reading = analyse(full, canon)
        return {**base, "available": True, "source": "computed", "state": (reading.get("primary") or {}).get("state"),
                "invalidated": None, "history": None, "parts": None, "computed_at": datetime.now(IST).isoformat(),
                **chart_count(reading)}
    finally:
        db.close()


BASELINE_NOTE = ("How past readings went, not used to set any rule. Every stock with prices was replayed (daily every 5 candles, "
                 "weekly every candle), each reading made only from the candles up to then; a count is recorded the first time it is seen. "
                 "Held: wave 2 passed the end of wave 1, wave 4 the end of wave 3, an early wave 3 reached 161.8% of wave 1, a C retraced "
                 "38.2% of B→C, before failing (the count's invalidation; for C, more than 1 ATR past its zone). Chance: what a coin-flip walk "
                 "gives over the same two distances. Stocks that left the index count; delisted stocks are missing, and one stock's "
                 "readings overlap in time. Past readings say nothing certain about the next one.")


@router.get("/elliott/baseline")
def baseline():
    """E6: how past readings went (elliott_baseline, weekly). `available: false` until migration 0087 and a first run."""
    db = get_db()
    try:
        if not db.execute(text("select to_regclass('elliott_baseline') is not null")).scalar():
            return {"available": False, "note": BASELINE_NOTE, "rows": []}
        rows = [dict(r._mapping) for r in db.execute(text("select timeframe, setup, direction, grp, readings, held, failed, unresolved, held_pct, "
                                                          "chance_pct, median_bars, first_date, last_date, computed_at from elliott_baseline "
                                                          "order by timeframe, setup, direction, grp")).all()]
        at = max((r["computed_at"] for r in rows), default=None)
        for r in rows:
            r.pop("computed_at")
        return {"available": bool(rows), "computed_at": at.isoformat() if at else None, "horizon": {"1D": 60, "1W": 13}, "note": BASELINE_NOTE, "rows": rows}
    finally:
        db.close()
