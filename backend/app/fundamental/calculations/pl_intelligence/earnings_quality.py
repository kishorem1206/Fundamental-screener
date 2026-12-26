"""How much of the year's profit comes from the business itself (spec Stage 10-11, redefined 26 Dec 2026).

Until then the "earnings quality index" was revenue ÷ (revenue + other income). That says how much of the money coming in is sales,
and nothing about profit: a company selling ₹1,700 crore and earning ₹11 crore of other income scored 99%, "high quality", and so
would one whose whole profit was that other income. Now:

    core profit         operating profit − depreciation − interest           (before other income and one-off items)
    core profit share   core profit ÷ profit before tax                      0 when the business itself loses money

Screener's profit statement is used line by line, on one basis and for one year; its "other income" already carries exceptional
items, so they fall outside core profit too. Nothing is worked out unless every line is on file. The share says where profit comes
from. It does not say whether the profit turned into cash (see the cash flow section) or will last.

`eqi` keeps its name in the stored results and the database; `label` and `formula` say what it now is.
"""
from __future__ import annotations

from app.fundamental.calculations.engine import safe_div

LABEL = "Core profit share"
FORMULA = "(operating profit − depreciation − interest) ÷ profit before tax"
EQI_HIGH_THRESHOLD = 0.90
EQI_MEDIUM_THRESHOLD = 0.75           # other income a quarter of profit before tax: the line the quarterly flags draw
ONE_OFF_GAIN_LIMIT = 0.10             # a one-off gain past a tenth of the year's profit keeps it from the top class

_NEEDED = ("ebitda", "depreciation", "finance_cost", "pbt")


def _none(why: str, period: dict) -> dict:
    return {"eqi": None, "label": LABEL, "formula": FORMULA, "confidence": "UNAVAILABLE", "classification": None, "reason": why, "core_profit": None,
            "pbt": period.get("pbt"), "other_income": period.get("other_income"), "sales_share_of_income": None, "exceptional_after_tax": period.get("exceptional_items")}


def compute_eqi(cascade_period: dict) -> dict:
    """`cascade_period`: one period's entry from `cascade.build_income_cascade()`."""
    p = cascade_period
    missing = [k for k in _NEEDED if p.get(k) is None]
    if missing:
        return _none("Not worked out: " + ", ".join({"ebitda": "operating profit", "finance_cost": "interest", "pbt": "profit before tax"}.get(k, k) for k in missing) + " not on file", p)
    pbt, other, revenue, one_off = p["pbt"], p.get("other_income"), p.get("revenue"), p.get("exceptional_items")
    core = round(p["ebitda"] - p["depreciation"] - p["finance_cost"], 2)
    if pbt <= 0:
        return {**_none("Not worked out: the year has no profit before tax to share out", p), "core_profit": core}
    share = max(0.0, min(core / pbt, 1.0))              # past 1 only when one-off losses pulled profit below what the business earned
    gain = one_off / p["pat"] if one_off and one_off > 0 and (p.get("pat") or 0) > 0 else 0.0
    if core <= 0:
        kind, reason = "LOW_QUALITY_NON_CORE_DEPENDENT", "The business itself made no profit; other income did"
    elif share >= EQI_HIGH_THRESHOLD and gain < ONE_OFF_GAIN_LIMIT:
        kind, reason = "HIGH_QUALITY", None
    elif share >= EQI_MEDIUM_THRESHOLD:
        kind, reason = "MODERATE_QUALITY", "A one-off gain is a tenth or more of the year's profit" if gain >= ONE_OFF_GAIN_LIMIT else None
    else:
        kind, reason = "LOW_QUALITY_NON_CORE_DEPENDENT", "Other income or one-off items are more than a quarter of profit before tax"
    return {
        "eqi": round(share, 4), "label": LABEL, "formula": FORMULA, "confidence": "MEDIUM",      # worked out from four reported lines
        "classification": kind, "reason": reason, "core_profit": core, "pbt": pbt, "other_income": other,
        "sales_share_of_income": round(share_of, 4) if revenue is not None and other is not None and (share_of := safe_div(revenue, revenue + other)) is not None else None,
        "exceptional_after_tax": one_off,
    }


def compute_non_core_income_ratios(cascade_period: dict) -> dict:
    """Other income against profit. Its parts (dividend, interest, gains) are one line at Screener, so they are not split. A year
    with a loss has no such share: ₹10 crore over a ₹5 crore loss is not "−200%"."""
    other_income = cascade_period.get("other_income")

    def share(of: float | None) -> float | None:
        return _pct(safe_div(other_income, of)) if of is not None and of > 0 else None

    return {
        "decomposition": "not_available",
        "reason": (
            "Screener.in's P&L reports Other Income as one aggregate line "
            "— dividend/interest/investment-gains/capital-gains/exceptional "
            "sub-buckets cannot be separated from what this app ingests."
        ),
        "aggregate_ratios": {
            "other_income_to_pat_pct": share(cascade_period.get("pat")),
            "other_income_to_pbt_pct": share(cascade_period.get("pbt")),
            "other_income_to_ebitda_pct": share(cascade_period.get("ebitda")),
        },
    }


def _pct(fraction: float | None) -> float | None:
    return round(fraction * 100, 2) if fraction is not None else None
