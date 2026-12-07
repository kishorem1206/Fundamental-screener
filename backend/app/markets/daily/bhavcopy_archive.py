"""NSE's daily bhavcopy before the stored history: back to NSE's first session (Nov 1994), so price history reaches
a stock's listing on NSE (user, 2026-12-07: "NSE archive into DB").

Two of NSE's archive formats, both one file per session for every listed share:
  * sec_bhavdata_full_DDMMYYYY.csv  from mid-2019 (the format app/markets/daily/bhavcopy.py reads every day)
  * cmDDMONYYYYbhav.csv.zip         back to 1994: the same prices, previous close, traded quantity and value and
                                    (from 2011) trades, but no delivery columns, which are stored empty
Rows go into nse_bhavcopy_daily exactly as the daily loader stores them (unadjusted, as NSE publishes them); the
price store (app/prices/nse_stocks.py rebuild) then adjusts them with NSE's splits and bonuses. A file whose own
date is another day (a holiday served the previous session) is no session. Files are cached in
backend/cache/nse_bhav_archive (git-ignored), so a second run (bench, then production) downloads nothing.

Run:  cd backend && .venv/bin/python -m app.markets.daily.bhavcopy_archive --download-only     # files only, any time
      cd backend && .venv/bin/python -m app.markets.daily.bhavcopy_archive                     # store every missing day
      cd backend && .venv/bin/python -m app.markets.daily.bhavcopy_archive --from 2015-01-01
"""
from __future__ import annotations

import argparse
import csv
import io
import time
import zipfile
from datetime import date, datetime, timedelta
from pathlib import Path

import httpx
from sqlalchemy.orm import Session

from app.logger import logger
from app.markets.daily import bhavcopy as bc

FIRST_SESSION = date(1994, 11, 3)
FULL_FROM = date(2019, 7, 1)         # sec_bhavdata_full answers from the second half of 2019
OLD_URL = "https://nsearchives.nseindia.com/content/historical/EQUITIES/{d:%Y}/{mon}/cm{d:%d}{mon}{d:%Y}bhav.csv.zip"
CACHE = Path(__file__).resolve().parents[3] / "cache" / "nse_bhav_archive"
NONE = "-"                            # cached marker: NSE has no session that day


def _cache(day: date) -> Path:
    return CACHE / f"{day:%Y}" / f"{day:%Y%m%d}.csv"


def parse_old(text_: str, day: date) -> list[dict]:
    """The old CM bhavcopy: SYMBOL, SERIES, OPEN, HIGH, LOW, CLOSE, LAST, PREVCLOSE, TOTTRDQTY, TOTTRDVAL (rupees),
    TIMESTAMP, TOTALTRADES (from 2011), ISIN. Same row shape as the full file's, delivery empty."""
    reader = csv.reader(text_.splitlines())
    head = [h.strip().upper() for h in next(reader, [])]
    if "SYMBOL" not in head or "TOTTRDQTY" not in head:
        raise bc.BhavcopyError(f"unexpected old bhavcopy columns for {day}: {head[:6]}")
    ix = {h: i for i, h in enumerate(head)}
    rows = []
    for raw in reader:
        if len(raw) < len(ix):
            continue
        g = lambda k: raw[ix[k]].strip() if k in ix else ""  # noqa: E731
        stamp = g("TIMESTAMP")
        if stamp:
            try:
                if datetime.strptime(stamp, "%d-%b-%Y").date() != day:
                    raise bc.WrongDay(f"the file for {day} is dated {stamp}")
            except ValueError:
                pass
        series, close = g("SERIES"), bc._num(g("CLOSE"))
        if series not in bc.SERIES or close is None:
            continue
        vol, val, trades = bc._num(g("TOTTRDQTY")), bc._num(g("TOTTRDVAL")), bc._num(g("TOTALTRADES"))
        rows.append({"bar_date": day, "symbol": g("SYMBOL"), "series": series, "prev_close": bc._num(g("PREVCLOSE")), "open": bc._num(g("OPEN")),
                     "high": bc._num(g("HIGH")), "low": bc._num(g("LOW")), "close": close,
                     "avg_price": round(val / vol, 4) if val and vol else None,
                     "volume": int(vol) if vol is not None else None, "turnover_lacs": round(val / 1e5, 4) if val is not None else None,
                     "trades": int(trades) if trades is not None else None, "deliv_qty": None, "deliv_pct": None})
    return rows


def _download(day: date, client: httpx.Client) -> str:
    """The session's file as text (full format, or the old one extracted), or NONE. Cached either way."""
    path = _cache(day)
    if path.exists():
        return path.read_text()
    out = NONE
    if day >= FULL_FROM:
        r = client.get(bc.URL.format(d=day))
        if r.status_code == 200 and r.text.strip() and "<html" not in r.text[:200].lower():
            out = "FULL\n" + r.text
        time.sleep(bc._PACE)
    if out == NONE:
        r = client.get(OLD_URL.format(d=day, mon=day.strftime("%b").upper()))
        if r.status_code == 200 and r.content[:2] == b"PK":
            with zipfile.ZipFile(io.BytesIO(r.content)) as z:
                out = "OLD\n" + z.read(z.namelist()[0]).decode("utf-8", "replace")
        elif r.status_code not in (200, 404):
            raise bc.BhavcopyError(f"NSE answered {r.status_code} for {day}")
        time.sleep(bc._PACE)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(out)
    return out


def rows_for(day: date, client: httpx.Client) -> list[dict] | None:
    """The day's rows, or None when NSE had no session."""
    got = _download(day, client)
    if got == NONE:
        return None
    kind, _, body = got.partition("\n")
    try:
        return bc.parse(body, day) if kind == "FULL" else parse_old(body, day)
    except bc.WrongDay:
        _cache(day).write_text(NONE)
        return None


def backfill(db: Session | None, start: date = FIRST_SESSION, end: date | None = None, download_only: bool = False, on_progress=None) -> dict:
    """Every calendar day from `start` up to the day before the earliest stored session (weekends too, for
    special sessions), oldest first. Days already stored are skipped; with `download_only` nothing is stored."""
    have = bc.stored_days(db) if db is not None else set()
    end = end or ((min(have) - timedelta(days=1)) if have else date.today())
    stored = sessions = 0
    failed: list[str] = []
    day = start
    with httpx.Client(timeout=60, headers=bc._HEADERS, follow_redirects=True) as client:
        while day <= end:
            if day not in have:
                try:
                    rows = rows_for(day, client)
                except (httpx.HTTPError, bc.BhavcopyError, csv.Error, zipfile.BadZipFile) as exc:
                    failed.append(day.isoformat())
                    logger.warning("bhavcopy archive: fetch failed", day=day.isoformat(), error=str(exc)[:200])
                    rows = None
                if rows:
                    sessions += 1
                    if not download_only and db is not None:
                        bc.store(db, day, rows)
                        stored += 1
            if on_progress and day.day == 1 and day.month == 1:
                on_progress(day, sessions)
            day += timedelta(days=1)
    return {"from": start.isoformat(), "to": end.isoformat(), "sessions_found": sessions, "days_stored": stored, "failed": failed[:50], "failed_count": len(failed)}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--from", dest="start", default=FIRST_SESSION.isoformat())
    ap.add_argument("--to", dest="end", default=None)
    ap.add_argument("--download-only", action="store_true")
    a = ap.parse_args()
    prog = lambda d, n: print(f"  {d.year}: {n} sessions so far", flush=True)  # noqa: E731
    if a.download_only:
        end = date.fromisoformat(a.end) if a.end else date(2021, 8, 15)
        print("ARCHIVE:", backfill(None, date.fromisoformat(a.start), end, download_only=True, on_progress=prog), flush=True)
        return
    from app.infrastructure.database.client import get_db
    db = get_db()
    try:
        print("ARCHIVE:", backfill(db, date.fromisoformat(a.start), date.fromisoformat(a.end) if a.end else None, on_progress=prog), flush=True)
    finally:
        db.close()


if __name__ == "__main__":
    main()
