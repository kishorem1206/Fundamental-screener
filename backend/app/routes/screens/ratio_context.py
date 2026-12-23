"""Industry ratios as context: the reference frameworks, one company beside its peers, and the business-model review
(docs/audits/industry-ratios). Nothing here feeds a score."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import text

from app.auth import CurrentUser, current_user
from app.fundamental.ratios import classification as cl
from app.fundamental.ratios import context
from app.fundamental.ratios import frameworks as fw
from app.infrastructure.database.client import get_db
from app.infrastructure.database.models import Stock

router = APIRouter(prefix="/api/ratios")


class Decision(BaseModel):
    stock_id: str
    primary: str | None = None          # None holds the company for review
    secondary: str | None = None
    note: str | None = Field(default=None, max_length=500)


def _admin(user: CurrentUser) -> CurrentUser:
    if user.role != "admin":
        raise HTTPException(status_code=403, detail="Only an admin can change a company's business model")
    return user


@router.get("/frameworks")
def frameworks():
    db = get_db()
    try:
        counts: dict[str, dict[str, int]] = {}
        for c in cl.classify_all(db).values():
            s = counts.setdefault(c.framework or "review", {})
            s[c.status] = s.get(c.status, 0) + 1
    finally:
        db.close()
    return context.catalogue() | {"companies": counts}


@router.get("/context/{stock_id}")
def company_context(stock_id: str):
    db = get_db()
    try:
        stock = db.get(Stock, stock_id)
        if stock is None:
            raise HTTPException(status_code=404, detail="Stock not found")
        return context.cached(db, stock_id, stock.basic_industry)
    finally:
        db.close()


@router.get("/business-models")
def business_models(status: str = "REVIEW", basic_industry: str | None = None, q: str | None = None, limit: int = 50, offset: int = 0):
    """Companies by status, largest first, with the evidence to decide on."""
    db = get_db()
    try:
        classes = cl.classify_all(db)
        totals: dict[str, int] = {}
        for c in classes.values():
            totals[c.status] = totals.get(c.status, 0) + 1
        ids = [s for s, c in classes.items() if c.status == status and (basic_industry is None or c.basic_industry == basic_industry)]
        industries: dict[str, int] = {}
        for c in classes.values():
            if c.status == status:
                industries[c.basic_industry or "None given"] = industries.get(c.basic_industry or "None given", 0) + 1
        rows = db.execute(text("select id, symbol, company_name, basic_industry from stocks where id = any(:ids) "
                               "and (cast(:q as text) is null or symbol ilike :q or company_name ilike :q) order by market_cap desc nulls last, symbol"),
                          {"ids": ids, "q": f"%{q}%" if q else None}).mappings().all()
        page = [dict(r) for r in rows[offset:offset + min(limit, 200)]]
        split = cl.turnover_split(db, [r["id"] for r in page])
        names = fw.models()
        for r in page:
            c = classes[r["id"]]
            r |= {"classification": c.dict(), "candidates": [{"id": m, "name": names[m]} for m in c.candidates], "turnover": split.get(r["id"], [])}
        return {"total": len(rows), "totals": totals, "industries": industries, "models": names, "companies": page}
    finally:
        db.close()


@router.put("/business-models")
def decide(body: Decision, user: CurrentUser = Depends(current_user)):
    _admin(user)
    db = get_db()
    try:
        return cl.decide(db, body.stock_id, user.email, body.primary, body.secondary, body.note).dict()
    except cl.Invalid as e:
        raise HTTPException(status_code=422, detail=str(e)) from e
    finally:
        db.close()


@router.delete("/business-models/{stock_id}")
def undo(stock_id: str, user: CurrentUser = Depends(current_user)):
    _admin(user)
    db = get_db()
    try:
        cl.clear(db, stock_id, user.email)
        return {"cleared": True}
    finally:
        db.close()
