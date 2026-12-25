"""Setups (app/technical/setups): today's list for one method, and one stock's reading with its bars. Research display
only: it describes what the prices did and which checks pass; it feeds no score and is not advice."""
from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping
from dataclasses import asdict, fields
from datetime import date, datetime

from fastapi import APIRouter, HTTPException, Request
from sqlalchemy import text

from app.infrastructure.database.client import get_db
from app.technical.setups import around, scan
from app.technical.setups.common import told

router = APIRouter(prefix="/setups", tags=["setups"])
DISCLAIMER = "Describes past prices and which checks pass. Not advice, and not a forecast."
INDEXES = ["nifty-50", "nifty-100", "nifty-200", "nifty-500", "nifty-total-market"]
_CACHE_SECONDS = 6 * 3600
_CHART_SESSIONS = 130
_PLACED = ("as_of", "status", "close", "level", "to_level_pct", "score", "passed", "of", "rs", "breakout", "risk_pct", "adr_pct", "value_cr", "phase", "phase_since", "kind", "from_average_pct", "week_ranges")      # what the table shows of a stock without a setup


def _setup(name: str):
    if name not in scan.SETUPS:
        raise HTTPException(status_code=404, detail=f"setup must be one of {', '.join(scan.SETUPS)}")
    return scan.SETUPS[name]


def _settings(make, limits: Mapping):
    """The method's settings with the limits given (in the address, or by the page); 400 for an unknown name or a value out of range."""
    changes = {}
    for k, v in limits.items():
        try:
            changes[k] = float(v)
        except ValueError:
            raise HTTPException(status_code=400, detail=f"{k} must be a number") from None
    try:
        return make().with_(**changes)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from None


def _above_200(got: dict[str, dict]) -> float | None:
    """The share of all stocks read that closed above their 200-day average, %: the past results are split by it."""
    known = [r["close"] > r["averages"]["sma200"] for r in got.values() if r.get("averages") and r["averages"]["sma200"] is not None]
    return round(sum(known) / len(known) * 100, 1) if known else None


def _listing(db, name: str, make, settings, rules) -> dict:
    from app.infrastructure.redis.client import cache_get_json, cache_set_json

    if db.execute(text("select to_regclass('setup_scan')")).scalar() is None:
        raise HTTPException(status_code=503, detail="The setups table is not there yet (migration 0091)")
    day, stamp = db.execute(text("select max(as_of), max(computed_at) from setup_scan where setup = :k"), {"k": name}).one()
    own, stored = settings == make(), day is not None
    if not stored:                                                    # a method new since the last scan: worked out now, not stored
        day = scan.last_day(db)
        if day is None:
            return {"rows": [], "left_out": [], "counts": {}, "as_of": None, "computed_at": None}
        stamp = datetime(day.year, day.month, day.day)
    tag = "own" if own else hashlib.sha1(json.dumps(asdict(settings), sort_keys=True).encode()).hexdigest()[:16]
    key = f"setups:{name}:v10:{'' if stored else 'live:'}{stamp.isoformat()}:{tag}"
    try:
        hit = cache_get_json(key)
    except Exception:  # noqa: BLE001 — without the cache the page is only slower
        hit = None
    if hit:
        return hit
    if own and stored:
        got = dict(db.execute(text("select stock_id, metrics from setup_scan where setup = :k"), {"k": name}).all())
    else:
        got, _ = scan.readings(db, name, settings)
        day = max((r["as_of"] for r in got.values()), default=day)
    total = db.execute(text("select count(*) from stocks where is_active and id like 'NSE:%'")).scalar()
    info = {r.id: r for r in db.execute(text("select id, symbol, company_name, sector, industry, market_cap, market_cap_category from stocks where id = any(:i)"),
                                       {"i": list(got)}).all()}
    members: dict[str, list[str]] = {}
    for sid, idx in db.execute(text("select stock_id, index_id from index_constituents where effective_to is null and index_id = any(:x)"), {"x": INDEXES}).all():
        members.setdefault(sid, []).append(idx)
    rows, left, counts, not_read, others, cycle = [], [], {}, {}, [], {k: [0, 0] for k in getattr(rules, "PHASES", ())}
    for sid, r in got.items():
        s = info.get(sid)
        if s is None:
            continue
        who = {"stock_id": sid, "symbol": s.symbol, "name": s.company_name, "sector": s.sector, "industry": s.industry,
               "market_cap": float(s.market_cap) if s.market_cap is not None else None, "cap": s.market_cap_category, "indexes": members.get(sid, [])}
        if r["status"] == scan.LEFT_OUT:
            why = r.get("why", "break")
            not_read[why] = not_read.get(why, 0) + 1
            if why == "break":
                left.append({**who, **{k: r[k] for k in ("reason", "break_day", "sessions_since", "sessions_needed")}})
        elif r["eligible"]:
            counts[r["status"]] = counts.get(r["status"], 0) + 1
            if cycle and r["phase"]:
                cycle[r["phase"]][0] += 1
                cycle[r["phase"]][1] += bool(r["checks"]["leader"])
            if r["status"] != "NONE":
                rows.append({**who, **{k: v for k, v in r.items() if k != "events"}})      # the chart's marks: only one stock's page needs them
            elif cycle:                                               # a method that places every stock: the rest, with what the table shows
                others.append({**who, **{k: r[k] for k in _PLACED}, "base": {k: r["base"][k] for k in ("move_pct", "sessions", "depth_pct")}})
    rows.sort(key=lambda r: (-(r.get("score") or 0), abs(r["to_level_pct"] or 0), r["symbol"]))
    more = {"others": others, "cycle": [{"phase": k, "name": rules.PHASES[k], "stocks": n, "leaders": m} for k, (n, m) in cycle.items()]} if cycle else {}
    out = {"rows": rows, **more, "left_out": sorted(left, key=lambda r: r["break_day"], reverse=True), "counts": counts, "read": len(got) - sum(not_read.values()), "all": total, "not_read": {**not_read, "no_prices": max(total - len(got), 0)},
           "above_200_pct": _above_200(got), "eligible": sum(counts.values()), "market": around.market_now(db, day if isinstance(day, date) else date.fromisoformat(day), rules.MARKET) if hasattr(rules, "MARKET") else None, "as_of": str(day), "computed_at": stamp.isoformat() if stored else None}
    try:
        cache_set_json(key, out, _CACHE_SECONDS)
    except Exception:  # noqa: BLE001
        pass
    return out


@router.get("/{name}")
def listing(name: str, request: Request):
    """Every eligible stock with something to show (status other than NONE) at the last completed close. Any limit can be
    changed in the address, e.g. ?min_move_pct=25&min_value_cr=10; the list is then worked out again (a few seconds)."""
    db = get_db()
    try:
        return listed(db, name, request.query_params)
    finally:
        db.close()


def listed(db, name: str, limits: Mapping) -> dict:
    """The list as the page gets it."""
    make, rules = _setup(name)
    settings = _settings(make, limits)
    out = _listing(db, name, make, settings, rules)
    base = make()
    return {"setup": name, **out, "limits": asdict(settings), "defaults": asdict(base), "changed": [f.name for f in fields(base) if getattr(settings, f.name) != getattr(base, f.name)],
            "bounds": make.bounds, "disclaimer": DISCLAIMER}


@router.get("/{name}/past-results")
def past_results(name: str):
    """How past breakouts of this method went, failures included (history.py, weekly). `available` false until it has run."""
    from app.technical.setups import history
    _setup(name)
    got = history.saved(name)
    return {"available": got is not None, **(got or {})}


@router.get("/{name}/{symbol}")
def one(name: str, symbol: str, request: Request):
    """One stock's reading, eligible or not, with the last six months of bars and averages for a small chart."""
    db = get_db()
    try:
        return stock(db, name, symbol, request.query_params)
    finally:
        db.close()


def _around(db, name: str, back: dict) -> dict:
    """What a failed breakout is set beside: the Nifty 50 on the day it fell back, and how often past ones did the same."""
    from app.technical.setups import history
    got = db.execute(text("select bar_date, close from index_bars_daily where index_name = 'Nifty 50' and bar_date <= :d order by bar_date desc limit 2"), {"d": back["date"]}).all()
    known = len(got) == 2 and str(got[0].bar_date) == back["date"] and got[1].close
    past = next(iter((((history.saved(name) or {}).get("groups") or {}).get("all") or {}).values()), {})
    return {"nifty_pct": round((float(got[0].close) / float(got[1].close) - 1) * 100, 2) if known else None, "past_fell_back_pct": past.get("fell_back_pct")}


def stock(db, name: str, symbol: str, limits: Mapping) -> dict:
    """One stock as the page gets it."""
    import pandas as pd

    from app.prices import breaks

    make, rules = _setup(name)
    settings = _settings(make, limits)
    st = db.execute(text("select id, symbol, company_name from stocks where exchange = 'NSE' and symbol = :s"), {"s": symbol.upper()}).first()
    if st is None:
        raise HTTPException(status_code=404, detail=f"Unknown symbol {symbol.upper()}")
    rows = db.execute(text("select bar_date, open, high, low, close, volume from price_bars_daily where stock_id = :s and bar_date >= current_date - :n "
                           "and source <> all(:live) order by bar_date"), {"s": st.id, "n": scan.WINDOW_DAYS + 30, "live": list(scan.LIVE)}).all()
    found = breaks.find(db, st.id)
    day = scan.last_day(db)
    b = found[-1] if found and rows and found[-1].day >= rows[0].bar_date else None
    rows = [r for r in rows if b is None or r.bar_date >= b.day]
    out = {"setup": name, "symbol": st.symbol, "name": st.company_name, "limits": asdict(settings), "disclaimer": DISCLAIMER, "break": b.as_dict() if b else None,
           "sessions": len(rows), "last_trade": rows[-1].bar_date.isoformat() if rows else None, "traded_last_day": bool(rows) and rows[-1].bar_date == day}
    beside = around.live(db, day, rules.NEEDS, st.id)(st.id) if rows else None
    x = scan.to_series(pd.DataFrame(rows, columns=["bar_date", "open", "high", "low", "close", "volume"]).astype({k: float for k in ("open", "high", "low", "close", "volume")}), beside) if rows else None
    reading = rules.read(x, settings) if x is not None and len(x) > rules.MIN_BARS else None
    back = (reading or {}).get("breakout") and reading["breakout"]["fell_back"]
    why = None
    if reading is None:
        why = b.text if b else f"Only {len(rows)} sessions of prices; {rules.MIN_BARS + 1} are needed." if rows else "No stored prices."
    clean = lambda a, i: None if a[i] != a[i] else round(float(a[i]), 2)  # noqa: E731 — NaN is the only value unequal to itself
    bars = [{"date": x.dates[i], "open": clean(x.o, i), "high": clean(x.h, i), "low": clean(x.l, i), "close": clean(x.c, i), "volume": int(x.v[i]),
             "ema10": clean(x.e10, i), "ema20": clean(x.e20, i), "ema21": clean(x.e21, i), "sma50": clean(x.s50, i), "sma100": clean(x.s100, i), "sma150": clean(x.s150, i), "sma200": clean(x.s200, i)} for i in range(max(0, len(x) - _CHART_SESSIONS), len(x))] if x is not None else []
    return {**out, "failure": _around(db, name, back) if back else None, "reading": reading, "told": told(rules, reading, out["limits"]) if reading and hasattr(rules, "tell") else None, "why_not": why, "bars": bars}
