"""Score history: how the app's reading of a stock changed month by month, using only what was known at the time
(R12, docs/analysis/trade-reference/IMPLEMENTATION_ROADMAP.md).

For each of up to 72 month-ends:
  quality, fundamental, business_quality
      `momentum.quality_at`, the framework's own replay. It uses the Screener statements published by that date:
      annual results 60 days after the year end, quarterly results 45 days after the quarter end, shareholding as
      filed. It leaves out inputs that have no history to replay (Yahoo-only figures, NSE pledge events, concall
      guidance tracking), so the latest month can differ from today's live score. The change from month to month is
      like for like.
  pe_z, pb_z
      P/E and P/B against the stock's own prior three years at that week (valuation_bands, R6). Already point in time:
      the EPS and book value of the latest fiscal year out by then, and bands from the prior 156 weeks only.
  stage
      the Weinstein stage stored for the last completed week on or before the month-end (stage_history).
  close
      the month-end NSE close (adjusted for splits and bonuses).

Display only: nothing here feeds a score. A replay takes a few seconds per stock, so it is prepared once a day in the
background and cached.
"""
from __future__ import annotations

import threading
from calendar import monthrange
from datetime import date

from sqlalchemy import text
from sqlalchemy.orm import Session

MONTHS = 72


def month_ends(today: date, n: int = MONTHS) -> list[date]:
    out, y, m = [], today.year, today.month
    for _ in range(n):
        m -= 1
        if m == 0:
            y, m = y - 1, 12
        out.append(date(y, m, monthrange(y, m)[1]))
    return sorted(out) + [today]                       # the completed month-ends, then today


def _last_on_or_before(rows: list[tuple[date, object]], d: date):
    best = None
    for k, v in rows:
        if k <= d:
            best = v
        else:
            break
    return best


def build(db: Session, stock_id: str, today: date | None = None) -> dict:
    from app.fundamental.calculations.valuation_bands import for_stock as bands_for
    from app.fundamental.framework import store
    from app.fundamental.framework.momentum import quality_at
    from app.fundamental.framework.peer_stats import is_lender
    from app.glance import resolve
    today = today or date.today()
    stock = resolve(db, stock_id)
    latest = store.latest(db, stock_id)
    framework = latest.sector_framework if latest else None
    lender = is_lender(db, stock) if stock else False
    bands = bands_for(db, stock_id)
    pe = [(date.fromisoformat(r["week"]), r["z"]) for r in bands["pe"]["series"]]
    pb = [(date.fromisoformat(r["week"]), r["z"]) for r in bands["pb"]["series"]]
    stages = [(d, s) for d, s in db.execute(text("select week_end, stage from stage_history where stock_id = :s and provisional is not true order by week_end"),
                                            {"s": stock_id})]
    closes = [(d, float(c)) for d, c in db.execute(text("select bar_date, close from price_bars_daily where stock_id = :s and close is not null "
                                                       "and bar_date >= :a order by bar_date"), {"s": stock_id, "a": date(today.year - 7, 1, 1)})]
    rows = []
    for d in month_ends(today):
        q = quality_at(db, stock_id, framework, lender, d) if framework else None
        rows.append({"month": d.isoformat(), "quality": q and q.get("quality"), "fundamental": q and q.get("fundamental"),
                     "business_quality": q and q.get("business_quality"), "latest_year": q and q.get("latest_year"),
                     "pe_z": _last_on_or_before(pe, d), "pb_z": _last_on_or_before(pb, d), "stage": _last_on_or_before(stages, d),
                     "close": _last_on_or_before(closes, d)})
    rows = [r for r in rows if any(r[k] is not None for k in ("quality", "pe_z", "stage"))]
    return {"symbol": stock_id, "framework": framework, "rows": rows, "live_quality": float(latest.quality) if latest and latest.quality is not None else None,
            "changes": {"1y": _change(rows, 12), "3y": _change(rows, 36)}}


def _change(rows: list[dict], months: int) -> dict | None:
    if len(rows) <= months:
        return None
    a, b = rows[-1 - months], rows[-1]
    diff = lambda k: round(b[k] - a[k], 1) if a.get(k) is not None and b.get(k) is not None else None      # noqa: E731
    return {"from": a["month"], "quality": diff("quality"), "pe_z": diff("pe_z"), "pb_z": diff("pb_z"),
            "price_pct": round((b["close"] / a["close"] - 1) * 100, 1) if a.get("close") and b.get("close") else None}


def _key(stock_id: str, today: date) -> str:
    return f"trajectory:v1:{stock_id}:{today.isoformat()}"


def _prepare(stock_id: str, key: str) -> None:
    from app.infrastructure.database.client import get_db
    from app.infrastructure.redis.client import cache_delete, cache_set_json
    db = get_db()
    try:
        cache_set_json(key, build(db, stock_id), 26 * 3600)
    except Exception as exc:  # noqa: BLE001
        from app.logger import logger
        logger.warning("trajectory: not prepared", stock_id=stock_id, error=str(exc))
        db.rollback()
    finally:
        db.close()
        cache_delete(key + ":lock")


def for_stock(db: Session, stock_id: str, wait: bool = False) -> dict:
    """Cached for the day; while it is being built, {"status": "preparing"}."""
    from app.infrastructure.redis.client import cache_get, cache_get_json, cache_set
    key = _key(stock_id, date.today())
    hit = cache_get_json(key)
    if hit:
        return hit
    if wait:
        _prepare(stock_id, key)
        return cache_get_json(key) or {"status": "failed"}
    if not cache_get(key + ":lock"):
        cache_set(key + ":lock", "1", 300)
        threading.Thread(target=_prepare, args=(stock_id, key), name=f"trajectory-{stock_id}", daemon=True).start()
    return {"status": "preparing"}
