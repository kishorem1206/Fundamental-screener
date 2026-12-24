"""The daily scan: every stock read by every setup at the last completed close, stored in `setup_scan`.

    cd backend && .venv/bin/python -m app.technical.setups.scan [--live]

`--live`: does nothing when the last completed day is already stored (the backend asks every few minutes).
A stock whose prices have an unexplained break (app/prices/breaks.py) is read from that day on; until it has enough
sessions again it is stored as LEFT_OUT with the reason. A stock that did not trade on the last day is not listed.
"""
from __future__ import annotations

import json
import sys
import time
from datetime import date, timedelta

import pandas as pd
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.logger import logger
from app.prices import breaks
from app.prices.store import LIVE
from app.technical.opportunities.structure import Daily
from app.technical.setups import qullamaggie
from app.technical.setups.common import MIN_BARS, Series
from app.technical.setups.settings import Qullamaggie

LEFT_OUT = "LEFT_OUT"
WINDOW_DAYS = 420              # the 200-day average and its value 20 sessions ago, with room for holidays
SETUPS = {"qullamaggie": (Qullamaggie, qullamaggie.read)}         # name: (its settings, its reader)


def to_series(g: pd.DataFrame) -> Series:
    """One stock's rows as bars. Stored prices and volumes are both split-adjusted already (app/prices/nse_stocks.py)."""
    a = {k: g[k].fillna(0).to_numpy(float) for k in ("open", "high", "low", "close", "volume")}
    return Series(Daily([str(d) for d in g["bar_date"]], *a.values()))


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
    make, read = SETUPS[setup]
    s = settings or make()
    day = last_day(db)
    counts = {"stocks": 0, "read": 0, "left_out": 0, "short": 0, "not_traded": 0, "failed": 0}
    if day is None:
        return {}, counts
    bars = load(db, day - timedelta(days=WINDOW_DAYS)) if bars is None else bars
    broken = {sid: b for sid, b in breaks.latest(db).items() if b.day > day - timedelta(days=WINDOW_DAYS)}
    out: dict[str, dict] = {}
    for sid, g in bars.items():
        counts["stocks"] += 1
        if g["bar_date"].iloc[-1] != day:
            counts["not_traded"] += 1
            continue
        b = broken.get(sid)
        try:
            r = read(to_series(g), s) if len(g) > MIN_BARS else None
        except Exception as exc:  # noqa: BLE001 — one stock never stops the scan
            counts["failed"] += 1
            logger.warning("setups scan: stock failed", setup=setup, stock_id=sid, error=str(exc))
            continue
        if r is None and b is None:
            counts["short"] += 1                                    # listed too recently
        elif r is None:
            counts["left_out"] += 1
            out[sid] = {"as_of": str(day), "status": LEFT_OUT, "eligible": False, "close": round(float(g["close"].iloc[-1]), 2), "reason": b.text,
                        "break_day": b.day.isoformat(), "sessions_since": len(g), "sessions_needed": MIN_BARS + 1}
        else:
            counts["read"] += 1
            out[sid] = {**r, "break_day": b.day.isoformat() if b else None}
    return out, counts


def scan(db: Session, log=print) -> dict:
    """Reads and stores every setup; rows of stocks no longer read are removed. One transaction a setup."""
    t0, result = time.time(), {}
    day = last_day(db)
    bars = load(db, day - timedelta(days=WINDOW_DAYS)) if day else {}
    for setup in SETUPS:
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
