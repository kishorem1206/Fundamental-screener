"""Tests for `concall_report_data._dedupe_guidance()` — pure function, no
DB needed (operates on already-fetched ManagementGuidance rows)."""
from __future__ import annotations

from app.infrastructure.database.models import ManagementGuidance
from app.fundamental.interpretation.concall_report_data import _dedupe_guidance


def _row(**kwargs):
    defaults = dict(
        metric="capex", category="Capital Allocation", period=None,
        guidance_type="quantitative", target_low=1200.0, target_high=1500.0,
        target_value=None, unit="crores",
        statement="Capex targeted for the full year is another INR1,200 crores to INR1,500 crores.",
        tone="positive", confidence="high", certainty="explicit", conditional=False, status="NEW",
    )
    defaults.update(kwargs)
    return ManagementGuidance(**defaults)


def test_exact_duplicate_collapses_to_one():
    rows = [_row(), _row()]
    result = _dedupe_guidance(rows)
    assert len(result) == 1


def test_unit_formatting_difference_still_collapses():
    """Real gap found live on GNFC: the same figure landed once as
    unit="crores" and once as unit="INR crores" across two extraction
    runs — a formatting difference, not a different number."""
    rows = [_row(unit="crores"), _row(unit="INR crores")]
    result = _dedupe_guidance(rows)
    assert len(result) == 1


def test_category_difference_still_collapses():
    """Same quote, same targets, different category tag across runs —
    still the same underlying guidance, not two."""
    rows = [_row(category="Capital Allocation"), _row(category="Operating")]
    result = _dedupe_guidance(rows)
    assert len(result) == 1


def test_different_targets_kept_separate():
    both = "Capex of INR1,200 crores to INR1,500 crores this year, and INR1,500 crores to INR1,800 crores the next."
    rows = [_row(target_low=1200.0, target_high=1500.0, statement=both), _row(target_low=1500.0, target_high=1800.0, statement=both)]
    result = _dedupe_guidance(rows)
    assert len(result) == 2


def test_different_metric_kept_separate_even_with_same_statement():
    both = "Capex and the price increase together are targeted at INR1,200 crores to INR1,500 crores."
    rows = [_row(metric="capex", statement=both), _row(metric="pricing", statement=both)]
    result = _dedupe_guidance(rows)
    assert len(result) == 2


def test_different_statement_kept_separate():
    rows = [_row(statement="Capex will be INR1,200 to INR1,500 crores."), _row(statement="We plan capex of INR1,200 to INR1,500 crores.")]
    result = _dedupe_guidance(rows)
    assert len(result) == 2
