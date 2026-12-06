"""Per-user chart content: indicator templates (Phase 5), drawings (Phase 6), layouts (Phase 10). Only what the user
made is stored; never market values."""
from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.infrastructure.database.models import ChartIndicatorTemplate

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
