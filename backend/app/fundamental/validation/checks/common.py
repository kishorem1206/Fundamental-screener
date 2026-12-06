"""Shared by the statement checks: reading one statement source from the ledger, units, rounding, bands.

Statements are checked one source at a time (Screener, the app's source for statements), one statement type
and one period at a time: consolidated and standalone are never mixed, and two sources' figures are never
added together. Within the source the latest retrieved row of each line is used.
"""
from __future__ import annotations

from collections import defaultdict
from datetime import date

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.fundamental.validation.result import PASS, REJECT, WARNING, CheckResult

STATEMENT_SOURCE = "SCREENER"
SCREENER_PRECISION_CR = 1.0      # Screener prints whole crores
LOOKBACK_YEARS = 5

# Amount units the ledger uses, to crore. Anything else (%, x, days, or an unknown label) is not an amount.
_TO_CRORE = {"cr": 1.0, "crore": 1.0, "crores": 1.0, "lakh": 0.01, "lakhs": 0.01, "mn": 0.1, "million": 0.1,
             "bn": 100.0, "billion": 100.0, "inr": 1e-7, "rs": 1e-7}


def to_crore(value: float, unit: str | None) -> float | None:
    """The amount in crore, or None when the unit is not a known amount unit."""
    factor = _TO_CRORE.get((unit or "").strip().lower())
    return None if factor is None else float(value) * factor


def rounding_allowance(components: int, precision_cr: float = SCREENER_PRECISION_CR) -> float:
    """Half the printed precision per figure summed, at least 1 crore (3 Screener figures: 1.5 crore)."""
    return max(1.0, 0.5 * precision_cr * components)


def classify(difference: float, denominator: float | None, rounding: float, pass_pct: float, reject_pct: float | None) -> tuple[str, float | None, float]:
    """(status, ratio, pass limit). PASS within max(rounding, pass_pct of the denominator); WARNING up to
    reject_pct; REJECT beyond it (reject_pct None: never REJECT, the most is WARNING)."""
    if not denominator:
        return (PASS if difference <= rounding else WARNING), None, rounding
    ratio = difference / abs(denominator)
    limit = max(rounding, pass_pct * abs(denominator))
    if difference <= limit:
        return PASS, ratio, limit
    if reject_pct is None or ratio <= reject_pct:
        return WARNING, ratio, limit
    return REJECT, ratio, limit


Lines = dict[str, tuple[float, str]]     # metric_key -> (value as stored, unit)


def load_statements(db: Session, company_id: str, keys: tuple[str, ...], source: str = STATEMENT_SOURCE) -> dict[tuple[str, str], Lines]:
    """{(statement_type, period): {metric_key: (value, unit)}} for dated periods in the last LOOKBACK_YEARS."""
    rows = db.execute(text(
        "select distinct on (metric_key, period, statement_type) metric_key, period, statement_type, value, unit "
        "from fa_metric_data_points where company_id = :c and source = :s and metric_key = any(:k) "
        "order by metric_key, period, statement_type, retrieved_at desc"), {"c": company_id, "s": source, "k": list(keys)}).all()
    cutoff = date(date.today().year - LOOKBACK_YEARS, 1, 1).isoformat()
    out: dict[tuple[str, str], Lines] = defaultdict(dict)
    for key, period, stype, value, unit in rows:
        if len(period) == 10 and period[4] == "-" and period >= cutoff:
            out[(stype, period)][key] = (float(value), unit)
    return out


def amounts(lines: Lines, keys: tuple[str, ...]) -> tuple[dict[str, float] | None, list[str], list[str]]:
    """(amounts in crore, missing keys, keys whose unit is not an amount)."""
    missing = [k for k in keys if k not in lines]
    bad = [k for k in keys if k in lines and to_crore(*lines[k]) is None]
    if missing or bad:
        return None, missing, bad
    return {k: to_crore(*lines[k]) for k in keys}, [], []


def unusable(check: str, company_id: str, stype: str, period: str, missing: list[str], bad: list[str]) -> CheckResult:
    """A unit that is not an amount is a REJECT before any arithmetic; a missing line only a WARNING."""
    if bad:
        return CheckResult(check, REJECT, company_id, stype, period, reason="unit_mismatch", details={"units": bad})
    return CheckResult(check, WARNING, company_id, stype, period, reason="not_checkable", details={"missing": missing})
