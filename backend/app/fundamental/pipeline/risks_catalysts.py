"""Risk flags and catalysts from the calculated metrics, with the numbers behind each (moved out of orchestrator.py on
23 Dec 2026, when they were made to fit the business and the latest quarters).

- An industrial company's tests (debt/equity, interest cover, ROCE, free cash flow, cash conversion) are not applied to a
  lender or an insurer: its own framework supplies the ones that fit (NPAs, capital, credit cost, solvency).
- A group that consolidates a lender says so where its debt or cash flow is flagged.
- A catalyst needs the fact it names: "Deleveraging" needs borrowings that fell (not only a ratio that did, after a share
  issue: Cholamandalam), and "Margin Expansion" needs a margin that rose over three years and has not dropped since."""
from __future__ import annotations

import re

from app.fundamental.calculations.financial_companies import FINANCIAL
from app.fundamental.calculations.money import crore
from app.fundamental.calculations.pl_intelligence.margin_trends import classify_margin_direction
from app.fundamental.calculations.display import shown

HIGH_PE = 50               # one level for every company; the Sector table judges a P/E by its industry's own levels
_STILL_THERE_PP = 1.0      # the last four quarters may run this far below the year before a gain counts as gone


def _fy(period: str) -> str:
    return f"FY{str(period)[2:4]}"


def _risk(severity: str, category: str, title: str, description: str, evidence: dict, confidence: float) -> dict:
    return {"severity": severity, "category": category, "title": title, "description": description, "evidence": evidence, "confidence": confidence}


def _pe_differs(pe: float | None, status: str | None) -> bool:
    """The flag says "very high" and the industry's levels do not (Indian Hotels at 62.7x: "GOOD" for a hotel company)."""
    return pe is not None and pe > HIGH_PE and status in ("EXCELLENT", "GOOD", "FAIR")


def pe_table_note(pe: float | None, status: str | None) -> str | None:
    """For the Sector table's P/E row."""
    return f"Judged by this industry's own levels. A separate flag calls any P/E above {HIGH_PE}x very high, whatever the industry." if _pe_differs(pe, status) else None


def risks(metrics: dict, sector_name: str | None = None, arm: dict | None = None, stmts: dict | None = None, pe_status: str | None = None) -> list[dict]:
    """`pe_status`: how the Sector table reads the P/E."""
    out: list[dict] = []
    group = ""
    if arm:
        from app.fundamental.calculations.finance_arm import sentence
        group = " " + sentence(arm)
    if sector_name not in FINANCIAL:
        de = metrics.get("debt_to_equity")
        if de is not None and de > 2.0:
            out.append(_risk("MEDIUM" if arm else "HIGH", "BALANCE_SHEET", "High Debt-to-Equity",
                             f"Borrowings are {shown(de, 2)} times equity." + (group or " That raises financial risk."), {"debt_to_equity": de, "threshold": 2.0}, 0.9))
        ic = metrics.get("interest_coverage")
        if ic is not None and ic < 2.0:
            out.append(_risk("HIGH" if ic < 1.0 else "MEDIUM", "BALANCE_SHEET", "Weak Interest Coverage",
                             (f"Profit before interest covers only {shown(ic, 1)} times the interest bill." if ic >= 0 else "The company made a loss even before interest."),
                             {"interest_coverage": ic}, 0.88))
        roce = metrics.get("roce")
        if roce is not None and roce < 8:
            out.append(_risk("MEDIUM", "PROFITABILITY", "Low Capital Returns (ROCE)", f"ROCE of {shown(roce, 1)}% (Screener) is below a usual cost of capital.", {"roce": roce}, 0.85))
        series = {k: v for k, v in (metrics.get("roce_series") or {}).items() if v is not None}
        last3 = list(series.items())[-3:]
        if len(last3) == 3 and last3[0][1] > last3[1][1] > last3[2][1] and metrics.get("roce_trend") in ("STRONGLY_DETERIORATING", "DETERIORATING"):
            out.append(_risk("MEDIUM", "PROFITABILITY", "Declining ROCE Trend",
                             f"ROCE fell two years running: {', '.join(f'{shown(v, 0)}% in {y}' for y, v in last3)} (Screener).", {"roce_series": dict(last3)}, 0.8))
        fcf = metrics.get("fcf_latest")
        if fcf is not None and fcf < 0:
            out.append(_risk("MEDIUM", "CASH_FLOW", "Negative Free Cash Flow",
                             f"Free cash flow was {crore(fcf / 1e7)} in the latest year: operations did not pay for the capital spending."
                             + (" New loans given out by the lending business count as an operating outflow." if arm else ""), {"fcf_latest": fcf}, 0.85))
        elif (conv := metrics.get("fcf_to_pat")) is not None and 0 <= conv < 30:
            out.append(_risk("LOW", "CASH_FLOW", "Low Cash Conversion", f"Free cash flow was {shown(conv, 0)}% of net profit in the latest year.", {"fcf_to_pat": conv}, 0.78))
    # NTPC FY26: net profit of ₹27,546 Cr on ₹24,669 Cr before tax. The credit does not recur, but the P/E rests on it.
    year = (stmts or {}).get("years") or []
    row = stmts["rows"][year[-1]] if year and stmts else {}
    before, after = row.get("pbt"), row.get("net_profit")
    if before and after and before > 0 and after > before * 1.01:
        out.append(_risk("MEDIUM", "PROFITABILITY", "Profit Lifted by a Tax Credit",
                         f"{_fy(year[-1])} net profit of {crore(after)} is above the {crore(before)} earned before tax: a tax credit of {crore(after - before)} "
                         "raised it, and with it the earnings per share the P/E is worked out on.", {"pbt": before, "net_profit": after}, 0.9))
    pe = metrics.get("pe_ratio")
    if pe is not None and pe > HIGH_PE:
        text = f"P/E of {shown(pe, 1)}x (Screener) prices in a lot of growth."
        if _pe_differs(pe, pe_status):
            text += (f" This flag uses one level, {HIGH_PE}x, for every company. The Sector table uses the usual levels of its industry"
                     f"{f' ({sector_name})' if sector_name else ''} and reads the same P/E as {pe_status.title()}.")
        out.append(_risk("MEDIUM", "VALUATION", "Very High Valuation", text, {"pe_ratio": pe, "threshold": HIGH_PE}, 0.82))
    return out


def _words(title: str) -> frozenset[str]:
    return frozenset(w for w in re.findall(r"[a-z]+", (title or "").lower()) if w not in {"the", "a", "of", "to", "and", "high", "low", "very", "weak"})


def merge(first: list[dict], second: list[dict]) -> list[dict]:
    """`first`, then those of `second` that say something new. The same finding came twice from two engines ("Low Cash
    Conversion" on TVS Motor)."""
    out = list(first)
    for r in second:
        words = _words(r.get("title") or "")
        if words and any(words == _words(x.get("title") or "") for x in out):
            continue
        out.append(r)
    return out


def _margin(row: dict) -> float | None:
    return 100 * row["ebitda"] / row["sales"] if row.get("sales") and row.get("ebitda") is not None else None


def catalysts(metrics: dict, sector_name: str | None = None, stmts: dict | None = None) -> list[dict]:
    """`stmts`: Screener's statements (screener_statements.load); without them the margin and debt catalysts are not given."""
    out: list[dict] = []
    financial = sector_name in FINANCIAL
    rows, years = (stmts or {}).get("rows") or {}, (stmts or {}).get("years") or []
    now, before = (rows[years[-1]], rows[years[-2]]) if len(years) >= 2 else ({}, {})
    ttm = _margin((stmts or {}).get("ttm") or {})
    held = ttm is None or _margin(now) is None or ttm >= _margin(now) - _STILL_THERE_PP      # the latest quarters have not undone the year
    recent = f"; the last four quarters ran at {shown(ttm, 1)}%" if ttm is not None else ""

    if not financial:
        series = list({k: v for k, v in (metrics.get("roce_series") or {}).items() if v is not None}.items())[-3:]
        if metrics.get("roce_trend") in ("IMPROVING", "STRONGLY_IMPROVING") and len(series) >= 2 and held:
            out.append({"type": "COMPANY_SPECIFIC", "title": "Improving Capital Efficiency", "confidence": 0.82,
                        "description": f"ROCE rose to {shown(series[-1][1], 0)}% in {series[-1][0]} from {shown(series[-2][1], 0)}% the year before (Screener)."})
        conv = metrics.get("fcf_to_pat")
        if conv and conv > 80 and (metrics.get("fcf_latest") or 0) > 0:
            out.append({"type": "STRUCTURAL", "title": "Strong Cash Generation", "confidence": 0.85,
                        "description": f"Free cash flow was {shown(conv, 0)}% of net profit in the latest year."})
    growth = metrics.get("revenue_cagr_3y")
    last = 100 * (now["sales"] / before["sales"] - 1) if now.get("sales") and (before.get("sales") or 0) > 0 else None
    if growth and growth > 15 and (last is None or last >= growth / 2):
        out.append({"type": "GROWTH", "title": "Strong Revenue Growth", "confidence": 0.88,
                    "description": f"Revenue grew {shown(growth, 1)}% a year over three years" + (f", and {shown(last, 1)}% in {_fy(years[-1])}." if last is not None else ".")})
    if not financial:
        owed, owed_before = now.get("borrowings"), before.get("borrowings")
        interim = rows.get((stmts or {}).get("balance_date")) or {}
        latest_owed = interim.get("borrowings", owed)
        if owed is not None and owed_before and owed_before > 0.05 * (before.get("total_assets") or 0) and owed < 0.95 * owed_before and (latest_owed or 0) <= 1.02 * owed:
            out.append({"type": "BALANCE_SHEET", "title": "Falling Debt", "confidence": 0.80,
                        "description": f"Borrowings fell from {crore(owed_before)} in {_fy(years[-2])} to {crore(owed)} in {_fy(years[-1])}."})
        margins = {y: m for y in years[-4:] if (m := _margin(rows[y])) is not None}
        if len(margins) >= 3 and held and classify_margin_direction(margins) == "EXPANSION":
            first = min(margins)
            out.append({"type": "PROFITABILITY", "title": "Margin Expansion", "confidence": 0.82,
                        "description": f"Operating margin rose from {shown(margins[first], 1)}% in {_fy(first)} to {shown(margins[max(margins)], 1)}% in {_fy(max(margins))}{recent}."})
    return out
