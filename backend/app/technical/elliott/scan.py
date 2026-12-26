"""The Elliott Wave scan: every active NSE stock on 1M/1W/1D, the intraday universe (Nifty 500, flagged and opened
stocks) also on 4H/1H. One candle read per stock; timeframes are read from the highest down, each passing its levels
and larger direction to the next. Results go to elliott_scan (stock × timeframe) and elliott_summary (one per stock).
Research display only: no score, gate or decision reads these tables.

Before a stored count is replaced, the candles completed since it was stored are checked against its invalidation
using wicks. A breach is recorded in history, separately from a verified replacement.
Split-adjusted prices are checked before interpreting any breach.

`--live` recomputes only the timeframes whose last completed candle moved (bollinger.scan.last_completed_starts, own
state file), plus the timeframe above each (its lower-timeframe part depends on them); the rest are read as stored.

Run:  cd backend && .venv/bin/python -m app.technical.elliott.scan                    # everything
      cd backend && .venv/bin/python -m app.technical.elliott.scan --live             # from the live-price job
      cd backend && .venv/bin/python -m app.technical.elliott.scan --symbols SBIN,ITC # a few stocks
"""
from __future__ import annotations

import json
import sys
import time
from datetime import datetime
from pathlib import Path

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.logger import logger
from app.jobs import progress
from app.prices import breaks
from app.technical.bollinger import candles as cd
from app.technical.bollinger.sessions import IST
from app.technical.elliott import engine, mtf, strict
from app.technical.elliott.mtf import ORDER

DAYS = {"1D": 1500}                  # about six years of daily candles (1W and 1M keep the chart's windows)
INTRADAY = ("4H", "1H")
HISTORY = 10
FLUSH = 3000
_STATE = Path(__file__).resolve().parents[3] / "cache" / "elliott_strict_state.json"

_COLS = ("stock_id", "timeframe", "status", "setup", "pattern", "direction", "state", "implication", "context", "leg", "price",
         "atr", "zone_low", "zone_high", "zone_n", "projection", "invalidation", "invalidation_side", "structure_invalidation",
         "zone_pct", "zone_atr", "inval_pct", "inval_atr", "validity", "agreement", "total", "parts", "close_call", "alt_setup",
         "alt_direction", "invalidated", "history", "limited", "last_completed", "reading")
_JSON = {"parts", "invalidated", "history", "reading"}


# ── stored rows ──────────────────────────────────────────────────────────────────────────────────────────────────────
def _stored(db: Session, stocks: list[str] | None, tfs: set[str], with_levels: bool) -> dict[tuple[str, str], dict]:
    """What the next run needs of each stored row: the count's identity, invalidation and points, the change log, and
    (live runs) the columns and levels of the timeframes it does not recompute."""
    levels = "reading->'levels'" if with_levels else "null"
    q = (f"select stock_id, timeframe, status, setup, pattern, direction, state, total, implication, context, leg, "
         f"last_completed, invalidated, history, reading->'primary'->'invalidation' as inv, reading->'primary'->'points' as pts, "
         f"reading->'primary'->>'count_id' as count_id, reading->'primary'->>'family' as family, reading->'primary'->>'name' as name, {levels} as levels "
         f"from elliott_scan where timeframe = any(:tfs) and {strict.CURRENT}")
    args: dict = {"tfs": sorted(tfs)}
    if stocks is not None:
        q += " and stock_id = any(:s)"
        args["s"] = stocks
    return {(r.stock_id, r.timeframe): dict(r._mapping) for r in db.execute(text(q), args).all()}


def _indicators(db: Session, stocks: list[str] | None, tfs: set[str]) -> dict[tuple[str, str], dict]:
    """RSI and MACD direction per stock and timeframe from the MTF scan (read, never recomputed)."""
    q = ("select stock_id, timeframe, indicator, metrics->>'direction' as rsi, metrics->>'histogram_direction' as macd "
         "from mtf_scan where timeframe = any(:tfs)")
    args: dict = {"tfs": sorted(tfs)}
    if stocks is not None:
        q += " and stock_id = any(:s)"
        args["s"] = stocks
    out: dict[tuple[str, str], dict] = {}
    for r in db.execute(text(q), args).all():
        d = out.setdefault((r.stock_id, r.timeframe), {})
        d["rsi" if r.indicator == "RSI" else "macd"] = r.rsi if r.indicator == "RSI" else r.macd
    return out


# ── invalidation of the stored count ─────────────────────────────────────────────────────────────────────────────────
def _iso(x) -> str:
    return x.isoformat() if hasattr(x, "isoformat") else str(x)


def adjusted(points: list[dict], done: list) -> bool:
    """Do the stored count's points still sit on the candles' highs or lows? Not: a split or bonus re-adjusted the
    history since, so its levels are in old prices and are not checked against new candles."""
    by_date = {_iso(c.start): c for c in done}
    for p in points or []:
        c = by_date.get(p["date"])
        if c is None or not p.get("price"):
            continue
        if min(abs(p["price"] - c.high), abs(p["price"] - c.low)) / p["price"] > 0.01:
            return True
    return False


def broke(stored: dict | None, done: list) -> dict | None:
    """The stored primary count, if a candle completed after it was stored crossed its invalidation (or the W5 cap)."""
    if not stored or stored.get("status") != "OK" or not stored.get("inv"):
        return None
    after = [c for c in done if _iso(c.start) > (stored.get("last_completed") or "")]
    if not after or adjusted(stored.get("pts") or [], done):
        return None
    levels = [stored["inv"]] + ([stored["inv"]["cap"]] if stored["inv"].get("cap") else [])
    for c in after:
        for lv in levels:
            if (lv["side"] == "below" and c.low < lv["price"]) or (lv["side"] == "above" and c.high > lv["price"]):
                return {"setup": stored["setup"], "name": stored.get("name"), "pattern": stored.get("pattern"),
                        "direction": stored.get("direction"), "price": lv["price"], "side": lv["side"], "rule": lv["rule"],
                        "at": _iso(c.start), "anchor": (stored.get("pts") or [{}])[0].get("date")}
    return None


def _change(stored: dict | None, primary: dict | None, broken: dict | None, at: str | None) -> dict | None:
    """A log entry when the stored count broke, or the primary is no longer the stored count (a count running on,
    W2 → W3, is no change)."""
    if not stored or stored.get("status") != "OK" or not stored.get("pts"):
        return None
    old = (stored["pts"][0]["date"], stored.get("family"), stored.get("direction"))
    new = (primary["points"][0]["date"], primary["family"], primary["direction"]) if primary else None
    if stored.get("count_id") and primary:
        if stored["count_id"] == primary.get("count_id") and not broken:
            return None
    elif old == new and not broken:
        return None
    if broken:
        why = f"invalidated: {broken['rule']} ({broken['side']} {broken['price']:,.2f} on {broken['at'][:16]})"
    elif stored.get("setup") in ("W5_DONE", "ABC_DONE", "WXY_DONE", "TRI_DONE"):
        why = "the count had run its course; a new one starts"
    elif primary is None:
        why = "no count passes the rules now"
    else:
        why = "a count that fits clearly better (by more than 10 points) replaced it"
    return {"at": at, "breach": broken, "from": {"count_id": stored.get("count_id"), "setup": stored.get("setup"), "direction": stored.get("direction"), "anchor": old[0]},
            "to": None if primary is None else {"count_id": primary.get("count_id"), "setup": primary["setup"], "direction": primary["direction"], "anchor": new[0]},
            "why": why}


# ── one stock ────────────────────────────────────────────────────────────────────────────────────────────────────────
def _compact(r: dict) -> dict:
    """The stored reading: everything the detail page and chart need, without the constant disclaimer."""
    return {k: v for k, v in r.items() if k != "disclaimer"}


def _row(sid: str, tf: str, r: dict, stored: dict | None, done: list, rank: dict | None, agree: dict | None) -> dict:
    broken = broke(stored, done)
    primary = r.get("primary") if r.get("status") == "OK" else None
    history = list((stored or {}).get("history") or [])
    entry = _change(stored, primary, broken, r.get("as_of"))
    if entry:
        history = [entry, *history][:HISTORY]
    row = {k: None for k in _COLS}
    row.update(stock_id=sid, timeframe=tf, status=r["status"], limited=bool(r.get("limited")), last_completed=r.get("as_of"),
               price=r.get("price"), atr=r.get("atr"), leg=r.get("leg"), close_call=False,
               history=history or None, reading=_compact(r))
    if primary:
        z, inv, d = primary.get("zone") or {}, primary["invalidation"], primary["distance"]
        alt = (r.get("alternates") or [None])[0]
        row.update(setup=primary["setup"], pattern=primary["pattern"], direction=primary["direction"], state=primary["state"],
                   implication=primary["implication"], context=primary["context"], zone_low=z.get("low"), zone_high=z.get("high"),
                   zone_n=z.get("n"), projection=(primary.get("projection") or {}).get("price"), invalidation=inv["price"],
                   invalidation_side=inv["side"], structure_invalidation=(inv.get("hard") or {}).get("price"),
                   zone_pct=d.get("zone_pct"), zone_atr=d.get("zone_atr"), inval_pct=d.get("inval_pct"), inval_atr=d.get("inval_atr"),
                   validity=primary["validity"], close_call=bool(primary.get("close_call")),
                   alt_setup=alt["setup"] if alt else None, alt_direction=alt["direction"] if alt else None)
        if rank:
            row.update(total=rank["total"], agreement=(agree or {}).get("share"),
                       parts={**rank, "agreement": agree})
    return row


def analyse_stock(sid: str, frames: dict, compute: list[str], stored: dict[str, dict], ind: dict[str, dict]) -> list[dict]:
    """Rows for the timeframes in `compute` (highest first). Timeframes not computed lend their stored levels,
    direction and running leg."""
    readings: dict[str, dict] = {}
    levels, ctx = None, None
    for tf in ORDER:
        if tf in compute:
            series = frames.get(tf) or []
            if tf in INTRADAY and not series and tf not in stored:
                continue
            r = engine.analyse(series, tf, htf_levels=levels, htf_context=ctx)
            readings[tf] = r
            if r.get("status") == "OK":
                levels, ctx = r.get("levels"), r["primary"]["context"]
        else:
            st = stored.get(tf)
            if st and st.get("status") == "OK":
                levels, ctx = st.get("levels") or levels, st.get("context") or ctx
    contexts, legs = {}, {}
    for tf in ORDER:
        r = readings.get(tf)
        if r is not None:
            contexts[tf] = r["primary"]["context"] if r.get("status") == "OK" else None
            legs[tf] = r.get("leg")
        elif tf in stored:
            contexts[tf] = stored[tf].get("context") if stored[tf].get("status") == "OK" else None
            legs[tf] = stored[tf].get("leg")
    rows = []
    for tf, r in readings.items():
        rank = agree = None
        if r.get("status") == "OK":
            imp = r["primary"]["implication"]
            agree = mtf.agreement(tf, imp, contexts)
            got = ind.get(tf) or {}
            rank = mtf.rank(r, agree["share"], mtf.lower_turn(tf, imp, legs), got.get("rsi"), got.get("macd"))
        done = [c for c in frames.get(tf) or [] if c.complete]
        rows.append(_row(sid, tf, r, stored.get(tf), done, rank, agree))
    return rows


def summary(sid: str, rows: dict[str, dict]) -> dict:
    """One line per stock: its best-ranked timeframe and every timeframe's setup, direction, state and total."""
    ok = {tf: x for tf, x in rows.items() if x.get("status") == "OK" and x.get("total") is not None}
    best = max(ok, key=lambda tf: (ok[tf]["total"], -ORDER.index(tf))) if ok else None
    b = ok.get(best) or {}
    return {"stock_id": sid, "best_tf": best, "setup": b.get("setup"), "direction": b.get("direction"), "state": b.get("state"),
            "total": b.get("total"),
            "timeframes": json.dumps({tf: [x.get("setup"), x.get("direction"), x.get("state"), x.get("total")]
                                      for tf, x in rows.items()}),
            "intraday": any(tf in rows for tf in INTRADAY),
            "limited": (rows.get("1D") or {}).get("status", "INSUFFICIENT_DATA") == "INSUFFICIENT_DATA"}


# ── writing ──────────────────────────────────────────────────────────────────────────────────────────────────────────
def _flush(db: Session, rows: list[dict], sums: list[dict]) -> None:
    if rows:
        vals = ", ".join(f"cast(:{c} as json)" if c in _JSON else f":{c}" for c in _COLS)
        upd = ", ".join(f"{c} = excluded.{c}" for c in _COLS if c not in ("stock_id", "timeframe"))
        db.execute(text(f"insert into elliott_scan ({', '.join(_COLS)}, computed_at) values ({vals}, now()) "
                        f"on conflict (stock_id, timeframe) do update set {upd}, computed_at = now()"),
                   [{k: (json.dumps(v, default=str) if k in _JSON and v is not None else v) for k, v in x.items()} for x in rows])
    if sums:
        db.execute(text("insert into elliott_summary (stock_id, best_tf, setup, direction, state, total, timeframes, intraday, limited, computed_at) "
                        "values (:stock_id, :best_tf, :setup, :direction, :state, :total, cast(:timeframes as json), :intraday, :limited, now()) "
                        "on conflict (stock_id) do update set best_tf = excluded.best_tf, setup = excluded.setup, direction = excluded.direction, "
                        "state = excluded.state, total = excluded.total, timeframes = excluded.timeframes, intraday = excluded.intraday, "
                        "limited = excluded.limited, computed_at = now()"), sums)
    db.commit()


def _compute_set(due: set[str]) -> list[str]:
    """The due timeframes and the one above each (its lower-timeframe turn reads them)."""
    out = set(due)
    for tf in due:
        i = ORDER.index(tf)
        if i:
            out.add(ORDER[i - 1])
    return [tf for tf in ORDER if tf in out]


def scan(db: Session, due: set[str] | None = None, stocks: list[str] | None = None, now: datetime | None = None, log=print) -> dict:
    """`due`: only these timeframes moved (live); None: everything. `stocks`: only these ids (tests, --symbols)."""
    from app.technical.bollinger.universe import intraday_universe

    now = now or datetime.now(IST)
    t0 = time.time()
    compute = list(ORDER) if due is None else _compute_set(due)
    live = due is not None
    ids = stocks if stocks is not None else [r[0] for r in db.execute(text(
        "select id from stocks where is_active and id like 'NSE:%' order by id")).all()]
    universe = set(intraday_universe(db))
    daily_tfs = [tf for tf in compute if tf not in INTRADAY]
    intra_tfs = [tf for tf in compute if tf in INTRADAY]
    stored_all = _stored(db, stocks, set(ORDER), with_levels=live)
    # Retain prior audit logs across upgrades without lending any legacy
    # points, levels or rank to the new profile.
    legacy = "select stock_id, timeframe, history from elliott_scan where history is not null and (reading->>'profile') is distinct from :version"
    if stocks is not None:
        legacy += " and stock_id = any(:stocks)"
    old_history = {(x.stock_id, x.timeframe): x.history for x in
                   db.execute(text(legacy), {"version": strict.VERSION, "stocks": stocks})}
    ind_all = _indicators(db, stocks, set(compute))
    counts = {"stocks": 0, "intraday_stocks": 0, "failed": 0, "rows": 0}
    rows: list[dict] = []
    sums: list[dict] = []
    breaks.latest(db)                    # read once here; candles.all_timeframes asks for each stock
    for sid in progress.each(ids):
        with_intraday = bool(intra_tfs) and sid in universe
        tfs = daily_tfs + (intra_tfs if with_intraday else [])
        if not tfs:
            continue
        try:
            frames = cd.all_timeframes(db, sid, now, with_intraday=with_intraday, tfs=set(tfs), lean=True, days=DAYS)
            stored = {tf: stored_all[(sid, tf)] for tf in ORDER if (sid, tf) in stored_all}
            got = analyse_stock(sid, frames, tfs, stored, {tf: ind_all.get((sid, tf), {}) for tf in tfs})
            for row in got:
                if (sid, row["timeframe"]) in old_history:
                    row["history"] = old_history[sid, row["timeframe"]]
            every = {tf: {"status": x["status"], "setup": x["setup"], "direction": x["direction"], "state": x["state"],
                          "total": x["total"]} for tf, x in stored.items()}
            every.update({x["timeframe"]: x for x in got})
            if not with_intraday and not live:
                every = {tf: x for tf, x in every.items() if tf not in INTRADAY}
            sums.append(summary(sid, every))
            rows += got
            counts["stocks"] += 1
            counts["intraday_stocks"] += with_intraday
        except Exception as exc:  # noqa: BLE001 — one stock never stops the scan
            db.rollback()
            # Fail closed. Do not leave yesterday's eligibility in the active list.
            failure = {"profile": strict.VERSION, "status": "INSUFFICIENT_DATA", "limited": True,
                       "reason": "Could not refresh the scan"}
            for tf in tfs:
                previous = stored_all.get((sid, tf))
                if previous:
                    rows.append(_row(sid, tf, {**failure, "tf": tf}, previous, [], None, None))
            kept = {tf: stored_all[sid, tf] for tf in ORDER if tf not in tfs and (sid, tf) in stored_all}
            sums.append(summary(sid, kept))
            counts["failed"] += 1
            logger.warning("elliott scan: stock failed", stock_id=sid, error=str(exc))
        if len(rows) >= FLUSH:
            _flush(db, rows, sums)
            counts["rows"] += len(rows)
            rows, sums = [], []
    _flush(db, rows, sums)
    counts["rows"] += len(rows)
    if not live and stocks is None:      # stocks that left the intraday universe or the market
        db.execute(text("delete from elliott_scan where (timeframe = any(:i) and not (stock_id = any(:u))) "
                        "or stock_id in (select id from stocks where not is_active)"), {"i": list(INTRADAY), "u": sorted(universe)})
        db.execute(text("delete from elliott_summary where stock_id in (select id from stocks where not is_active)"))
        db.commit()
    counts["seconds"] = round(time.time() - t0, 1)
    counts["timeframes"] = compute
    log(f"elliott scan: {counts}")
    return counts


def main() -> None:
    from app.infrastructure.database.client import get_db
    from app.technical.bollinger import scan as bb

    args = sys.argv[1:]
    db = get_db()
    try:
        if db.execute(text("select to_regclass('elliott_scan')")).scalar() is None:
            print("elliott scan: table elliott_scan missing (migration 0086 not applied here); nothing scanned")
            return
        if "--symbols" in args:
            syms = args[args.index("--symbols") + 1].split(",")
            scan(db, stocks=[s if s.startswith("NSE:") else f"NSE:{s.strip().upper()}" for s in syms])
            return
        current = bb.last_completed_starts(db)
        if "--live" in args:
            try:
                seen = json.loads(_STATE.read_text())
            except (OSError, ValueError):
                seen = {}
            due = {tf for tf in ORDER if current.get(tf) and seen.get(tf) != current.get(tf)}
            if not due:
                return
            scan(db, due=due)
        else:
            scan(db)
        _STATE.parent.mkdir(exist_ok=True)
        _STATE.write_text(json.dumps({tf: current.get(tf) for tf in ORDER}))
    finally:
        db.close()


if __name__ == "__main__":
    main()
