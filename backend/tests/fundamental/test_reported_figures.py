"""Industry figures taken from what is already on file, so the Sector section stops saying "not measured" (23 Dec 2026)."""
from __future__ import annotations

import uuid
from datetime import date, datetime, timezone

import pytest

from app.fundamental.sectors import reported_figures as rf
from app.fundamental.sectors.ledger_bridge import inject_ledger_bridge
from app.infrastructure.database import metric_store
from app.infrastructure.database.models import Stock

SEP = date(2026, 9, 30)


def row(metric, unit, period, value, segment="company"):
    return (metric, unit, period, rf.when(period), float(value), "Key figures", 7, segment)


def by_metric(figures):
    return {f.metric: f for f in figures}


@pytest.mark.parametrize("metric, name, unit, value, kept", [
    ("capital_adequacy_ratio", "CRAR", "%", 22.4, True), ("capital_adequacy_ratio", "Cargo share", "%", 46.0, False),       # a port's "car…go"
    ("credit_cost", "Credit cost", "%", 1.8, True), ("credit_cost", "Credit Cost % (non-annualised)", "%", 0.99, False),
    ("gross_npa", "GNPA", "%", 1.79, True), ("gross_npa", "Gross NPA amount", "₹ Cr", 12.0, False),
    ("solvency_ratio", "Solvency ratio", "%", 197.0, True), ("sssg", "Like-for-Like Net EBITDA Margin", "%", 47.7, False),
    ("ebitda_per_tonne", "EBITDA/t", None, 21.6, False), ("ebitda_per_tonne", "EBITDA/ton", "Rs", 5999.0, True)])
def test_a_label_must_be_the_measure_itself(metric, name, unit, value, kept):
    got = rf._fits(rf.LEVELS[metric], name, unit, value)
    assert (got is not None) is kept
    assert metric != "solvency_ratio" or got == 1.97


def test_levels_growth_and_the_room_rate_come_from_one_table():
    out = by_metric(rf._figures([row("Occupancy", "%", "Q2FY27", 82), row("Standalone RevPAR", "₹/Night", "Q2FY27", 13860),
                                 row("Delivery volumes", "million tons", "Q2FY27", 7.92), row("Delivery volumes", "million tons", "Q2FY26", 7.91)], ""))
    assert out["occupancy_rate"].value == 82 and out["revpar"].value == 13860
    assert out["arr"].value == 16902 and out["arr"].calculated
    assert out["production_volume_growth"].value == 0.1 and out["production_volume_growth"].period == SEP


def test_one_month_is_not_a_years_growth():
    assert "production_volume_growth" not in by_metric(rf._figures([row("Coal production", "MT", "October FY 2026-27", 67.2), row("Coal production", "MT", "October FY 2025-26", 56.4)], ""))


def test_stores_counted_brand_by_brand_must_make_up_the_total():
    now, then = {SEP: 0.0}, date(2025, 9, 30)
    brands = {("store count", ""): {"zudio": {SEP: 999.0, then: 806.0}, "westside": {SEP: 311.0, then: 261.0}, "company": {SEP: 1342.0}}}
    del now
    (f,) = rf._added_up(brands, set())
    assert f.metric == "store_count_growth" and f.value == 22.8
    brands[("store count", "")]["company"] = {SEP: 2600.0}
    assert rf._added_up(brands, set()) == []


def test_ratios_stated_in_the_overview_need_their_year():
    text = "Key Ratios:[2]\nGNPA: 2.15% in FY26 vs 2.47% in FY25\nNIM: 2.9%\n\nFY27 Guidance\nCredit cost: 3.5% in FY27"
    out = by_metric(rf.from_overview(text))
    assert out["gross_npa"].value == 2.15 and out["gross_npa"].period == date(2026, 3, 31)
    assert "nim" not in out and "credit_cost" not in out


@pytest.fixture
def lender(db) -> str:
    now = datetime.now(timezone.utc)
    sid = f"TEST:{uuid.uuid4().hex[:10].upper()}"
    db.add(Stock(id=sid, symbol=sid[5:], exchange="TEST", company_name="Test Finance Ltd", is_active=True, created_at=now, updated_at=now))
    db.flush()
    return sid


def test_a_figure_is_stored_once_and_read_by_the_framework_with_its_source(db, lender, monkeypatch):
    figure = rf.Figure("capital_adequacy_ratio", 26.9, SEP, "%", "NSE_INVESTOR_PRESENTATION", "Company presentation: Highlights, page 4", "CRAR: 26.9 %")
    monkeypatch.setattr(rf, "collect", lambda *a: {"capital_adequacy_ratio": figure})
    assert rf.fill(db, lender, "Microfinance", ["capital_adequacy_ratio"]) == ["capital_adequacy_ratio"]
    assert rf.fill(db, lender, "Microfinance", ["capital_adequacy_ratio"]) == []          # nothing newer
    assert rf.fill(db, lender, "Microfinance", ["nim"]) == []                              # not a measure of this framework
    data = inject_ledger_bridge({}, db, lender, ["capital_adequacy_ratio"])
    assert data["_ledger_metrics"] == {"capital_adequacy_ratio": 26.9} and data["_ledger_notes"]["capital_adequacy_ratio"] == "September 2026, investor presentation"


def test_the_later_quarter_wins_over_an_older_figure_under_the_plain_name(db, lender):
    def put(key, period, value):
        metric_store.insert_metric_value(db, company_id=lender, metric_key=key, period=period, value=value, unit="%", source="NSE_INVESTOR_PRESENTATION", source_tier=1,
                                         reported_or_calculated="REPORTED", confidence="MEDIUM", statement_type="CONSOLIDATED")
    put("occupancy_rate", "2026-06-30", 70.0)
    put("qtr_hotels_occupancy", "2026-09-30", 82.0)
    assert inject_ledger_bridge({}, db, lender, ["occupancy_rate"])["_ledger_metrics"]["occupancy_rate"] == 82.0
