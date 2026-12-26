"""The report-wide consistency audit and the parts of data quality."""
from __future__ import annotations

from types import SimpleNamespace

import pytest

from app.reporting.consistency import audit
from app.reporting.data_quality import detail

FY = "2026-03-31"


def _report(**metrics):
    m = {"latest_fy": "FY2026", "roce": 43.8, "pat_margin": 11.2, "cfo_latest": 325e7, "fcf_latest": 294e7, "roce_basis": "CONSOLIDATED", **metrics}
    full = {"id": "x", "overall_score": 80.4, "scores": {"overall": 80.4, "growth": 90.0}, "metrics": m, "sector_analysis": {"key_metrics": [{"name": "roce", "value": 43.8}]},
            "peers": {"company_metrics": {"roce": 43.8}}, "company_info": {"current_price": {"price": 470.0}},
            "score_breakdown": {"overall": 80.4, "total": 80.4, "adds_up": True, "rows": [{"key": "growth", "label": "Growth", "score": 90.0}]}}
    bundle = {"/pl-intelligence/NSE:X": {"statement_type": "CONSOLIDATED", "period": FY, "margins": {"pat_margin": 11.2}},
              "/balance-sheet-intelligence/NSE:X": {"statement_type": "CONSOLIDATED", "period": "2026-09-30", "derived_metrics": {"roce": 43.8, "roce_bridge": {"split": 32.2, "split_sheet": "2026-09-30", "split_formula": "EBIT ÷ capital employed"}}},
              "/cash-flow-intelligence/NSE:X": {"statement_type": "CONSOLIDATED", "period": FY, "free_cash_flow": {"reconciliation": {"cfo": 325.0, "reported_fcf": 294.0, "computed_fcf": 292.0, "definition": "with sales", "simple_definition": "without"}}}}
    return full, bundle


def _row(result, figure):
    return next(r for r in result["rows"] if r["figure"] == figure)


def test_what_agrees_and_what_is_another_thing():
    result = audit(*_report())
    assert result["status"] == "OK" and result["different"] == []
    assert _row(result, "PAT margin, latest year")["status"] == "SAME"            # "FY2026" and 2026-03-31 are one period
    for figure in ("ROCE", "Free cash flow"):                                    # two formulas: explained, not called an error
        row = _row(result, figure)
        assert row["status"] == "NOT_COMPARABLE" and "formula" in row["why"]


@pytest.mark.parametrize("wrong, figure", [({"pat_margin": 14.0}, "PAT margin, latest year"), ({"roce": 38.0}, "ROCE"), ({"cfo_latest": 300e7}, "Cash from operations"), ({"fcf_latest": 292e7}, "Free cash flow")])
def test_the_same_thing_with_two_values_is_a_fault(wrong, figure):
    result = audit(*_report(**wrong))
    assert result["status"] == "DIFFERENT" and result["different"] == [figure]


def test_two_overall_scores_are_a_fault():
    full, bundle = _report()
    full["overall_score"] = 80.6
    assert "Overall score" in audit(full, bundle)["different"]


def test_missing_is_left_out_and_never_compared_as_zero():
    row = _row(audit(*_report(roce=None)), "ROCE")
    assert all(p["place"] != "Metrics" for p in row["places"])
    assert audit({}, {})["status"] == "OK"


def test_every_place_says_its_unit_period_basis_source_and_formula():
    for row in audit(*_report())["rows"]:
        for place in row["places"]:
            assert set(place) == {"place", "value", "unit", "period", "basis", "source", "formula"}


def _analysis(years=2, **over):
    revenue = {f"{2027 - i}-03-31": 100.0 for i in range(1, years + 1)}
    given = dict(financial_data={"income": {"revenue": revenue}}, metrics={"_metric_sources": {"roce": "SCREENER", "roe": "SCREENER", "pb_ratio": "YAHOO"}}, sector_analysis={"sector_name": "Capital Goods", "sector_matched": True},
                 data_quality_score=77.8, confidence_score=68.4)
    return SimpleNamespace(**{**given, **over})


def _part(d, key):
    return next(p for p in d["parts"] if p["key"] == key)


def test_a_short_record_is_not_a_gap():
    d = detail(_analysis())
    assert _part(d, "history")["said"].startswith("2 of the 5 wanted") and "short record" in _part(d, "history")["said"]
    assert _part(d, "source")["said"].startswith("2 of 3 from filings")
    assert (d["data_quality"], d["confidence"]) == (78, 68)                      # no false precision
    assert d["data_quality_formula"] and d["confidence_formula"]


def test_old_accounts_and_disagreements_are_answered_apart():
    a = _analysis(financial_data={"income": {"revenue": {"2024-03-31": 100.0}}, "diagnostics": {"is_stale": True}},
                  metrics={"_metric_sources": {}, "_report_check": {"consistency": {"rows": [{"status": "SAME"}, {"status": "DIFFERENT"}, {"status": "ONE_PLACE"}]}}})
    d = detail(a)
    assert _part(d, "freshness")["level"] == "LOW" and _part(d, "formulas")["said"].startswith("1 of 2 agree")
    assert detail(_analysis(financial_data=None)) is None
