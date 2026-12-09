"""Results broadcast times for every company, read from NSE by date range (R13, docs/analysis/trade-reference/).

NSE publishes results through two feeds, both of which accept a date range without a symbol:
  legacy       `corporates-financial-results?index=equities&period=Quarterly&from_date&to_date` (a list; up to mid-2025)
  integrated   `integrated-filing-results?index=equities&type=Integrated Filing- Financials&from_date&to_date&page&size`
               (from 2025; an answer holds at most 3,000 rows)
A month is read at a time; a month whose answer reaches the cap is split in half and read again, so nothing is cut.
The legacy feed is read for months up to Jun 2025 and the integrated one from Oct 2024 (the overlap makes sure no
quarter falls between them). One row per stock, quarter and basis: the earliest broadcast. NSE's times are IST
clock times (`nse_filings._parse_datetime` tags them IST).

The daily results job reads the last 10 days of both feeds (two calls), so the table stays current. No model is
involved.
"""
from __future__ import annotations

from datetime import date, datetime, timedelta
from urllib.parse import quote

from sqlalchemy import text
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

CAP = 2900                    # an answer this large may have been cut (the integrated feed stops at 3,000)
LEGACY_UNTIL = date(2025, 6, 30)
INTEGRATED_FROM = date(2024, 10, 1)
_INTEGRATED_TYPE = quote("Integrated Filing- Financials")


def parse_legacy(rows: list[dict]) -> list[dict]:
    from app.ingestion.nse_filings import _parse_date, _parse_datetime
    out = []
    for r in rows if isinstance(rows, list) else []:
        q, t = _parse_date(r.get("toDate")), _parse_datetime(r.get("broadCastDate") or r.get("filingDate"))
        if r.get("symbol") and q and t:
            out.append({"symbol": r["symbol"], "quarter_end": q, "basis": "CONSOLIDATED" if r.get("consolidated") == "Consolidated" else "STANDALONE",
                        "broadcast_at": t, "feed": "legacy"})
    return out


def parse_integrated(rows: list[dict]) -> list[dict]:
    from app.ingestion.nse_filings import _parse_date, _parse_datetime
    out = []
    for r in rows or []:
        q, t = _parse_date(r.get("qe_Date")), _parse_datetime(r.get("broadcast_Date") or r.get("creation_Date"))
        if r.get("symbol") and q and t:
            out.append({"symbol": r["symbol"], "quarter_end": q, "basis": "CONSOLIDATED" if r.get("consolidated") == "Consolidated" else "STANDALONE",
                        "broadcast_at": t, "feed": "integrated"})
    return out


def earliest(rows: list[dict]) -> list[dict]:
    """One row per (symbol, quarter, basis): the earliest broadcast."""
    best: dict[tuple, dict] = {}
    for r in rows:
        k = (r["symbol"], r["quarter_end"], r["basis"])
        if k not in best or r["broadcast_at"] < best[k]["broadcast_at"]:
            best[k] = r
    return list(best.values())


def months(start: date, end: date) -> list[tuple[date, date]]:
    out, d = [], date(start.year, start.month, 1)
    while d <= end:
        nxt = date(d.year + (d.month == 12), d.month % 12 + 1, 1)
        out.append((max(d, start), min(nxt - timedelta(days=1), end)))
        d = nxt
    return out


def read_range(nse, feed: str, a: date, b: date, calls: list | None = None) -> list[dict]:
    """Both ends inclusive. Splits the range in half while an answer reaches the cap."""
    rng = f"from_date={a:%d-%m-%Y}&to_date={b:%d-%m-%Y}"
    if feed == "legacy":
        raw = nse._json(f"corporates-financial-results?index=equities&period=Quarterly&{rng}")
        rows, size = parse_legacy(raw), len(raw) if isinstance(raw, list) else 0
    else:
        raw = nse._json(f"integrated-filing-results?index=equities&type={_INTEGRATED_TYPE}&{rng}&page=1&size=5000")
        data = raw.get("data") if isinstance(raw, dict) else None
        rows, size = parse_integrated(data or []), max(len(data or []), int((raw or {}).get("totalCount") or 0) if isinstance(raw, dict) else 0)
    if calls is not None:
        calls.append((feed, a.isoformat(), b.isoformat(), size))
    if size >= CAP and a < b:
        mid = a + (b - a) // 2
        return read_range(nse, feed, a, mid, calls) + read_range(nse, feed, mid + timedelta(days=1), b, calls)
    return rows


def store(db: Session, rows: list[dict]) -> int:
    """Upsert, keeping the earlier broadcast. Rows for symbols not in the stocks table are left out."""
    ids = {s: i for s, i in db.execute(text("select symbol, id from stocks where exchange = 'NSE'"))}
    n = 0
    from app.infrastructure.database.models import ResultsBroadcast
    for r in earliest(rows):
        sid = ids.get(r["symbol"])
        if sid is None:
            continue
        stmt = insert(ResultsBroadcast).values(stock_id=sid, quarter_end=r["quarter_end"], basis=r["basis"], broadcast_at=r["broadcast_at"], feed=r["feed"])
        db.execute(stmt.on_conflict_do_update(
            index_elements=["stock_id", "quarter_end", "basis"],
            set_={"broadcast_at": text("least(results_broadcasts.broadcast_at, excluded.broadcast_at)"),
                  "feed": text("case when excluded.broadcast_at < results_broadcasts.broadcast_at then excluded.feed else results_broadcasts.feed end")}))
        n += 1
    db.commit()
    return n


def backfill(db: Session, start: date, end: date, log=print, dry_run: bool = False) -> dict:
    from app.ingestion.nse_filings import NseFilings
    nse, calls, total = NseFilings(), [], 0
    for a, b in months(start, end):
        rows = []
        if a <= LEGACY_UNTIL:
            rows += read_range(nse, "legacy", a, min(b, LEGACY_UNTIL), calls)
        if b >= INTEGRATED_FROM:
            rows += read_range(nse, "integrated", max(a, INTEGRATED_FROM), b, calls)
        n = len(earliest(rows)) if dry_run else store(db, rows)
        total += n
        log(f"{a:%Y-%m}: {len(rows)} filings, {n} {'would be stored' if dry_run else 'stored'} ({len(calls)} calls so far)")
    return {"calls": len(calls), "rows": total, "split": sum(1 for c in calls if c[3] >= CAP)}


def sync_recent(db: Session, today: date | None = None, days: int = 10) -> dict:
    """The daily job: the last `days` days of both feeds (two calls)."""
    from app.ingestion.nse_filings import NseFilings
    today = today or date.today()
    nse, a = NseFilings(), today - timedelta(days=days)
    rows = read_range(nse, "integrated", a, today)
    if a <= LEGACY_UNTIL:
        rows += read_range(nse, "legacy", a, min(today, LEGACY_UNTIL))
    return {"stored": store(db, rows)}


def events(db: Session, since: date) -> list[tuple[str, date, datetime]]:
    """(stock_id, quarter end, earliest broadcast across bases as IST wall clock), oldest first."""
    from app.ingestion.nse_filings import IST
    rows = db.execute(text("select stock_id, quarter_end, min(broadcast_at) from results_broadcasts where broadcast_at >= :s "
                           "group by stock_id, quarter_end order by 3"), {"s": datetime.combine(since, datetime.min.time(), IST)}).all()
    return [(sid, q, t.astimezone(IST).replace(tzinfo=None)) for sid, q, t in rows]


def last_event(db: Session, stock_id: str) -> datetime | None:
    from app.ingestion.nse_filings import IST
    t = db.execute(text("select max(broadcast_at) from results_broadcasts where stock_id = :s"), {"s": stock_id}).scalar()
    return t.astimezone(IST).replace(tzinfo=None) if t else None
