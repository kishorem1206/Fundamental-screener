"""What each company published in its quarterly filing (app/fundamental/company_kpis/). Reference only:
nothing here feeds a score, a gate or a decision."""
import re
import threading

from fastapi import APIRouter, HTTPException

from app.fundamental.company_kpis import extract, runner
from app.infrastructure.database.client import get_db
from app.infrastructure.database.models import CompanyDeck, CompanyKpi, CompanyPlan, Stock

router = APIRouter(prefix="/api/company-kpis")

_reading: set[str] = set()
_lock = threading.Lock()
_PERIOD = re.compile(r"(Q[1-4]|H[12]|9M|FY)\s*'?(?:FY)?\s*'?(\d{2,4})?(?:\s*-\s*\d{2})?", re.I)
_RANK = {"q1": 1, "q2": 2, "h1": 2.5, "q3": 3, "9m": 3.5, "q4": 4, "h2": 4.5, "fy": 5}


def period_key(label: str) -> tuple:
    """Newest first: Q2 FY27, H1 FY27, Q1 FY27, FY26, Q2 FY26. Unknown labels go last."""
    years = re.findall(r"(?:FY|\b)\s*'?(\d{2})(?:\d{2})?\b", label)
    m = _PERIOD.search(label)
    if not m or not years:
        return (0, 0, label)
    return (int(years[-1]), _RANK.get(m.group(1).lower(), 0), label)


_WHOLE = {"company", "group", "overall", "consolidated", "total", "standalone"}


def segment_of(segment: str, metric: str) -> str:
    """"Company" when the filing means the whole business, or the model repeated the metric."""
    return "Company" if segment.strip().lower() in _WHOLE | {metric.strip().lower()} else segment


def _view(stock: Stock, db) -> dict:
    decks = db.query(CompanyDeck).filter(CompanyDeck.stock_id == stock.id).order_by(CompanyDeck.quarter.desc()).all()
    urls = {d.id: d.url for d in decks}
    sections: dict[str, dict] = {}
    for k in db.query(CompanyKpi).filter(CompanyKpi.stock_id == stock.id).order_by(CompanyKpi.deck_id.desc(), CompanyKpi.page, CompanyKpi.id):
        section = sections.setdefault(k.section, {"name": k.section, "page": k.page, "url": urls.get(k.deck_id), "periods": set(), "rows": {}})
        segment = segment_of(k.segment, k.metric)
        row = section["rows"].setdefault((segment.lower(), k.metric.lower(), (k.unit or "").lower()),
                                         {"segment": segment, "metric": k.metric, "unit": k.unit, "values": {}})
        section["periods"].add(k.period)
        row["values"].setdefault(k.period, {"value": float(k.value), "page": k.page, "url": urls.get(k.deck_id)})
    out = []
    for section in sections.values():
        out.append({**section, "periods": sorted(section["periods"], key=period_key, reverse=True), "rows": list(section["rows"].values())})
    plans = db.query(CompanyPlan).filter(CompanyPlan.stock_id == stock.id).order_by(CompanyPlan.deck_id.desc(), CompanyPlan.page).all()
    latest = decks[0] if decks else None
    shown = next((d for d in decks if d.status == "READ"), None)
    return {"symbol": stock.symbol, "reading": stock.id in _reading, "sections": out,
            "shown_quarter": shown.quarter.isoformat() if shown else None, "newer_missing": bool(shown and latest and shown.id != latest.id),
            "plans": [{"topic": p.topic, "text": p.text, "quote": p.quote, "page": p.page, "url": urls.get(p.deck_id)} for p in plans],
            "filings": [{"quarter": d.quarter.isoformat(), "status": d.status, "kind": d.kind, "filed_on": d.filed_on.isoformat() if d.filed_on else None, "url": d.url, "pages": d.pages,
                         "kept": d.kept, "rejected": d.rejected, "note": d.note} for d in decks],
            "latest_status": latest.status if latest else None}


def _stock(db, symbol: str) -> Stock:
    stock = db.query(Stock).filter(Stock.symbol == symbol.upper()).first()
    if stock is None:
        raise HTTPException(404, f"Unknown symbol '{symbol}'")
    return stock


@router.get("/{symbol}")
def company_kpis(symbol: str):
    db = get_db()
    try:
        return _view(_stock(db, symbol), db)
    finally:
        db.close()


def _read(stock_id: str) -> None:
    db = get_db()
    try:
        try:
            runner.read_one(db, db.get(Stock, stock_id))
        except extract.QuotaUsed:
            pass
    finally:
        db.close()
        with _lock:
            _reading.discard(stock_id)


@router.post("/{symbol}/read")
def read_now(symbol: str):
    """Read this company's latest filing now, on a background thread (under a minute)."""
    db = get_db()
    try:
        stock = _stock(db, symbol)
        with _lock:
            if stock.id in _reading:
                raise HTTPException(409, "Already reading this filing")
            _reading.add(stock.id)
        threading.Thread(target=_read, args=(stock.id,), daemon=True).start()
        return {"started": True}
    finally:
        db.close()
