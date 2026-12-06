"""Trendline Pressure screener (app/technical/trendlines/). Stored results, plus chart indicators for one
stock worked out on request. Nothing here feeds another score."""
import csv
import io
import threading
from datetime import date, datetime, timezone

import numpy as np
from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from sqlalchemy import func, or_, text
from sqlalchemy.dialects.postgresql import insert

from app.infrastructure.database.client import get_db
from app.infrastructure.database.models import Stock, TrendlineBaseline, TrendlineLine, TrendlineManual, TrendlineScore
from app.technical.stages.indicators import _macd, _rsi
from app.markets.structure import brief as market_brief
from app.technical.data.stored_bars import get_stored_ohlcv
from app.technical.trendlines import engine, runner, settings

router = APIRouter(prefix="/api/trendlines")
_recalc = threading.Lock()

_ACTIVE = ("PRE_BREAKOUT", "DEVELOPING", "BREAKING_OUT", "CONFIRMED")
_NUMBERS = ("pressure", "quality", "close", "resistance", "distance_pct", "support", "prior_advance_pct", "volume_ratio", "dry_up", "accumulation", "contraction", "rsi", "rs")
_SORT = (*_NUMBERS, "touches", "stage")
_DAILY_EMAS, _WEEKLY_EMAS = (20, 50, 200), (10, 20, 40)
_TEXT = {"symbol": Stock.symbol, "company_name": Stock.company_name, "sector": Stock.sector}


def _n(v):
    return float(v) if v is not None else None


def _filtered(db, timeframe, status, q, sector, nifty_500, min_quality, min_touches, max_distance, dried_up, accumulating, tightening, vcp, stages):
    query = db.query(TrendlineScore, Stock).join(Stock, Stock.id == TrendlineScore.stock_id).filter(TrendlineScore.timeframe == timeframe)
    if status == "ACTIVE":
        query = query.filter(TrendlineScore.status.in_(_ACTIVE))
    elif status != "ALL":
        query = query.filter(TrendlineScore.status == status)
    if q and q.strip():
        needle = f"%{q.strip()}%"
        query = query.filter(or_(Stock.symbol.ilike(needle), Stock.company_name.ilike(needle)))
    if sector:
        query = query.filter(Stock.sector == sector)
    if nifty_500:
        query = query.filter(TrendlineScore.nifty_500.is_(True))
    if min_quality:
        query = query.filter(TrendlineScore.quality >= min_quality)
    if min_touches:
        query = query.filter(TrendlineScore.touches >= min_touches)
    if max_distance is not None:
        query = query.filter(TrendlineScore.distance_pct <= max_distance)
    for flag, column in ((dried_up, TrendlineScore.dried_up), (accumulating, TrendlineScore.accumulating), (tightening, TrendlineScore.tightening), (vcp, TrendlineScore.vcp)):
        if flag:
            query = query.filter(column.is_(True))
    if stages:
        query = query.filter(TrendlineScore.stage.in_([int(c) for c in stages if c.isdigit()]))
    return query


def _ordered(query, sort_by, order):
    column = _TEXT.get(sort_by) or getattr(TrendlineScore, sort_by if sort_by in _SORT else "pressure")
    return query.order_by((column.asc() if order == "asc" else column.desc()).nullslast(), Stock.symbol)


def _day(d: date | None) -> str | None:
    return d.isoformat() if d else None


@router.get("/overview")
def overview(timeframe: str = "1W", nifty_500: bool = False):
    db = get_db()
    try:
        q = db.query(TrendlineScore).filter(TrendlineScore.timeframe == timeframe)
        if nifty_500:
            q = q.filter(TrendlineScore.nifty_500.is_(True))
        rows = {k: v for k, v in q.with_entities(TrendlineScore.status, func.count()).group_by(TrendlineScore.status)}
        latest = q.with_entities(func.max(TrendlineScore.as_of)).scalar()
        return {"total": sum(rows.values()), "statuses": rows, "improving": q.filter(TrendlineScore.improving.is_(True), TrendlineScore.status.in_(_ACTIVE)).count(),
                "newly_near": q.filter(TrendlineScore.newly_near.is_(True)).count(), "recalculating": _recalc.locked(), "as_of": latest.isoformat() if latest else None,
                "sectors": [r[0] for r in q.join(Stock, Stock.id == TrendlineScore.stock_id).with_entities(Stock.sector).filter(Stock.sector.isnot(None)).distinct().order_by(Stock.sector)]}
    finally:
        db.close()


@router.get("/scores")
def scores(timeframe: str = "1W", status: str = "ACTIVE", q: str | None = None, sector: str | None = None, nifty_500: bool = False, min_quality: float = 0, min_touches: int = 0, max_distance: float | None = None,
           dried_up: bool = False, accumulating: bool = False, tightening: bool = False, vcp: bool = False, stages: str = "", sort_by: str = "pressure", order: str = "desc", limit: int = Query(100, ge=1, le=500), offset: int = 0, rotation: str | None = None):
    """`status`: ACTIVE, ALL or one status. `stages`: digits, such as "12" for Stage 1 or 2."""
    db = get_db()
    try:
        query = _filtered(db, timeframe, status, q, sector, nifty_500, min_quality, min_touches, max_distance, dried_up, accumulating, tightening, vcp, stages)
        sectors = market_brief.for_all(db)
        if rotation:
            query = query.filter(Stock.id.in_(market_brief.in_quadrant(sectors, rotation)))
        total = query.count()
        rows = _ordered(query, sort_by, order).offset(offset).limit(limit).all()
        return {"total": total, "results": [{"stock_id": s.id, "symbol": s.symbol, "company_name": s.company_name, "sector": s.sector, **{k: _n(getattr(t, k)) for k in _NUMBERS},
                                             "status": t.status, "touches": t.touches, "proximity": t.proximity, "dried_up": t.dried_up, "accumulating": t.accumulating, "improving": t.improving,
                                             "tightening": t.tightening, "vcp": t.vcp, "stage": t.stage, "sub_stage": t.sub_stage, "newly_near": t.newly_near, "market": sectors.get(s.id)} for t, s in rows]}
    finally:
        db.close()


_EXPORT = (("Symbol", "symbol"), ("Company", "company_name"), ("Sector", "sector"), ("Status", "status"), ("Pressure", "pressure"), ("CMP", "close"), ("Resistance", "resistance"), ("To line %", "distance_pct"),
           ("Touches", "touches"), ("Quality", "quality"), ("Volume ratio", "volume_ratio"), ("Dry-up", "dry_up"), ("Accumulation", "accumulation"), ("Tightening", "contraction"), ("VCP", "vcp"), ("RSI", "rsi"), ("RS", "rs"), ("Stage", "stage"))


@router.get("/export")
def export(timeframe: str = "1W", status: str = "ACTIVE", q: str | None = None, sector: str | None = None, nifty_500: bool = False, min_quality: float = 0, min_touches: int = 0, max_distance: float | None = None,
           dried_up: bool = False, accumulating: bool = False, tightening: bool = False, vcp: bool = False, stages: str = "", sort_by: str = "pressure", order: str = "desc", rotation: str | None = None):
    """The filtered list, every row, as CSV."""
    db = get_db()
    try:
        query = _filtered(db, timeframe, status, q, sector, nifty_500, min_quality, min_touches, max_distance, dried_up, accumulating, tightening, vcp, stages)
        if rotation:
            query = query.filter(Stock.id.in_(market_brief.in_quadrant(market_brief.for_all(db), rotation)))
        rows = _ordered(query, sort_by, order).all()
        out = io.StringIO()
        writer = csv.writer(out)
        writer.writerow([h for h, _ in _EXPORT])
        for t, s in rows:
            writer.writerow([getattr(s if hasattr(s, k) and not hasattr(t, k) else t, k) for _, k in _EXPORT])
    finally:
        db.close()
    return StreamingResponse(iter([out.getvalue()]), media_type="text/csv", headers={"Content-Disposition": f'attachment; filename="trendline_pressure_{timeframe}.csv"'})


_GROUPS = """select {columns}, count(*) n, avg(broke_out::int) * 100 broke, percentile_cont(0.5) within group (order by bars_to_break) bars,
    100.0 * sum(failed::int) / nullif(sum(broke_out::int), 0) failed, avg(excess_pct) mean, percentile_cont(0.5) within group (order by excess_pct) median,
    avg((excess_pct > 0)::int) * 100 beat, avg(best_pct) best, avg(worst_pct) worst
    from trendline_signals where reached and timeframe = :tf and (not :n500 or nifty_500) {where} group by {columns}"""


def _groups(db, tf: str, n500: bool, columns: str, where: str = "") -> list[dict]:
    rows = db.execute(text(_GROUPS.format(columns=columns, where=where)), {"tf": tf, "n500": n500}).mappings().all()
    return [{k: (round(float(v), 1) if v is not None and k not in columns.split(", ") else v) for k, v in r.items()} for r in rows]


@router.get("/evidence")
def evidence(timeframe: str = "1W", nifty_500: bool = False):
    """What past setups did over the next three months or so, and what an ordinary stock did."""
    db = get_db()
    try:
        span = db.execute(text("select min(detected_on), max(detected_on), count(distinct stock_id) from trendline_signals where reached and timeframe = :t"), {"t": timeframe}).first()
        split = "(detected_on >= date '2026-01-01')"
        quartiles = db.execute(text("""with s as (select *, ntile(4) over (order by pressure) band from trendline_signals where reached and timeframe = :tf and (not :n500 or nifty_500)
              and status in ('PRE_BREAKOUT', 'DEVELOPING') and pressure is not null)
            select band, round(min(pressure)) low, round(max(pressure)) high, count(*) n, round(avg(excess_pct), 1) mean, round(avg((excess_pct > 0)::int) * 100, 0) beat from s group by band order by band"""), {"tf": timeframe, "n500": nifty_500}).mappings().all()
        return {"from": span[0].isoformat() if span[0] else None, "to": span[1].isoformat() if span[1] else None, "stocks": span[2], "by_status": _groups(db, timeframe, nifty_500, "status"),
                "by_market": _groups(db, timeframe, nifty_500, "status, market"), "by_period": [{**r, "mean": float(r["mean"]), "beat": float(r["beat"])} for r in db.execute(text(f"""select status, {split} later, count(*) n, round(avg(excess_pct), 1) mean, round(avg((excess_pct > 0)::int) * 100, 0) beat from trendline_signals
                    where reached and timeframe = :tf and (not :n500 or nifty_500) group by 1, 2"""), {"tf": timeframe, "n500": nifty_500}).mappings()],
                "by_vcp": _groups(db, timeframe, nifty_500, "vcp", "and status = 'PRE_BREAKOUT'"), "by_pressure": [{k: float(v) for k, v in r.items()} for r in quartiles],
                "baseline": [{"market": b.market, "readings": b.readings, "mean": float(b.mean_excess), "median": float(b.median_excess), "beat": float(b.beat_share)}
                             for b in db.query(TrendlineBaseline).filter(TrendlineBaseline.nifty_500.is_(nifty_500))]}
    finally:
        db.close()


@router.get("/settings")
def get_settings():
    db = get_db()
    try:
        current = settings.load(db)
        return {"recalculating": _recalc.locked(), "settings": [{"key": k, "value": current[k], "default": d, "min": low, "max": high, "group": group, "label": label}
                                                               for k, (d, low, high, group, label) in settings.EDITABLE.items()]}
    finally:
        db.close()


@router.put("/settings")
def put_settings(changes: dict[str, float]):
    db = get_db()
    try:
        return settings.save(db, changes)
    except ValueError as e:
        raise HTTPException(400, str(e))
    finally:
        db.close()


def _rescan() -> None:
    db = get_db()
    try:
        runner.run(db)
    finally:
        db.close()
        _recalc.release()


@router.post("/recalculate")
def recalculate():
    """Rescans every stock on a background thread (under a minute). The backtest is not rerun."""
    if not _recalc.acquire(blocking=False):
        raise HTTPException(409, "A rescan is already running")
    threading.Thread(target=_rescan, daemon=True).start()
    return {"started": True}


class ManualLine(BaseModel):
    stock_id: str
    timeframe: str
    start_date: date
    start_price: float
    end_date: date
    end_price: float


@router.put("/manual")
def save_manual(line: ManualLine):
    """Your own line on a stock's chart. It never changes the stock's status or score."""
    if line.timeframe not in settings.TIMEFRAMES or line.end_date <= line.start_date or min(line.start_price, line.end_price) <= 0:
        raise HTTPException(400, "A line needs two points, the second after the first")
    db = get_db()
    try:
        values = {**line.model_dump(), "updated_at": datetime.now(timezone.utc)}
        stmt = insert(TrendlineManual).values(**values)
        db.execute(stmt.on_conflict_do_update(index_elements=["stock_id", "timeframe"], set_={k: stmt.excluded[k] for k in values if k not in ("stock_id", "timeframe")}))
        db.commit()
        return {"saved": True}
    finally:
        db.close()


@router.delete("/manual")
def delete_manual(stock_id: str, timeframe: str):
    db = get_db()
    try:
        db.query(TrendlineManual).filter(TrendlineManual.stock_id == stock_id, TrendlineManual.timeframe == timeframe).delete()
        db.commit()
        return {"deleted": True}
    finally:
        db.close()


def _ema(values: np.ndarray, n: int) -> list[float | None]:
    if len(values) < n:
        return [None] * len(values)
    k, out, ema = 2 / (n + 1), [None] * (n - 1), float(values[:n].mean())
    out.append(ema)
    for v in values[n:]:
        ema = float(v) * k + ema * (1 - k)
        out.append(ema)
    return out


def _clean(a) -> list[float | None]:
    return [None if v is None or v != v else round(float(v), 2) for v in a]


@router.get("/stock")
def stock(stock_id: str, timeframe: str = "1W"):
    """One stock's chart. The line is the stored one; the indicators are worked out here for this stock only."""
    if timeframe not in settings.TIMEFRAMES:
        raise HTTPException(400, "timeframe must be 1W or 1D")
    db = get_db()
    try:
        found = db.get(Stock, stock_id)
        if found is None:
            raise HTTPException(404, "Unknown stock")
        row = db.get(TrendlineScore, (stock_id, timeframe))
        bars = engine.from_ohlcv(get_stored_ohlcv(found.exchange, found.symbol, timeframe), timeframe)
        close, volume = bars.close, bars.volume
        direction = np.sign(np.diff(close, prepend=close[0]))
        macd, signal = _macd(close)
        avg = [None if i < 19 else float(volume[i - 19:i + 1].mean()) for i in range(len(volume))]
        out = {"symbol": found.symbol, "company_name": found.company_name, "sector": found.sector, "timeframe": timeframe, "reading": None,
               "bars": [{"date": d, "open": round(float(o), 2), "high": round(float(h), 2), "low": round(float(l), 2), "close": round(float(c), 2), "volume": float(v)}
                        for d, o, h, l, c, v in zip(bars.dates, bars.open, bars.high, bars.low, close, volume)],
               # 200 weeks is more than the stored history, so weekly uses the same spans in weeks
               "emas": [{"label": f"EMA {n}", "values": _clean(_ema(close, n))} for n in (_WEEKLY_EMAS if timeframe == "1W" else _DAILY_EMAS)], "volume_avg": _clean(avg), "obv": np.cumsum(direction * volume).round().tolist(),
               "rsi": _clean(_rsi(close, 14)), "macd": _clean(macd), "macd_signal": _clean(signal),
               "lifecycle": [{"number": x.number, "lead": x.lead, "state": x.state, "kind": x.kind, "reason": x.reason, "start_date": x.start_date.isoformat(), "start_price": _n(x.start_price), "second_date": x.second_date.isoformat(), "second_price": _n(x.second_price),
                              "slope": x.slope, "touches": x.touches, "activated_on": _day(x.activated_on), "ended_on": _day(x.ended_on), "next_number": x.next_number, "resistance": _n(x.resistance), "distance_pct": _n(x.distance_pct), "quality": _n(x.quality),
                              "confirmed": x.confirmed, "pokes": x.pokes} for x in db.query(TrendlineLine).filter(TrendlineLine.stock_id == stock_id, TrendlineLine.timeframe == timeframe).order_by(TrendlineLine.seq)]}
        drawn = db.get(TrendlineManual, (stock_id, timeframe))
        out["manual"] = {"start_date": drawn.start_date.isoformat(), "start_price": _n(drawn.start_price), "end_date": drawn.end_date.isoformat(), "end_price": _n(drawn.end_price)} if drawn else None
        if row:
            d = row.detail or {}
            active = next((x for x in out["lifecycle"] if x["state"] in ("ACTIVE", "APPROACHING")), None)
            if active:
                start = next((i for i, x in enumerate(bars.dates) if x >= active["start_date"]), 0)
                out["line"] = [None if i < start else round(active["start_price"] + active["slope"] * (i - start), 2) for i in range(len(bars))]
            out["reading"] = {"status": row.status, "pressure": _n(row.pressure), "quality": _n(row.quality), "touches": row.touches, "resistance": _n(row.resistance), "distance_pct": _n(row.distance_pct), "proximity": row.proximity,
                              "support": _n(row.support), "stage": row.stage, "sub_stage": row.sub_stage, "rs": _n(row.rs), "prior_advance_pct": _n(row.prior_advance_pct), "dried_up": row.dried_up, "accumulating": row.accumulating,
                              "tightening": row.tightening, "vcp": row.vcp, "as_of": row.as_of.isoformat(), "detail": d}
        return out
    finally:
        db.close()
