"""One check's outcome (plan Phase 2: deterministic validation, recorded in shadow mode).

Statuses:
  PASS                  the figures agree within the rounding allowance or the PASS band
  WARNING               they differ by less than the REJECT band, or the check could not run because a
                        component is missing (reason "not_checkable"): missing data is never a REJECT
  REJECT                they disagree beyond the REJECT band, or a unit is unknown ("unit_mismatch")
  REQUIRES_RETRIEVAL    the data is missing or stale and should be fetched again
In "record" mode nothing acts on a status; it is stored for review (fa_verification_results).
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field

PASS, WARNING, REJECT, REQUIRES_RETRY, REQUIRES_RETRIEVAL = "PASS", "WARNING", "REJECT", "REQUIRES_RETRY", "REQUIRES_RETRIEVAL"
STATUSES = (PASS, WARNING, REJECT, REQUIRES_RETRY, REQUIRES_RETRIEVAL)


@dataclass
class CheckResult:
    check: str
    status: str
    company_id: str
    statement_type: str | None = None
    period: str | None = None
    reason: str | None = None
    difference: float | None = None      # in crore for statement checks
    denominator: float | None = None
    ratio: float | None = None           # difference / denominator
    tolerance: float | None = None       # the PASS limit actually applied, in crore
    details: dict = field(default_factory=dict)

    def __post_init__(self):
        if self.status not in STATUSES:
            raise ValueError(f"unknown status {self.status}")

    def as_dict(self) -> dict:
        return asdict(self)
