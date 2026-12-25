"""The daily scan: every stock read by every setup at the last completed close, stored in `setup_scan`.

    cd backend && .venv/bin/python -m app.technical.setups.scan [--live]

`--live`: does nothing when the last completed day is already stored (the backend asks every few minutes).
Every stock is considered (user, 25 Dec 2026). One that did not trade on the last day is read at its own last close, up to
QUIET_SESSIONS back. What cannot be read is stored as LEFT_OUT with the reason: too few sessions since it listed, no trade
for longer, or an unexplained price break (app/prices/breaks.py), after which a stock is read from that day on.
"""
from __future__ import annotations

import json
import sys
import time
from datetime import date, timedelta

import pandas as pd
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.jobs import progress
from app.logger import logger
from app.prices import breaks
from app.prices.store import LIVE
from app.technical.opportunities.structure import Daily
from app.technical.setups import around, blueprint, harris, kell, livermore, minervini, qullamaggie, zanger
from app.technical.setups.common import Series
from app.technical.setups.settings import Blueprint, Harris, Kell, Livermore, Minervini, Qullamaggie, Zanger

LEFT_OUT = "LEFT_OUT"
QUIET_SESSIONS = 5             # a last close older than this many market sessions is no longer today's price
WINDOW_DAYS = 420              # the 200-day average and its value 20 sessions ago, with room for holidays
SETUPS = {"qullamaggie": (Qullamaggie, qullamaggie), "minervini": (Minervini, minervini), "livermore": (Livermore, livermore),
          "zanger": (Zanger, zanger), "kell": (Kell, kell), "harris": (Harris, harris), "blueprint": (Blueprint, blueprint)}         # name: (its settings, its rules)


def to_series(g: pd.DataFrame, beside: dict | None = None) -> Series:
    """One stock's rows as bars, with what the method reads beside them (around.py). Stored prices and volumes are both split-adjusted already (app/prices/nse_stocks.py)."""
    a = {k: g[k].fillna(0).to_numpy(float) for k in ("open", "high", "low", "close", "volume")}
    dates = [str(d) for d in g["bar_date"]]
    return Series(Daily(dates, *a.values()), **{k: v if k == "results" else around.along(*v, dates) for k, v in (beside or {}).items()})


def load(db: Session, since: date | str) -> dict[str, pd.DataFrame]:
    """{stock_id: completed daily bars}, each from its last price break on."""
    q = ("select p.stock_id, p.bar_date, p.open, p.high, p.low, p.close, p.volume from price_bars_daily p "
         "join stocks s on s.id = p.stock_id where s.is_active and p.stock_id like 'NSE:%' and p.bar_date >= :d and p.source <> all(:live) "
         "order by p.stock_id, p.bar_date")
    df = pd.read_sql(text(q), db.connection(), params={"d": since, "live": list(LIVE)}, coerce_float=True)
    return {sid: g for sid, g in breaks.clean_frame(db, df).groupby("stock_id")}


def last_day(db: Session) -> date | None:
    return db.execute(text("select max(bar_date) from price_bars_daily where stock_id like 'NSE:%' and source <> all(:live)"), {"live": list(LIVE)}).scalar()


def readings(db: Session, setup: str, settings=None, bars: dict[str, pd.DataFrame] | None = None) -> tuple[dict[str, dict], dict]:
    """{stock_id: reading} at the last completed close, and the counts of what is not in it."""
    make, rules = SETUPS[setup]
    s = settings or make()
    day = last_day(db)
    counts = {"stocks": 0, "read": 0, "break": 0, "new": 0, "quiet": 0, "failed": 0}
    if day is None:
        return {}, counts
    bars = load(db, day - timedelta(days=WINDOW_DAYS)) if bars is None else bars
    beside = around.live(db, day, rules.NEEDS)
    broken = {sid: b for sid, b in breaks.latest(db).items() if b.day > day - timedelta(days=WINDOW_DAYS)}
    sessions = sorted({d for g in bars.values() for d in g["bar_date"].iloc[-QUIET_SESSIONS - 1:]})
    oldest = sessions[-min(QUIET_SESSIONS, len(sessions))] if sessions else day
    out: dict[str, dict] = {}
    for sid, g in bars.items():
        counts["stocks"] += 1
        b, last = broken.get(sid), g["bar_date"].iloc[-1]

        def left(why: str, reason: str, **more) -> dict:
            counts[why] += 1
            return {"as_of": str(day), "status": LEFT_OUT, "eligible": False, "close": round(float(g["close"].iloc[-1]), 2), "why": why, "reason": reason, "last_trade": str(last), "sessions_since": len(g), **more}

        if last < oldest:
            out[sid] = left("quiet", f"Last traded on {last.day} {last:%b %Y}.")
            continue
        try:
            r = rules.read(to_series(g, beside(sid)), s) if len(g) > rules.MIN_BARS else None
        except Exception as exc:  # noqa: BLE001 — one stock never stops the scan
            counts["failed"] += 1
            logger.warning("setups scan: stock failed", setup=setup, stock_id=sid, error=str(exc))
            continue
        if r is None:
            out[sid] = left("break", b.text, break_day=b.day.isoformat(), sessions_needed=rules.MIN_BARS + 1) if b else left("new", f"Only {len(g)} sessions of prices; {rules.MIN_BARS + 1} are needed.", sessions_needed=rules.MIN_BARS + 1)
        else:
            counts["read"] += 1
            out[sid] = {**r, "break_day": b.day.isoformat() if b else None}
    return out, counts


def scan(db: Session, log=print) -> dict:
    """Reads and stores every setup; rows of stocks no longer read are removed. One transaction a setup."""
    t0, result = time.time(), {}
    day = last_day(db)
    bars = load(db, day - timedelta(days=WINDOW_DAYS)) if day else {}
    if day:
        around.live(db, day, frozenset({"rs", "group"}), refresh=True)      # prices may have been corrected since they were last kept
    for setup in progress.each(SETUPS, "methods"):
        got, counts = readings(db, setup, bars=bars)
        if not got:                                                 # nothing readable: keep what is stored
            result[setup] = counts
            continue
        db.execute(text("delete from setup_scan where setup = :k"), {"k": setup})
        db.execute(text("insert into setup_scan (setup, stock_id, as_of, status, eligible, metrics, computed_at) "
                        "values (:k, :s, :d, :st, :e, cast(:m as json), now())"),
                   [{"k": setup, "s": sid, "d": r["as_of"], "st": r["status"], "e": r["eligible"], "m": json.dumps(r)} for sid, r in got.items()])
        db.commit()
        result[setup] = counts
    result["day"], result["seconds"] = str(day), round(time.time() - t0, 1)
    log(f"setups scan: {result}")
    return result


def stored_day(db: Session) -> date | None:
    """The day every setup has been stored for."""
    days = dict(db.execute(text("select setup, max(as_of) from setup_scan group by setup")).all())
    return min(days.values()) if all(k in days for k in SETUPS) else None


def main() -> None:
    from app.infrastructure.database.client import get_db

    db = get_db()
    try:
        if db.execute(text("select to_regclass('setup_scan')")).scalar() is None:
            print("setups scan: table setup_scan missing (migration 0091 not applied here); nothing scanned")
            return
        if "--live" in sys.argv and stored_day(db) == last_day(db):
            return
        scan(db)
    finally:
        db.close()


if __name__ == "__main__":
    main()
