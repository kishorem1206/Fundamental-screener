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


def test_the_same_target_said_twice_in_other_words_is_one_row():
    rows = [_row(statement="Capex will be INR1,200 to INR1,500 crores."), _row(statement="We plan capex of INR1,200 to INR1,500 crores.")]
    result = _dedupe_guidance(rows)
    assert len(result) == 1 and result[0].times_said == 2


def test_a_figure_inside_a_range_is_the_same_target_under_the_more_careful_kind():
    """Lohia Corp's margin stood three times: 19-21% (expectation), 19-21% and 20% (own target)."""
    m = dict(metric="ebitda_margin", unit="percent")
    rows = [_row(**m, target_low=19.0, target_high=21.0, statement="As far as the EBITDA margins are concerned, we should look at somewhere in the range of 19% to 21%."),
            _row(**m, target_low=20.0, target_high=20.0, statement="At a sustainable level, we internally take 20% as our EBITDA margin.")]
    (only,) = _dedupe_guidance(rows)
    assert (float(only.target_low), float(only.target_high), only.kind, only.times_said) == (19.0, 21.0, "INTERNAL_TARGET", 2)


def test_two_parts_of_a_business_are_not_merged():
    m = dict(metric="revenue", unit="INR crores", period="FY27")
    rows = [_row(**m, target_low=30.0, target_high=35.0, statement="Total revenue from the recycling piece would be INR30 crores to INR35 crores in FY27."),
            _row(**m, target_low=None, target_high=None, target_value=35.0, statement="Printing presses should give revenue of INR35 crores in FY27."),
            _row(**m, target_low=None, target_high=None, target_value=35.0, statement="On recycling we are looking at FY27 revenue of INR35 crores.")]
    assert len(_dedupe_guidance(rows, {"revenue": 1717.0})) == 2


def test_that_revenue_is_what_was_named_before_it():
    said = "I mean, we are very confident of doubling that revenue next year."
    row = _row(metric="revenue", guidance_type="qualitative", target_low=None, target_high=None, unit=None, statement=said, utterance_id="u3", quarter="Q2 FY27")
    before = ["What growth can we see in this? What revenue can you expect from this segment?",
              "This year we expect that the total revenue from the recycling piece of machinery would be around INR30 crores to INR35 crores."]
    (g,) = _dedupe_guidance([row], {"revenue": 1717.0}, {"u3": {"speaker": "A. Agarwal", "before": before}})
    assert "recycling" in g.refers_to and "not of the company" in g.scope and g.period == "FY28" and g.speaker == "A. Agarwal"
    (alone,) = _dedupe_guidance([_row(metric="revenue", guidance_type="qualitative", target_low=None, target_high=None, unit=None, statement=said)], {"revenue": 1717.0})
    assert alone.refers_to is None and alone.scope == "the words do not say of what"


def test_an_unnamed_half_year_figure_is_the_halfs_sales():
    said = "Between 45% to 47% gets executed in the first half. We did around INR1,100 crores in first half. So, we believe that INR1,200 crores to INR1,300 crores would be the fair estimate for the second half."
    (g,) = _dedupe_guidance([_row(metric="other", target_low=1200.0, target_high=1300.0, period="H2", quarter="Q2 FY27", statement=said)], {"revenue": 1717.0})
    assert (g.metric, g.period, g.scope) == ("revenue", "H2 FY27", "one half-year, not the full year")
