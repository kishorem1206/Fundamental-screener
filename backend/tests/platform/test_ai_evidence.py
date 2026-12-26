"""The commentary against the packet it was written from, on Lohia Corp's real figures (user, 26 Dec 2026)."""
from __future__ import annotations

import pytest

from app.llm import ai_evidence as ev

PACKET = {
    "scores": {"profitability": 88.6, "cash_flow": 92.4}, "years_of_data": 2,
    "key_metrics": {"ebitda_margin": 18.7, "pat_margin": 11.24, "roce": 43.8, "roe": 44.6, "fcf_to_pat": 152.33, "debt_to_equity": 0.2021, "pe_ratio": 22.2, "ev_to_ebitda": 15.15, "pb_ratio": 7.4311},
    "borrowings": {"latest_year_cr": 175.0, "year_before_cr": 237.0},
    "growth_not_measured": "From FY2025 to FY2026: sales +24.7%, net profit +63.6%, one year only.",
    "income": {"revenue": 1717.0}, "cash_flow": {"cfo": 325.0, "cfo_prior_year": 141.0, "cfo_yoy_pct": 130.5, "operating_profit": 321.0, "cfo_to_operating_profit_pct": 101.2},
    "latest_quarter": {"quarter_end": "2026-09-30", "sales": 594.0, "sales_yoy_pct": 42.1, "net_profit": 78.0, "tax_pct": 12.0, "net_profit_yoy_pct": 50.0},
    "recent_news": [{"headline": "Order book surges 93%"}],
    "peer_position": {"metrics": {"ebitda_margin": {"value": 18.7, "peer_median": 14.98, "percentile": 67}, "pe_ratio": {"value": 22.2, "peer_median": 93.43, "peer_aggregate": 99.58}}},
    "management_statements": [
        {"about": "revenue growth", "figures": [30.0, 35.0], "unit": "percent", "period": "FY27", "type": "MANAGEMENT_EXPECTATION", "scope": None, "words": "top-line growth of 30%, 35% this year"},
        {"about": "ebitda margin", "figures": [19.0, 21.0], "unit": "percent", "type": "INTERNAL_TARGET", "scope": None, "words": "19% to 21%, internal target of 20%"},
        {"about": "revenue", "figures": [30.0, 35.0], "unit": "crores", "period": "FY27", "type": "MANAGEMENT_EXPECTATION", "scope": "one part of the business, not the company",
         "words": "revenue from the recycling piece of machinery would be INR30 crores to INR35 crores"},
        {"about": "revenue", "figures": [2500.0], "unit": "INR crore", "type": "CAPACITY_POTENTIAL", "scope": "what present capacity can support, not a target", "words": "our current capacities are good for INR2,500 crores"},
        {"about": "pipeline", "figures": [13000.0], "unit": "INR crore", "type": "INQUIRY_PIPELINE", "scope": None, "words": "INR13,000 crores inquiry pipeline"}],
}
FACTS = {"net_debt": -123.0, "borrowings": 175.0, "borrowings_before": 237.0, "cfo": 325.0, "cfo_before": 141.0,
         "pe": 22.2, "pe_peers": 99.58, "ev_to_ebitda": 15.15, "ev_to_ebitda_peers": 57.92, "pb": 7.43, "pb_peers": 9.45}


def left(sentence: str, facts: dict = FACTS, packet: dict = PACKET) -> str | None:
    return ev.check({"executive_summary": sentence}, packet, facts)["executive_summary"]


@pytest.mark.parametrize("sentence", [
    "EBITDA margin of 18.7% and ROCE of 43.8% place the company above most peers.",
    "CFO rose to ₹325 Cr from ₹141 Cr, 101% of operating profit, and free cash flow is 152% of net profit.",
    "In Q2 FY27 sales grew 42.1% and net profit 50% on the same quarter a year earlier.",
    "Debt‑to‑equity is 0.20 and borrowings fell from ₹237 Cr to ₹175 Cr.",
    "Management expects sales growth of 30‑35% in FY27 and has its own target of 19‑21% for the EBITDA margin.",
    "The plants could make up to ₹2,500 Cr of revenue.",
    "The inquiry pipeline of ₹13,000 Cr is not an order book.",
    "The recycling machines may bring revenue of ₹30-35 Cr in FY27.",
    "Two years of accounts cannot show whether margins are stable.",
    "The company has net cash and no net debt.",
    "P/E of 22.2 is below the peer aggregate of 99.58.",
    "Growth is not measured beyond one year.",
])
def test_what_the_figures_support_stays(sentence):
    assert left(sentence) == sentence


@pytest.mark.parametrize("sentence, because", [
    ("Sales should reach ₹2,266 Cr.", "not among"),                                                    # worked out by the model
    ("The order book rose 93%.", "not among"),                                                           # only in a headline
    ("Operating profit of ₹1,717 Cr shows scale.", "not operating profit"),                              # sales called operating profit
    ("Sales and profit rose 42.1% and 50% respectively over the prior quarter.", "a year earlier"),      # GPT-OSS's own words
    ("Free cash flow exceeds net profit by 152%.", "share of the other figure"),
    ("Consistent margins point to a steady business.", "2 years"),
    ("Sustained high returns on capital.", "2 years"),
    ("Deleveraging adds to flexibility.", "more cash than borrowings"),
    ("Net debt of ₹175 Cr is easily carried.", None),
    ("An order book of ₹13,000 Cr gives visibility.", "inquiries"),
    ("Management has guided to revenue of ₹2,500 Cr.", None),
    ("Revenue is expected to reach ₹2,500 Cr.", "not a forecast"),
    ("Management guidance is an EBITDA margin of 19-21%.", "did not call this figure guidance"),
    ("The company will earn revenue of ₹30-35 Cr in FY27.", "one part of the business"),
    ("High valuation multiples relative to peers.", "below the peers'"),
    ("EBITDA margin falling below 12%.", "not a figure given for EBITDA margin"),
])
def test_what_they_do_not_support_goes(sentence, because):
    out = ev.check({"executive_summary": sentence}, PACKET, FACTS)
    assert out["executive_summary"] is None
    if because:
        assert because in out["_checks"][-1]["removed"][0]["computed"]


def test_better_cash_needs_a_year_to_compare_with():
    said = "Improving cash conversion supports the balance sheet."
    assert left(said) == said and left(said, {**FACTS, "cfo_before": None}) is None


def test_steady_is_allowed_with_enough_years():
    said = "Margins have been stable."
    assert left(said, packet={**PACKET, "years_of_data": 8}) == said


def test_kinds_tell_fact_from_inference_and_uncertainty():
    ai = {"bull_case": ["ROCE was 43.8% in FY26", "High returns suggest a good business", "Orders may slow"], "key_uncertainties": ["Growth beyond one year"]}
    assert ev.kinds(ai) == {"bull_case": ["FACT", "INFERENCE", "UNCERTAINTY"], "key_uncertainties": ["UNCERTAINTY"]}


def test_a_company_name_with_a_full_stop_does_not_cut_the_sentence():
    assert left("Voltas Ltd. will reach sales of ₹9,999 Cr.") is None


def test_a_low_multiple_is_no_upside():
    from app.llm.ai_schema import check_claims
    out = check_claims({"bull_case": ["Low valuation offers upside potential", "P/E of 22.2 is below the peers' 99.6"]}, {"valuation_view": "ATTRACTIVE", "years": 5})
    assert out["bull_case"] == ["P/E of 22.2 is below the peers' 99.6"]


@pytest.mark.parametrize("sentence", ["Attractive valuation multiples compared to peers", "The stock is attractively valued against its industry",
                                      "The current valuation is attractive on a relative basis"])
def test_below_the_peers_is_not_attractive_even_when_the_reports_reading_is(sentence):
    """Tanla, 26 Dec 2026: the report's own reading was ATTRACTIVE, the ground given was the peers."""
    from app.llm.ai_schema import check_claims
    assert check_claims({"bull_case": [sentence]}, {"valuation_view": "ATTRACTIVE", "years": 5})["bull_case"] == []


def test_an_improvement_does_not_break_a_good_reading():
    lines = ["Improvement in EBITDA and PAT margins", "Sustained high FCF generation", "A fall in the EBITDA margin", "Higher receivable days", "Increase in borrowings", "Revenue growth below the peers'"]
    out = ev.check({"thesis_breakers": lines}, PACKET, {**FACTS, "overall_score": 76.0})
    assert out["thesis_breakers"] == lines[2:] and out["_checks"][-1]["check"] == "breakers"
    assert ev.check({"thesis_breakers": lines}, PACKET, {**FACTS, "overall_score": 38.0})["thesis_breakers"] == lines      # for a weak one it would
    assert ev.check({"thesis_breakers": lines}, PACKET, FACTS)["thesis_breakers"] == lines


def test_one_parts_score_is_not_the_overall_one():
    """Lohia Corp, 26 Dec 2026: "an 88.6 overall score" was the score for profitability."""
    from app.llm.ai_schema import check_claims, in_words
    out = check_claims({"executive_summary": "Lohia Corp has an 88.6 overall score."}, {"scores": {"overall": 80.4, "profitability": 88.6}, "years": 5})
    assert out["executive_summary"] == "Lohia Corp has an 80.4 overall score."
    assert in_words({"executive_summary": "It has a net cash trend."})["executive_summary"] == "It has a net cash position."
    assert in_words({"executive_summary": "It has a net cash position implied by the net cash trend."})["executive_summary"] == "It has a net cash position."
