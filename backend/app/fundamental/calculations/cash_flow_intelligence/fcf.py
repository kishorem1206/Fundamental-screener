"""Free cash flow: one figure the app uses, and one it is compared with.

**The figure used everywhere** (ratios, scores, charts, rules) is the "Free Cash Flow" row Screener prints. What it is was
worked out from the accounts on 26 Dec 2026: cash from operations − fixed assets bought + fixed assets sold, within ₹2 Cr
in 977 of 1,003 company-years. **Cash from operations less capital spending** leaves the sales out, so the two differ by what
was sold plus rounding, since every line on Screener is a whole number of crores (Lohia Corp FY26: 325 − 33 + 1 = 293 against
294 printed, and 292 without the sale). Neither replaces the other, and a year with no capital spending on file has no
"less capital spending" figure: a missing line is not nil.
"""
from __future__ import annotations

_DIVERGENCE_TOLERANCE_PCT = 5.0
_ROUNDING_CR = 2.0      # four lines, each rounded to a crore
from app.fundamental.calculations.display import half_up

DEFINITION = "Cash from operations − fixed assets bought + fixed assets sold"
SIMPLE_DEFINITION = "Cash from operations − fixed assets bought"


def compute_fcf(reported_fcf: float | None, cfo: float | None, capex: float | None, assets_sold: float | None = None,
                period: str | None = None, basis: str | None = None) -> dict:
    """`capex` (fixed_assets_purchased) arrives negative-signed from Screener. `status`:
    RECONCILED (the lines give the printed figure), DIFFERENT (they do not: say so, keep the printed one), NOT_CHECKED (a line is
    missing), NOT_REPORTED (no printed figure: none is put in its place)."""
    simple = round(cfo + capex, 2) if cfo is not None and capex is not None else None
    rebuilt = round(simple + (assets_sold or 0.0), 2) if simple is not None else None

    divergence_pct = None
    if reported_fcf is not None and simple is not None and reported_fcf:
        divergence_pct = round(abs(reported_fcf - simple) / abs(reported_fcf) * 100, 2)

    if reported_fcf is None:
        status = "NOT_REPORTED"
    elif rebuilt is None:
        status = "NOT_CHECKED"
    else:
        near = abs(reported_fcf - rebuilt) <= max(_ROUNDING_CR, abs(reported_fcf) * 0.01)
        status = "RECONCILED" if near else "DIFFERENT"
    return {
        "reported_fcf": reported_fcf,
        "computed_fcf": simple,
        "divergence_pct": divergence_pct,
        "divergent": divergence_pct is not None and divergence_pct > _DIVERGENCE_TOLERANCE_PCT,
        "definition": DEFINITION, "simple_definition": SIMPLE_DEFINITION, "source": "Screener" if reported_fcf is not None else None,
        "cfo": cfo, "assets_bought": abs(capex) if capex is not None else None, "assets_sold": assets_sold, "rebuilt_fcf": rebuilt,
        "difference": round(reported_fcf - simple, 2) if reported_fcf is not None and simple is not None else None,
        "rounding": round(reported_fcf - rebuilt, 2) if reported_fcf is not None and rebuilt is not None else None,
        "status": status, "period": period, "basis": basis,
    }


def _ratio(name: str, top: float | None, below: float | None, top_name: str, below_name: str, period: str | None) -> dict:
    """One cash ratio with what it is made of. No percentage of a loss or of nothing."""
    why = (f"{top_name} not on file" if top is None else f"{below_name} not on file" if below is None
           else f"{below_name} is not above zero" if below <= 0 else None)
    return {"name": name, "value_pct": None if why else half_up(top / below * 100, 1), "numerator": top, "denominator": below,
            "formula": f"{top_name} ÷ {below_name}", "period": period, "reason": why}


def cash_ratios(fcf: float | None, cfo: float | None, pat: float | None, period: str | None) -> dict:
    """Free cash flow and operating cash against the same year's profit: Screener's free cash flow, never the simple figure."""
    return {"fcf_to_pat": _ratio("Free cash flow / profit", fcf, pat, "Free cash flow (Screener)", "net profit", period),
            "cfo_to_pat": _ratio("Operating cash / profit", cfo, pat, "Cash from operations", "net profit", period)}


def classify_fcf_quality(fcf_series: dict[str, float | None]) -> dict:
    """Spec §20 — from at least three years: two good years are not "consistent". `CONSISTENT_POSITIVE_FCF` needs
    every available period positive; `PERSISTENT_NEGATIVE_FCF` needs every
    period negative; anything mixed is `VOLATILE_FCF` (or `INTERMITTENT_FCF`
    when positive/negative periods alternate rather than trend)."""
    values = [v for v in fcf_series.values() if v is not None]
    if len(values) < 3:
        return {"classification": "INSUFFICIENT_DATA", "periods_available": len(values)}

    positive_count = sum(1 for v in values if v > 0)
    negative_count = sum(1 for v in values if v < 0)

    if positive_count == len(values):
        classification = "CONSISTENT_POSITIVE_FCF"
    elif negative_count == len(values):
        classification = "PERSISTENT_NEGATIVE_FCF"
    else:
        # sign changes between consecutive periods -> alternating (intermittent);
        # otherwise a volatile-but-trending mix
        sorted_periods = sorted(fcf_series.items())
        signs = [1 if v > 0 else (-1 if v < 0 else 0) for _, v in sorted_periods if v is not None]
        flips = sum(1 for a, b in zip(signs, signs[1:]) if a != b and a != 0 and b != 0)
        classification = "INTERMITTENT_FCF" if flips >= max(1, len(signs) // 2) else "VOLATILE_FCF"

    return {
        "classification": classification,
        "periods_available": len(values),
        "positive_periods": positive_count,
        "negative_periods": negative_count,
    }


OTHER_DUES_SHARE_PCT = 25.0


def other_dues_in_cash(other_working_capital: float | None, cfo: float | None) -> dict | None:
    """How much of the year's operating cash came from other dues going up (customers' advances, expenses not yet paid) and not from
    trading. Said only from a quarter of the cash on: Lohia Corp FY26, ₹156 Cr of ₹325 Cr. Such money is owed back in goods or cash."""
    if other_working_capital is None or not cfo or cfo <= 0 or other_working_capital <= 0:
        return None
    share = other_working_capital / cfo * 100
    return {"amount": half_up(other_working_capital, 1), "share_of_cfo_pct": half_up(share, 1)} if share >= OTHER_DUES_SHARE_PCT else None
