"""Stored filing figures that cannot be right are withheld, not shown, flagged or scored (23 Dec 2026).

Found once the Sector tab began to show filing-based flags: SUZLON's 6.1 GW order book was stored as ₹6.1 Cr and raised a
false HIGH "Low Order Book"; RBLBANK had a 33.3% NIM, and a 13.42% gross NPA read by OCR beside Screener's 1.30%.
The rows stay in the ledger; the metric reads as missing. No replacement value is chosen."""
from __future__ import annotations

from sqlalchemy.orm import Session

from app.infrastructure.database import metric_store
from app.infrastructure.database.models import MetricDataPoint

# metric -> (lowest, highest) possible. Wide on purpose: only a misread falls outside. The highest real NIMs on file
# are about 20% (small-ticket lenders); every real order book on file is over 30% of a year's sales.
BOUNDS: dict[str, tuple[float | None, float | None]] = {"nim": (None, 25.0), "order_book_to_revenue": (0.02, None)}
OCR = "BSE_FILING_OCR"
_OCR_DISAGREEMENT = 2.0      # an OCR figure this many times another source's, for the same period, is not trusted


def problem(db: Session, metric: str, row: MetricDataPoint) -> str | None:
    """Why this row must not be used for `metric`, or None when it is usable."""
    value = float(row.value)
    low, high = BOUNDS.get(metric, (None, None))
    if (low is not None and value < low) or (high is not None and value > high):
        return f"{metric} of {value:g} is outside the possible range"
    if row.source == OCR and value > 0:
        others = [float(r.value) for r in metric_store.get_metric_history(db, row.company_id, row.metric_key, row.period,
                                                                          statement_type=row.statement_type)
                  if r.source != OCR and r.value is not None and float(r.value) > 0]
        if any(max(value / o, o / value) > _OCR_DISAGREEMENT for o in others):
            return f"{metric} read by OCR ({value:g}) disagrees with another source for {row.period}"
    return None
