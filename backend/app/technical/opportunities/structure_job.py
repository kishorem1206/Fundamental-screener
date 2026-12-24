"""Stores app/technical/opportunities/structure.py's reading for every active NSE stock in `daily_structure`.

Completed sessions only: the provisional live candle (sources in app.prices.store.LIVE) is left out of the stock and
the index series alike. Prices are split-adjusted (open/high/low scaled by adj_close / close). Benchmarks: the Nifty 50,
the Nifty 500 and the stock's official NSE sector index (app.prices.benchmarks.NSE_SECTOR_INDEX). Delivery % comes from
NSE's bhavcopy (nse_bhavcopy_daily). One stock's failure is logged and skipped.

    cd backend && .venv/bin/python -m app.technical.opportunities.structure_job
"""
from __future__ import annotations

import json
import time
from datetime import date, timedelta

import numpy as np
import pandas as pd
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.logger import logger
from app.technical.opportunities.structure import Daily, read
from app.prices.benchmarks import NSE_SECTOR_INDEX
from app.prices import breaks
from app.prices.store import LIVE

SESSIONS = 420


def _index_series(db: Session, names: set[str], since: date) -> dict[str, dict[str, float]]:
    rows = db.execute(text("select index_name, bar_date, close from index_bars_daily where index_name = any(:n) and bar_date >= :d "
                           "and (source_url is null or source_url <> all(:live))"), {"n": list(names), "d": since, "live": list(LIVE)}).all()
    out: dict[str, dict[str, float]] = {}
    for name, d, c in rows:
        out.setdefault(name, {})[d.isoformat()] = float(c)
    return out


def _delivery(db: Session, since: date) -> dict[str, dict]:
    df = pd.read_sql(text("select stock_id, bar_date, deliv_pct from nse_bhavcopy_daily where stock_id is not null and deliv_pct is not null and bar_date >= :d order by bar_date"),
                     db.bind, params={"d": since})
    out = {}
    for sid, g in df.groupby("stock_id"):
        p = g["deliv_pct"].astype(float).to_numpy()
        if len(p) < 20:
            continue
        recent, before = p[-10:].mean(), p[-50:-10].mean() if len(p) > 20 else np.nan
        out[sid] = {"deliv_pct": round(float(p[-1]), 1), "deliv_10": round(float(recent), 1), "deliv_prior_40": round(float(before), 1) if np.isfinite(before) else None,
                    "deliv_trend_pp": round(float(recent - before), 1) if np.isfinite(before) else None, "as_of": g["bar_date"].iloc[-1].isoformat()}
    return out


def run(db: Session, log=print) -> dict:
    t0 = time.time()
    since = date.today() - timedelta(days=int(SESSIONS * 1.6))
    stocks = {r.id: r.sector for r in db.execute(text("select id, sector from stocks where is_active and id like 'NSE:%'")).all()}
    sector_index = {s: NSE_SECTOR_INDEX[s][0] for s in set(stocks.values()) if s in NSE_SECTOR_INDEX and NSE_SECTOR_INDEX[s][0]}
    bench = _index_series(db, {"Nifty 50", "Nifty 500", *sector_index.values()}, since)
    deliv = _delivery(db, date.today() - timedelta(days=90))
    prices = pd.read_sql(text("select stock_id, bar_date, open, high, low, close, adj_close, volume from price_bars_daily "
                              "where bar_date >= :d and source <> all(:live) order by stock_id, bar_date"), db.bind, params={"d": since, "live": list(LIVE)})
    prices = breaks.clean_frame(db, prices)
    counts = {"stocks": 0, "stored": 0, "short": 0, "failed": 0}
    rows = []
    for sid, g in prices.groupby("stock_id"):
        if sid not in stocks:
            continue
        counts["stocks"] += 1
        try:
            g = g.tail(SESSIONS)
            c = g["close"].astype(float).to_numpy()
            adj = g["adj_close"].astype(float).fillna(g["close"].astype(float)).to_numpy()
            f = np.where(c > 0, adj / np.where(c > 0, c, 1), 1.0)
            d = Daily([x.isoformat() for x in g["bar_date"]], g["open"].astype(float).to_numpy() * f, g["high"].astype(float).to_numpy() * f,
                      g["low"].astype(float).to_numpy() * f, adj, g["volume"].astype(float).fillna(0).to_numpy())
            sec = sector_index.get(stocks[sid] or "")
            b = {"n50": bench.get("Nifty 50", {}), "n500": bench.get("Nifty 500", {})}
            if sec and sec in bench:
                b["sector"] = bench[sec]
            m = read(d, b)
            if m is None:
                counts["short"] += 1
                continue
            m["sector_index"] = sec
            m["delivery"] = deliv.get(sid)
            rows.append({"s": sid, "d": date.fromisoformat(m["as_of"]), "m": json.dumps(m, default=str)})
        except Exception as exc:  # noqa: BLE001 — one stock never stops the job
            counts["failed"] += 1
            logger.warning("daily structure: stock failed", stock_id=sid, error=str(exc))
    if rows:
        db.execute(text("insert into daily_structure (stock_id, as_of, metrics, computed_at) values (:s, :d, cast(:m as json), now()) "
                        "on conflict (stock_id) do update set as_of = excluded.as_of, metrics = excluded.metrics, computed_at = now()"), rows)
        db.commit()
    counts["stored"] = len(rows)
    counts["seconds"] = round(time.time() - t0)
    log(f"daily structure: {counts}")
    return counts


def main() -> None:
    from app.infrastructure.database.client import get_db

    db = get_db()
    try:
        run(db)
    finally:
        db.close()


if __name__ == "__main__":
    main()
