"""Score Refinement — the explicit "fold the new engines' metrics into the
overall score" deliverable. This is the FINAL orchestrator stage (after
`pl_intelligence_scoring`/`balance_sheet_intelligence_scoring`/
`cash_flow_intelligence_scoring` have all already run this analysis) that
re-reads their already-computed results and blends them into the existing
`scoring.py`-produced `profitability`/`balance_sheet`/`cash_flow` category
scores, then recomputes `overall` via `scoring.recompute_overall()` using
the SAME, UNCHANGED weight dict `compute_scores()` already chose
(`UNIVERSAL_WEIGHTS` or a `SECTOR_WEIGHTS` entry — none of the 35 weight
dicts are touched by this module).

Chosen over reordering the pipeline (which would mean computing all three
intelligence engines BEFORE the "scoring" stage, touching 12 already-tuned
stages for no real benefit) — this module is purely additive: it reads
`analysis.scores` (already persisted) plus the three engines' already-
computed result dicts, and overwrites `analysis.scores`/`overall_score` in
place with a refined version.

Every blend is a BOUNDED pull of the base category score toward a 0-100
"proxy score" derived from that engine's own classifications (archetype,
volatility, conversion band, red-flag count) — never an unbounded
override. A single category score can move by at most `_MAX_ADJUSTMENT`
points from this refinement, and every blend's base/proxy/adjustment is
recorded in the returned `refinement` dict for traceability. When an
engine has no usable signal (e.g. no Screener data for that company yet),
its proxy is `None` and the base score is left untouched — never pulled
toward an arbitrary 50.
"""
from __future__ import annotations

from app.fundamental.calculations.scoring import SCORE_DIGITS, classify_overall_rating, exact_overall

_MAX_ADJUSTMENT = 10.0  # points a single category score may move from this refinement
_BLEND_FACTOR = 0.5     # how far the base score moves toward the proxy, before capping


def _clamp(v: float, lo: float = 0.0, hi: float = 100.0) -> float:
    return max(lo, min(hi, v))

# ── Cash Flow Intelligence proxy ────────────────────────────────────────────

_CF_ARCHETYPE_PROXY = {
    "CASH_COMPOUNDER": 90.0, "CASH_HARVEST": 82.0, "GROWTH_REINVESTMENT": 68.0,
    "ASSET_LIQUIDATION_SUPPORTED": 40.0, "WORKING_CAPITAL_TRAP": 30.0,
    "DEBT_FUNDED_BUSINESS": 15.0, "MIXED": 50.0,
}
_CF_VOLATILITY_PROXY = {
    "STABLE_CFO": 85.0, "DECLINING_CFO": 40.0, "VOLATILE_CFO": 45.0, "NEGATIVE_CFO_PATTERN": 15.0,
}
_CF_CONVERSION_BAND_PROXY = {"<50%": 30.0, "50-100%": 65.0, "~100%": 88.0, ">100%": 78.0}
_CF_RED_FLAG_PENALTY_PER_FLAG = 5.0
_CF_RED_FLAG_PENALTY_CAP = 15.0

# ── Balance Sheet Intelligence proxy ────────────────────────────────────────

_BS_ARCHETYPE_PROXY = {"STRONG": 88.0, "TRANSFORMING": 68.0, "MIDDLE": 48.0, "WEAK": 20.0}
_BS_RED_FLAG_PENALTY_PER_FLAG = 5.0
_BS_RED_FLAG_PENALTY_CAP = 15.0

# ── P&L Intelligence proxy ──────────────────────────────────────────────────
# `master_pl_score` is already a 0-100 figure (weighted M1-M5 blend, see
# `pl_intelligence/scoring.py::compute_master_score()`) — used directly as
# the proxy, no further derivation needed.


def _bounded_blend(base: float, proxy: float | None) -> tuple[float, float]:
    """Pulls `base` toward `proxy` by `_BLEND_FACTOR`, then caps the total
    movement at +/- `_MAX_ADJUSTMENT`. Returns (refined_score, adjustment)."""
    if proxy is None:
        return base, 0.0
    raw_adjustment = (proxy - base) * _BLEND_FACTOR
    adjustment = max(-_MAX_ADJUSTMENT, min(_MAX_ADJUSTMENT, raw_adjustment))
    return _clamp(base + adjustment), adjustment


def _triggered(result: dict) -> list[str]:
    return [f.get("flag_id") or "" for f in (result.get("risk_flags") or []) if f.get("status") == "TRIGGERED"]


def _second_look(parts: list[dict], flags: list[str], per_flag: float, cap: float) -> dict | None:
    """The average of the parts by their shares, less the flags: {"parts", "flags", "flag_points", "score"}. None with no part."""
    if not parts:
        return None
    total_w = sum(p["weight"] for p in parts)
    taken = min(cap, len(flags) * per_flag)
    score = sum(p["score"] * p["weight"] for p in parts) / total_w - taken
    return {"parts": parts, "flags": flags, "flag_points": taken, "score": max(0.0, min(100.0, score))}


def cash_flow_look(cfi_result: dict | None) -> dict | None:
    """Conversion band + archetype + volatility (0.35/0.40/0.25), minus 5 points a triggered flag, 15 at most. None when none of the
    three is known."""
    r = cfi_result or {}
    found = (("conversion", ((r.get("conversion") or {}).get("latest") or {}).get("band"), _CF_CONVERSION_BAND_PROXY, 0.35),
             ("archetype", (r.get("archetype") or {}).get("classification"), _CF_ARCHETYPE_PROXY, 0.40),
             ("volatility", (r.get("volatility") or {}).get("classification"), _CF_VOLATILITY_PROXY, 0.25))
    parts = [{"key": k, "value": v, "score": table[v], "weight": w} for k, v, table, w in found if v in table]
    return _second_look(parts, _triggered(r), _CF_RED_FLAG_PENALTY_PER_FLAG, _CF_RED_FLAG_PENALTY_CAP)


def balance_sheet_look(bsi_result: dict | None) -> dict | None:
    """The archetype's points, minus the flags'. `NOT_APPLICABLE` (banks) gives None: `compute_scores()` has their own thresholds."""
    r = bsi_result or {}
    kind = (r.get("archetype") or {}).get("classification")
    parts = [{"key": "archetype", "value": kind, "score": _BS_ARCHETYPE_PROXY[kind], "weight": 1.0}] if kind in _BS_ARCHETYPE_PROXY else []
    return _second_look(parts, _triggered(r), _BS_RED_FLAG_PENALTY_PER_FLAG, _BS_RED_FLAG_PENALTY_CAP)


def profitability_look(pli_result: dict | None) -> dict | None:
    """The P&L score M1-M5 (pl_intelligence/scoring.py), with its parts. Flags are not part of it."""
    score = (pli_result or {}).get("score") or {}
    if score.get("master_pl_score") is None:
        return None
    parts = [{"key": k, "value": None, "score": v, "weight": (score.get("weights") or {}).get(k)} for k, v in (score.get("components") or {}).items() if v is not None]
    return {"parts": parts, "flags": [], "flag_points": 0.0, "score": score["master_pl_score"]}


def _refine(base_score: float | None, look: dict | None, source: str) -> dict:
    if base_score is None:              # a part that is not scored for this kind of company (scoring.NOT_SCORED) has nothing to move
        return {"base_score": None, "proxy_score": None, "adjustment": 0.0, "refined_score": None, "exact": None, "source": None, "look": None}
    proxy = look["score"] if look else None
    refined, adjustment = _bounded_blend(base_score, proxy)
    return {
        "base_score": round(base_score, SCORE_DIGITS), "proxy_score": round(proxy, 2) if proxy is not None else None,
        "adjustment": round(adjustment, 2), "refined_score": round(refined, SCORE_DIGITS), "exact": refined, "source": source if look else None,
        # what the second look is made of, kept so the report can explain it (score_breakdown.py)
        "look": {k: look[k] for k in ("parts", "flags", "flag_points")} if look else None,
    }


def refine_cashflow_score(base_score: float, cfi_result: dict | None) -> dict:
    """The cash flow score from `scoring.py` (which sees cfo_to_pat, fcf_to_pat and fcf_margin only), moved toward the second look."""
    return _refine(base_score, cash_flow_look(cfi_result), "cash_flow_intelligence")


def refine_balance_sheet_score(base_score: float, bsi_result: dict | None) -> dict:
    """The balance sheet score (debt to equity, interest cover, current ratio), moved toward the second look."""
    return _refine(base_score, balance_sheet_look(bsi_result), "balance_sheet_intelligence")


def refine_profitability_score(base_score: float, pli_result: dict | None) -> dict:
    """The profitability score (margins, ROE, ROCE), moved toward the P&L score M1-M5."""
    return _refine(base_score, profitability_look(pli_result), "pl_intelligence")


def apply_score_refinement(scores: dict, pli_result: dict | None = None,
                            bsi_result: dict | None = None, cfi_result: dict | None = None,
                            governance_result: dict | None = None) -> dict:
    """Returns a NEW scores dict (never mutates `scores` in place) with
    `profitability`/`balance_sheet`/`cash_flow` replaced by their refined
    values and `overall` recomputed from the exact weight dict `scores`
    already carries (`scores["weights"]`, set by `compute_scores()` — the
    same `UNIVERSAL_WEIGHTS`/`SECTOR_WEIGHTS` entry, untouched). Returns
    `scores` unchanged if it carries no `weights` (e.g. the "scoring"
    stage itself failed upstream this run) — recomputing `overall` without
    the real weight dict would silently fall back to a wrong default.

    `governance_result` (see `governance_scoring.py::compute_governance_penalty()`)
    is applied as a direct penalty on `overall`, after the category blends
    below — it has no "base score" of its own to blend toward, unlike the
    three intelligence engines."""
    weights = scores.get("weights")
    if not weights:
        return scores

    exact = {c: scores.get(c, 50.0) for c in ("growth", "profitability", "cash_flow", "balance_sheet", "efficiency", "valuation")}
    exact.update({c: v for c, v in (scores.get("exact") or {}).items() if c in exact})       # before rounding, where kept
    profitability_refinement = refine_profitability_score(exact["profitability"], pli_result)
    balance_sheet_refinement = refine_balance_sheet_score(exact["balance_sheet"], bsi_result)
    cash_flow_refinement = refine_cashflow_score(exact["cash_flow"], cfi_result)
    exact.update({"profitability": profitability_refinement.pop("exact"), "balance_sheet": balance_sheet_refinement.pop("exact"), "cash_flow": cash_flow_refinement.pop("exact")})

    refined_scores = dict(scores)
    refined_scores["profitability"] = profitability_refinement["refined_score"]
    refined_scores["balance_sheet"] = balance_sheet_refinement["refined_score"]
    refined_scores["cash_flow"] = cash_flow_refinement["refined_score"]
    total = exact_overall(exact, weights)
    governance_penalty = (governance_result or {}).get("penalty") or 0.0
    if governance_penalty:
        total = _clamp(total - governance_penalty)
    overall = round(total, SCORE_DIGITS)
    refined_scores["exact"] = {**exact, "overall": total}
    refined_scores["overall"] = overall
    refined_scores["overall_rating"] = classify_overall_rating(overall)
    refined_scores["refinement"] = {
        "profitability": profitability_refinement,
        "balance_sheet": balance_sheet_refinement,
        "cash_flow": cash_flow_refinement,
        "governance": governance_result,
        "pre_refinement_overall": scores.get("overall"),
    }
    if governance_result and governance_result.get("flags"):
        refined_scores["red_flags"] = [
            *(scores.get("red_flags") or []),
            *(f"{f['severity'].title()} — {f['description']}" for f in governance_result["flags"]),
        ]
    return refined_scores
