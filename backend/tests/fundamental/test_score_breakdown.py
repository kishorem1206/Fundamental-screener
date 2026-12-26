"""The score explained part by part (user, 26 Dec 2026): the explanation must add up to the score, for every kind of company."""
from __future__ import annotations

import random

import pytest

from app.fundamental.calculations.score_breakdown import build, rule_text
from app.fundamental.calculations.score_refinement import apply_score_refinement
from app.fundamental.calculations.scoring import _DIRECTION_POINTS, compute_scores

RANGES = {"revenue_cagr_3y": (-20, 60), "pat_cagr_3y": (-50, 90), "eps_cagr_3y": (-50, 90), "fcf_cagr_3y": (-50, 90), "ebitda_margin": (-20, 60), "pat_margin": (-20, 40), "roe": (-20, 50),
          "roce": (-20, 60), "roa": (-2, 8), "cfo_to_pat": (-100, 200), "fcf_to_pat": (-100, 200), "fcf_margin": (-20, 30), "debt_to_equity": (0, 25), "interest_coverage": (-1, 40),
          "current_ratio": (0, 5), "asset_turnover": (0, 4), "inventory_days": (0, 400), "receivable_days": (0, 300), "pe_ratio": (-5, 150), "ev_to_ebitda": (-3, 60), "pb_ratio": (-1, 20),
          "fcf_yield": (-10, 15), "cost_to_income_ratio": (20, 95), "nim": (1, 15), "ev_to_sales": (-1, 40)}
CF = {"conversion": {"latest": {"band": "~100%"}}, "archetype": {"classification": "CASH_HARVEST"}, "volatility": {"classification": "VOLATILE_CFO"},
      "risk_flags": [{"flag_id": "LOW_CFO_CONVERSION", "status": "TRIGGERED"}]}
BS = {"archetype": {"classification": "MIDDLE"}, "risk_flags": []}
PL = {"score": {"master_pl_score": 90.62, "components": {"M1": 70.0, "M2": 100.0, "M3": None, "M4": 100.0, "M5": 100.0}, "weights": {"M1": .25, "M2": .2, "M3": .2, "M4": .2, "M5": .15}}}


def test_a_direction_scored_from_two_years_says_so():
    m = {"ebitda_margin": 18.7, "ebitda_margin_trend": "STRONGLY_IMPROVING", "ebitda_margin_series": {"FY2025": 16.1, "FY2026": 18.7}}
    step = lambda m: next(r for r in build(compute_scores(m, "Capital Goods"), m, "Capital Goods")["rows"] if r["key"] == "profitability")["steps"][0]  # noqa: E731
    assert "two years" in step(m)["old_rule"]
    assert "old_rule" not in step(m | {"ebitda_margin_series": {"FY2024": 15.0, "FY2025": 16.1, "FY2026": 18.7}})


@pytest.mark.parametrize("sector", ["Capital Goods", "Banks", "NBFCs", "Insurance", "Fintech", "No such sector"])
def test_the_parts_add_up_to_the_score_for_any_figures(sector):
    rng = random.Random(sector)
    for _ in range(400):
        m = {k: round(rng.uniform(*r), 2) for k, r in RANGES.items() if rng.random() > .3}
        for k in ("ebitda_margin", "pat_margin", "roe", "roce", "roa"):
            m[f"{k}_trend"] = rng.choice([None, "INSUFFICIENT_DATA", *_DIRECTION_POINTS])
        if rng.random() > .5:
            m |= {"quarterly_growth_score": 71.2, "quarterly_growth_pct": {"revenue": 12.0, "pat": 20.0}, "quarterly_growth_scores": {"revenue": 66.0, "pat": 90.0}}
        scores = apply_score_refinement(compute_scores(m, sector), rng.choice([PL, None]), rng.choice([BS, None]), rng.choice([CF, None]), {"penalty": rng.choice([0.0, 6.0]), "flags": []})
        b = build(scores, m, sector)
        assert b["adds_up"], (m, scores, b)
        for row in b["rows"]:
            if row["parts"]:
                assert sum(p["share"] for p in row["parts"]) == pytest.approx(100, abs=.3) and sum(p["points"] for p in row["parts"]) == pytest.approx(row["average"], abs=.35)
                if row["steps"] and not row["capped"]:
                    assert row["average"] + sum(s["points"] for s in row["steps"]) == pytest.approx(row["score"], abs=.35) or row["score"] in (0.0, 100.0)


def test_each_part_carries_its_figure_score_share_and_rule():
    m = {"ebitda_margin": 18.7, "pat_margin": 11.23, "roe": 44.6, "roce": 43.8}
    b = build(compute_scores(m, "Capital Goods"), m, "Capital Goods")
    row = next(r for r in b["rows"] if r["key"] == "profitability")
    first = row["parts"][0]
    assert (first["label"], first["value"], first["score"], first["share"], first["rule"]) == ("EBITDA margin", "18.7%", 76.1, 30.0, "15% scores 65 and 20% scores 80")
    assert [p["score"] for p in row["parts"][2:]] == [100, 100]


def test_growth_not_measured_is_left_out_and_its_share_spread():
    m = {"roe": 20.0, "roce": 20.0}
    b = build(compute_scores(m, ""), m, "")
    growth = next(r for r in b["rows"] if r["key"] == "growth")
    assert growth["score"] is None and growth["points"] == 0 and "Not measured" in growth["note"]
    assert sum(r["share"] for r in b["rows"]) == pytest.approx(100, abs=.3)


def test_the_second_look_says_what_it_is_made_of_or_that_it_was_not_kept():
    m = {"cfo_to_pat": 168.0, "fcf_to_pat": 152.0, "fcf_margin": 17.0}
    scores = apply_score_refinement(compute_scores(m, ""), None, None, CF, None)
    step = next(r for r in build(scores, m, "")["rows"] if r["key"] == "cash_flow")["steps"][0]
    assert step["parts"][1]["value"] == "good cash, little reinvestment needed" and step["flags"] == ["cash flow low against profit before working-capital changes"] and step["flag_points"] == 5.0
    old = {**scores, "refinement": {k: ({a: b for a, b in v.items() if a != "look"} if isinstance(v, dict) else v) for k, v in scores["refinement"].items()}}
    same = lambda: {"score": scores["refinement"]["cash_flow"]["proxy_score"], "parts": [], "flags": [], "flag_points": 0.0}
    other = lambda: {"score": 10.0, "parts": [], "flags": [], "flag_points": 0.0}
    cash = lambda looks: next(r for r in build(old, m, "", looks)["rows"] if r["key"] == "cash_flow")["steps"][0]
    assert "parts_missing" not in cash({"cash_flow": same}) and "Run the analysis again" in cash({"cash_flow": other})["parts_missing"]


def test_a_report_scored_by_other_rules_says_so_and_is_not_bent_to_fit():
    m = {"asset_turnover": 1.0, "inventory_days": 30.0, "receivable_days": 30.0}
    scores = {**compute_scores(m, ""), "efficiency": 40.0}
    b = build(scores, m, "")
    row = next(r for r in b["rows"] if r["key"] == "efficiency")
    assert not b["adds_up"] and not row["adds_up"] and "40.0" in row["mismatch"]


@pytest.mark.parametrize("value, said", [(-5, "0% or less scores 10"), (0, "0% or less scores 10"), (5, "5% scores 30"), (7, "5% scores 30 and 10% scores 50"), (40, "35% or more scores 100")])
def test_rule_text(value, said):
    assert rule_text(value, [(0, 10), (5, 30), (10, 50), (35, 100)], "%") == said


LENDERS = ["Banks", "NBFCs", "Housing Finance", "Microfinance", "Gold Loans", "Insurance"]


@pytest.mark.parametrize("sector", LENDERS)
def test_a_lender_has_no_cash_flow_score_and_its_share_goes_to_the_others(sector):
    m = {"roe": 14.0, "roa": 1.8, "pat_margin": 20.0, "revenue_cagr_3y": 15.0, "cfo_to_pat": 5.0, "fcf_to_pat": -80.0}
    base = compute_scores(m, sector)
    scores = apply_score_refinement(base, None, None, CF, None)             # the test made for factories has nothing to move
    assert base["cash_flow"] is None and scores["cash_flow"] is None and scores["overall"] == base["overall"]
    b = build(scores, m, sector)
    row = next(r for r in b["rows"] if r["key"] == "cash_flow")
    assert (row["score"], row["share"], row["points"]) == (None, 0.0, 0.0) and "left out" in row["note"]
    assert b["adds_up"] and sum(r["share"] for r in b["rows"]) == pytest.approx(100, abs=.3)
    assert compute_scores(m, "Fintech")["cash_flow"] is not None


@pytest.mark.parametrize("sector", LENDERS)
def test_a_lenders_cash_flow_stays_out_of_the_quick_and_framework_scores(sector):
    from app.fundamental.framework.fundamental import compute_fundamental, weights_for
    from app.fundamental.quick_analysis.approx import approximate_refinement

    m = {"roe": 14.0, "roa": 1.8, "revenue_cagr_3y": 15.0}
    base = compute_scores(m, sector)
    quick = approximate_refinement(base, {}, m, sector)
    assert quick["cash_flow"] is None and quick["overall"] == base["overall"]
    assert weights_for(sector)["cash_flow"] == 0 and sum(weights_for(sector).values()) == pytest.approx(1)
    old = {"growth": 70, "profitability": 70, "balance_sheet": 70, "efficiency": 70}
    assert compute_fundamental({**old, "cash_flow": 10}, m, {}, sector)["score"] == compute_fundamental({**old, "cash_flow": 90}, m, {}, sector)["score"]
