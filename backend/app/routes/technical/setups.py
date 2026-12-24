"""Setups (app/technical/setups): today's list for one method, and one stock's reading with its bars. Research display
only: it describes what the prices did and which checks pass; it feeds no score and is not advice."""
from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, fields

from fastapi import APIRouter, HTTPException, Request
from sqlalchemy import text

from app.infrastructure.database.client import get_db
from app.technical.setups import scan
from app.technical.setups.common import MIN_BARS
from app.technical.setups.settings import BOUNDS

router = APIRouter(prefix="/setups", tags=["setups"])
DISCLAIMER = "Describes past prices and which checks pass. Not advice, and not a forecast."
INDEXES = ["nifty-50", "nifty-100", "nifty-200", "nifty-500", "nifty-total-market"]
_CACHE_SECONDS = 6 * 3600
_CHART_SESSIONS = 130


def _setup(name: str):
    if name not in scan.SETUPS:
        raise HTTPException(status_code=404, detail=f"setup must be one of {', '.join(scan.SETUPS)}")
    return scan.SETUPS[name]


def _settings(make, request: Request):
    """The method's settings with the limits given in the address; 400 for an unknown name or a value out of range."""
    changes = {}
    for k, v in request.query_params.items():
        try:
            changes[k] = float(v)
        except ValueError:
            raise HTTPException(status_code=400, detail=f"{k} must be a number") from None
    try:
        return make().with_(**changes)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from None


def _listing(db, name: str, make, settings) -> dict:
    from app.infrastructure.redis.client import cache_get_json, cache_set_json

    if db.execute(text("select to_regclass('setup_scan')")).scalar() is None:
        raise HTTPException(status_code=503, detail="The setups table is not there yet (migration 0091)")
    day, stamp = db.execute(text("select max(as_of), max(computed_at) from setup_scan where setup = :k"), {"k": name}).one()
    if day is None:
        return {"rows": [], "left_out": [], "counts": {}, "as_of": None, "computed_at": None}
    own = settings == make()
    tag = "own" if own else hashlib.sha1(json.dumps(asdict(settings), sort_keys=True).encode()).hexdigest()[:16]
    key = f"setups:{name}:v1:{stamp.isoformat()}:{tag}"
    try:
        hit = cache_get_json(key)
    except Exception:  # noqa: BLE001 — without the cache the page is only slower
        hit = None
    if hit:
        return hit
    if own:
        got = dict(db.execute(text("select stock_id, metrics from setup_scan where setup = :k"), {"k": name}).all())
    else:
        got, _ = scan.readings(db, name, settings)
        day = max((r["as_of"] for r in got.values()), default=day)
    info = {r.id: r for r in db.execute(text("select id, symbol, company_name, sector, industry, market_cap, market_cap_category from stocks where id = any(:i)"),
                                       {"i": list(got)}).all()}
    members: dict[str, list[str]] = {}
    for sid, idx in db.execute(text("select stock_id, index_id from index_constituents where effective_to is null and index_id = any(:x)"), {"x": INDEXES}).all():
        members.setdefault(sid, []).append(idx)
    rows, left, counts = [], [], {}
    for sid, r in got.items():
        s = info.get(sid)
        if s is None:
            continue
        who = {"stock_id": sid, "symbol": s.symbol, "name": s.company_name, "sector": s.sector, "industry": s.industry,
               "market_cap": float(s.market_cap) if s.market_cap is not None else None, "cap": s.market_cap_category, "indexes": members.get(sid, [])}
        if r["status"] == scan.LEFT_OUT:
            left.append({**who, **{k: r[k] for k in ("reason", "break_day", "sessions_since", "sessions_needed")}})
        elif r["eligible"]:
            counts[r["status"]] = counts.get(r["status"], 0) + 1
            if r["status"] != "NONE":
                rows.append({**who, **r})
    rows.sort(key=lambda r: (-r["passed"] / max(r["of"], 1), abs(r["to_level_pct"] or 0), r["symbol"]))
    out = {"rows": rows, "left_out": sorted(left, key=lambda r: r["break_day"], reverse=True), "counts": counts, "read": len(got) - len(left),
           "eligible": sum(counts.values()), "as_of": str(day), "computed_at": stamp.isoformat()}
    try:
        cache_set_json(key, out, _CACHE_SECONDS)
    except Exception:  # noqa: BLE001
        pass
    return out


@router.get("/{name}")
def listing(name: str, request: Request):
    """Every eligible stock with something to show (status other than NONE) at the last completed close. Any limit can be
    changed in the address, e.g. ?min_move_pct=25&min_value_cr=10; the list is then worked out again (a few seconds)."""
    make, _ = _setup(name)
    settings = _settings(make, request)
    db = get_db()
    try:
        out = _listing(db, name, make, settings)
    finally:
        db.close()
    base = make()
    return {"setup": name, **out, "limits": asdict(settings), "changed": [f.name for f in fields(base) if getattr(settings, f.name) != getattr(base, f.name)],
            "bounds": BOUNDS, "disclaimer": DISCLAIMER}


@router.get("/{name}/{symbol}")
def one(name: str, symbol: str, request: Request):
    """One stock's reading, eligible or not, with the last six months of bars and averages for a small chart."""
    make, read = _setup(name)
    settings = _settings(make, request)
    db = get_db()
    try:
        st = db.execute(text("select id, symbol, company_name from stocks where exchange = 'NSE' and symbol = :s"), {"s": symbol.upper()}).first()
        if st is None:
            raise HTTPException(status_code=404, detail=f"Unknown symbol {symbol.upper()}")
        from app.prices import breaks
        rows = db.execute(text("select bar_date, open, high, low, close, volume from price_bars_daily where stock_id = :s and bar_date >= current_date - :n "
                               "and source <> all(:live) order by bar_date"), {"s": st.id, "n": scan.WINDOW_DAYS + 30, "live": list(scan.LIVE)}).all()
        found = breaks.find(db, st.id)
        day = scan.last_day(db)
    finally:
        db.close()
    import pandas as pd
    b = found[-1] if found and rows and found[-1].day >= rows[0].bar_date else None
    rows = [r for r in rows if b is None or r.bar_date >= b.day]
    out = {"setup": name, "symbol": st.symbol, "name": st.company_name, "limits": asdict(settings), "disclaimer": DISCLAIMER, "break": b.as_dict() if b else None,
           "sessions": len(rows), "last_trade": rows[-1].bar_date.isoformat() if rows else None, "traded_last_day": bool(rows) and rows[-1].bar_date == day}
    x = scan.to_series(pd.DataFrame(rows, columns=["bar_date", "open", "high", "low", "close", "volume"]).astype({k: float for k in ("open", "high", "low", "close", "volume")})) if rows else None
    reading = read(x, settings) if x is not None and len(x) > MIN_BARS else None
    why = None
    if reading is None:
        why = b.text if b else f"Only {len(rows)} sessions of prices; {MIN_BARS + 1} are needed." if rows else "No stored prices."
    clean = lambda a, i: None if a[i] != a[i] else round(float(a[i]), 2)  # noqa: E731 — NaN is the only value unequal to itself
    bars = [{"date": x.dates[i], "open": clean(x.o, i), "high": clean(x.h, i), "low": clean(x.l, i), "close": clean(x.c, i), "volume": int(x.v[i]),
             "ema10": clean(x.e10, i), "ema20": clean(x.e20, i), "sma50": clean(x.s50, i)} for i in range(max(0, len(x) - _CHART_SESSIONS), len(x))] if x is not None else []
    return {**out, "reading": reading, "why_not": why, "bars": bars}
