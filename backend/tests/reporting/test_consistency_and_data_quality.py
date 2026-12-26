"""The report-wide consistency audit and the parts of data quality."""
from __future__ import annotations

from types import SimpleNamespace

import pytest

from app.reporting.consistency import audit
from app.reporting.data_quality import detail

FY = "2026-03-31"


def _report(key=None, **metrics):
    """A report with the few parts the cross-check reads. `key`: other values for the sector's key metrics."""
    m = {"latest_fy": "FY2026", "roce": 43.8, "pat_margin": 11.2, "pe_ratio": 45.0, "roce_basis": "CONSOLIDATED",
         "_metric_sources": {"pat_margin": "SCREENER", "ebitda_margin": "SCREENER"}, **metrics}
    shown = {"roce": m["roce"], "pat_margin": m["pat_margin"], "pe_ratio": m["pe_ratio"], **(key or {})}
    full = {"id": "x", "overall_score": 80.4, "scores": {"overall": 80.4, "growth": 90.0}, "metrics": m, "sector_analysis": {"key_metrics": [{"name": k, "value": v} for k, v in shown.items()]},
            "company_info": {"market_cap": 2237e7, "current_price": {"price": 1496.5, "session": "2026-12-24", "price_kind": "OFFICIAL_CLOSE", "source": "NSE"}},
            "score_breakdown": {"overall": 80.4, "total": 80.4, "adds_up": True, "rows": [{"key": "growth", "label": "Growth", "score": 90.0}]}}
    bundle = {"/pl-intelligence/NSE:X": {"statement_type": "CONSOLIDATED", "period": FY, "margins": {"pat_margin": 11.2}},
              "/premium/NSE:X": {"price_chart": {"1y": [{"date": "2026-12-24", "close": 1496.5}]}},
              "/balance-sheet-intelligence/NSE:X": {"statement_type": "CONSOLIDATED", "period": "2026-09-30", "derived_metrics": {"roce": 43.8, "roce_bridge": {"split": 32.2, "split_sheet": "2026-09-30", "split_formula": "EBIT ÷ capital employed"}}},
              "/cash-flow-intelligence/NSE:X": {"statement_type": "CONSOLIDATED", "period": FY, "free_cash_flow": {"reconciliation": {"cfo": 325.0, "reported_fcf": 294.0, "computed_fcf": 292.0, "definition": "with sales", "simple_definition": "without"}},
                                                "reconciliation": {"cash_bridge": {"cfo": 325.0}}}}
    return full, bundle


def _row(result, figure):
    return next(r for r in result["rows"] if r["figure"] == figure)


def test_what_agrees_and_what_is_another_thing():
    result = audit(*_report())
    assert result["status"] == "OK" and result["different"] == []
    assert _row(result, "Net margin, latest year")["status"] == "SAME"            # "FY2026" and 2026-03-31 are one period
    assert _row(result, "Free cash flow")["status"] == "NOT_COMPARABLE" and "formula" in _row(result, "Free cash flow")["why"]
    roce = _row(result, "ROCE")                                                    # Screener's ROCE agrees with itself; the split beside it is another measure
    assert roce["status"] == "SAME" and len(roce["groups"]) == 2 and "ROCE" in result["incomparable"]


@pytest.mark.parametrize("key, figure", [({"pat_margin": 14.0}, "Net margin, latest year"), ({"roce": 38.0}, "ROCE"), ({"pe_ratio": 44.9}, "P/E")])
def test_the_same_thing_with_two_values_is_a_fault(key, figure):
    result = audit(*_report(key))
    assert result["status"] == "DIFFERENT" and result["different"] == [figure] and result["discrepancies"] == 1
    assert result["matches"] == result["repeated"] - 1


def test_two_overall_scores_are_a_fault():
    full, bundle = _report()
    full["overall_score"] = 80.6
    assert "Overall score" in audit(full, bundle)["different"]


def test_missing_is_left_out_and_never_compared_as_zero():
    row = _row(audit(*_report(roce=None)), "ROCE")
    assert all(p["value"] for p in row["places"]) and audit({}, {})["status"] == "OK"


def test_no_allowance_in_percent_a_last_trade_is_not_the_close():
    """Krishna Defence: ₹1,490.00 last traded, ₹1,496.50 closed, 0.43% apart and counted as one figure."""
    full, bundle = _report()
    full["company_info"]["current_price"]["price"] = 1490.0
    assert audit(full, bundle)["different"] == ["Share price"]                      # called the close, it must be the close
    full["company_info"]["current_price"].update(price_kind="UNOFFICIAL", source="Yahoo Finance")
    result = audit(full, bundle)
    assert result["different"] == [] and "Share price" in result["incomparable"]    # called a last trade, it is another thing


@pytest.mark.parametrize("a, b, agree", [(11.24, 11.2, True), (11.26, 11.2, False), (11.2, 11.2, True)])
def test_rounding_is_allowed_only_to_the_precision_a_place_holds(a, b, agree):
    from app.reporting.consistency import _agree
    assert _agree([{"value": a, "digits": 2}, {"value": b, "digits": 1}]) is agree


def test_the_counts_come_from_one_place():
    from app.reporting.consistency import put_in, said
    full = put_in(*(lambda f, b: ({**f, "data_quality": {"parts": [{"key": "formulas", "said": "22 of 22 agree"}]}}, b))(*_report()))
    c = full["consistency"]
    assert c["matches"] + c["discrepancies"] == c["repeated"] == sum(g["places"] > 1 for r in c["rows"] for g in r["groups"])
    assert [p["said"] for p in full["data_quality"]["parts"]] == [said(c)] and said(c).startswith(f"{c['matches']} of {c['repeated']} figures")


def test_every_place_says_where_it_stands_and_what_it_is():
    for row in audit(*_report())["rows"]:
        for place in row["places"]:
            assert set(place) == {"block", "place", "value", "digits", "shown", "unit", "period", "basis", "source", "formula"} and place["block"].startswith("er-")


def _analysis(years=2, **over):
    revenue = {f"{2027 - i}-03-31": 100.0 for i in range(1, years + 1)}
    given = dict(financial_data={"income": {"revenue": revenue}}, metrics={"_metric_sources": {"roce": "SCREENER", "roe": "SCREENER", "pb_ratio": "YAHOO"}}, sector_analysis={"sector_name": "Capital Goods", "sector_matched": True},
                 data_quality_score=77.8, confidence_score=68.4)
    return SimpleNamespace(**{**given, **over})


def _part(d, key):
    return next(p for p in d["parts"] if p["key"] == key)


def test_a_short_record_is_not_a_gap():
    d = detail(_analysis())
    assert _part(d, "history")["said"].startswith("2 of the 5 wanted") and "begin with 2025-03-31" in _part(d, "history")["said"]
    assert _part(d, "source")["said"].startswith("2 of 3 from filings")
    assert (d["data_quality"], d["confidence"]) == (78, 68)                      # no false precision
    assert d["data_quality_formula"] and d["confidence_formula"]


def test_old_accounts_and_disagreements_are_answered_apart():
    counted = {"version": 2, "repeated": 2, "matches": 1, "discrepancies": 1, "incomparable": ["ROCE"]}
    a = _analysis(financial_data={"income": {"revenue": {"2024-03-31": 100.0}}, "diagnostics": {"is_stale": True}}, metrics={"_metric_sources": {}, "_report_check": {"consistency": counted}})
    d = detail(a)
    assert _part(d, "freshness")["level"] == "LOW" and _part(d, "formulas")["said"].startswith("1 of 2 figures") and _part(d, "formulas")["level"] == "LOW"
    assert detail(_analysis(financial_data=None)) is None
    old = detail(_analysis(metrics={"_metric_sources": {}, "_report_check": {"consistency": {"rows": [{"status": "SAME"}]}}}))
    assert not [p for p in old["parts"] if p["key"] == "formulas"]                 # counted by the old rule: not shown under the new one
