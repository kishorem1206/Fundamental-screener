"""Which reference framework a company is read against (roadmap I3).

    CURATED      a person approved the business model            → compared with peers, position shown when enough peers
    PROVISIONAL  the NSE basic industry points to one model      → peers described, never ranked
    BAND         the industry has reference bands, not a model   → bands shown, labelled as not regulatory
    REVIEW       the industry mixes models, or says nothing      → the company's own figures only

NSE's classification is never changed: this is a label beside it. Evidence is the company's own turnover split from its
BRSR filing where one is stored. The rule suggested to the reviewer is NSE's own for industries: the business with more
than half of turnover."""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.fundamental.ratios import frameworks as fw

CURATED, PROVISIONAL, BAND, REVIEW = "CURATED", "PROVISIONAL", "BAND", "REVIEW"


@dataclass
class Classification:
    status: str
    framework: str | None                       # frameworks.json id; None under review
    basic_industry: str | None
    reason: str
    secondary: str | None = None
    candidates: list[str] = field(default_factory=list)
    approved_by: str | None = None
    approved_at: str | None = None
    note: str | None = None

    def dict(self) -> dict:
        return asdict(self)


def from_industry(basic_industry: str | None) -> Classification:
    bi = (basic_industry or "").strip()
    if not bi:
        return Classification(REVIEW, None, None, "NSE gives no basic industry for this company")
    if bi in fw.PROVISIONAL:
        return Classification(PROVISIONAL, fw.PROVISIONAL[bi], bi, f"NSE basic industry: {bi}")
    if bi in fw.REVIEW:
        c = list(fw.REVIEW[bi])
        return Classification(REVIEW, None, bi, f"NSE's “{bi}” covers {'several business models' if c else 'unrelated businesses'}", candidates=c)
    if bi in fw.BAND:
        return Classification(BAND, fw.BAND[bi], bi, f"NSE basic industry: {bi}")
    return Classification(BAND, fw.GENERAL, bi, f"No specific framework for “{bi}”")


def _stored(db: Session, stock_ids: list[str] | None = None) -> dict[str, dict]:
    where = "" if stock_ids is None else " where stock_id = any(:ids)"
    rows = db.execute(text("select stock_id, status, primary_model, secondary_model, note, approved_by, approved_at "
                           f"from company_business_models{where}"), {} if stock_ids is None else {"ids": stock_ids}).mappings()
    return {r["stock_id"]: dict(r) for r in rows}


def _apply(base: Classification, row: dict | None) -> Classification:
    if row is None:
        return base
    who = dict(approved_by=row["approved_by"], approved_at=row["approved_at"].isoformat(), note=row["note"])
    if row["status"] == REVIEW:
        return Classification(REVIEW, None, base.basic_industry, "Held for review by a person", candidates=base.candidates, **who)
    return Classification(CURATED, row["primary_model"], base.basic_industry, "Approved by a person", secondary=row["secondary_model"],
                          candidates=base.candidates, **who)


def classify(db: Session, stock_id: str, basic_industry: str | None) -> Classification:
    return _apply(from_industry(basic_industry), _stored(db, [stock_id]).get(stock_id))


def classify_all(db: Session) -> dict[str, Classification]:
    """Every active NSE stock, a person's decision over the industry's suggestion."""
    stored = _stored(db)
    return {sid: _apply(from_industry(bi), stored.get(sid)) for sid, bi in db.execute(text(
        "select id, basic_industry from stocks where coalesce(is_active, true) and exchange = 'NSE'")).all()}


def turnover_split(db: Session, stock_ids: list[str]) -> dict[str, list[dict]]:
    """{company: [{activity, share %, period}]} from the latest stored BRSR filing, largest first."""
    rows = db.execute(text(
        "select company_id, dimension, value_num, period_end from bie_facts where fact_type = 'business_activity' "
        "and company_id = any(:ids) and value_num is not null order by company_id, period_end desc, value_num desc"),
        {"ids": stock_ids}).all()
    out: dict[str, list[dict]] = {}
    for cid, name, share, period in rows:
        items = out.setdefault(cid, [])
        if (not items or items[0]["period"] == str(period)) and name not in {i["activity"] for i in items}:
            items.append({"activity": name, "share": round(float(share) * 100, 1), "period": str(period)})
    return out


# ── a person's decision ───────────────────────────────────────────────────────
class Invalid(ValueError):
    pass


def decide(db: Session, stock_id: str, by: str, primary: str | None, secondary: str | None = None, note: str | None = None) -> Classification:
    """Approve a business model (`primary`), or hold the company for review (`primary` None). Commits."""
    names = fw.models()
    for m in (primary, secondary):
        if m is not None and m not in names:
            raise Invalid(f"Unknown business model: {m}")
    if secondary is not None and (primary is None or secondary == primary):
        raise Invalid("The second business model needs a different first one")
    stock = db.execute(text("select isin, basic_industry from stocks where id = :i"), {"i": stock_id}).first()
    if stock is None:
        raise Invalid("Unknown stock")
    before = _stored(db, [stock_id]).get(stock_id)
    evidence = {"basic_industry": stock.basic_industry, "turnover": turnover_split(db, [stock_id]).get(stock_id, [])}
    after = {"status": CURATED if primary else REVIEW, "primary_model": primary, "secondary_model": secondary, "note": note}
    import json
    db.execute(text(
        "insert into company_business_models (stock_id, isin, status, primary_model, secondary_model, note, evidence, approved_by, approved_at) "
        "values (:s, :isin, :status, :primary_model, :secondary_model, :note, cast(:ev as jsonb), :by, :at) on conflict (stock_id) do update set "
        "isin = excluded.isin, status = excluded.status, primary_model = excluded.primary_model, secondary_model = excluded.secondary_model, "
        "note = excluded.note, evidence = excluded.evidence, approved_by = excluded.approved_by, approved_at = excluded.approved_at"),
        {"s": stock_id, "isin": stock.isin, **after, "ev": json.dumps(evidence), "by": by, "at": datetime.now(timezone.utc)})
    _audit(db, stock_id, "CHANGE" if before else "SET", before, after, by)
    db.commit()
    return classify(db, stock_id, stock.basic_industry)


def clear(db: Session, stock_id: str, by: str) -> None:
    """Drop a person's decision: the NSE industry's suggestion applies again. Commits."""
    before = _stored(db, [stock_id]).get(stock_id)
    if before is None:
        return
    db.execute(text("delete from company_business_models where stock_id = :s"), {"s": stock_id})
    _audit(db, stock_id, "CLEAR", before, None, by)
    db.commit()


def _audit(db: Session, stock_id: str, action: str, before: dict | None, after: dict | None, by: str) -> None:
    import json

    def j(d: dict | None) -> str | None:
        return None if d is None else json.dumps(d, default=str)
    db.execute(text("insert into company_business_model_audit (stock_id, action, before, after, by) "
                    "values (:s, :a, cast(:b as jsonb), cast(:n as jsonb), :by)"), {"s": stock_id, "a": action, "b": j(before), "n": j(after), "by": by})
