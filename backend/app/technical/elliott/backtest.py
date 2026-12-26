"""Historical exploratory templates only (not a strict accuracy measure). How past Elliott readings went (E6). Every stock is replayed: daily candles every 5 bars, weekly candles every bar,
each reading made by the same engine on the candles up to that point only (the engine's causality test guarantees a
later candle never changes it), with the previous reading's count carried forward as the scan does. A setup is
recorded the first time it is seen, per count (setup, anchor, direction); only then does the code look forward.

Recorded, and what counts as each outcome within the horizon (60 daily or 13 weekly bars), wicks included; a candle
that reaches both levels counts as failed:
  W2   wave 2 testing its zone      held: price passes the end of wave 1      failed: the count's invalidation
  W4   wave 4 testing its zone      held: price passes the end of wave 3      failed: the count's invalidation
  W3   wave 3 early (before its     held: 161.8% of wave 1 from the end of    failed: the count's invalidation
       zone, not yet near it)             wave 2
  C    wave C at its zone           held: a 38.2% retracement of B→C          failed: more than 1 ATR past the zone's far edge
"chance" is what a coin-flip walk would give over the same two distances (down / (up + down)), so a held rate can be
read against it. Runs over every stock with prices, not only today's Nifty 500, so stocks that left the index count;
delisted stocks are missing (survivorship). Successive readings of one stock overlap in time. Nothing here sets or
tunes any rule: the result is shown as "how past readings went".

    cd backend && .venv/bin/python -m app.technical.elliott.backtest
"""
from __future__ import annotations

import os
import sys
from concurrent.futures import ProcessPoolExecutor
from datetime import datetime, timezone

import numpy as np
from sqlalchemy import text

from app.infrastructure.database.client import get_db
from app.prices import breaks

HORIZON = {"1D": 60, "1W": 13}
STEP = {"1D": 5, "1W": 1}
TFS = ("1D", "1W")
SETUPS = ("W2", "W4", "W3", "C")
C_TURN = 0.382              # C held: a 38.2% retracement of B→C
W3_REACH = 1.618            # W3 held: 161.8% of wave 1 from the end of wave 2


def _arrays(rows, tf: str):
    from app.technical.data.stored_bars import to_bars
    b = to_bars(rows, tf)
    f = lambda k: np.array([getattr(x, k) for x in b], dtype=float)
    return [x.date for x in b], f("open"), f("high"), f("low"), f("close"), f("volume")


def levels(setup: str, p: dict, close: float, atr: float) -> tuple[float, float, int] | None:
    """(reference, failure, side) for a recorded count: side +1 means the reference is above the close."""
    pts = [x["price"] for x in p["points"]]
    s = 1 if p["direction"] == "up" else -1
    inv = (p.get("invalidation") or {}).get("price")
    if setup == "W2" and len(pts) >= 2:
        ref, fail, side = pts[1], inv, s
    elif setup == "W4" and len(pts) >= 4:
        ref, fail, side = pts[3], inv, s
    elif setup == "W3" and len(pts) >= 3:
        ref, fail, side = pts[2] + W3_REACH * (pts[1] - pts[0]), inv, s
    elif setup == "C" and len(pts) >= 4 and p.get("zone") and "low" in p["zone"]:
        far = p["zone"]["high"] if s > 0 else p["zone"]["low"]
        ref, fail, side = pts[3] - s * C_TURN * abs(pts[3] - pts[2]), far + s * atr, -s
    else:
        return None
    if ref is None or fail is None or side * (ref - close) <= 0 or side * (close - fail) <= 0:
        return None                     # already past either level at the reading: nothing to judge
    return float(ref), float(fail), side


def outcome(h: np.ndarray, l: np.ndarray, e: int, ref: float, fail: float, side: int, horizon: int) -> tuple[str, int | None]:
    """The first of the two levels reached in the bars after `e` (both in one candle: failed)."""
    for j in range(e + 1, min(e + horizon, len(h) - 1) + 1):
        up, dn = h[j], l[j]
        hit_ref = up >= ref if side > 0 else dn <= ref
        hit_fail = dn <= fail if side > 0 else up >= fail
        if hit_fail:
            return "failed", j - e
        if hit_ref:
            return "held", j - e
    return "unresolved", None


def _key(setup: str, p: dict) -> str | None:
    """Which recorded setup a reading is, if any."""
    st, su = p.get("state"), p["setup"]
    if su in ("W2", "W4") and st == "TESTING":
        return su
    if su == "C" and st in ("TESTING", "NEAR_PROJECTION"):   # (a developing wave at its zone reads "near projection")
        return su
    if su == "W3" and st in ("FORMING", "APPROACHING") and ((p.get("distance") or {}).get("zone_pct") or 0) > 0:
        return "W3"
    return None


def replay(dates, o, h, l, c, v, tf: str) -> list[dict]:
    from app.technical.elliott import settings as S
    from app.technical.elliott.engine import analyse_arrays

    out, seen, prev = [], set(), None
    n = len(c)
    start = S.swing(tf).min_history
    for e in range(start - 1, n - 1, STEP[tf]):          # the last candle has nothing after it to judge
        r = analyse_arrays(dates[:e + 1], o[:e + 1], h[:e + 1], l[:e + 1], c[:e + 1], v[:e + 1], tf, prev=prev, exploratory=True)
        p = r.get("primary")
        if r.get("status") != "OK" or not p:
            prev = None
            continue
        prev = {"anchor": p["points"][0]["date"], "family": p["family"], "direction": p["direction"]}
        k = _key(p["setup"], p)
        if k is None:
            continue
        ident = (k, p["points"][0]["date"], p["direction"])
        if ident in seen:
            continue
        seen.add(ident)
        lv = levels(k, p, float(c[e]), float(r.get("atr") or 0))
        if lv is None:
            continue
        ref, fail, side = lv
        res, bars = outcome(h, l, e, ref, fail, side, HORIZON[tf])
        up, dn = abs(ref - c[e]), abs(c[e] - fail)
        out.append({"timeframe": tf, "setup": k, "direction": p["direction"], "date": str(dates[e])[:10], "zone_n": (p.get("zone") or {}).get("n") or 0,
                    "outcome": res, "bars": bars, "chance": float(dn / (up + dn)) if up + dn > 0 else None})
    return out


def _stock(job: tuple) -> list[dict]:
    sid, rows = job
    found = []
    for tf in TFS:
        try:
            arr = _arrays(rows, tf)
            found += [{**x, "stock_id": sid} for x in replay(*arr, tf)]
        except Exception:  # noqa: BLE001 — one stock never stops the run
            continue
    return found


def aggregate(rows: list[dict], in_500: set[str]) -> list[dict]:
    groups: dict[tuple, list[dict]] = {}
    for r in rows:
        zb = "zone:3+" if r["zone_n"] >= 3 else f"zone:{max(1, r['zone_n'])}"
        for g in ("all", zb, *(("nifty500",) if r["stock_id"] in in_500 else ())):
            groups.setdefault((r["timeframe"], r["setup"], r["direction"], g), []).append(r)
    out = []
    for (tf, setup, d, g), xs in sorted(groups.items()):
        held = sum(x["outcome"] == "held" for x in xs)
        failed = sum(x["outcome"] == "failed" for x in xs)
        resolved = [x for x in xs if x["outcome"] != "unresolved"]
        chance = [x["chance"] for x in resolved if x["chance"] is not None]
        out.append({"timeframe": tf, "setup": setup, "direction": d, "grp": g, "readings": len(xs), "held": held, "failed": failed,
                    "unresolved": len(xs) - held - failed, "held_pct": round(100 * held / len(resolved), 1) if resolved else None,
                    "chance_pct": round(100 * float(np.mean(chance)), 1) if chance else None,
                    "median_bars": float(np.median([x["bars"] for x in resolved])) if resolved else None,
                    "first_date": min(x["date"] for x in xs), "last_date": max(x["date"] for x in xs)})
    return out


def run(db, log=print, stocks: list[str] | None = None, workers: int | None = None) -> dict:
    if not db.execute(text("select to_regclass('elliott_baseline') is not null")).scalar():
        log("elliott backtest: table elliott_baseline missing (migration 0087 not applied); skipped")
        return {"skipped": True}
    ids = stocks or [r[0] for r in db.execute(text("select id from stocks where is_active and id like 'NSE:%'"))]
    jobs = []
    first = breaks.starts(db)
    for i in range(0, len(ids), 300):
        chunk: dict[str, list] = {}
        for sid, *bar in db.execute(text("select stock_id, bar_date, open, high, low, close, adj_close, volume from price_bars_daily "
                                         "where stock_id = any(:ids) and bar_date >= current_date - 2000 order by stock_id, bar_date"), {"ids": ids[i:i + 300]}):
            if sid in first and bar[0] < first[sid]:
                continue
            chunk.setdefault(sid, []).append(bar)
        jobs += [(sid, bars) for sid, bars in chunk.items() if len(bars) > 150]
    in_500 = {r[0] for r in db.execute(text("select stock_id from index_constituents where index_id = 'nifty-500' and effective_to is null"))}
    rows: list[dict] = []
    t0 = datetime.now(timezone.utc)
    with ProcessPoolExecutor(max_workers=workers or max(2, (os.cpu_count() or 4) - 2)) as pool:
        for k, found in enumerate(pool.map(_stock, jobs, chunksize=8), 1):
            rows += found
            if k % 500 == 0:
                log(f"  ...{k}/{len(jobs)} stocks, {len(rows)} readings")
    agg = aggregate(rows, in_500)
    db.execute(text("delete from elliott_baseline"))
    if agg:
        db.execute(text("insert into elliott_baseline (timeframe, setup, direction, grp, readings, held, failed, unresolved, held_pct, chance_pct, "
                        "median_bars, first_date, last_date) values (:timeframe, :setup, :direction, :grp, :readings, :held, :failed, :unresolved, "
                        ":held_pct, :chance_pct, :median_bars, :first_date, :last_date)"), agg)
    db.commit()
    return {"stocks": len(jobs), "readings": len(rows), "groups": len(agg), "seconds": round((datetime.now(timezone.utc) - t0).total_seconds())}


def main() -> None:
    db = get_db()
    try:
        syms = None
        if "--symbols" in sys.argv:
            syms = [f"NSE:{s.strip().upper()}" for s in sys.argv[sys.argv.index("--symbols") + 1].split(",")]
        print("ELLIOTT BACKTEST:", run(db, log=lambda m: print(m, flush=True), stocks=syms), flush=True)
    finally:
        db.close()


if __name__ == "__main__":
    main()
