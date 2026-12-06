"""Per-user chart content: indicator templates (Phase 5), drawings (Phase 6), layouts (Phase 10). Only what the user
made is stored; never market values."""
from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.infrastructure.database.models import ChartDrawing, ChartIndicatorTemplate

MAX_NAME = 80


def _now() -> datetime:
    return datetime.now(timezone.utc)


def list_templates(db: Session, user_id: int) -> list[dict]:
    rows = db.execute(select(ChartIndicatorTemplate).where(ChartIndicatorTemplate.user_id == user_id).order_by(ChartIndicatorTemplate.name)).scalars()
    return [{"name": r.name, "specs": r.specs, "updated_at": r.updated_at.isoformat()} for r in rows]


def save_template(db: Session, user_id: int, name: str, specs: list) -> dict:
    name = (name or "").strip()[:MAX_NAME]
    if not name or not isinstance(specs, list):
        raise ValueError("a template needs a name and a list of indicators")
    row = db.execute(select(ChartIndicatorTemplate).where(ChartIndicatorTemplate.user_id == user_id, ChartIndicatorTemplate.name == name)).scalar_one_or_none()
    if row is None:
        row = ChartIndicatorTemplate(user_id=user_id, name=name, specs=specs, updated_at=_now())
        db.add(row)
    else:
        row.specs, row.updated_at = specs, _now()
    db.flush()
    return {"name": row.name, "specs": row.specs, "updated_at": row.updated_at.isoformat()}


def delete_template(db: Session, user_id: int, name: str) -> bool:
    row = db.execute(select(ChartIndicatorTemplate).where(ChartIndicatorTemplate.user_id == user_id, ChartIndicatorTemplate.name == name)).scalar_one_or_none()
    if row is None:
        return False
    db.delete(row)
    db.flush()
    return True


# ── drawings (Phase 6) ──────────────────────────────────────────────────────────────────────────────────────────────
KINDS = {"trendline", "ray", "hline", "vline", "channel", "rect", "fib_retracement", "fib_extension", "text", "arrow",
         "measure", "freehand", "regression"}
MAX_POINTS = 500


class VersionConflict(Exception):
    """The drawing changed elsewhere (another tab) since this copy was read."""


def _drawing(r: ChartDrawing) -> dict:
    return {"id": r.id, "stock_id": r.stock_id, "tf_scope": r.tf_scope, "kind": r.kind, "points": r.points, "style": r.style,
            "text": r.text, "locked": r.locked, "version": r.version, "updated_at": r.updated_at.isoformat()}


def list_drawings(db: Session, user_id: int, stock_id: str) -> list[dict]:
    rows = db.execute(select(ChartDrawing).where(ChartDrawing.user_id == user_id, ChartDrawing.stock_id == stock_id)
                      .order_by(ChartDrawing.updated_at)).scalars()
    return [_drawing(r) for r in rows]


def save_drawing(db: Session, user_id: int, d: dict) -> dict:
    """Create, or update when the stored version equals the one sent (else VersionConflict). Points must be
    [{t, p}] numbers: candle time and price, never pixels."""
    kind, pts, did = d.get("kind"), d.get("points"), str(d.get("id") or "")
    if kind not in KINDS or not did or not isinstance(pts, list) or not (1 <= len(pts) <= MAX_POINTS) or \
            not all(isinstance(x, dict) and isinstance(x.get("t"), (int, float)) and isinstance(x.get("p"), (int, float)) for x in pts):
        raise ValueError("a drawing needs an id, a known kind and points [{t, p}]")
    row = db.get(ChartDrawing, did)
    if row is not None and row.user_id != user_id:
        raise ValueError("not your drawing")
    if row is None:
        row = ChartDrawing(id=did, user_id=user_id, stock_id=str(d.get("stock_id")), version=1)
        db.add(row)
    else:
        if int(d.get("version") or 0) != row.version:
            raise VersionConflict(_drawing(row))
        row.version += 1
    row.tf_scope = str(d.get("tf_scope") or "all")
    row.kind, row.points, row.style = kind, [{"t": float(x["t"]), "p": float(x["p"])} for x in pts], d.get("style") or {}
    row.text = (d.get("text") or None) and str(d["text"])[:500]
    row.locked, row.updated_at = bool(d.get("locked")), _now()
    db.flush()
    return _drawing(row)


def delete_drawing(db: Session, user_id: int, drawing_id: str) -> bool:
    row = db.get(ChartDrawing, drawing_id)
    if row is None or row.user_id != user_id:
        return False
    db.delete(row)
    db.flush()
    return True
