"""Write a run's results to fa_verification_results (one row per result, sharing run_id)."""
from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.infrastructure.database.models import VerificationResult
from app.fundamental.validation.result import CheckResult


def save(db: Session, run_id: str, results: list[CheckResult], *, mode: str, analysis_id: str | None = None) -> int:
    now = datetime.now(timezone.utc)
    db.bulk_insert_mappings(VerificationResult, [{
        "run_id": run_id, "company_id": r.company_id, "analysis_id": analysis_id, "check_name": r.check, "status": r.status,
        "reason": r.reason, "statement_type": r.statement_type, "period": r.period, "difference": r.difference,
        "denominator": r.denominator, "ratio": r.ratio, "tolerance": r.tolerance, "details": r.details or None,
        "mode": mode, "created_at": now} for r in results])
    db.commit()
    return len(results)
