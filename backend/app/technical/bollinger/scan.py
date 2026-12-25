"""The Bollinger scan: every stock on 1M/1W/1D, the intraday universe on the seven intraday timeframes, each
stock/timeframe classified (classify.py) and stored in bb_scan (one row each, replaced every scan).

After the daily part, stocks outside Nifty 500 with a bullish daily setup join the intraday watch list and get their
past intraday candles from Yahoo, so the next scan (and the NSE recorder) covers them: the user's "shortlist" rule.
A bullish daily setup (`shortlisted`) is an upper band ride, a middle band pullback, a breakout that is not
extended, or a bullish squeeze release, with a weekly that is not bearish; or a daily squeeze with a bullish weekly.
(Any constructive class on daily or weekly caught about half the market on 19 Nov 2026; this rule catches ~12%.)
A flag lasts 14 days after the stock last qualified; stocks the user opened stay on the list.

A stock that fails is logged and skipped; it never stops the scan.

Run:  cd backend && .venv/bin/python -m app.technical.bollinger.scan             # everything
      cd backend && .venv/bin/python -m app.technical.bollinger.scan --daily     # 1M/1W/1D only
      cd backend && .venv/bin/python -m app.technical.bollinger.scan --live      # from the live-price job: only the timeframes
                                                                     # that completed a candle since the last scan

Incremental (phase 6): every reading is on completed candles, so a timeframe changes only when one of its candles
completes. `due_timeframes` compares each timeframe's last completed candle (by the clock for intraday, the newest final
NSE daily bar for 1M/1W/1D) with the one scanned last (cache/bollinger_scan_state.json); the live scan recomputes only
those timeframes, reads only the history they need, and scores each stock with its other timeframes as stored.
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
from app.technical.bollinger.classify import classify
from app.technical.bollinger.confluence import score as confluence_score
from app.technical.bollinger.engine import metrics
from app.technical.bollinger.sessions import INTRADAY, IST
from app.logger import logger

FLAG_DAYS = 14
NEW_WATCH_PER_SCAN = 200           # Yahoo backfills per scan, so one scan cannot turn into thousands of downloads
_STAMP = Path(__file__).resolve().parents[3] / "cache" / "bollinger_scan.last"


def _row(stock_id: str, tf: str, m: dict) -> dict:
    c = classify(m)
    stored = {k: v for k, v in m.items() if k != "recent"}
    return {"s": stock_id, "tf": tf, "sig": c["class"], "dir": c["direction"], "det": c["detail"], "lc": m.get("last_completed"),
            "m": json.dumps({**stored, "volume_flag": c["volume"], "extended": c["extended"]}, default=str), "r": json.dumps(c["reasons"])}


def _store(db: Session, rows: list[dict]) -> None:
    if not rows:
        return
    db.execute(text(
        "insert into bb_scan (stock_id, timeframe, signal, direction, detail, last_completed, metrics, reasons, computed_at) "
        "values (:s, :tf, :sig, :dir, :det, :lc, cast(:m as json), cast(:r as json), now()) "
        "on conflict (stock_id, timeframe) do update set signal = excluded.signal, direction = excluded.direction, detail = excluded.detail, "
        "last_completed = excluded.last_completed, metrics = excluded.metrics, reasons = excluded.reasons, computed_at = now()"), rows)
    db.commit()


def _cells(rows: list[dict]) -> dict[str, dict]:
    return {x["tf"]: {"signal": x["sig"], "direction": x["dir"], "detail": x["det"], "metrics": json.loads(x["m"])} for x in rows}


def _store_confluence(db: Session, rows: list[dict]) -> None:
    if rows:
        db.execute(text(
            "insert into bb_confluence (stock_id, score, status, stage, intraday, detail, computed_at) "
            "values (:s, :sc, :st, :sg, :i, cast(:d as json), now()) on conflict (stock_id) do update set score = excluded.score, "
            "status = excluded.status, stage = excluded.stage, intraday = excluded.intraday, detail = excluded.detail, computed_at = now()"), rows)
        db.commit()


def scan(db: Session, daily: bool = True, intraday: bool = True, log=print, tfs: set[str] | None = None) -> dict:
    """`tfs`: only these timeframes (the live scan); daily/intraday follow from them."""
    if tfs is not None:
        daily, intraday = bool(tfs & {"1M", "1W", "1D"}), bool(tfs & set(INTRADAY))
    from app.technical.bollinger.universe import intraday_universe, nifty500

    now = datetime.now(IST)
    t0 = time.time()
    stocks = [r[0] for r in db.execute(text("select id from stocks where is_active and id like 'NSE:%' order by id")).all()]
    universe = set(intraday_universe(db))
    core = nifty500(db)   # the shortlist checks every stock outside Nifty 500, watched or not, so a flag is renewed
    counts = {"stocks": 0, "intraday_stocks": 0, "failed": 0, "rows": 0}
    flagged: list[str] = []
    batch: list[dict] = []
    scores: list[dict] = []
    partial_scan = tfs is not None or not (daily and intraday)
    stored = _stored_cells(db) if partial_scan else {}   # a partial scan scores with the other timeframes as stored
    breaks.latest(db)                    # read once here; candles.all_timeframes asks for each stock
    for sid in progress.each(stocks):
        with_intraday = intraday and sid in universe
        if not daily and not with_intraday:
            continue
        first = len(batch)
        try:
            frames = cd.all_timeframes(db, sid, now, with_intraday=with_intraday, tfs=tfs, lean=True)
            for tf, series in frames.items():
                if tf in INTRADAY and not with_intraday or tf not in INTRADAY and not daily:
                    continue
                batch.append(_row(sid, tf, metrics(series, tf in INTRADAY)))
            if daily and sid not in core:
                mine = {x["tf"]: x for x in batch[first:]}
                if shortlisted(mine.get("1D"), mine.get("1W") or _as_row(stored.get(sid, {}).get("1W"))):
                    flagged.append(sid)
            cells = {**stored.get(sid, {}), **_cells(batch[first:])}
            c = confluence_score(cells)
            scores.append({"s": sid, "sc": c["score"], "st": c["status"], "sg": c["stage"], "i": c["intraday"],
                           "d": json.dumps({k: c[k] for k in ("parts", "penalties", "coverage", "reasons", "status_label", "status_reasons", "limited_history")})})
            counts["stocks"] += 1
            counts["intraday_stocks"] += with_intraday
        except Exception as exc:  # noqa: BLE001 — one stock never stops the scan
            db.rollback()
            counts["failed"] += 1
            logger.warning("bollinger scan: stock failed", stock_id=sid, error=str(exc))
        if len(batch) >= 2000:
            _store(db, batch)
            _store_confluence(db, scores)
            counts["rows"] += len(batch)
            batch, scores = [], []
    _store(db, batch)
    _store_confluence(db, scores)
    counts["rows"] += len(batch)
    counts["seconds"] = round(time.time() - t0)
    counts["timeframes"] = sorted(tfs) if tfs is not None else "all"
    log(f"bollinger scan: {counts}")

    if daily:
        counts.update(_update_shortlist(db, flagged, log))
    _STAMP.parent.mkdir(exist_ok=True)
    _STAMP.write_text(now.isoformat())
    return counts


def _as_row(cell: dict | None) -> dict | None:
    return None if not cell else {"sig": cell["signal"], "dir": cell["direction"], "m": json.dumps(cell["metrics"])}


_STATE = Path(__file__).resolve().parents[3] / "cache" / "bollinger_scan_state.json"


def last_completed_starts(db: Session, now: datetime | None = None) -> dict[str, str]:
    """Each timeframe's last completed candle start as of `now`: intraday by NSE's session clock, 1M/1W/1D by the
    newest final (non-live) NSE daily bar."""
    from datetime import timedelta

    from app.technical.bollinger.sessions import MINUTES, bucket, session_bounds

    now = (now or datetime.now(IST)).astimezone(IST)
    out: dict[str, str] = {}
    day_final = db.execute(text("select max(bar_date) from price_bars_daily where source = 'NSE'")).scalar()
    for tf in ("1M", "1W", "1D"):
        out[tf] = str(day_final)
    for tf, m in MINUTES.items():
        t = now
        for _ in range(12):   # step back to the last moment inside a session (over nights and weekends)
            if t.weekday() >= 5:
                t = session_bounds(t.date() - timedelta(days=1))[1] - timedelta(seconds=1)
                continue
            b = bucket(t, m)
            if b is not None and b[1] <= now:
                out[tf] = b[0].isoformat()
                break
            if b is not None:            # inside the forming candle: the one before it
                t = b[0] - timedelta(seconds=1)
                continue
            close = session_bounds(t.date())[1]
            t = close - timedelta(seconds=1) if t >= close else session_bounds(t.date() - timedelta(days=1))[1] - timedelta(seconds=1)
    return out


def due_timeframes(db: Session, now: datetime | None = None) -> tuple[set[str], dict[str, str]]:
    """Timeframes whose last completed candle differs from the one last scanned."""
    current = last_completed_starts(db, now)
    try:
        seen = json.loads(_STATE.read_text())
    except (OSError, ValueError):
        seen = {}
    return {tf for tf, v in current.items() if seen.get(tf) != v}, current


def _remember(current: dict[str, str]) -> None:
    _STATE.parent.mkdir(exist_ok=True)
    _STATE.write_text(json.dumps(current))


def _stored_cells(db: Session) -> dict[str, dict[str, dict]]:
    out: dict[str, dict[str, dict]] = {}
    for sid, tf, sig, d, det, m in db.execute(text("select stock_id, timeframe, signal, direction, detail, metrics from bb_scan")).all():
        out.setdefault(sid, {})[tf] = {"signal": sig, "direction": d, "detail": det, "metrics": m}
    return out


def shortlisted(day: dict | None, week: dict | None) -> bool:
    """A bullish daily setup with a weekly that is not bearish, or a daily squeeze with a bullish weekly."""
    if not day:
        return False
    sig, direction = day["sig"], day["dir"]
    extended = json.loads(day["m"]).get("extended") if isinstance(day.get("m"), str) else False
    week_dir = week["dir"] if week else "neutral"
    bullish_day = (sig in ("UPPER_BAND_RIDE", "MIDDLE_BAND_PULLBACK") or (sig == "BULLISH_BREAKOUT" and not extended)
                   or (sig == "SQUEEZE_RELEASE" and direction == "bullish"))
    return (bullish_day and week_dir != "bearish") or (sig == "SQUEEZE" and week_dir == "bullish")


def _update_shortlist(db: Session, flagged: list[str], log=print) -> dict:
    """Refresh flagged stocks on the intraday list, retire flags older than FLAG_DAYS, backfill the new ones."""
    from app.technical.bollinger.backfill import backfill

    if flagged:
        db.execute(text("insert into bb_intraday_watch (stock_id, reason) values (:s, 'flagged') "
                        "on conflict (stock_id) do update set added_at = now() where bb_intraday_watch.reason = 'flagged'"),
                   [{"s": s} for s in flagged])
    retired = db.execute(text("delete from bb_intraday_watch where reason = 'flagged' and added_at < now() - make_interval(days => :d)"),
                         {"d": FLAG_DAYS}).rowcount
    db.commit()
    have = {r[0] for r in db.execute(text("select distinct stock_id from intraday_bars where interval = '5m'")).all()}
    new = [s for s in flagged if s not in have][:NEW_WATCH_PER_SCAN]
    got = backfill(db, new) if new else {}
    log(f"bollinger scan: {len(flagged)} stocks outside Nifty 500 shortlisted; {len(new)} new backfilled {got}; {retired} flags retired")
    return {"shortlisted": len(flagged), "newly_backfilled": len(new), "flags_retired": retired}


def main() -> None:
    from app.infrastructure.database.client import get_db

    args = set(sys.argv[1:])
    db = get_db()
    try:
        if "--live" in args:
            due, current = due_timeframes(db)
            if due:
                scan(db, tfs=due)
                _remember(current)
            return
        scan(db, daily="--intraday" not in args, intraday="--daily" not in args)
        _remember(last_completed_starts(db))
    finally:
        db.close()


if __name__ == "__main__":
    main()
