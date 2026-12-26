"""The commentary against the packet it was written from, on Lohia Corp's real figures (user, 26 Dec 2026)."""
from __future__ import annotations

import pytest

from app.llm import ai_evidence as ev

PACKET = {
    "scores": {"profitability": 88.6, "cash_flow": 92.4}, "years_of_data": 2,
    "key_metrics": {"ebitda_margin": 18.7, "pat_margin": 11.24, "roce": 43.8, "roe": 44.6, "fcf_to_pat": 152.33, "debt_to_equity": 0.2021, "pe_ratio": 22.2, "ev_to_ebitda": 15.15, "pb_ratio": 7.4311},
    "borrowings": {"latest_year_cr": 175.0, "year_before_cr": 237.0},
    "growth_not_measured": "From FY2025 to FY2026: sales +24.7%, net profit +63.6%, one year only.",
    "income": {"revenue": 1717.0}, "cash_flow": {"cfo": 325.0, "cfo_prior_year": 141.0, "cfo_yoy_pct": 130.5, "profit_before_working_capital_changes": 321.0, "cfo_to_profit_before_working_capital_changes_pct": 101.2},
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


# ── the review of FA-2026-000146 (user, 26 Dec 2026) ──
PLACED = {**PACKET, "net_cash_cr": 124, "peer_position": {"metrics": {
    "ebitda_margin": {"value": 18.7, "peer_median": 15.0, "place": "3rd of 7"}, "pat_margin": {"value": 11.2, "peer_median": 11.7, "place": "4th of 7"},
    "roce": {"value": 43.8, "peer_median": 15.4, "place": "1st of 7"}, "roe": {"value": 44.6, "peer_median": 12.9, "place": "1st of 7"},
    "fcf_to_pat": {"value": 152.3, "peer_median": 36.2, "place": "2nd of 7"}, "pe_ratio": {"value": 22.2, "peer_median": 93.4, "place": "lowest of 6", "peer_aggregate": 99.6}}}}


@pytest.mark.parametrize("sentence, because", [
    ("They target an EBITDA margin of 19\u201121% and anticipate a 30\u201135% revenue increase in the recycling segment.", "in rupees, not as a percentage"),
    ("Margins and returns are well above peer medians, placing the company in the top percentile for profitability and efficiency.", "efficiency is not compared"),
    ("The company is in the top percentile for ROCE.", "not percentiles"),
    ("The EBITDA margin of 18.7% is the highest among its peers.", "3rd of 7"),
    ("ROCE of 43.8% and an EBITDA margin of 18.7%, the best in the sector.", "3rd of 7"),
    ("Profitability is industry-leading.", "of 7 among the peers"),
    ("Free cash flow against profit ranks as the third-highest among peers.", "2nd of 7"),
    ("The company leads its peers.", "no measure"),
    ("High margins and returns above peers.", "pat margin is 11.2"),
    ("P/E of 22.2 against a peer aggregate of 99.58.", "not among the figures"),
    ("Net cash of 124%.", "not among the figures"),
])
def test_units_places_and_rounding(sentence, because):
    out = ev.check({"executive_summary": sentence}, PLACED, FACTS)
    assert out["executive_summary"] is None and because in out["_checks"][-1]["removed"][0]["computed"]


@pytest.mark.parametrize("sentence", [
    "ROCE of 43.8% and ROE of 44.6% are the highest among the peers.",
    "ROCE of 43.8% is the highest among the peers, while the EBITDA margin of 18.7% is above their median.",
    "The P/E of 22.2 is the lowest among its peers.",
    "Free cash flow is 152% of net profit, the second-highest among peers.",
    "The EBITDA margin is 3rd of 7 and above the peer median of 15.0%.",
    "Management expects revenue growth of 30-35% in FY27, with ₹30-35 crore from recycling machines.",
    "The company has net cash of ₹124 Cr.",
    "P/E of 22.2 is the lowest among peers, and the PAT margin of 11.2% is 4th highest of 7.",
    "Returns are well above the peer medians.",
    "Top-line growth of 30-35% is expected in FY27.",
])
def test_places_and_units_that_hold_stay(sentence):
    assert left(sentence, packet=PLACED) == sentence


def test_a_warning_level_must_be_within_reach():
    lines = ["P/E exceeding 99.6", "EBITDA margin falling below 15.0%", "Debt-to-equity rising above 0.31", "ROCE falling below 15.4%", "EBITDA margin below 19%", "Borrowings rising again"]
    packet = {**PLACED, "key_metrics": {**PACKET["key_metrics"], "debt_to_equity": 0.2}}
    known = {**packet, "peer_position": {"metrics": {**packet["peer_position"]["metrics"], "debt_to_equity": {"value": 0.2, "peer_median": 0.31, "place": "3rd of 7"}}}}
    out = ev.check({"thesis_breakers": lines}, known, FACTS)
    assert out["thesis_breakers"] == ["EBITDA margin falling below 15.0%", "Debt-to-equity rising above 0.31", "Borrowings rising again"]
    assert "too far" in out["_checks"][-1]["removed"][0]["computed"] and "already" in out["_checks"][-1]["removed"][-1]["computed"]


def test_a_saved_commentary_gets_the_same_rules_and_the_reports_rounding():
    from app.fundamental.pipeline.ai_context import as_printed
    ai = {"valuation_commentary": "The P/E of 22.2 is below the peer aggregate of 99.58.", "business_quality_assessment": "EBITDA margin 18.7% versus 14.98% median.",
          "management_execution": "Growth of 30-35% is expected. A 30-35% revenue increase in the recycling segment is expected.", "thesis_breakers": ["P/E exceeding 99.58", "EBITDA margin falling below 14.98% median"],
          "kinds": {"thesis_breakers": ["UNCERTAINTY", "UNCERTAINTY"]}}
    ai = as_printed(ai, {"sector_medians": {"ebitda_margin": 14.98, "pe_ratio": 93.43}, "pe_benchmark": {"aggregate": 99.58}})
    out = ev.check_saved(ai, PLACED)
    assert out["valuation_commentary"].endswith("99.6.") and "15.0% median" in out["business_quality_assessment"]
    assert out["management_execution"] == "Growth of 30-35% is expected."
    assert out["thesis_breakers"] == ["EBITDA margin falling below 15.0% median"] and out["kinds"]["thesis_breakers"] == ["UNCERTAINTY"]


def test_net_cash_is_no_trend():
    from app.llm.ai_schema import in_words
    assert in_words({"executive_summary": "Borrowings fell, and the debt trend is net cash."})["executive_summary"] == "Borrowings fell, and the company has net cash."


def test_a_ratio_is_rounded_once():
    from app.fundamental.calculations.cash_flow_intelligence.conversion import cfo_operating_profit_ratio
    assert f"{cfo_operating_profit_ratio(325.0, 321.0)['ratio_pct']:.1f}" == "101.2"


HALF = {**PACKET, "management_statements": [*PACKET["management_statements"], {
    "about": "revenue", "figures": [1200.0, 1300.0], "unit": "INR crore", "period": "H2 FY27", "type": "MANAGEMENT_EXPECTATION", "scope": "one half-year, not the full year",
    "words": "INR1,200 crores to INR1,300 crores would be the fair estimate for the second half"}]}


@pytest.mark.parametrize("sentence, kept", [
    ("Management expects recycling revenue of 30\u201335 Cr in FY27 and 1,200\u20131,300 Cr in H2 FY27.", False),
    ("Management expects recycling revenue of 30\u201335 Cr in FY27, and company revenue of 1,200\u20131,300 Cr in H2 FY27.", True),
    ("Management expects revenue of 1,200\u20131,300 Cr in H2 FY27 and 30\u201335 Cr from recycling machines in FY27.", True),
])
def test_a_company_figure_is_not_given_to_one_part(sentence, kept):
    out = ev.check({"executive_summary": sentence}, HALF, FACTS)
    assert (out["executive_summary"] is not None) is kept, out.get("_checks")


def test_the_same_note_is_written_once():
    from app.llm.ai_schema import _drop_sentences
    out = _drop_sentences({"executive_summary": "One bad. Two good."}, lambda s: "x" if "One" in s else None, "evidence", "Note.")
    out = _drop_sentences(out, lambda s: "y" if "Two" in s else None, "evidence", "Note.")
    assert len(out["_checks"]) == 1 and len(out["_checks"][0]["removed"]) == 2


@pytest.mark.parametrize("sentence, kept", [
    ("Sales have grown at 10% over three years and rose 25.4% YoY in the quarter.", True),
    ("Sales grew 10% a year over the last three years and 25.4% this year.", True),
    ("ROCE of 10% is over the 25.4% of its peers.", False),
])
def test_over_a_span_of_time_is_no_comparison(sentence, kept):
    from app.llm.ai_schema import check_facts
    assert (check_facts({"executive_summary": sentence}, {})["executive_summary"] is not None) is kept


@pytest.mark.parametrize("sentence, kept", [
    ("The company trades at a P/E of 22.2, the lowest among peers; its P/B of 7.43 is below the peer median of 9.45.", True),
    ("ROCE is high; the EBITDA margin is 18.7%, the best among peers.", False),
])
def test_a_ranking_word_belongs_to_what_stands_before_it(sentence, kept):
    assert (ev._wrong_place(sentence, {**ev.places_of(PLACED), "pb_ratio": "4th highest of 7"}) is None) is kept


@pytest.mark.parametrize("sentence, kept", [
    ("Management targets EBITDA margins of 19-21%, while noting that current capacity could support 2,500 Cr.", True),
    ("Management expects revenue of 2,500 Cr.", False),
    ("Management targets 2,500 Cr from current capacity.", False),
])
def test_capacity_is_judged_in_its_own_clause(sentence, kept):
    out = ev.check({"executive_summary": sentence}, HALF, FACTS)
    assert (out["executive_summary"] is not None) is kept, out.get("_checks")


def test_a_lender_is_not_given_its_cash_flow():
    from app.fundamental.pipeline.ai_context import for_a_lender
    out = for_a_lender({"cash_flow": {"cfo": 1}, "latest_quarter": {"sales": 2}, "peer_position": {"note": "n", "metrics": {"roe": {"value": 14.3}, "debt_to_equity": {"value": 0.98}}}})
    assert out == {"latest_quarter": {"sales": 2}, "peer_position": {"note": "n", "metrics": {"roe": {"value": 14.3}}}}
    assert "peer_position" not in for_a_lender({"peer_position": {"metrics": {"fcf_to_pat": {"value": 151}}}})
