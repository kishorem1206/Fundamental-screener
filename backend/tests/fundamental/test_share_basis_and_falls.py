"""Faults found on the bank and Tanla pages, 26 Dec 2026: a bonus read as new shares, and an old "in one quarter" that was a year."""
from __future__ import annotations

from types import SimpleNamespace

import pytest

from app.fundamental.calculations import historical_valuation as hv
from app.fundamental.calculations.bank_roe_engine import _share_history
from app.fundamental.calculations.promoter_holding import declines
from app.fundamental.interpretation.guidance_sense import label_for
from app.llm.ai_schema import check_claims
from app.reporting.data_quality import detail


class _Rows:
    def __init__(self, rows): self.rows = rows
    def query(self, *_): return self
    filter_by = order_by = lambda self, *a, **k: self
    def all(self): return self.rows


def _year(end, price, bvps, pb):
    return SimpleNamespace(period_end=end, price=price, price_date=end, pe=20.0, pb=pb, eps=45.0, eps_source="x", book_value_per_share=bvps, bvps_source="x")


def test_past_price_to_book_is_on_one_share_count(monkeypatch):
    """HDFC Bank gave one share for each held in August 2025: its price of March 2025 is on file halved, its book value was not."""
    monkeypatch.setattr(hv, "_book_values", lambda db, c: {"2025-03-31": 341.0, "2026-03-31": 380.8})
    rows = hv.past_years(_Rows([_year("2024-03-31", 724.0, 600.5, 1.21), _year("2025-03-31", 914.1, 682.1, 1.34), _year("2026-03-31", 731.6, 380.8, 1.92)]), "X")
    assert [r.pb for r in rows] == [None, 2.68, 1.92]                 # no figure on today's shares: blank, not the wrong one
    monkeypatch.setattr(hv, "_book_values", lambda db, c: None)
    assert hv.past_years(_Rows([_year("2025-03-31", 914.1, 682.1, 1.34)]), "X")[0].pb == 1.34


def test_a_bonus_is_not_a_rise_in_shares():
    equity = {"FY2025": 521789e7, "FY2026": 586059e7}
    assert _share_history(equity, {"FY2025": 341.0, "FY2026": 380.8})[-1]["yoy_pct"] == pytest.approx(0.6, abs=0.2)


def test_a_fall_over_a_year_is_not_a_fall_in_a_quarter():
    row = lambda end, pct: SimpleNamespace(period_end=end, promoter_pct=pct)
    assert declines([row("2019-03-31", 35.06), row("2020-03-31", 32.42)]) == []
    assert "2.64 percentage points in one quarter" in declines([row("2019-12-31", 35.06), row("2020-03-31", 32.42)])[0]["description"]


def test_how_far_off_a_figure_may_be_is_not_the_figure():
    said = "On GNPA, if we look through that, one would believe the crop should have the output, give or take a variance of about 3% to 5%."
    assert label_for("gnpa", said, [3.0, 5.0], "percent") is None
    assert label_for("gnpa", "We expect GNPA to stay at 1.2% to 1.4% next year.", [1.2, 1.4], "percent") == "gnpa"


def test_years_the_app_holds_are_not_a_short_record():
    a = SimpleNamespace(financial_data={"income": {"revenue": {f"FY{y}": 1.0 for y in (2023, 2024, 2025, 2026)}}}, metrics={"_metric_sources": {}}, sector_analysis={"sector_name": "Banks"}, data_quality_score=68.0, confidence_score=61.0)
    history = lambda *more: next(p["said"] for p in detail(a, *more)["parts"] if p["key"] == "history")
    assert "12 are on file now" in history(12) and "short record" not in history(12)
    assert "begin with FY2023" in history(4)


def test_a_multiple_gives_no_margin_of_safety():
    assert check_claims({"investment_thesis": ["A valuation of about 15x P/E offers a margin of safety if margins stabilize."]}, {"valuation_view": "ATTRACTIVE", "years": 5})["investment_thesis"] == []
