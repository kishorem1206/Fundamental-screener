"""Market structure and breadth (app/markets/structure/). Reads the stored tables. Context only: nothing
here feeds a score, a gate or a decision."""
import threading

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel

from app.infrastructure.database.client import get_db
from app.infrastructure.database.models import MarketIndex, TrendlineScore
from app.markets.structure import brief, history, runner, settings, view
from app.routes.screens import framework

router = APIRouter(prefix="/api/market")
_recalc = threading.Lock()
_TRENDLINE_NEAR = ("PRE_BREAKOUT", "DEVELOPING")
_LEADING_SIDE = ("LEADING", "IMPROVING")
_WEAK_SIDE = ("WEAKENING", "LAGGING")
_STRONG_FUNDAMENTAL, _STRONG_TECHNICAL, _STRONG_RS = 70, 65, 60
_MOST_LISTED = 60


def _benchmark(name: str) -> str:
    if name not in settings.BENCHMARKS:
        raise HTTPException(400, f"benchmark must be one of {', '.join(settings.BENCHMARKS)}")
    return name


@router.get("/overview")
def overview(benchmark: str = "Nifty 50"):
    db = get_db()
    try:
        return {**view.overview(db, _benchmark(benchmark)), "recalculating": _recalc.locked()}
    finally:
        db.close()


@router.get("/rotation")
def rotation(benchmark: str = "Nifty 50", timeframe: str = Query("1D", pattern="^(1D|1W|1M)$"), period: str = Query("3M", pattern="^(1M|3M|6M|12M)$")):
    db = get_db()
    try:
        return view.rotation(db, _benchmark(benchmark), timeframe, period)
    finally:
        db.close()


@router.get("/breadth")
def breadth(universes: str = "all,nifty-50,nifty-500,nifty-midcap-150,nifty-smallcap-250", days: int = Query(250, ge=20, le=800)):
    db = get_db()
    try:
        return view.breadth(db, [u for u in universes.split(",") if u], days)
    finally:
        db.close()


@router.get("/index")
def index_page(name: str, benchmark: str = "Nifty 50"):
    db = get_db()
    try:
        out = view.index_detail(db, name, _benchmark(benchmark))
        if out is None:
            raise HTTPException(404, f"No readings for {name}")
        return out
    finally:
        db.close()


@router.get("/history")
def past(benchmark: str = "Nifty 50"):
    db = get_db()
    try:
        return history.summary(db, _benchmark(benchmark))
    finally:
        db.close()


def _matches(preset: str, r: dict, sector: dict | None, near: set[str], quiet: set[str]) -> bool:
    if not sector:
        return False
    q, stage = sector["quadrant"], r.get("stage")
    if preset == "quality_stage2_leading":
        return (r.get("fundamental") or 0) >= _STRONG_FUNDAMENTAL and stage == 2 and q == "LEADING"
    if preset == "pre_breakout_improving":
        return r["stock_id"] in near and q == "IMPROVING"
    if preset == "strong_in_weak_sector":
        return (r.get("technical") or 0) >= _STRONG_TECHNICAL and q in _WEAK_SIDE
    if preset == "aligned":
        return (r.get("technical") or 0) >= _STRONG_TECHNICAL and (r.get("relative_strength") or 0) >= _STRONG_RS and q in _LEADING_SIDE
    return stage == 2 and r["stock_id"] in near and r["stock_id"] in quiet and q in _LEADING_SIDE    # the whole chain


PRESETS = ("quality_stage2_leading", "pre_breakout_improving", "strong_in_weak_sector", "aligned", "full_chain")


@router.get("/research")
def research(preset: str = "aligned"):
    """Stocks where a sector reading and a stock reading meet. A research list, not advice."""
    if preset not in PRESETS:
        raise HTTPException(400, f"preset must be one of {', '.join(PRESETS)}")
    db = get_db()
    try:
        rows = framework._rows(db, None, None, None, None, None, None, None, None, "combined", "desc")[0]
        lines = db.query(TrendlineScore.stock_id, TrendlineScore.dried_up).filter(TrendlineScore.timeframe == "1W", TrendlineScore.status.in_(_TRENDLINE_NEAR)).all()
        near, quiet = {s for s, _ in lines}, {s for s, d in lines if d}
        found = [r for r in rows if _matches(preset, r, r.get("market"), near, quiet)]
        return {"total": len(found), "results": [{k: r.get(k) for k in ("stock_id", "symbol", "company_name", "combined", "fundamental", "technical", "relative_strength", "stage", "market", "trendline")} for r in found[:_MOST_LISTED]]}
    finally:
        db.close()


@router.get("/universe")
def universe():
    db = get_db()
    try:
        return [{"index_name": u.index_name, "label": u.label, "group": u.group_name, "enabled": u.enabled} for u in db.query(MarketIndex).order_by(MarketIndex.sort)]
    finally:
        db.close()


class Enabled(BaseModel):
    index_name: str
    enabled: bool


@router.put("/universe")
def set_universe(body: Enabled):
    if body.index_name in settings.BENCHMARKS and not body.enabled:
        raise HTTPException(400, "A benchmark cannot be switched off")
    db = get_db()
    try:
        row = db.get(MarketIndex, body.index_name)
        if row is None:
            raise HTTPException(404, "Unknown index")
        row.enabled = body.enabled
        db.commit()
        return {"saved": True}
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


def _rebuild() -> None:
    db = get_db()
    try:
        runner.run(db)
    finally:
        db.close()
        _recalc.release()


@router.post("/recalculate")
def recalculate():
    """Rebuilds every reading on a background thread, in about 15 seconds."""
    if not _recalc.acquire(blocking=False):
        raise HTTPException(409, "A rebuild is already running")
    threading.Thread(target=_rebuild, daemon=True).start()
    return {"started": True}
