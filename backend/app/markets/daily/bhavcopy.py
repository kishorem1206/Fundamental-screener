"""NSE's full daily bhavcopy, from NSE's own archive: one CSV per session with, for every symbol,
the official open/high/low/close, NSE's previous close, traded quantity, turnover, number of trades,
and delivery quantity and percentage.

  https://nsearchives.nseindia.com/products/content/sec_bhavdata_full_DDMMYYYY.csv

NSE publishes the day's file in the evening (usually by 18:30 IST). On a holiday the archive does not
answer "not found": it serves the previous session's file again, so the date inside the file (DATE1) is
what decides which session a file is; a file dated another day is treated as no session. Weekends are
tried too, for special sessions (Diwali's Muhurat trading, a Budget Sunday). Files are fetched one at a time, half a second apart, and a stored day is never fetched again.
Only share series are kept: EQ, BE, BZ (main board), SM, ST, SZ (SME).
Not the same file as app/prices/nse_bhavcopy.py, which reads NSE's CM bhavcopy only to check stored
closes and keeps nothing: that file has no delivery columns.
"""
from __future__ import annotations

import csv
import io
import time
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import httpx
from sqlalchemy import text
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.infrastructure.database.models import NseBhavcopy
from app.prices.nse_indices import HEADERS
from app.logger import logger

URL = "https://nsearchives.nseindia.com/products/content/sec_bhavdata_full_{d:%d%m%Y}.csv"
SERIES = ("EQ", "BE", "BZ", "SM", "ST", "SZ")
IST = ZoneInfo("Asia/Kolkata")
PUBLISHED_BY = 18          # hour IST after which the day's file is expected
_PACE = 0.5
_HEADERS = HEADERS


class BhavcopyError(Exception):
    pass


class WrongDay(BhavcopyError):
    """The archive served another session's file: the requested day had no session."""


def _date(v: str) -> date | None:
    try:
        return datetime.strptime(v.strip(), "%d-%b-%Y").date()
    except ValueError:
        return None


def _num(v: str):
    v = (v or "").strip()
    if v in ("", "-"):
        return None
    try:
        return float(v)
    except ValueError:
        return None


def parse(text_: str, day: date) -> list[dict]:
    # splitlines: some older files (2022) end rows with a bare carriage return, which csv rejects as a newline
    # inside an unquoted field
    reader = csv.reader(text_.splitlines())
    head = [h.strip().upper() for h in next(reader, [])]
    if "SYMBOL" not in head or "DELIV_PER" not in head:
        raise BhavcopyError(f"unexpected bhavcopy columns for {day}: {head[:6]}")
    ix = {h: i for i, h in enumerate(head)}
    rows = []
    stamp = ix.get("DATE1")
    for raw in reader:
        if len(raw) < len(head):
            continue
        g = lambda k: raw[ix[k]].strip()  # noqa: E731
        if stamp is not None and _date(raw[stamp]) != day:
            raise WrongDay(f"the file for {day} is dated {raw[stamp].strip()}")
        series = g("SERIES")
        close = _num(g("CLOSE_PRICE"))
        if series not in SERIES or close is None:
            continue
        vol, trades, deliv = _num(g("TTL_TRD_QNTY")), _num(g("NO_OF_TRADES")), _num(g("DELIV_QTY"))
        rows.append({"bar_date": day, "symbol": g("SYMBOL"), "series": series, "prev_close": _num(g("PREV_CLOSE")), "open": _num(g("OPEN_PRICE")),
                     "high": _num(g("HIGH_PRICE")), "low": _num(g("LOW_PRICE")), "close": close, "avg_price": _num(g("AVG_PRICE")),
                     "volume": int(vol) if vol is not None else None, "turnover_lacs": _num(g("TURNOVER_LACS")),
                     "trades": int(trades) if trades is not None else None, "deliv_qty": int(deliv) if deliv is not None else None,
                     "deliv_pct": _num(g("DELIV_PER"))})
    return rows


def fetch(day: date, client: httpx.Client | None = None) -> list[dict] | None:
    """The day's rows, or None when NSE has no file for it (a holiday, or not published yet)."""
    own = client is None
    client = client or httpx.Client(timeout=30, headers=_HEADERS, follow_redirects=True)
    try:
        r = client.get(URL.format(d=day))
        if r.status_code == 404 or (r.status_code == 200 and not r.text.strip()):
            return None
        if r.status_code != 200:
            raise BhavcopyError(f"NSE answered {r.status_code} for {day}")
        if "<html" in r.text[:200].lower():
            return None
        try:
            return parse(r.text, day)
        except BhavcopyError:
            # another day's file under this day's name (4 Nov 2021, the Muhurat session) or an Excel workbook
            # (8 Aug 2022): the session was lost (8 Dec 2026). NSE's old-format zip for the day is right; where it
            # no longer exists (after mid-2024) this is still None, as before.
            from app.markets.daily.bhavcopy_archive import old_rows
            time.sleep(_PACE)
            return old_rows(day, client)
    finally:
        if own:
            client.close()


def store(db: Session, day: date, rows: list[dict]) -> int:
    if not rows:
        return 0
    known = {s: i for s, i in db.execute(text("select symbol, id from stocks where exchange = 'NSE'"))}
    now = datetime.now(timezone.utc)
    values = [{**r, "stock_id": known.get(r["symbol"]), "read_at": now} for r in rows]
    for i in range(0, len(values), 1000):
        stmt = insert(NseBhavcopy).values(values[i:i + 1000])
        db.execute(stmt.on_conflict_do_update(index_elements=["bar_date", "symbol", "series"],
                                              set_={c: stmt.excluded[c] for c in values[0] if c not in ("bar_date", "symbol", "series")}))
    db.commit()
    return len(values)


def stored_days(db: Session) -> set[date]:
    return {d for (d,) in db.execute(text("select distinct bar_date from nse_bhavcopy_daily"))}


def latest_due(now: datetime | None = None) -> date:
    """The latest day whose file should exist: today after the evening publish, else yesterday."""
    ist = (now or datetime.now(timezone.utc)).astimezone(IST)
    return ist.date() if ist.hour >= PUBLISHED_BY else ist.date() - timedelta(days=1)


def update(db: Session, sessions: int = 270, newest: date | None = None) -> dict:
    """Fetch every missing session, newest first, until `sessions` sessions are covered. Every calendar
    day is tried (weekends for special sessions); a stored day is never fetched again. The first run
    fills about a year; later runs fetch only the new days."""
    removed = remove_copies(db)
    have = stored_days(db)
    day = newest or latest_due()
    found, fetched, holidays, failed = 0, 0, [], []
    with httpx.Client(timeout=30, headers=_HEADERS, follow_redirects=True) as client:
        for _ in range(int(sessions * 1.6)):
            if found >= sessions:
                break
            if day in have:
                found += 1
            else:
                try:
                    rows = fetch(day, client)
                except (httpx.HTTPError, BhavcopyError, csv.Error) as exc:
                    failed.append(day.isoformat())
                    logger.warning("bhavcopy: fetch failed", day=day.isoformat(), error=str(exc))
                    rows = None
                if rows:
                    store(db, day, rows)
                    found += 1
                    fetched += 1
                elif rows is None and day.isoformat() not in failed and day.weekday() < 5:
                    holidays.append(day.isoformat())
                time.sleep(_PACE)
            day -= timedelta(days=1)
    return {"fetched": fetched, "sessions_covered": found, "weekday_holidays": holidays[:30], "failed": failed[:20], "copies_removed": removed}


def remove_copies(db: Session) -> list[str]:
    """Days stored before the date check whose rows are the previous day's again (a holiday served the
    last session's file): every symbol's close, volume and trades equal to the day before."""
    gone = []
    # only the full-format days read before the date check (Aug 2021 on); the archive loader checks every file's
    # own date, so older days never need this (and comparing ~8,000 day pairs each night would be slow)
    days = sorted(d for d in stored_days(db) if d >= date(2021, 8, 1))
    for prev, day in zip(days, days[1:]):
        same = db.execute(text("""
            select count(*) filter (where a.close = b.close and a.volume is not distinct from b.volume and a.trades is not distinct from b.trades),
                   count(*)
            from nse_bhavcopy_daily a join nse_bhavcopy_daily b on b.symbol = a.symbol and b.series = a.series and b.bar_date = :p
            where a.bar_date = :d"""), {"d": day, "p": prev}).one()
        if same[1] and same[0] == same[1]:
            db.execute(text("delete from nse_bhavcopy_daily where bar_date = :d"), {"d": day})
            gone.append(day.isoformat())
    db.commit()
    return gone


ETF_LIST = "https://nsearchives.nseindia.com/content/equities/eq_etfseclist.csv"


def update_etfs(db: Session) -> int:
    """NSE's list of ETFs, replaced whole when it reads; kept as it was when NSE does not answer."""
    with httpx.Client(timeout=30, headers=_HEADERS, follow_redirects=True) as client:
        r = client.get(ETF_LIST)
    if r.status_code != 200 or "Symbol" not in r.text[:200]:
        raise BhavcopyError(f"NSE's ETF list answered {r.status_code}")
    now = datetime.now(timezone.utc)
    rows = []
    for row in csv.DictReader(io.StringIO(r.text.lstrip("\ufeff"))):
        sym = (row.get("Symbol") or "").strip()
        if sym:
            rows.append({"symbol": sym, "name": (row.get("SecurityName") or "").strip(), "underlying": (row.get("Underlying Asset") or "").strip(),
                         "asset": (row.get("ETF Underlying") or "").strip(), "isin": (row.get("ISINNumber") or "").strip(), "read_at": now})
    if len(rows) < 50:
        raise BhavcopyError(f"NSE's ETF list had only {len(rows)} rows")
    db.execute(text("delete from nse_etfs"))
    db.execute(text("insert into nse_etfs (symbol, name, underlying, asset, isin, read_at) values (:symbol, :name, :underlying, :asset, :isin, :read_at)"), rows)
    db.commit()
    return len(rows)
