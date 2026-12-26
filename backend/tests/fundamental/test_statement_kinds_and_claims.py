"""What a management statement is, and what a commentary may claim (user, 26 Dec 2026)."""
from __future__ import annotations

from types import SimpleNamespace

import pytest

from app.fundamental.interpretation.guidance_sense import KINDS, kind_for, period_for, scope_for
from app.fundamental.calculations.historical_valuation import past_years
from app.fundamental.pipeline.full_analysis_service import _full_windows_only
from app.llm.ai_schema import check_claims
from app.reporting.governance import _with_departures

# Lohia Corp's own words on its November 2026 call
@pytest.mark.parametrize("metric, figures, said, kind", [
    ("pipeline", [13000.0], "I believe we would be sitting at around INR13,000 crores inquiry pipeline for all the machines put together.", "INQUIRY_PIPELINE"),
    ("revenue", [2500.0], "Our current capacities are good to serve us to a revenue of, let's say, INR2,500 crores.", "CAPACITY_POTENTIAL"),
    ("ebitda_margin", [20.0], "Otherwise, at a sustainable level, we internally take 20% as our EBITDA margin.", "INTERNAL_TARGET"),
    ("ebitda_margin", [19.0, 21.0], "So, unless we see further headwinds, we believe that 19% to 21%, internal target of 20% of EBITDA is a doable target for us.", "INTERNAL_TARGET"),
    ("other", [1200.0, 1300.0], "So, we believe that INR1,200 crores to INR1,300 crores would be the fair estimate for the second half.", "MANAGEMENT_EXPECTATION"),
    ("revenue_growth", [2.5, 4.0], "Our FY27 growth guidance is now 2.5% to 4%.", "FORMAL_GUIDANCE"),
    ("revenue_growth", [10.0], "We are not giving any guidance, but 10% should be possible.", "MANAGEMENT_EXPECTATION"),
    ("revenue_growth", [15.0], "If the monsoon is normal, we expect 15% growth.", "CONDITIONAL_OUTLOOK"),
    ("ebitda_margin", [16.0], "Last year, our operating margin was 16%.", "HISTORICAL_FACT"),
    ("order_book", [1994.0], "The order book stood at INR1,994 crores.", "ORDER_BOOK"),
    ("capacity", [], "And apart from that, we have plans to add a big, large assembly space within the complex.", "GENERAL_COMMENTARY"),
])
def test_kind_of_statement(metric, figures, said, kind):
    assert kind_for(metric, said, figures) == kind and kind in KINDS


def test_half_year_and_one_product_line_are_not_the_company():
    assert period_for("INR1,200 crores to INR1,300 crores would be the fair estimate for the second half.", [1200.0, 1300.0], "H2", "Q2 FY27") == "H2 FY27"
    assert scope_for("revenue", "INR30 crores, INR35 crores is spare business.", [30.0, 35.0], "INR crores", 1717.0) == "one part of the business, not the company"


FAIR = {"valuation_view": "FAIR", "order_book_low": True, "years": 2, "scores": {"cash_flow": 92.4}}


def _one(sentence: str, facts: dict = FAIR) -> str | None:
    return check_claims({"growth_outlook": sentence}, facts)["growth_outlook"]


@pytest.mark.parametrize("sentence, left", [
    ("The company has high margins, a 44.6% ROE and 43.8% ROCE, indicating a robust business model and competitive moat, though the low order book may limit upside.",
     "The company has high margins, a 44.6% ROE and 43.8% ROCE, though the low order book may limit upside."),
    ("It trades at a P/E of 22.2, below the peer median of 93.4, indicating attractive multiples relative to peers.", "It trades at a P/E of 22.2, below the peer median of 93.4."),
    ("With a 30% revenue CAGR, growth appears sustainable.", None),
    ("Improving margins and expanding order book potential", None),
    ("The stock is undervalued against its earnings.", None),
    ("Cash generation is strong, making it a cautiously attractive play.", None),
    # kept: doubts, unknowns, facts
    ("Falling returns raise concerns about the sustainability of growth.", "Falling returns raise concerns about the sustainability of growth."),
    ("Its moat is unclear from the figures given.", "Its moat is unclear from the figures given."),
    ("The low order book limits what can be said of next year.", "The low order book limits what can be said of next year."),
    ("Sustained high revenue growth (92% CAGR)", "Sustained high revenue growth (92% CAGR)"),
])
def test_claims_without_ground(sentence, left):
    assert _one(sentence) == left


@pytest.mark.parametrize("claim", ["The stock is overpriced relative to its fundamentals.", "High valuation may not be justified.", "Brand strength supports premium pricing."])
def test_a_verdict_on_the_price_or_on_the_brand_is_taken_out(claim):
    assert check_claims({"bull_case": [claim, "Low debt keeps financial risk small."]}, FAIR)["bull_case"] == ["Low debt keeps financial risk small."]


def test_attractive_is_allowed_only_with_the_reports_own_reading():
    said = "Attractive valuation metrics (P/E 17)"
    assert _one(said, {"valuation_view": "ATTRACTIVE"}) == said and _one(said, {"valuation_view": "FAIR"}) is None


def test_a_score_quoted_before_the_last_step_is_corrected_and_a_short_record_lowers_conviction():
    out = check_claims({"executive_summary": "It has a 100% cash‑flow score and a quarterly growth score of 93.1.", "conviction": "HIGH", "confidence": 0.9}, FAIR | {"scores": {"cash_flow": 92.4, "growth": 80.0}})
    assert out["executive_summary"] == "It has a 92.4 cash‑flow score and a quarterly growth score of 93.1."
    assert (out["conviction"], out["confidence"]) == ("LOW", 0.5)
    assert check_claims(out, FAIR | {"scores": {"cash_flow": 92.4, "growth": 80.0}}) == out      # safe to run again


def test_no_commentary_is_left_alone():
    assert check_claims(None, FAIR) is None and check_claims({"unavailable": "x"}, FAIR) == {"unavailable": "x"}


def test_old_reports_lose_averages_of_too_few_years():
    m = {"data_years": 2, "roce_series": {"a": 1, "b": 2}, "roce_3y_avg": 1.5, "roce_trend": "IMPROVING", "d_e_series": {"a": 1, "b": 1, "c": 1}, "debt_to_equity_3y_avg": 1.0, "debt_to_equity_5y_avg": 1.0, "debt_trend": "STABLE", "roe": 9.0}
    out = _full_windows_only(m)
    assert (out["roce_3y_avg"], out["roce_trend"], out["debt_to_equity_3y_avg"], out["debt_to_equity_5y_avg"], out["debt_trend"], out["roe"]) == (None, "INSUFFICIENT_DATA", 1.0, None, "STABLE", 9.0)
    assert m["roce_3y_avg"] == 1.5


def test_a_year_that_ended_before_the_listing_has_no_pe(monkeypatch):
    monkeypatch.setattr("app.fundamental.calculations.historical_valuation._book_values", lambda *_: None)   # no statements on file
    row = lambda end, day: SimpleNamespace(period_end=end, eps=11.0, eps_source="SCREENER", book_value_per_share=34.8, bvps_source="SCREENER", price=535.0, price_date=day, pe=48.3, pb=15.4)

    class Db:
        def query(self, *_): return self
        filter_by = order_by = lambda self, *a, **k: self
        def all(self): return [row("2025-03-31", "2026-07-31"), row("2026-03-31", "2026-03-30")]

    first, second = past_years(Db(), "NSE:X")
    assert (first.pe, first.price, first.eps) == (None, None, 11.0) and second.pe == 48.3


def test_a_director_who_left_after_the_filing_is_marked():
    board = {"period": "2026-09-30", "directors": [{"name": "Mr RAJENDRA KUMAR ARYA"}, {"name": "Mr RAJ KUMAR LOHIA"}]}
    out = _with_departures(board, [{"date": "2026-11-05", "kind": "Resignation of Director/KMP/SMP", "text": "Resignation of Director/KMP/SMP"},
                                   {"date": "2026-11-04", "kind": "Cessation", "text": "Cessation of  Rajendra Kumar Arya as Executive Director"}])
    assert [d["left"] for d in out["directors"]] == ["2026-11-04", None] and out["unnamed_departures"] == ["2026-11-05"]
