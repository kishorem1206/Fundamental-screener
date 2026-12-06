"""Read each company's filing once a quarter, after its result date on the calendar.

    cd backend && .venv/bin/python -m app.fundamental.company_kpis.runner               # what is due, for an hour at most
    cd backend && .venv/bin/python -m app.fundamental.company_kpis.runner --symbols RAINBOW,TCS

Holdings first, then the largest companies. What the time limit leaves is due tomorrow.
"""
from __future__ import annotations

import argparse
import time
from datetime import date, datetime, timedelta, timezone

from sqlalchemy import text
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.fundamental.company_kpis import extract, pages
from app.config import config
from app.infrastructure.database.client import get_db
from app.infrastructure.database.models import CompanyDeck, CompanyKpi, CompanyPlan, ResultsCalendar, Stock
from app.ingestion import nse_client
from app.ingestion.nse_investor_presentation_client import fetch_investor_presentation, find_investor_presentation_filings
from app.ingestion.quarterly_operating_metrics_ingestion import _find_nse_filings
from app.logger import logger
from app.fundamental.results.calendar import expected_quarter

MINUTES = 60
_LOOK_BACK_DAYS = 75
_WAIT_FOR_FILING_DAYS = 10     # a deck can follow the results by a few days
_MAX_ATTEMPTS = 3
_QUARTERS_BACK = 3             # how far back to look when the latest quarter is not filed
_LOOK_BACK_FILINGS = 400
_PACE_SECONDS = 7              # the API allows about ten requests a minute
_MAX_PDF_BYTES = 18_000_000    # the API's limit for a PDF sent inline


def _filed(filing: dict) -> date | None:
    try:
        return datetime.strptime(filing["an_dt"].split(" ")[0], "%d-%b-%Y").date()
    except (KeyError, ValueError, AttributeError):
        return None


def pick_filing(filings: list[dict], quarter: date) -> dict | None:
    """The newest filed after the quarter ended. An older deck is last quarter's."""
    dated = [(d, f) for f in filings if (d := _filed(f)) and d > quarter and f.get("attchmntFile")]
    return max(dated, key=lambda x: x[0])[1] if dated else None


def _source(symbol: str, quarter: date, session, lookback_days: int = 120) -> tuple[str, dict, bytes, str] | None:
    """(kind, filing, pdf, url). The deck, or the press release when there is no deck."""
    deck = pick_filing(find_investor_presentation_filings(symbol, session=session, lookback_days=lookback_days), quarter)
    if deck:
        got = fetch_investor_presentation(deck, symbol, session=session)
        if got:
            return "DECK", deck, got[0], got[1]
    press = pick_filing(_find_nse_filings(symbol, "press", session, lookback_days=lookback_days), quarter)
    if press:
        r = session.get(press["attchmntFile"], timeout=30)
        r.raise_for_status()
        if r.content.startswith(b"%PDF"):
            return "PRESS_RELEASE", press, r.content, press["attchmntFile"]
    return ("DECK", deck, b"", deck["attchmntFile"]) if deck else None


def _save(db: Session, stock_id: str, quarter: date, **fields) -> CompanyDeck:
    now = datetime.now(timezone.utc)
    stmt = insert(CompanyDeck).values(stock_id=stock_id, quarter=quarter, read_at=now, attempts=1, **fields)
    db.execute(stmt.on_conflict_do_update(constraint="company_decks_stock_quarter_uniq", set_={**fields, "read_at": now, "attempts": CompanyDeck.attempts + 1}))
    db.flush()
    return db.query(CompanyDeck).filter(CompanyDeck.stock_id == stock_id, CompanyDeck.quarter == quarter).one()


def _earlier(quarter: date, n: int) -> list[date]:
    """The `n` quarters before this one, newest first."""
    out = []
    for _ in range(n):
        quarter = expected_quarter(quarter)
        out.append(quarter)
    return out


def read_one(db: Session, stock: Stock, quarter: date | None = None, session=None) -> dict:
    """Read a quarter's filing. If it is not filed yet and nothing is on hand from this
    company, read the last quarter that is, so the page always has something to show."""
    quarter = quarter or expected_quarter(date.today())
    session = session or nse_client._session()
    out = _read_quarter(db, stock, quarter, session)
    if out["status"] != "NO_FILING" or db.query(CompanyDeck).filter(CompanyDeck.stock_id == stock.id, CompanyDeck.status == "READ").first():
        return out
    for earlier in _earlier(quarter, _QUARTERS_BACK):
        back = _read_quarter(db, stock, earlier, session, lookback_days=_LOOK_BACK_FILINGS, record_miss=False)
        if back["status"] == "READ":
            return {**out, "fell_back_to": earlier.isoformat(), "fallback": back}
    return out


def _read_quarter(db: Session, stock: Stock, quarter: date, session, lookback_days: int = 120, record_miss: bool = True) -> dict:
    """Every outcome leaves a row, so nothing is read twice by accident. Only
    extract.QuotaUsed comes back to the caller, with nothing stored."""
    blank = dict(kind=None, filed_on=None, url=None, pages=None, pages_read=None, kept=0, rejected=0)
    try:
        found = _source(stock.symbol, quarter, session, lookback_days)
        if not found:
            if record_miss:
                _save(db, stock.id, quarter, status="NO_FILING", note="No deck or press release on NSE for this quarter", **blank)
                db.commit()
            return {"status": "NO_FILING"}
        kind, filing, pdf, url = found
        meta = dict(kind=kind, filed_on=_filed(filing), url=url)
        all_pages = pages.read_pages(pdf) if pdf else []
        if sum(len(p.plain) for p in all_pages) < pages.MIN_DECK_CHARS:
            note = "The filing is images with no readable text" if pdf else "The filing's PDF could not be fetched from NSE"
            deck = _save(db, stock.id, quarter, status="NO_TEXT", note=note, pages=len(all_pages), pages_read=0, kept=0, rejected=0, **meta)
            db.commit()
            return {"status": deck.status}
        if len(pdf) > _MAX_PDF_BYTES and not extract.uses_claude():   # the Claude reader splits big files instead
            deck = _save(db, stock.id, quarter, status="FAILED", note=f"The filing is {len(pdf) // 1_000_000} MB, over the reader's limit", pages=len(all_pages), pages_read=0, kept=0, rejected=0, **meta)
            db.commit()
            return {"status": deck.status}
        reading = extract.read_pdf(pdf, stock.sector)
        unique, plans, rejected = extract.clean(reading, all_pages)
        status = "READ" if unique or plans else "NO_KPIS"
        pages_read = reading.get("pages_read") or len(all_pages)
        note = f"Read the first {pages_read} of {len(all_pages)} pages" if pages_read < len(all_pages) else None
        deck = _save(db, stock.id, quarter, status=status, pages=len(all_pages), pages_read=pages_read, kept=len(unique) + len(plans), rejected=rejected, note=note, **meta)
        db.query(CompanyKpi).filter(CompanyKpi.deck_id == deck.id).delete()
        db.query(CompanyPlan).filter(CompanyPlan.deck_id == deck.id).delete()
        db.bulk_insert_mappings(CompanyKpi, [{**row, "deck_id": deck.id, "stock_id": stock.id} for row in unique])
        db.bulk_insert_mappings(CompanyPlan, [{**row, "deck_id": deck.id, "stock_id": stock.id} for row in plans])
        db.commit()
        return {"status": status, "kpis": len(unique), "plans": len(plans), "rejected": rejected, "kind": kind}
    except extract.QuotaUsed:
        raise
    except Exception as exc:  # noqa: BLE001 — one bad filing must not stop the rest
        db.rollback()
        _save(db, stock.id, quarter, status="FAILED", note=str(exc)[:200], **blank)
        db.commit()
        return {"status": "FAILED", "error": str(exc)[:120]}


def due(db: Session, today: date | None = None) -> list[tuple[str, date]]:
    """(stock_id, quarter) with results in and no finished read. A filing not there yet
    stays due for a few days after the meeting; a failed read gets three tries."""
    today = today or date.today()
    rows = (db.query(ResultsCalendar.stock_id, ResultsCalendar.board_date).filter(ResultsCalendar.status == "DONE", ResultsCalendar.board_date >= today - timedelta(days=_LOOK_BACK_DAYS))
            .order_by(ResultsCalendar.board_date).all())
    decks = {(d.stock_id, d.quarter): d for d in db.query(CompanyDeck)}
    out: dict[tuple[str, date], None] = {}
    for sid, board in rows:
        quarter = expected_quarter(board)
        d = decks.get((sid, quarter))
        waiting = d is None or (d.status == "NO_FILING" and today <= board + timedelta(days=_WAIT_FOR_FILING_DAYS) and d.read_at.date() < today) \
            or (d.status == "FAILED" and d.attempts < _MAX_ATTEMPTS and d.read_at.date() < today)
        if waiting:
            out[(sid, quarter)] = None
    return list(out)


def _order(db: Session, wanted: list[tuple[str, date]]) -> list[tuple[Stock, date]]:
    held = {r[0] for r in db.execute(text("select stock_id from pf_holdings where stock_id is not null"))}
    stocks = {s.id: s for s in db.query(Stock).filter(Stock.id.in_([w[0] for w in wanted]))} if wanted else {}
    pairs = [(stocks[sid], q) for sid, q in wanted if sid in stocks]
    return sorted(pairs, key=lambda x: (x[0].id not in held, -float(x[0].market_cap or 0)))


def run(db: Session, minutes: float = MINUTES, log=print) -> dict:
    wanted = _order(db, due(db))
    stop, session, counts = time.time() + minutes * 60, nse_client._session(), {}
    log(f"due: {len(wanted)} filings")
    for i, (stock, quarter) in enumerate(wanted, 1):
        if time.time() > stop:
            break
        try:
            out = read_one(db, stock, quarter, session=session)
        except extract.QuotaUsed:
            db.rollback()
            log("  the day's allowance is used: the rest stay due")
            break
        counts[out["status"]] = counts.get(out["status"], 0) + 1
        log(f"  {i}/{len(wanted)} {stock.symbol} {out}")
        time.sleep(_PACE_SECONDS)
    return {"due": len(wanted), **counts}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--symbols", default="")
    ap.add_argument("--minutes", type=float, default=MINUTES)
    args = ap.parse_args()
    db = get_db()
    try:
        if args.symbols:
            session = nse_client._session()
            for symbol in args.symbols.split(","):
                stock = db.query(Stock).filter(Stock.symbol == symbol.strip().upper()).one()
                print(symbol, read_one(db, stock, session=session), flush=True)
        else:
            print("COMPANY KPIS:", run(db, args.minutes), flush=True)
    finally:
        db.close()


if __name__ == "__main__":
    main()
