"""Phase 5: deterministic checks on the AI text (no second model). Sentences are taken from stored analyses:
TANLA FA-2026-000141 (Claude), and the false drops found while building the checks (ZYDUSLIFE, WABAG, ACE,
APOLLOHOSP, MUTHOOTFIN, SUZLON), which must be kept."""
from __future__ import annotations

import pytest

from app.llm import client as llm
from app.llm.ai_schema import check_peer_claims, check_unsupported_valuation
from app.fundamental.pipeline import orchestrator as orch

TANLA_PCT = {"revenue_cagr_3y": 43, "ebitda_margin": 86, "pat_margin": 86, "roce": 100, "roe": 100, "fcf_to_pat": 71}
A11 = "The business earns solid returns with ROCE of 26% and ROE of 21.4%, but its EBITDA margin of 16.4% is modest for a software products company."
A12 = "A valuation of about 15x P/E and 10x EV/EBITDA offers a margin of safety if margins stabilize."


def _peer(sentence: str, pct: dict = TANLA_PCT) -> bool:
    """True if the sentence is dropped."""
    out = check_peer_claims({"key_risks": [sentence]}, pct)
    return out["key_risks"] == []


def _val(sentence: str, has_range: bool = False) -> bool:
    out = check_unsupported_valuation({"key_risks": [sentence]}, has_range)
    return out["key_risks"] == []


def test_a11_modest_margin_at_86th_percentile_is_removed_and_recorded():
    out = check_peer_claims({"business_quality_assessment": A11 + " Client concentration is unavailable."}, TANLA_PCT)
    assert out["business_quality_assessment"] == "Client concentration is unavailable."
    (c,) = out["_checks"]
    assert c["check"] == "peer_claim" and c["removed"][0]["computed"] == 'ebitda margin at the 86th peer percentile, called "modest"'


@pytest.mark.parametrize("sentence", [
    # Phase 4 Opus answer: agrees with the ranks
    "Returns are the strongest among the named peers, with ROCE of 26% and ROE of 21.4% both at the 100th percentile, and EBITDA and PAT margins sit at the 86th percentile.",
    "The 3-year revenue CAGR of 10% trails the peer median of 12% (43rd percentile).",
    # ZYDUSLIFE FA-103: "weak" is about cash generation, and the ROCE part is a trend
    "Zydus Lifesciences shows solid profitability and a strong balance sheet but is hampered by weak cash generation and deteriorating ROCE, leading to a fair investment outlook.",
    # an absolute statement names no comparison (WABAG FA-069, revenue growth at the 17th percentile)
    "Strong revenue growth",
    # hypothetical
    "EBITDA margin could look modest against peers if pricing weakens.",
])
def test_sentences_that_agree_or_make_no_peer_claim_are_kept(sentence):
    assert not _peer(sentence, {**TANLA_PCT, "revenue_cagr_3y": 17})


@pytest.mark.parametrize("sentence, pct", [
    ("Revenue growth lags peers.", {"revenue_cagr_3y": 80}),
    ("ROCE is strong relative to the sector.", {"roce": 20}),
    ("PAT margin is below the peer median.", {"pat_margin": 90}),
    ("EBITDA and PAT margins are thin for an industry this profitable.", {"ebitda_margin": 86}),
])
def test_relative_words_against_the_rank_are_removed(sentence, pct):
    assert _peer(sentence, pct)


def test_middle_ranks_and_valuation_multiples_are_not_judged():
    assert not _peer("Revenue growth lags peers.", {"revenue_cagr_3y": 43})
    assert not _peer("P/E is weak compared with peers.", {"pe_ratio": 90})
    assert check_peer_claims({"key_risks": ["x"]}, {}) == {"key_risks": ["x"]}


def test_a12_margin_of_safety_is_removed():
    assert _val(A12)
    assert _val("Valuation discount provides margin of safety")                         # TANLA FA-042


@pytest.mark.parametrize("sentence", [
    "The company's valuation is significantly higher than the fair value based on its growth and profitability metrics.",
    "PE of 81 and EV/EBITDA 36.7 place the stock in the very expensive range, likely above intrinsic value.",
    "The current valuation is very expensive compared to historical averages and fair value estimates.",
    "Shares offer 25% upside from here.",
    "A price target of ₹900 looks achievable.",
])
def test_claims_needing_a_valuation_the_model_was_not_given_are_removed(sentence):
    assert _val(sentence)


@pytest.mark.parametrize("sentence", [
    "Valuation multiples (33x P/E, 26x EV/EBITDA, 7.4x P/B) leave little margin of safety if growth or margins disappoint",   # ACE
    "Very high valuation with almost no margin of safety",                                                                    # APOLLOHOSP
    "PE of 8.17 and PB of 2.28 are below sector averages, suggesting the stock is undervalued relative to its earnings and book value.",  # MUTHOOTFIN
    "With a PE of 16.9 and EV/EBITDA of 16.9, the stock trades at a reasonable multiple, suggesting fair value within the capital goods space.",  # SUZLON
    "Sustained revenue acceleration could drive a rerating toward peer multiples, given the large P/E gap.",
])
def test_cautions_and_supported_relative_valuation_are_kept(sentence):
    assert not _val(sentence)


def test_with_a_valuation_range_nothing_is_removed():
    assert not _val(A12, has_range=True)


def test_text_field_emptied_by_removal_becomes_none():
    out = check_unsupported_valuation({"valuation_commentary": A12}, False)
    assert out["valuation_commentary"] is None and out["_checks"][0]["check"] == "valuation_claim"


def test_pipeline_applies_both_checks_with_the_stored_ranks(monkeypatch):
    answer = {"rating": "GOOD", "conviction": "MEDIUM", "business_quality_assessment": A11, "investment_thesis": [A12, "Net cash."],
              "bull_case": [], "bear_case": [], "key_risks": [], "key_catalysts": [], "monitoring_points": []}
    monkeypatch.setattr(llm.config, "llm_primary", "groq")
    monkeypatch.setattr(llm.llm_client, "chat_json", lambda *a, **k: dict(answer))
    out = orch._run_ai_analysis(company_info={"company_name": "Tanla"}, metrics={}, scores={"overall": 70},
                                sector_analysis={"sector_name": "Information Technology"},
                                peers={"company_percentiles": TANLA_PCT}, risks=[], catalysts=[])
    assert out["business_quality_assessment"] is None and out["investment_thesis"] == ["Net cash."]
    assert {c["check"] for c in out["_checks"]} == {"peer_claim", "valuation_claim"}
