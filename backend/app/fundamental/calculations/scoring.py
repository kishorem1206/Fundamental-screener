"""
Scoring engine — translates calculated metrics into 0-100 component scores.
Universal defaults + sector-specific scoring for banks, NBFCs, insurance.

N/A handling:
  When a metric is None, it is excluded from the weighted average denominator
  rather than scored as 0. This prevents punishing a company for metrics that
  don't apply to its business model (e.g. EBITDA margin for banks).

Financial sector special handling:
  Banks  → _bank_*_score() functions (ROA/ROE focused, D/E thresholds ~10x)
  NBFCs  → _nbfc_*_score() functions (similar to banks, D/E thresholds ~6x)
  Others → universal _*_score() functions
"""
from __future__ import annotations

import math
from typing import Any
from app.fundamental.calculations.display import shown


def _clamp(v: float, lo: float = 0.0, hi: float = 100.0) -> float:
    return max(lo, min(hi, v))


def _score_metric(value: float | None, thresholds: list[tuple[float, float]]) -> float:
    """
    Map a metric value to a 0-100 score using a piecewise linear thresholds table.
    thresholds: [(value_breakpoint, score_at_breakpoint), ...] sorted ascending by value.
    """
    if value is None:
        return 50.0  # neutral for missing
    if not thresholds:
        return 50.0
    # Below minimum
    if value <= thresholds[0][0]:
        return thresholds[0][1]
    # Above maximum
    if value >= thresholds[-1][0]:
        return thresholds[-1][1]
    # Interpolate
    for i in range(1, len(thresholds)):
        lo_v, lo_s = thresholds[i - 1]
        hi_v, hi_s = thresholds[i]
        if lo_v <= value <= hi_v:
            if hi_v == lo_v:
                return lo_s
            t = (value - lo_v) / (hi_v - lo_v)
            return lo_s + t * (hi_s - lo_s)
    return 50.0


# ── Universal scoring thresholds ──────────────────────────────────────────────

GROWTH_SCORE_CONFIG = {
    "revenue_cagr_3y":  [(0, 20), (5, 40), (10, 60), (15, 75), (20, 90), (30, 100)],
    "pat_cagr_3y":      [(0, 20), (5, 40), (10, 60), (15, 75), (20, 90), (30, 100)],
    "eps_cagr_3y":      [(0, 20), (5, 40), (10, 65), (15, 80), (20, 95), (25, 100)],
    "fcf_cagr_3y":      [(0, 20), (5, 45), (10, 65), (15, 80), (20, 90), (25, 100)],
}

PROFITABILITY_SCORE_CONFIG = {
    "ebitda_margin":    [(0, 10), (5, 30), (10, 50), (15, 65), (20, 80), (25, 90), (35, 100)],
    "pat_margin":       [(0, 10), (2, 25), (5, 45), (10, 65), (15, 80), (20, 95), (25, 100)],
    "roe":              [(0, 10), (8, 30), (12, 50), (15, 65), (20, 80), (25, 90), (30, 100)],
    "roce":             [(0, 10), (8, 30), (12, 50), (15, 65), (20, 80), (25, 90), (30, 100)],
}

CASHFLOW_SCORE_CONFIG = {
    "cfo_to_pat":       [(-50, 0), (0, 20), (50, 50), (70, 65), (80, 75), (90, 85), (100, 90), (120, 100)],
    "fcf_to_pat":       [(-50, 0), (0, 20), (50, 50), (70, 65), (80, 75), (90, 85), (100, 95), (120, 100)],
    "fcf_margin":       [(-10, 0), (0, 20), (3, 40), (5, 55), (8, 70), (12, 85), (15, 100)],
}

BALANCE_SHEET_SCORE_CONFIG = {
    # Lower D/E is better (inverted): score = (1 - D/E) scaled
    "debt_to_equity_inv": [(0.0, 100), (0.5, 80), (1.0, 60), (1.5, 40), (2.0, 25), (3.0, 10), (5.0, 0)],
    "interest_coverage":  [(0, 0), (1, 20), (2, 40), (3, 55), (5, 70), (8, 85), (10, 92), (15, 100)],
    "current_ratio":      [(0, 0), (0.5, 20), (1.0, 50), (1.2, 65), (1.5, 80), (2.0, 90), (3.0, 100)],
}

EFFICIENCY_SCORE_CONFIG = {
    "asset_turnover":   [(0.0, 10), (0.3, 30), (0.5, 50), (0.8, 65), (1.0, 75), (1.5, 85), (2.0, 100)],
    # lower inventory/receivable days is better
    "inv_days_inv":     [(0, 100), (15, 90), (30, 80), (45, 65), (60, 50), (90, 30), (120, 10), (200, 0)],
    "rec_days_inv":     [(0, 100), (15, 90), (30, 80), (60, 60), (90, 40), (120, 20), (180, 0)],
}

# Cost-to-income ratio thresholds — best-in-class Indian private banks run
# ~35-40% (HDFC/Kotak/ICICI, confirmed on real ingested data), PSU/mid-tier
# banks 45-55%, stressed ones 65%+. Lower is better (inverted).
BANK_EFFICIENCY_CONFIG = {
    "cost_to_income_ratio_inv": [(30, 100), (35, 90), (40, 80), (45, 65), (50, 50), (55, 35), (65, 20), (80, 5)],
    # Bank NIM (higher = better) — real ingested range confirmed live:
    # ICICI 4.36%, Kotak 4.53-4.60%, Axis 3.46%, SBI ~2.9%. A tight band
    # since banks' NIM is structurally similar (deposit-funded lending).
    "nim_bank": [(2.0, 20), (2.5, 40), (3.0, 55), (3.5, 70), (4.0, 85), (4.5, 95), (5.5, 100)],
    # NBFC NIM (higher = better) — deliberately a much wider band than
    # banks': this group spans Housing Finance (funded like a bank, NIM
    # ~3-4%) to gold-loan/microfinance NBFCs (wholesale-funded, lend at a
    # much wider spread, NIM often 8-14%+). A coarser proxy across a
    # genuinely heterogeneous group — better than no NIM signal at all,
    # but a Housing Finance company's NIM will read as structurally lower
    # here than a gold-loan NBFC's even when both are healthy for their
    # own sub-sector; there is no ready NIM-normalization across NBFC
    # sub-types in the data available to this app today.
    "nim_nbfc": [(2.0, 30), (4.0, 55), (6.0, 70), (8.0, 85), (10.0, 95), (13.0, 100)],
}

VALUATION_SCORE_CONFIG = {
    # Lower P/E is better (inverted) for value, but too low may be distress
    "pe_ratio_inv":     [(0, 60), (8, 80), (15, 90), (20, 80), (25, 70), (35, 50), (50, 30), (80, 10), (100, 0)],
    "ev_ebitda_inv":    [(0, 60), (5, 90), (8, 85), (12, 75), (16, 60), (20, 45), (25, 30), (35, 10)],
    "pb_ratio_inv":     [(0, 50), (0.5, 80), (1.0, 90), (2.0, 75), (3.0, 60), (5.0, 40), (8.0, 20), (15, 0)],
    "fcf_yield":        [(0, 10), (1, 30), (2, 50), (3, 65), (4, 75), (5, 85), (8, 100)],
}


# ── What each score is made of ────────────────────────────────────────────────
#
# One table per kind of company and per score: (measure, its points table, its share). The scores below are worked out from these
# tables and `score_breakdown.py` explains them from the same ones, so the explanation cannot say something else than the score.
# A measure that is missing is left out and the others keep their proportions. `positive`: counted only above zero (a multiple of
# a loss says nothing). The tables for lenders are filled in further down, beside their points.

def _parts(m: dict, table: list[tuple]) -> list[dict]:
    """[{"key", "value", "score", "weight", "table"}] for the measures on file."""
    out = []
    for key, points, weight, *rule in table:
        value = m.get(key)
        if value is None or ("positive" in rule or "profitable" in rule) and not value > 0:
            continue
        if "profitable" in rule and not (m.get("pat_margin") is not None and m["pat_margin"] > 0):
            continue
        out.append({"key": key, "value": value, "score": _score_metric(value, points), "weight": weight, "table": points})
    return out


def _mean(parts: list[dict]) -> float:
    """The average of the parts by their shares; 50 when there is none."""
    total = sum(p["weight"] for p in parts)
    return _clamp(sum(p["score"] * p["weight"] for p in parts) / total) if total else 50.0


ANNUAL_GROWTH_PARTS = [(k, GROWTH_SCORE_CONFIG[k], w) for k, w in
                       (("revenue_cagr_3y", 0.35), ("pat_cagr_3y", 0.3), ("eps_cagr_3y", 0.2), ("fcf_cagr_3y", 0.15))]

_COMPANY_PARTS = {
    "profitability": [(k, PROFITABILITY_SCORE_CONFIG[k], w) for k, w in (("ebitda_margin", 0.3), ("pat_margin", 0.2), ("roe", 0.25), ("roce", 0.25))],
    "cash_flow": [(k, CASHFLOW_SCORE_CONFIG[k], w) for k, w in (("cfo_to_pat", 0.35), ("fcf_to_pat", 0.35), ("fcf_margin", 0.3))],
    "balance_sheet": [("debt_to_equity", BALANCE_SHEET_SCORE_CONFIG["debt_to_equity_inv"], 0.35),
                      ("interest_coverage", BALANCE_SHEET_SCORE_CONFIG["interest_coverage"], 0.35),
                      ("current_ratio", BALANCE_SHEET_SCORE_CONFIG["current_ratio"], 0.3)],
    "efficiency": [("asset_turnover", EFFICIENCY_SCORE_CONFIG["asset_turnover"], 0.4),
                   ("inventory_days", EFFICIENCY_SCORE_CONFIG["inv_days_inv"], 0.3),
                   ("receivable_days", EFFICIENCY_SCORE_CONFIG["rec_days_inv"], 0.3)],
    "valuation": [("pe_ratio", VALUATION_SCORE_CONFIG["pe_ratio_inv"], 0.35, "positive"),
                  ("ev_to_ebitda", VALUATION_SCORE_CONFIG["ev_ebitda_inv"], 0.3, "positive"),
                  ("pb_ratio", VALUATION_SCORE_CONFIG["pb_ratio_inv"], 0.2, "positive"),
                  ("fcf_yield", VALUATION_SCORE_CONFIG["fcf_yield"], 0.15)],
}
_PARTS_BY_KIND: dict[str, dict[str, list[tuple]]] = {"company": _COMPANY_PARTS}


def component_parts(m: dict, kind: str, component: str) -> list[dict]:
    return _parts(m, _PARTS_BY_KIND[kind].get(component, []))


# Recent-quarters-dominate blend (2026-09-27, explicit user brief): a
# multi-year CAGR can mask a real recent slowdown (Anthem Biosciences'
# revenue_cagr_3y of 26% alone scored ~93/100 while its trailing 4 quarters
# of revenue are flat-to-down against the 4 before that). `_QUARTERLY_GROWTH_WEIGHT`
# lets `app/fundamental/calculations/quarterly_growth.py`'s recency-weighted quarterly
# score dominate the blend when it's available, without discarding the
# annual view entirely — a company can't score well on growth purely
# because of one strong recent quarter if its multi-year trend disagrees.
_QUARTERLY_GROWTH_WEIGHT = 0.65


def _annual_growth_score(m: dict) -> float | None:
    """None when no 3-year rate exists: growth is then not measured, not average."""
    parts = _parts(m, ANNUAL_GROWTH_PARTS)
    return _mean(parts) if parts else None


def _growth_score(m: dict) -> float | None:
    """Blends the annual (FY CAGR) growth score with the quarterly growth
    score `app/fundamental/calculations/quarterly_growth.py::compute_quarterly_growth()`
    computes and merges into `m` (as `quarterly_growth_score`) before this
    runs — see that module's docstring for the recent-quarters-first
    method. Exposes both raw component scores back onto `m` (mutated in
    place, same convention `screener_metrics_override.py` already uses) so
    the two numbers can be shown separately, not just the blend. Falls back
    to the annual score alone when no quarterly score is available (a
    recently-listed company with under 8 quarters on record, or a company
    whose quarterly ingestion hasn't run yet) — same degrade-gracefully
    contract as everywhere else in this module.

    With neither (under four years and under eight quarters on record) it is
    None: growth is left out and the other five parts carry the score (user,
    26 Dec 2026). A neutral 50 would mark a company down for being new."""
    annual = _annual_growth_score(m)
    m["growth_score_annual"] = None if annual is None else round(annual, 1)

    quarterly = m.get("quarterly_growth_score")
    if quarterly is None:
        return annual

    m["growth_score_quarterly"] = round(quarterly, 1)
    if annual is None:
        return _clamp(quarterly)
    blended = _QUARTERLY_GROWTH_WEIGHT * quarterly + (1 - _QUARTERLY_GROWTH_WEIGHT) * annual
    return _clamp(blended)


# Direction-aware profitability (2026-10-06, user's explicit decision after
# Sigma Solve scored 97 on profitability with ROCE, ROE and EBITDA margin all
# labelled "deteriorating"): the level sets the score, and the direction of
# each return and margin then moves it — a falling ROCE or margin pulls it
# down, a rising one lifts it a little. Points are weighted by the same
# weights the metrics carry in the score, over the trend labels available;
# with no labels the score is exactly what it was. The labels are the ones
# shown beside each metric (engine.py::trend_direction — the latest year's
# move; ROCE's from Screener's own series).
_DIRECTION_POINTS = {
    "STRONGLY_IMPROVING": 7.0, "IMPROVING": 4.0, "STABLE": 0.0, "VOLATILE": -3.0,
    "DETERIORATING": -10.0, "STRONGLY_DETERIORATING": -18.0,
}


def profitability_direction(m: dict, weights: dict[str, float]) -> dict:
    """{"adjustment": points, "signals": {metric: label}} for the metrics in `weights` that have a trend label."""
    used = {k: (m.get(f"{k}_trend"), w) for k, w in weights.items() if m.get(f"{k}_trend") in _DIRECTION_POINTS}
    total = sum(w for _, w in used.values())
    if not total:
        return {"adjustment": 0.0, "signals": {}}
    adj = sum(_DIRECTION_POINTS[label] * w for label, w in used.values()) / total
    return {"adjustment": adj, "signals": {k: label for k, (label, _) in used.items()}}


_PROFITABILITY_WEIGHTS = {"ebitda_margin": 0.3, "pat_margin": 0.2, "roe": 0.25, "roce": 0.25}
_LENDER_PROFITABILITY_WEIGHTS = {"roe": 0.50, "roa": 0.40, "pat_margin": 0.10}


def _level_and_direction(m: dict, kind: str, weights: dict[str, float]) -> float:
    parts = component_parts(m, kind, "profitability")
    return _clamp(_mean(parts) + profitability_direction(m, weights)["adjustment"]) if parts else 50.0


def _profitability_score(m: dict) -> float:
    return _level_and_direction(m, "company", _PROFITABILITY_WEIGHTS)


def _cashflow_score(m: dict) -> float:
    return _mean(component_parts(m, "company", "cash_flow"))


def _balance_sheet_score(m: dict) -> float:
    return _mean(component_parts(m, "company", "balance_sheet"))


def _efficiency_score(m: dict) -> float:
    return _mean(component_parts(m, "company", "efficiency"))


def _valuation_score(m: dict) -> float:
    return _mean(component_parts(m, "company", "valuation"))


# ── Universal component weights ───────────────────────────────────────────────
#
# Valuation's weight was cut to 40% of its previous value across every dict
# in this file (2026-09-23, explicit user directive): "fundamentally good
# stocks will be in high valuation most of the times which is given by the
# public which doesn't depend on companies financials" — i.e. a stock
# trading expensive BECAUSE it's genuinely high-quality shouldn't have its
# overall quality score dragged down much by that same market-set price.
# `valuation_view` (CHEAP/ATTRACTIVE/FAIR/EXPENSIVE/VERY_EXPENSIVE) remains
# the dedicated signal for "is this cheap or expensive" — `overall` is now
# deliberately weighted toward the five fundamentals-only categories
# instead. Freed weight was redistributed proportionally across
# growth/profitability/cash_flow/balance_sheet/efficiency (each dict still
# sums to exactly 1.00) rather than handed disproportionately to any one
# category. See `docs/specs/AGENTS.md` §12 for the worked example
# and `docs/specs/ARCHITECTURE.md` for the historical note.
UNIVERSAL_WEIGHTS = {
    "growth":        0.25,
    "profitability": 0.21,
    "cash_flow":     0.19,
    "balance_sheet": 0.19,
    "efficiency":    0.10,
    "valuation":     0.06,
}

# Sector weight overrides — keyed by SectorFramework.sector_name. Mirrored
# exactly (same values, per sector_name) in each SectorFramework subclass's
# own `SECTOR_WEIGHTS` class attribute under app/fundamental/sectors/ — that copy feeds
# the display-only `sector_analysis.sector_weights` API field, THIS dict is
# what actually computes `scores["overall"]` (see `recompute_overall()`
# below and `compute_scores()`'s `SECTOR_WEIGHTS.get(sector, UNIVERSAL_WEIGHTS)`
# lookup). Keep the two in sync by hand when either changes — confirmed via
# a 2026-09-23 audit that they had already drifted apart for Fintech and
# Utilities before this rewrite; both are now identical again.
SECTOR_WEIGHTS = {
    "Automobile": {
        "growth": 0.25, "profitability": 0.22, "cash_flow": 0.17,
        "balance_sheet": 0.13, "efficiency": 0.17, "valuation": 0.06,
    },
    # Banks: ROE/ROA dominate; traditional FCF and efficiency not applicable
    "Banks": {
        "growth": 0.22, "profitability": 0.36, "cash_flow": 0.06,
        "balance_sheet": 0.27, "efficiency": 0.03, "valuation": 0.06,
    },
    # NBFCs: similar to banks but slightly different balance sheet weight
    "NBFCs": {
        "growth": 0.25, "profitability": 0.31, "cash_flow": 0.06,
        "balance_sheet": 0.29, "efficiency": 0.03, "valuation": 0.06,
    },
    "Housing Finance": {
        "growth": 0.24, "profitability": 0.29, "cash_flow": 0.06,
        "balance_sheet": 0.32, "efficiency": 0.03, "valuation": 0.06,
    },
    "Microfinance": {
        "growth": 0.22, "profitability": 0.26, "cash_flow": 0.05,
        "balance_sheet": 0.37, "efficiency": 0.05, "valuation": 0.05,
    },
    "Gold Loans": {
        "growth": 0.27, "profitability": 0.30, "cash_flow": 0.09,
        "balance_sheet": 0.23, "efficiency": 0.06, "valuation": 0.05,
    },
    "Insurance": {
        "growth": 0.25, "profitability": 0.32, "cash_flow": 0.05,
        "balance_sheet": 0.26, "efficiency": 0.06, "valuation": 0.06,
    },
    # Fintech: efficiency is forced neutral (asset-light, no inventory/
    # receivable-days concept), so its weight is minimal here — growth and
    # cash_flow (FCF/PAT — the spec's own core chain endpoint) carry more.
    # Valuation still gets the highest weight of any sector here (0.10,
    # after the universal cut) since P/E is unreliable for a pre/newly-
    # profitable business and EV/Sales needs to do real work — but even
    # this "valuation matters most" sector now weighs it far less than
    # before the 2026-09-23 cut (was 0.25).
    "Fintech": {
        "growth": 0.29, "profitability": 0.21, "cash_flow": 0.25,
        "balance_sheet": 0.12, "efficiency": 0.03, "valuation": 0.10,
    },
    "Information Technology": {
        "growth": 0.27, "profitability": 0.27, "cash_flow": 0.21,
        "balance_sheet": 0.11, "efficiency": 0.08, "valuation": 0.06,
    },
    "Healthcare": {
        "growth": 0.25, "profitability": 0.22, "cash_flow": 0.20,
        "balance_sheet": 0.17, "efficiency": 0.10, "valuation": 0.06,
    },
    "Fast Moving Consumer Goods": {
        "growth": 0.22, "profitability": 0.26, "cash_flow": 0.21,
        "balance_sheet": 0.13, "efficiency": 0.13, "valuation": 0.05,
    },
    "Auto Ancillaries": {
        "growth": 0.24, "profitability": 0.22, "cash_flow": 0.17,
        "balance_sheet": 0.15, "efficiency": 0.17, "valuation": 0.05,
    },
    "Consumer Durables": {
        "growth": 0.25, "profitability": 0.23, "cash_flow": 0.17,
        "balance_sheet": 0.15, "efficiency": 0.14, "valuation": 0.06,
    },
    "Chemicals": {
        "growth": 0.24, "profitability": 0.23, "cash_flow": 0.17,
        "balance_sheet": 0.16, "efficiency": 0.14, "valuation": 0.06,
    },
    "Specialty Chemicals": {
        "growth": 0.25, "profitability": 0.26, "cash_flow": 0.17,
        "balance_sheet": 0.15, "efficiency": 0.11, "valuation": 0.06,
    },
    "Metals": {
        "growth": 0.21, "profitability": 0.23, "cash_flow": 0.20,
        "balance_sheet": 0.21, "efficiency": 0.10, "valuation": 0.05,
    },
    "Mining": {
        "growth": 0.19, "profitability": 0.23, "cash_flow": 0.23,
        "balance_sheet": 0.20, "efficiency": 0.10, "valuation": 0.05,
    },
    "Cement": {
        "growth": 0.22, "profitability": 0.23, "cash_flow": 0.19,
        "balance_sheet": 0.19, "efficiency": 0.12, "valuation": 0.05,
    },
    "Oil & Gas": {
        "growth": 0.18, "profitability": 0.22, "cash_flow": 0.24,
        "balance_sheet": 0.21, "efficiency": 0.10, "valuation": 0.05,
    },
    "Power": {
        "growth": 0.20, "profitability": 0.21, "cash_flow": 0.23,
        "balance_sheet": 0.22, "efficiency": 0.10, "valuation": 0.04,
    },
    "Utilities": {
        "growth": 0.20, "profitability": 0.21, "cash_flow": 0.23,
        "balance_sheet": 0.22, "efficiency": 0.10, "valuation": 0.04,
    },
    "Renewable Energy": {
        "growth": 0.26, "profitability": 0.19, "cash_flow": 0.21,
        "balance_sheet": 0.20, "efficiency": 0.10, "valuation": 0.04,
    },
    "Telecom": {
        "growth": 0.24, "profitability": 0.24, "cash_flow": 0.22,
        "balance_sheet": 0.22, "efficiency": 0.05, "valuation": 0.03,
    },
    "Retail": {
        "growth": 0.26, "profitability": 0.22, "cash_flow": 0.19,
        "balance_sheet": 0.16, "efficiency": 0.13, "valuation": 0.04,
    },
    "Real Estate": {
        "growth": 0.24, "profitability": 0.19, "cash_flow": 0.22,
        "balance_sheet": 0.25, "efficiency": 0.07, "valuation": 0.03,
    },
    "Construction": {
        "growth": 0.24, "profitability": 0.20, "cash_flow": 0.20,
        "balance_sheet": 0.22, "efficiency": 0.10, "valuation": 0.04,
    },
    "Infrastructure": {
        "growth": 0.22, "profitability": 0.20, "cash_flow": 0.25,
        "balance_sheet": 0.22, "efficiency": 0.08, "valuation": 0.03,
    },
    "Capital Goods": {
        "growth": 0.24, "profitability": 0.23, "cash_flow": 0.17,
        "balance_sheet": 0.19, "efficiency": 0.12, "valuation": 0.05,
    },
    "Industrials": {
        "growth": 0.24, "profitability": 0.23, "cash_flow": 0.17,
        "balance_sheet": 0.19, "efficiency": 0.12, "valuation": 0.05,
    },
    "Defence": {
        "growth": 0.27, "profitability": 0.22, "cash_flow": 0.17,
        "balance_sheet": 0.19, "efficiency": 0.10, "valuation": 0.05,
    },
    "Aviation": {
        "growth": 0.24, "profitability": 0.23, "cash_flow": 0.22,
        "balance_sheet": 0.22, "efficiency": 0.07, "valuation": 0.02,
    },
    "Hotels & Restaurants": {
        "growth": 0.24, "profitability": 0.23, "cash_flow": 0.20,
        "balance_sheet": 0.19, "efficiency": 0.10, "valuation": 0.04,
    },
    "Logistics": {
        "growth": 0.24, "profitability": 0.22, "cash_flow": 0.19,
        "balance_sheet": 0.19, "efficiency": 0.12, "valuation": 0.04,
    },
    "Media & Entertainment": {
        "growth": 0.27, "profitability": 0.23, "cash_flow": 0.21,
        "balance_sheet": 0.16, "efficiency": 0.08, "valuation": 0.05,
    },
    "Electronics": {
        "growth": 0.26, "profitability": 0.22, "cash_flow": 0.17,
        "balance_sheet": 0.19, "efficiency": 0.12, "valuation": 0.04,
    },
    # Previously ONLY defined in the matching SectorFramework subclass's
    # display-only `SECTOR_WEIGHTS` (app/fundamental/sectors/diversified.py,
    # commodities_forest_materials.py, services.py, textiles.py) — these 4
    # sector_names had NO entry here at all, so any company routed to them
    # silently used UNIVERSAL_WEIGHTS for its real `overall` score instead
    # of its own sector's calibration (found during the 2026-09-23 audit
    # that produced this rewrite). Added here, using each sector's own
    # pre-cut values as the base for the same valuation-weight
    # transformation applied everywhere else in this dict.
    "Diversified": {
        "growth": 0.21, "profitability": 0.23, "cash_flow": 0.18,
        "balance_sheet": 0.18, "efficiency": 0.13, "valuation": 0.07,
    },
    "Forest Materials": {
        "growth": 0.21, "profitability": 0.23, "cash_flow": 0.19,
        "balance_sheet": 0.19, "efficiency": 0.13, "valuation": 0.05,
    },
    "Services": {
        "growth": 0.24, "profitability": 0.21, "cash_flow": 0.20,
        "balance_sheet": 0.19, "efficiency": 0.12, "valuation": 0.04,
    },
    "Textiles": {
        "growth": 0.27, "profitability": 0.22, "cash_flow": 0.15,
        "balance_sheet": 0.15, "efficiency": 0.16, "valuation": 0.05,
    },
}

# ── Financial-sector specific scoring configs ─────────────────────────────────

BANK_PROFITABILITY_CONFIG = {
    "roe": [(0, 5), (6, 20), (10, 40), (13, 60), (16, 75), (18, 87), (22, 100)],
    "roa": [(0, 5), (0.3, 20), (0.6, 40), (0.9, 60), (1.1, 75), (1.4, 88), (1.8, 100)],
    "pat_margin": [(0, 10), (5, 30), (10, 50), (15, 68), (20, 82), (25, 100)],
}
BANK_BALANCE_SHEET_CONFIG = {
    # Banks run 8-12x D/E naturally via deposits — different thresholds
    "debt_to_equity": [(0, 60), (5, 80), (10, 85), (13, 75), (16, 55), (20, 30), (25, 5)],
}
BANK_VALUATION_CONFIG = {
    # P/B is primary valuation for banks; quality banks command premium
    "pb_ratio": [(0.3, 40), (0.7, 60), (1.2, 78), (2.0, 85), (3.0, 76), (4.5, 58), (7.0, 30), (12, 5)],
    "pe_ratio": [(0, 50), (6, 72), (10, 88), (16, 82), (22, 68), (30, 50), (45, 28), (80, 8)],
}

NBFC_PROFITABILITY_CONFIG = {
    "roe": [(0, 5), (5, 18), (10, 40), (14, 60), (17, 76), (20, 88), (25, 100)],
    "roa": [(0, 5), (0.5, 22), (1.0, 42), (1.8, 60), (2.5, 78), (3.2, 92), (4.0, 100)],
    "pat_margin": [(0, 10), (5, 30), (10, 50), (15, 68), (20, 84), (25, 100)],
}
NBFC_BALANCE_SHEET_CONFIG = {
    # NBFCs: 3-7x D/E is typical; above 10x is concerning
    "debt_to_equity": [(0, 60), (2, 80), (4, 90), (6, 80), (8, 60), (10, 38), (14, 15), (18, 0)],
    "interest_coverage": [(0, 5), (1.0, 30), (1.3, 55), (1.6, 72), (2.0, 85), (2.5, 95), (3.0, 100)],
}
NBFC_VALUATION_CONFIG = {
    "pb_ratio": [(0.3, 35), (0.7, 55), (1.2, 72), (2.0, 82), (3.0, 78), (4.5, 60), (7.0, 35), (12, 5)],
    "pe_ratio": [(0, 45), (8, 68), (14, 85), (20, 80), (28, 65), (38, 45), (55, 22), (80, 5)],
}

# Fintech_Analysis_Framework.md §24: "Use P/S, EV/Sales, P/E when profitable,
# FCF yield, unit-economics-based valuation. Avoid valuation based solely on
# revenue growth." EV/Sales thresholds are deliberately much lower than
# EV/EBITDA's (typical Indian-listed fintech range ~2-12x vs EV/EBITDA's
# 5-35x, since sales includes all the cost lines EBITDA already stripped out).
FINTECH_VALUATION_CONFIG = {
    "ev_to_sales": [(0, 60), (2, 85), (4, 80), (6, 68), (9, 52), (13, 35), (18, 15), (25, 0)],
}


def classify_overall_rating(score: float) -> str:
    """Extracted out of `compute_scores()`'s inline `rating()` closure so
    `score_refinement.py` can re-derive `overall_rating` after recomputing
    `overall` — otherwise a refined score could silently carry a stale
    rating computed from the PRE-refinement overall."""
    if score >= 80: return "STRONG"
    if score >= 65: return "GOOD"
    if score >= 50: return "FAIR"
    if score >= 35: return "WEAK"
    return "POOR"


# One rounding rule for scores (26 Dec 2026): everything is worked out in full, and one decimal place is what is printed. Until then each
# part was rounded first and the total added up from the rounded parts, so a report could show 80.4 over a column that adds to 80.5.
SCORE_DIGITS = 1


def printed_points(points: list[float], total: float, digits: int = SCORE_DIGITS) -> list[float]:
    """The points as printed: each rounded, and the leftover last digit given to those that lost most by rounding, so that the column
    adds up to the printed total. No figure moves by more than one last digit."""
    unit = 10 ** digits
    floors = [math.floor(p * unit + 1e-9) for p in points]
    left = round(round(total, digits) * unit) - sum(floors)
    order = sorted(range(len(points)), key=lambda i: points[i] * unit - floors[i], reverse=True)
    if not points or not 0 <= left <= len(points):       # the parts do not make the total (an old report): plain rounding, never bent to fit
        return [round(p, digits) for p in points]
    for i in order[:left]:
        floors[i] += 1
    return [f / unit for f in floors]


def exact_overall(component_scores: dict, weights: dict) -> float:
    """Weighted sum over the 6 category scores using an arbitrary weights
    dict (`UNIVERSAL_WEIGHTS` or a `SECTOR_WEIGHTS` entry) — extracted out
    of `compute_scores()`'s own inline calculation below so
    `score_refinement.py`'s final orchestrator stage can recompute
    `overall` from REFINED component scores using the exact same formula,
    without duplicating it. `component_scores` missing a category defaults
    that category to 50.0 (neutral), matching every other N/A-handling
    convention in this module. One given as None was not measurable: it is
    left out and the others keep their shares of the whole."""
    scored = {cat: component_scores.get(cat, 50.0) for cat in weights}
    used = {cat: w for cat, w in weights.items() if scored[cat] is not None}
    if not used or len(used) == len(weights):
        return _clamp(sum(scored[cat] * w for cat, w in used.items()))
    return _clamp(sum(scored[cat] * w for cat, w in used.items()) / sum(used.values()))


def recompute_overall(component_scores: dict, weights: dict) -> float:
    """`exact_overall`, as printed."""
    return round(exact_overall(component_scores, weights), SCORE_DIGITS)


# ── Banks, other lenders and insurers, fintechs: their own tables ─────────────

_PARTS_BY_KIND["bank"] = {
    "profitability": [(k, BANK_PROFITABILITY_CONFIG[k], w) for k, w in _LENDER_PROFITABILITY_WEIGHTS.items()],
    "cash_flow": [],            # never scored: see NOT_SCORED
    "balance_sheet": [("debt_to_equity", BANK_BALANCE_SHEET_CONFIG["debt_to_equity"], 1.0)],
    # Cost to income first (the purer reading of cost discipline), the interest margin second (user, 27 Sep 2026). Both come from
    # the filings (banking_data_bridge.py); with neither on file the score is a neutral 50.
    "efficiency": [("cost_to_income_ratio", BANK_EFFICIENCY_CONFIG["cost_to_income_ratio_inv"], 0.60), ("nim", BANK_EFFICIENCY_CONFIG["nim_bank"], 0.40)],
    "valuation": [("pb_ratio", BANK_VALUATION_CONFIG["pb_ratio"], 0.60, "positive"), ("pe_ratio", BANK_VALUATION_CONFIG["pe_ratio"], 0.40, "positive")],
}
_PARTS_BY_KIND["nbfc"] = {
    "profitability": [(k, NBFC_PROFITABILITY_CONFIG[k], w) for k, w in _LENDER_PROFITABILITY_WEIGHTS.items()],
    "cash_flow": [],            # never scored: see NOT_SCORED
    "balance_sheet": [("debt_to_equity", NBFC_BALANCE_SHEET_CONFIG["debt_to_equity"], 0.60),
                      ("interest_coverage", NBFC_BALANCE_SHEET_CONFIG["interest_coverage"], 0.40)],
    # a much wider band for the interest margin than a bank's: see the note on nim_nbfc
    "efficiency": [("cost_to_income_ratio", BANK_EFFICIENCY_CONFIG["cost_to_income_ratio_inv"], 0.60), ("nim", BANK_EFFICIENCY_CONFIG["nim_nbfc"], 0.40)],
    "valuation": [("pb_ratio", NBFC_VALUATION_CONFIG["pb_ratio"], 0.55, "positive"), ("pe_ratio", NBFC_VALUATION_CONFIG["pe_ratio"], 0.45, "positive")],
}
# Fintech_Analysis_Framework.md §24: EV/Sales first (it works before a company is profitable), P/E only when the company earns
# something, free cash flow yield beside it. Never on revenue growth: that is the growth score's. Efficiency stays 50: no stock or
# debtor cycle to measure.
_PARTS_BY_KIND["fintech"] = {
    **_COMPANY_PARTS, "efficiency": [],
    "valuation": [("ev_to_sales", FINTECH_VALUATION_CONFIG["ev_to_sales"], 0.45, "positive"),
                  ("pe_ratio", VALUATION_SCORE_CONFIG["pe_ratio_inv"], 0.25, "profitable"),
                  ("fcf_yield", VALUATION_SCORE_CONFIG["fcf_yield"], 0.30)],
}


# A part that has no measure for this kind of company at all: no score, its weight goes to the other parts. A bank's cash flow is its
# lending and deposits; until 26 Dec 2026 it stood at 50 and a test made for factories then moved it (user: "no need of cashflow for banks").
# The same for other lenders and insurers (user, 26 Dec 2026): their net margin stood there, already counted under profitability.
NOT_SCORED = {"bank": frozenset({"cash_flow"}), "nbfc": frozenset({"cash_flow"})}


def _bank_profitability_score(m: dict) -> float:
    return _level_and_direction(m, "bank", _LENDER_PROFITABILITY_WEIGHTS)


def _bank_efficiency_score(m: dict) -> float:
    return _mean(component_parts(m, "bank", "efficiency"))


def _nbfc_profitability_score(m: dict) -> float:
    return _level_and_direction(m, "nbfc", _LENDER_PROFITABILITY_WEIGHTS)


def _nbfc_efficiency_score(m: dict) -> float:
    return _mean(component_parts(m, "nbfc", "efficiency"))


# Sector names that use financial-sector specific scoring
_BANK_SECTORS = {"Banks"}
_NBFC_SECTORS = {"NBFCs", "Housing Finance", "Microfinance", "Gold Loans"}
_INSURANCE_SECTORS = {"Insurance"}
_FINTECH_SECTORS = {"Fintech"}


_GROWTH_NOT_MEASURED = ("Not measured: it needs four years of accounts or eight quarters. It is left out, and the other parts "
                        "make up the whole score.")


def _cash_flow_left_out(who: str, what: str) -> dict:
    return {"cash_flow": {"label": "Cash flow", "ranked": False,
                          "note": f"Not scored for {who}: its cash flow is {what}. It is left out, and the other parts make up the whole score."}}


def _component_notes(is_bank: bool, is_nbfc: bool, is_insurance: bool, is_fintech: bool, growth: float | None = 0.0) -> dict:
    if growth is None:
        return {**_component_notes(is_bank, is_nbfc, is_insurance, is_fintech),
                "growth": {"label": "Growth", "note": _GROWTH_NOT_MEASURED, "ranked": False}}
    return _stand_ins(is_bank, is_nbfc, is_insurance, is_fintech)


def _stand_ins(is_bank: bool, is_nbfc: bool, is_insurance: bool, is_fintech: bool) -> dict:
    """{component: {"label", "note", "ranked"}} for the slots filled with something else. `ranked` False: a fixed or stand-in
    number that must not be called the strongest or weakest side of the business."""
    if is_bank:
        return _cash_flow_left_out("a bank", "the money it lends and the deposits it takes")
    if is_nbfc:
        return _cash_flow_left_out("a lender", "the money it borrows and lends")
    if is_insurance:
        return _cash_flow_left_out("an insurer", "the premiums it takes and the claims it pays")
    if is_fintech:
        return {"efficiency": {"label": "Efficiency", "ranked": False, "note": "No stock or debtor cycle to measure: fixed at 50."}}
    return {}


def kind_of(sector: str) -> str:
    """Which tables a sector is scored by."""
    if sector in _BANK_SECTORS:
        return "bank"
    if sector in _NBFC_SECTORS | _INSURANCE_SECTORS:
        return "nbfc"
    return "fintech" if sector in _FINTECH_SECTORS else "company"


def direction_weights(kind: str) -> dict[str, float]:
    return _LENDER_PROFITABILITY_WEIGHTS if kind in ("bank", "nbfc") else _PROFITABILITY_WEIGHTS


def compute_scores(metrics: dict, sector: str = "") -> dict:
    """
    Compute component scores and overall score for a stock.
    Routes to sector-specific scorers for Banks and NBFCs so that inapplicable
    metrics (EBITDA margin for banks, asset turnover for NBFCs) do not distort scores.
    """
    is_bank = sector in _BANK_SECTORS
    is_nbfc = sector in _NBFC_SECTORS
    is_insurance = sector in _INSURANCE_SECTORS
    is_fintech = sector in _FINTECH_SECTORS

    kind = kind_of(sector)
    exact = {"growth": _growth_score(metrics),  # universal growth metrics work for all
             "profitability": _level_and_direction(metrics, kind, direction_weights(kind)),
             **{c: None if c in NOT_SCORED.get(kind, ()) else _mean(component_parts(metrics, kind, c)) for c in ("cash_flow", "balance_sheet", "efficiency", "valuation")}}
    growth, profitability, cash_flow, balance_sheet, efficiency, valuation = (
        None if exact[c] is None else round(exact[c], SCORE_DIGITS) for c in ("growth", "profitability", "cash_flow", "balance_sheet", "efficiency", "valuation"))

    weights = SECTOR_WEIGHTS.get(sector, UNIVERSAL_WEIGHTS)
    exact["overall"] = exact_overall(exact, weights)
    overall = round(exact["overall"], SCORE_DIGITS)

    rating = classify_overall_rating

    def val_rating(pe, ev_ebitda, pb) -> str:
        count_exp = sum([
            1 for v in [pe, ev_ebitda, pb]
            if v and v > 0 and v > 30
        ])
        if pe and pe > 50: return "VERY_EXPENSIVE"
        if ev_ebitda and ev_ebitda > 25: return "VERY_EXPENSIVE"
        if count_exp >= 2: return "EXPENSIVE"
        if pe and pe < 12 and ev_ebitda and ev_ebitda < 8: return "CHEAP"
        if pe and pe < 18: return "ATTRACTIVE"
        return "FAIR"

    # Detect universal red flags — sector-aware thresholds
    red_flags = []
    if growth is not None and growth < 30:
        red_flags.append("Poor Revenue & Profit Growth")
    if profitability < 30:
        red_flags.append("Weak Profitability Metrics")
    if not (is_bank or is_nbfc or is_insurance) and cash_flow < 30:
        red_flags.append("Poor Cash Generation")
    if balance_sheet < 30:
        red_flags.append("Balance Sheet Risk")

    de = metrics.get("debt_to_equity")
    if de is not None:
        # Banks: flag above 20x (natural leverage via deposits); NBFCs above 10x; others above 2x
        de_threshold = 20.0 if is_bank else (10.0 if is_nbfc else 2.0)
        if de > de_threshold:
            red_flags.append(f"High Debt-to-Equity ({shown(de, 1)}x)")

    ic = metrics.get("interest_coverage")
    if ic is not None:
        # NBFCs/banks have lower coverage ratios by nature; threshold 1.2x vs 2.0x
        ic_threshold = 1.2 if (is_bank or is_nbfc) else 2.0
        if ic < ic_threshold:
            red_flags.append(f"Weak Interest Coverage ({shown(ic, 1)}x)")

    # FCF/PAT not applicable for banks/NBFCs/insurance
    if not (is_bank or is_nbfc or is_insurance):
        fcf_pat = metrics.get("fcf_to_pat")
        if fcf_pat is not None and fcf_pat < 20:
            red_flags.append("Very Low Cash Conversion")
        roce = metrics.get("roce")
        if roce is not None and roce < 5:
            red_flags.append(f"Very Low ROCE ({shown(roce, 1)}%)")

    # Bank/NBFC specific
    if is_bank or is_nbfc:
        roa = metrics.get("roa")
        if roa is not None and roa < 0.5:
            red_flags.append(f"Very Low ROA ({shown(roa, 2)}%)")
        roe = metrics.get("roe")
        if roe is not None and roe < 8:
            red_flags.append(f"Low ROE ({shown(roe, 1)}%)")

    return {
        "overall": overall,
        "exact": exact,          # the same scores before rounding: score_refinement.py and score_breakdown.py go on from these
        "growth": growth,
        # Both components of the blended `growth` score above — see
        # `_growth_score()`'s docstring. `growth_quarterly` is None when too
        # few quarters were on record (`quarterly_growth.py`'s
        # `_MIN_QUARTERS`), in which case `growth` == `growth_annual`.
        "growth_annual": metrics.get("growth_score_annual"),
        "growth_quarterly": metrics.get("growth_score_quarterly"),
        "profitability": profitability,
        "cash_flow": cash_flow,
        "balance_sheet": balance_sheet,
        "efficiency": efficiency,
        "valuation": valuation,
        "overall_rating": rating(overall),
        "valuation_view": val_rating(
            metrics.get("pe_ratio"),
            metrics.get("ev_to_ebitda"),
            metrics.get("pb_ratio"),
        ),
        # What a component really holds where it is not what its name says (23 Dec 2026). LIC Housing's "Cash flow" was called its
        # strongest dimension on an operating outflow of ₹8,504 Cr. Lenders and insurers have no cash flow score (NOT_SCORED).
        "component_notes": _component_notes(is_bank, is_nbfc, is_insurance, is_fintech, growth),
        "sector_matched": False,  # Will be updated by orchestrator
        # how the direction of returns and margins moved the profitability score (points, and the labels behind it)
        "profitability_direction": profitability_direction(metrics, direction_weights(kind)),
        "red_flags": red_flags,
        "weights": weights,
    }


def _lender_checks(financial_data: dict, metrics: dict, insurer: bool) -> list[tuple[str, bool]]:
    """What a lender's or an insurer's analysis rests on. Judged by an industrial company's list it lost points for having no
    EBITDA, capital expenditure or free cash flow, and got none for bad loans, capital or solvency being on file."""
    filed = {**(financial_data.get("_ledger_metrics") or {}), **(financial_data.get("_banking_authoritative_metrics") or {})}
    wanted = [("solvency_ratio",), ("gwp_growth",), ("vnb_margin", "combined_ratio")] if insurer else \
        [("gross_npa",), ("net_npa",), ("capital_adequacy_ratio",), ("nim",), ("credit_cost", "provision_coverage_ratio")]
    return [(" or ".join(k.replace("_", " ") for k in keys), any(filed.get(k) is not None or metrics.get(k) is not None for k in keys)) for keys in wanted]


DEEP_ENOUGH_YEARS = 5


def data_quality_checks(financial_data: dict, metrics: dict, sector: str = "") -> list[dict]:
    """What the data quality figure counts, one line each: {"name", "ok", "needs_years"}. `needs_years` marks a check that a company with
    few years of accounts cannot pass, whatever it publishes, so the report can tell a short record from a gap."""
    financial_company = sector in _BANK_SECTORS | _NBFC_SECTORS | _INSURANCE_SECTORS
    inc, bal, cf, mkt = (financial_data.get(k) or {} for k in ("income", "balance", "cash_flow", "market"))
    out: list[dict] = []

    def line(name: str, ok: bool, needs_years: int | None = None) -> None:
        out.append({"name": name, "ok": bool(ok), "needs_years": needs_years})

    def years(name: str, series: dict | None, wanted: int) -> None:
        line(name, sum(v is not None for v in (series or {}).values()) >= wanted, wanted)

    years("sales, 3 years", inc.get("revenue"), 3)
    years("net profit, 3 years", inc.get("net_income"), 3)
    if financial_company:
        for name, ok in _lender_checks(financial_data, metrics, sector in _INSURANCE_SECTORS):
            line(name, ok)
    else:
        years("operating profit", inc.get("ebitda"), 2)
        years("operating profit after depreciation", inc.get("ebit"), 2)
    years("total assets", bal.get("total_assets"), 2)
    years("net worth", bal.get("total_equity"), 2)
    if sector not in _INSURANCE_SECTORS:
        years("borrowings", bal.get("total_debt"), 2)
    if not financial_company:
        years("cash from operations", cf.get("operating_cash_flow"), 2)
        years("capital spending", cf.get("capital_expenditure"), 2)
        years("free cash flow", cf.get("free_cash_flow"), 2)
    line("market cap", mkt.get("market_cap") is not None)
    line("P/E", mkt.get("trailing_pe") is not None)
    line("P/B", mkt.get("price_to_book") is not None)
    if not financial_company:
        line("ROCE", metrics.get("roce") is not None)
    line("ROE", metrics.get("roe") is not None)
    line("3-year sales growth", metrics.get("revenue_cagr_3y") is not None, 4)
    if sector not in _INSURANCE_SECTORS:
        line("debt to equity", metrics.get("debt_to_equity") is not None)
    years(f"sales, {DEEP_ENOUGH_YEARS} years", inc.get("revenue"), DEEP_ENOUGH_YEARS)
    return out


def compute_data_quality(financial_data: dict, metrics: dict, sector: str = "") -> float:
    """0-100: the share of data_quality_checks passed, less 15 when the figures are stale and 5 (at most 20) for each critical field missing."""
    checks = data_quality_checks(financial_data, metrics, sector)
    score = sum(c["ok"] for c in checks) / len(checks) * 100
    diag = financial_data.get("diagnostics", {})
    if diag.get("is_stale"):
        score = max(0.0, score - 15.0)
    score = max(0.0, score - min(20.0, len(diag.get("missing_fields", [])) * 5.0))
    return round(score, 1)


def compute_confidence(data_quality: float, metrics: dict, sector_matched: bool, sector: str = "") -> float:
    """Compute analysis confidence score 0-100."""
    base = data_quality * 0.6

    # Bonus for validated metrics
    keys = ("roe", "roa", "pat_margin", "revenue_cagr_3y", "pat_cagr_3y", "pb_ratio") if sector in _BANK_SECTORS | _NBFC_SECTORS | _INSURANCE_SECTORS \
        else ("roce", "roe", "ebitda_margin", "revenue_cagr_3y", "fcf_to_pat", "debt_to_equity")
    n_metrics = sum(1 for k in keys if metrics.get(k) is not None)
    metric_bonus = min(25.0, n_metrics * 4)

    sector_bonus = 5.0 if sector_matched else 0.0
    years = metrics.get("data_years", 0)
    depth_bonus = min(10.0, years * 2.5)

    confidence = base + metric_bonus * 0.25 + sector_bonus + depth_bonus
    return round(min(100.0, confidence), 1)
