"""Read-only look at one stock's counts, and a timing projection for the full scan. Writes nothing.

  cd backend && uv run python -m app.technical.elliott.inspect PETRONET --tf 1W
  cd backend && uv run python -m app.technical.elliott.inspect PETRONET                 (all five timeframes)
  cd backend && uv run python -m app.technical.elliott.inspect --time 200               (200 random stocks, 1M/1W/1D)
  add --as-of 2026-12-10 to count only candles up to that date; --json for the raw reading

Timeframes are read from the highest down (1M → 1W → 1D → 4H → 1H) and each passes its levels and its larger
direction to the next, as the scan does.
"""
from __future__ import annotations

import argparse
import json
import random
import sys
import time
from datetime import date, datetime, time as dtime, timedelta

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.technical.elliott import engine

ORDER = ("1M", "1W", "1D", "4H", "1H")
DAYS = {"1D": 1500}
INTRADAY = {"4H", "1H"}


def frames_as_of(db: Session, stock_id: str, want: list[str], as_of: date, with_intraday: bool) -> dict:
    """Candles as they stood at the end of `as_of`: later daily rows are dropped before weeks and months are built,
    later intraday candles are dropped. For pinned reference counts that must not move as new prices arrive."""
    from app.technical.bollinger import candles as cd
    from app.technical.bollinger.sessions import IST
    rows = [r for r in cd.daily_rows(db, stock_id, as_of - timedelta(days=365 * 16)) if r.bar_date <= as_of]
    out = {tf: cd.daily(db, stock_id, tf, as_of, rows, DAYS.get(tf)) for tf in want if tf in ("1M", "1W", "1D")}
    intra = [tf for tf in want if tf in INTRADAY]
    if with_intraday and intra:
        end = datetime.combine(as_of, dtime(23, 59), IST)
        got = cd.intraday_all(db, stock_id, end, set(intra), lean=False)
        out.update({tf: [c for c in got.get(tf, []) if c.start.date() <= as_of] for tf in intra})
    return out


def read_stock(db: Session, stock_id: str, tfs=ORDER, now: datetime | None = None, with_intraday: bool = True,
               as_of: date | None = None, *, exploratory=False) -> dict[str, dict]:
    """Readings for the asked timeframes, highest first, each fed the next higher reading's levels and direction."""
    from app.technical.bollinger import candles as cd
    from app.technical.bollinger.sessions import IST
    now = now or datetime.now(IST)
    want = [tf for tf in ORDER if tf in tfs]
    if as_of:
        frames = frames_as_of(db, stock_id, want, as_of, with_intraday)
    else:
        frames = cd.all_timeframes(db, stock_id, now, with_intraday=with_intraday and bool(INTRADAY & set(want)),
                                   tfs=set(want), lean=True, days=DAYS)
    out: dict[str, dict] = {}
    htf = None
    for tf in want:
        series = frames.get(tf) or []
        if tf in INTRADAY and not series:
            continue
        r = engine.analyse(series, tf, exploratory=exploratory, htf_levels=(htf or {}).get("levels"),
                           htf_context=((htf or {}).get("primary") or {}).get("context"))
        out[tf] = r
        if r.get("status") == "OK":
            htf = r
    return out


def _line(r: dict) -> str:
    if r.get("status") != "OK":
        return f"  {r['tf']:>3}  {r.get('status')}: {r.get('reason', '')}"
    p = r["primary"]
    z = p["zone"] or {}
    d = p["distance"]
    pts = " ".join(f"{x['label']}:{x['price']:,.2f}{'' if x['confirmed'] else '?'}" for x in p["points"])
    s = [f"  {r['tf']:>3}  {p['name']} · {p['pattern_name']} {p['direction']} · {p['degree']} · fit {p['validity']:.0f}"
         + (" · close call" if p.get("close_call") else ""),
         f"       points  {pts}  (as of {r['as_of'][:16]}, close {r['price']:,.2f})",
         f"       zone    {z.get('low', 0):,.2f}–{z.get('high', 0):,.2f} · {z.get('n', 0)} independent "
         f"relationship{'s' if z.get('n') != 1 else ''}{' (single)' if z.get('single') else ''} · {p['state']} "
         f"({d['zone_pct']}% / {d['zone_atr']} ATR away)",
         f"       fails   {p['invalidation']['side']} {p['invalidation']['price']:,.2f} ({p['invalidation']['rule']}); "
         f"room {d['inval_pct']}% / {d['inval_atr']} ATR",
         "       why     " + " | ".join(p["why"])]
    for a in r["alternates"]:
        s.append(f"       alt     {a['name']} · {a['pattern_name']} {a['direction']} · fit {a['validity']:.0f} · {a['state']}")
    for x in r["rejected"]:
        s.append(f"       no      {x['name']} {x['direction']}: " + "; ".join(b["rule"] for b in x["broken"]))
    return "\n".join(s)


def _resolve(db: Session, symbol: str) -> str:
    sid = symbol if symbol.startswith("NSE:") else f"NSE:{symbol.upper()}"
    if not db.execute(text("select 1 from stocks where id = :s"), {"s": sid}).first():
        sys.exit(f"unknown stock {sid}")
    return sid


def _timing(db: Session, n: int, now: datetime) -> None:
    from app.technical.bollinger.universe import intraday_universe
    ids = [r[0] for r in db.execute(text("select id from stocks where is_active and id like 'NSE:%'")).all()]
    universe = set(intraday_universe(db))
    random.seed(7)
    pick = random.sample(ids, min(n, len(ids)))
    t0 = time.time()
    statuses: dict[str, int] = {}
    for sid in pick:
        for tf, r in read_stock(db, sid, now=now, with_intraday=sid in universe).items():
            k = f"{tf} {r.get('status')}" + (f" {r['primary']['setup']}" if r.get("status") == "OK" else "")
            statuses[k] = statuses.get(k, 0) + 1
    took = time.time() - t0
    print(f"{len(pick)} stocks in {took:.1f} s ({took / len(pick) * 1000:.0f} ms a stock); "
          f"{len(ids)} active stocks would take about {took / len(pick) * len(ids):.0f} s in one process")
    for k in sorted(statuses):
        print(f"  {k}: {statuses[k]}")


def main() -> None:
    from app.infrastructure.database.client import get_db
    from app.technical.bollinger.sessions import IST
    ap = argparse.ArgumentParser()
    ap.add_argument("symbol", nargs="?")
    ap.add_argument("--tf", action="append")
    ap.add_argument("--as-of")
    ap.add_argument("--time", type=int)
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()
    as_of = date.fromisoformat(args.as_of) if args.as_of else None
    now = datetime.now(IST)
    db = get_db()
    try:
        if args.time:
            _timing(db, args.time, now)
            return
        if not args.symbol:
            sys.exit("give a symbol or --time N")
        sid = _resolve(db, args.symbol)
        res = read_stock(db, sid, tuple(args.tf or ORDER), now, as_of=as_of)
        if args.json:
            print(json.dumps(res, indent=1, default=str))
            return
        print(f"{sid}  (one reading of the swings, not a fact; zones are reference levels, not targets or stops)")
        for tf in ORDER:
            if tf in res:
                print(_line(res[tf]))
    finally:
        db.close()


if __name__ == "__main__":
    main()
