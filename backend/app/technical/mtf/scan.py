"""The RSI and MACD scan: every stock on 1M/1W/1D, the Bollinger intraday universe (Nifty 500, flagged and opened
stocks) on the seven intraday timeframes. One read of each stock's candles serves both indicators. Results go to
mtf_scan (one row per indicator, stock and timeframe) and mtf_confluence (the score and readiness per indicator).

Incremental like the Bollinger scan: readings change only when a candle completes, so `--live` recomputes only the
timeframes whose last completed candle moved since the last scan (bollinger.scan.due_timeframes, own state file) and
scores each stock with its other timeframes as stored. A stock that fails is logged and skipped.

Run:  cd backend && .venv/bin/python -m app.technical.mtf.scan          # everything
      cd backend && .venv/bin/python -m app.technical.mtf.scan --live   # from the live-price job
"""
from __future__ import annotations

import json
import sys
import time
from datetime import datetime
from pathlib import Path

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.jobs import progress
from app.prices import breaks
from app.technical.bollinger import candles as cd
from app.technical.bollinger.sessions import INTRADAY, IST
from app.logger import logger
from app.technical.mtf import confluence, macd, rsi

INDICATORS = {"RSI": rsi, "MACD": macd}
_STATE = Path(__file__).resolve().parents[3] / "cache" / "mtf_scan_state.json"


def _stored(db: Session) -> dict[tuple[str, str], dict[str, dict]]:
    out: dict[tuple[str, str], dict[str, dict]] = {}
    for ind, sid, tf, m in db.execute(text("select indicator, stock_id, timeframe, metrics from mtf_scan")).all():
        out.setdefault((ind, sid), {})[tf] = m
    return out


def _flush(db: Session, rows: list[dict], scores: list[dict]) -> None:
    if rows:
        db.execute(text(
            "insert into mtf_scan (indicator, stock_id, timeframe, signal, direction, detail, last_completed, metrics, reasons, computed_at) "
            "values (:i, :s, :tf, :sig, :dir, :det, :lc, cast(:m as json), cast(:r as json), now()) "
            "on conflict (indicator, stock_id, timeframe) do update set signal = excluded.signal, direction = excluded.direction, "
            "detail = excluded.detail, last_completed = excluded.last_completed, metrics = excluded.metrics, reasons = excluded.reasons, computed_at = now()"), rows)
    if scores:
        db.execute(text(
            "insert into mtf_confluence (indicator, stock_id, score, status, stage, intraday, detail, computed_at) "
            "values (:i, :s, :sc, :st, :sg, :in, cast(:d as json), now()) on conflict (indicator, stock_id) do update set "
            "score = excluded.score, status = excluded.status, stage = excluded.stage, intraday = excluded.intraday, detail = excluded.detail, computed_at = now()"),
            scores)
    db.commit()


def scan(db: Session, tfs: set[str] | None = None, log=print) -> dict:
    from app.technical.bollinger.universe import intraday_universe

    now = datetime.now(IST)
    t0 = time.time()
    daily = tfs is None or bool(tfs & {"1M", "1W", "1D"})
    intraday = tfs is None or bool(tfs & set(INTRADAY))
    stocks = [r[0] for r in db.execute(text("select id from stocks where is_active and id like 'NSE:%' order by id")).all()]
    universe = set(intraday_universe(db))
    stored = _stored(db) if tfs is not None else {}
    counts = {"stocks": 0, "intraday_stocks": 0, "failed": 0, "rows": 0}
    rows: list[dict] = []
    scores: list[dict] = []
    breaks.latest(db)                    # read once here; candles.all_timeframes asks for each stock
    for sid in progress.each(stocks):
        with_intraday = intraday and sid in universe
        if not daily and not with_intraday:
            continue
        try:
            frames = cd.all_timeframes(db, sid, now, with_intraday=with_intraday, tfs=tfs, lean=True)
            for name, ind in INDICATORS.items():
                cells = dict(stored.get((name, sid), {}))
                for tf, series in frames.items():
                    if (tf in INTRADAY and not with_intraday) or (tf not in INTRADAY and not daily):
                        continue
                    m = ind.analyse(series)
                    cells[tf] = m
                    sig = m["signal"]
                    rows.append({"i": name, "s": sid, "tf": tf, "sig": sig["class"], "dir": sig["direction"], "det": sig["detail"],
                                 "lc": m.get("last_completed"), "m": json.dumps(m, default=str), "r": json.dumps(sig["reasons"])})
                c = confluence.score(ind, cells)
                scores.append({"i": name, "s": sid, "sc": c["score"], "st": c["status"], "sg": c["stage"], "in": c["intraday"],
                               "d": json.dumps({k: c[k] for k in ("parts", "penalties", "coverage", "reasons", "status_label", "status_reasons", "limited_history")})})
            counts["stocks"] += 1
            counts["intraday_stocks"] += with_intraday
        except Exception as exc:  # noqa: BLE001 — one stock never stops the scan
            db.rollback()
            counts["failed"] += 1
            logger.warning("mtf scan: stock failed", stock_id=sid, error=str(exc))
        if len(rows) >= 3000:
            _flush(db, rows, scores)
            counts["rows"] += len(rows)
            rows, scores = [], []
    _flush(db, rows, scores)
    counts["rows"] += len(rows)
    counts["seconds"] = round(time.time() - t0)
    counts["timeframes"] = sorted(tfs) if tfs is not None else "all"
    log(f"mtf scan: {counts}")
    return counts


def main() -> None:
    from app.technical.bollinger import scan as bb
    from app.infrastructure.database.client import get_db

    db = get_db()
    try:
        current = bb.last_completed_starts(db)
        if "--live" in sys.argv[1:]:
            try:
                seen = json.loads(_STATE.read_text())
            except (OSError, ValueError):
                seen = {}
            due = {tf for tf, v in current.items() if seen.get(tf) != v}
            if not due:
                return
            scan(db, tfs=due)
        else:
            scan(db)
        _STATE.parent.mkdir(exist_ok=True)
        _STATE.write_text(json.dumps(current))
    finally:
        db.close()


if __name__ == "__main__":
    main()
