"""How the overall score comes about, part by part (user, 26 Dec 2026: "each section should have different scores for sub-sections").

Read-only and worked out from what the analysis stored, from the same tables the scores are worked out with (`scoring.component_parts`,
`score_refinement.*_look`), so the explanation and the score cannot drift apart. Every step is added up again and compared with the
stored score. Where they differ (an old report whose rules or figures have changed since) that part says so; it is never bent to fit.

Shape: rows (the six parts), each {score, share, points, parts, average, steps}; points of all rows, less the promoter deduction, are
the overall score."""
from __future__ import annotations

from app.fundamental.calculations.engine import MIN_TREND_YEARS
from app.fundamental.calculations.quarterly_growth import METRIC_WEIGHTS, points_of
from app.fundamental.calculations.scoring import (
    _DIRECTION_POINTS, _QUARTERLY_GROWTH_WEIGHT, ANNUAL_GROWTH_PARTS, UNIVERSAL_WEIGHTS, _clamp, _mean, _parts, component_parts, direction_weights, kind_of,
    printed_points, profitability_direction,
)
from app.fundamental.calculations.display import shown

NAMES = {"growth": "Growth", "profitability": "Profitability", "cash_flow": "Cash flow", "balance_sheet": "Balance sheet", "efficiency": "Efficiency", "valuation": "Valuation"}

# measure -> (name, unit, digits)
_MEASURES: dict[str, tuple[str, str, int]] = {
    "revenue_cagr_3y": ("Sales growth, 3 years, a year", "%", 1), "pat_cagr_3y": ("Profit growth, 3 years, a year", "%", 1),
    "eps_cagr_3y": ("EPS growth, 3 years, a year", "%", 1), "fcf_cagr_3y": ("Free cash flow growth, 3 years, a year", "%", 1),
    "ebitda_margin": ("EBITDA margin", "%", 1), "pat_margin": ("Net profit margin", "%", 1), "roe": ("ROE", "%", 1), "roce": ("ROCE", "%", 1), "roa": ("Return on assets", "%", 2),
    "cfo_to_pat": ("Operating cash flow to profit", "%", 0), "fcf_to_pat": ("Free cash flow to profit", "%", 0), "fcf_margin": ("Free cash flow to sales", "%", 1),
    "debt_to_equity": ("Debt to equity", "x", 2), "interest_coverage": ("Interest cover", "x", 1), "current_ratio": ("Current ratio", "x", 2),
    "asset_turnover": ("Sales to total assets", "x", 2), "inventory_days": ("Inventory days", " days", 0), "receivable_days": ("Receivable days", " days", 0),
    "pe_ratio": ("P/E", "x", 1), "ev_to_ebitda": ("EV to EBITDA", "x", 1), "pb_ratio": ("Price to book", "x", 1), "fcf_yield": ("Free cash flow yield", "%", 1), "ev_to_sales": ("EV to sales", "x", 1),
    "cost_to_income_ratio": ("Cost to income", "%", 1), "nim": ("Net interest margin", "%", 2),
}
_QUARTERLY = {"revenue": ("Sales, last four quarters against the four before", "%"), "pat": ("Profit, last four quarters against the four before", "%"),
              "eps": ("EPS, last four quarters against the four before", "%"), "margin": ("Operating margin, change over the same quarters", " points")}
_TREND = {"STRONGLY_IMPROVING": "rising strongly", "IMPROVING": "rising", "STABLE": "stable", "VOLATILE": "up and down", "DETERIORATING": "falling", "STRONGLY_DETERIORATING": "falling strongly"}
_LOOK_NAMES = {
    "profitability": "Second look: the profit and loss score", "balance_sheet": "Second look: the balance sheet's pattern and warning flags", "cash_flow": "Second look: the cash flow's pattern and warning flags"}
_LOOK_PARTS = {"M1": "Net margin against the sector's companies", "M2": "Room for the margin to rise, with sales growth", "M3": "Years for sales to double at the 3-year rate",
               "M4": "Share of profit from the main business", "M5": "The parent company's own share of the group", "conversion": "Cash flow against profit before working-capital changes", "archetype": "Pattern", "volatility": "Steadiness of cash flow"}
_LOOK_VALUES = {
    "STRONG": "strong", "TRANSFORMING": "changing for the better", "MIDDLE": "neither strong nor weak", "WEAK": "weak",
    "CASH_COMPOUNDER": "steady cash, reinvested", "CASH_HARVEST": "good cash, little reinvestment needed", "GROWTH_REINVESTMENT": "cash going into growth", "ASSET_LIQUIDATION_SUPPORTED": "helped by selling assets",
    "WORKING_CAPITAL_TRAP": "cash stuck in stock and customers", "DEBT_FUNDED_BUSINESS": "running on borrowed money", "MIXED": "mixed",
    "STABLE_CFO": "steady", "DECLINING_CFO": "falling", "VOLATILE_CFO": "up and down", "NEGATIVE_CFO_PATTERN": "often negative"}
_FLAG_NAMES = {
    "ACCOUNTING_IMBALANCE": "assets and liabilities do not match", "HIGH_LEVERAGE": "high debt against equity", "HIGH_LEVERAGE_INVESTIGATION": "very high debt", "LOW_CASH_EARNINGS_CONVERSION": "cash well below profit for three years",
    "WORKING_CAPITAL_DRAG": "customers' dues and stock growing faster than sales", "EXTERNAL_FUNDING_DEPENDENCE": "new shares issued while cash flow is weak", "RELATED_PARTY_EXPOSURE": "loans to related parties",
    "CONTINGENT_LIABILITY_RISK": "contingent liabilities", "UNPRODUCTIVE_CAPEX_INVESTIGATION": "new assets while cash flow is negative", "WORKING_CAPITAL_STRESS": "a longer cash cycle with less cash",
    "LIQUIDITY_PRESSURE": "short of cash for the near term", "MATURITY_LIQUIDITY_RISK": "debt due within a year", "LOW_CFO_CONVERSION": "cash flow low against profit before working-capital changes", "UNALLOCATED_CAPITAL_DRAG": "large unexplained investing items",
    "CFO_NEGATIVE_MULTIPLE_PERIODS": "several years of negative cash flow", "FCF_NEGATIVE_MULTIPLE_PERIODS": "several years of negative free cash flow", "CASH_RECONCILIATION_MISMATCH": "cash flow and cash balance do not match"}
_CLOSE = 0.15          # both sides are rounded to one decimal place


def _num(v: float, digits: int) -> str:
    return f"{v:,.{digits}f}"


def _value(key: str, v: float) -> str:
    _, unit, digits = _MEASURES[key]
    return f"{_num(v, digits)}{unit}"


def rule_text(value: float, table: list[tuple[float, float]], unit: str) -> str:
    """The two points of the table the figure lies between: "20% scores 80 and 25% scores 90"."""
    def at(p: tuple[float, float]) -> str:
        return f"{p[0]:g}{unit} scores {p[1]:g}"
    if value <= table[0][0]:
        return f"{table[0][0]:g}{unit} or less scores {table[0][1]:g}"
    if value >= table[-1][0]:
        return f"{table[-1][0]:g}{unit} or more scores {table[-1][1]:g}"
    for lo, hi in zip(table, table[1:]):
        if lo[0] <= value <= hi[0]:
            return at(lo) if value == lo[0] else at(hi) if value == hi[0] else f"{at(lo)} and {at(hi)}"
    return ""


def _shares(parts: list[dict]) -> list[dict]:
    """Share of the average (rescaled to what is on file) and the points each part gives it."""
    total = sum(p["weight"] for p in parts) or 1.0
    points = [p["score"] * p["weight"] / total for p in parts]
    return [{**p, "share": round(p["weight"] / total * 100, 1), "points": printed, "score": round(p["score"], 1)} for p, printed in zip(parts, printed_points(points, sum(points)))]


def _measured(parts: list[dict]) -> list[dict]:
    out = [{"key": p["key"], "label": _MEASURES[p["key"]][0], "value": _value(p["key"], p["value"]), "score": p["score"], "weight": p["weight"],
            "rule": rule_text(p["value"], p["table"], _MEASURES[p["key"]][1])} for p in parts]
    return _shares(out)


def _left_out(metrics: dict, kind: str, component: str, used: list[dict]) -> list[dict]:
    from app.fundamental.calculations.scoring import _PARTS_BY_KIND
    have = {p["key"] for p in used}
    table = ANNUAL_GROWTH_PARTS if component == "growth" else _PARTS_BY_KIND[kind].get(component, [])
    return [{"label": _MEASURES[k][0], "why": "needs four years of accounts" if k.endswith("_cagr_3y") and metrics.get(k) is None else
             "no figure on file" if metrics.get(k) is None else "not counted: there is no profit or value above zero to measure it by"} for k, *_ in table if k not in have]


def _growth(metrics: dict, scores: dict) -> tuple[list[dict], float | None]:
    groups: list[dict] = []
    annual = _parts(metrics, ANNUAL_GROWTH_PARTS)
    if annual:
        groups.append({"key": "annual", "label": "By year: the 3-year rates", "value": None, "score": _mean(annual), "weight": 1 - _QUARTERLY_GROWTH_WEIGHT, "rule": None, "parts": _measured(annual)})
    quarterly = metrics.get("quarterly_growth_score")
    if quarterly is not None:
        sub = []
        for key, pct in (metrics.get("quarterly_growth_pct") or {}).items():
            table = points_of(key)
            score = (metrics.get("quarterly_growth_scores") or {}).get(key)
            label, unit = _QUARTERLY[key]
            sub.append({"key": key, "label": label, "value": f"{shown(pct, 1, signed=True)}{unit}", "score": score if score is not None else _parts({key: pct}, [(key, table, 1.0)])[0]["score"],
                        "weight": METRIC_WEIGHTS[key], "rule": rule_text(pct, table, unit)})
        groups.append({"key": "quarterly", "label": "By quarter: the latest four quarters count most", "value": None, "score": quarterly, "weight": _QUARTERLY_GROWTH_WEIGHT, "rule": None, "parts": _shares(sub)})
    if not groups:
        return [], None
    return _shares(groups), _mean(groups)


def _direction_step(metrics: dict, scores: dict, kind: str) -> dict | None:
    stored = scores.get("profitability_direction")
    found = stored if stored is not None else profitability_direction(metrics, direction_weights(kind))
    if not found.get("signals"):
        return None
    weights = direction_weights(kind)
    parts = [{"key": k, "label": _MEASURES[k][0], "value": _TREND.get(label, label.lower()), "score": _DIRECTION_POINTS[label], "weight": weights.get(k, 0.0)} for k, label in found["signals"].items() if label in _DIRECTION_POINTS]
    total = sum(p["weight"] for p in parts) or 1.0
    series = [s for k in found["signals"] if isinstance(s := metrics.get(f"{k}_series"), dict)]
    short = bool(series) and max(sum(v is not None for v in s.values()) for s in series) < MIN_TREND_YEARS
    return {"key": "direction", "label": "Direction of the margins and returns", "points": found["adjustment"],
            "why": "A rising margin or return adds up to 7 points, a falling one takes off up to 18.",
            **({"old_rule": "This report was scored when two years counted as a direction. They no longer do: run the analysis again and this step is left out."} if short else {}),
            "parts": [{**p, "share": round(p["weight"] / total * 100, 1), "points": round(p["score"] * p["weight"] / total, 1)} for p in parts]}


def _look_step(component: str, found: dict, look: dict | None) -> dict | None:
    """The second look: how far it moved the score, and what it is made of when that is on file."""
    if found.get("proxy_score") is None:
        return None
    parts = _shares([{"key": p["key"], "label": _LOOK_PARTS.get(p["key"], p["key"]), "value": _LOOK_VALUES.get(p["value"], p["value"]) if p.get("value") else None,
                      "score": p["score"], "weight": p["weight"] or 0.0} for p in look["parts"]]) if look else []
    step = {"key": "second_look", "label": _LOOK_NAMES[component], "points": round(found["refined_score"] - found["base_score"], 1), "look_score": round(found["proxy_score"], 1),
            "why": f"The second look gives {shown(found['proxy_score'], 1)}. The score moves half of the way toward it, by 10 points at most.",
            "parts": parts, "flags": [_FLAG_NAMES.get(f, f.replace("_", " ").lower()) for f in look["flags"]] if look else [], "flag_points": look["flag_points"] if look else 0.0}
    if not look:
        step["parts_missing"] = "What the second look was made of was not kept with this report, and today's figures give another result. Run the analysis again to see it."
    return step


def stored_or_same(found: dict, now) -> dict | None:
    """What the second look was made of: as stored, or worked out today when that gives the very score the report used."""
    if found.get("look"):
        return found["look"]
    if found.get("proxy_score") is None or now is None:
        return None
    look = now()
    return look if look and abs(look["score"] - found["proxy_score"]) < _CLOSE else None


def build(scores: dict | None, metrics: dict | None, sector: str, looks: dict | None = None) -> dict | None:
    """`looks`: {component: function giving today's second look}, for reports stored before its parts were kept."""
    scores, metrics = scores or {}, metrics or {}
    if scores.get("overall") is None:
        return None
    kind, refinement, notes = kind_of(sector), scores.get("refinement") or {}, scores.get("component_notes") or {}
    weights = scores.get("weights") or UNIVERSAL_WEIGHTS
    used = sum(w for c, w in weights.items() if scores.get(c) is not None) or 1.0
    exact = scores.get("exact") or {}           # reports from before 26 Dec 2026 kept the rounded scores only
    rows, given = [], []
    for component, weight in weights.items():
        final, note = scores.get(component), notes.get(component) or {}
        row = {"key": component, "label": note.get("label") or NAMES.get(component, component), "note": note.get("note"), "weight": round(weight * 100, 1), "score": final}
        if final is None:
            rows.append({**row, "share": 0.0, "points": 0.0, "parts": [], "average": None, "steps": [], "left_out": [], "adds_up": True})
            continue
        if component == "growth":
            parts, average = _growth(metrics, scores)
            raw = _parts(metrics, ANNUAL_GROWTH_PARTS)
        else:
            raw = component_parts(metrics, kind, component)
            parts, average = _measured(raw), _mean(raw)
        steps = [s for s in ([_direction_step(metrics, scores, kind)] if component == "profitability" and raw else []) if s]
        base = _clamp((average if average is not None else 50.0) + sum(s["points"] for s in steps))
        found = refinement.get(component) or {}
        stored_base = found.get("base_score", final)
        look = _look_step(component, found, stored_or_same(found, (looks or {}).get(component))) if component in _LOOK_NAMES else None
        rows.append({**row, "share": round(weight / used * 100, 1), "points": 0.0, "parts": parts,
                     "average": None if average is None else round(average, 1), "steps": steps + ([look] if look else []),
                     "capped": bool(steps) and base in (0.0, 100.0), "left_out": _left_out(metrics, kind, component, raw), "adds_up": abs(base - stored_base) <= _CLOSE,
                     **({} if abs(base - stored_base) <= _CLOSE else {"mismatch": f"The figures kept with this report add up to {shown(base, 1)} today; the report was scored {shown(stored_base, 1)} by the rules of its day."})})
        given.append((rows[-1], (exact.get(component) if exact.get(component) is not None else final) * weight / used))
    governance = refinement.get("governance") or {}
    penalty = governance.get("penalty") or 0.0
    before = sum(p for _, p in given)
    total = _clamp(before - penalty)
    # the printed column, less the promoter deduction, adds up to the printed score
    aim = scores["overall"] + round(penalty, 1) if abs(total - scores["overall"]) <= _CLOSE and before >= penalty else before
    for (row, _), printed in zip(given, printed_points([p for _, p in given], aim)):
        row["points"] = printed
    return {"overall": scores["overall"], "rating": scores.get("overall_rating"), "rows": rows, "total": round(total, 1), "adds_up": abs(total - scores["overall"]) <= _CLOSE and all(r["adds_up"] for r in rows),
            "deduction": {"points": governance.get("penalty") or 0.0, "flags": governance.get("flags") or [], "checked": bool(governance)}}


def for_analysis(db, analysis) -> dict | None:
    """The breakdown of a stored analysis. The three second looks are worked out again only when a report did not keep their parts."""
    from app.fundamental.calculations import score_refinement as refinement
    from app.fundamental.calculations.balance_sheet_intelligence import compute_balance_sheet_intelligence
    from app.fundamental.calculations.cash_flow_intelligence import compute_cash_flow_intelligence
    from app.fundamental.calculations.pl_intelligence import compute_pl_intelligence

    sector = (analysis.sector_analysis or {}).get("sector_name") or ""
    return build(analysis.scores, analysis.metrics, sector, {
        "profitability": lambda: refinement.profitability_look(compute_pl_intelligence(db, analysis.stock_id, sector_name=sector)),
        "balance_sheet": lambda: refinement.balance_sheet_look(compute_balance_sheet_intelligence(db, analysis.stock_id, sector_name=sector)),
        "cash_flow": lambda: refinement.cash_flow_look(compute_cash_flow_intelligence(db, analysis.stock_id, sector_name=sector))})
