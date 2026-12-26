"""Moat evidence, return on incremental capital, capex against depreciation, the earnings-quality gap and the margin's
position in its own history (R5, docs/analysis/trade-reference/IMPLEMENTATION_ROADMAP.md).

Display only. Nothing here feeds a score. ROCE is Screener's (the app's one ROCE source).

**Inputs.** Screener's stored yearly and quarterly figures in `fa_metric_data_points`. One basis for the whole
company: consolidated when it files consolidated profit. One value per period: the latest retrieved, as in
peer_stats. Fiscal years only ("TTM" is used only where stated).

**Moat evidence** (seven tests on the last ten fiscal years; the first counts double, so 8 points). Evidence, not a
rating:
  1. ROCE at or above 15% in at least 8 of the last 10 years (fewer years: at least 80% of them; 5 needed)
  2. Returns held up: worst-year ROCE at or above 10%
  3. Stable margins: operating-margin standard deviation of 3 percentage points or less
  4. Margin premium: the 5-year median operating margin at least 3 points above the industry median (peer_stats)
  5. Grows with high returns: 5-year revenue CAGR of 8% or more and 5-year average ROCE of 15% or more
  6. Profits turn into cash: free cash flow ÷ net profit over 5 years of 0.8 or more
  7. Among the largest: top 5 by market cap in its industry group (peer_stats)

**Return on incremental capital** (rolling 3-year windows):
  ΔNOPAT ÷ Δ(equity + borrowings)
  - NOPAT = (profit before tax + interest) × (1 − tax rate). This includes other income, which is stated.
  - Shown as "n/m" when capital grew less than 5% or shrank.

**Capex ÷ depreciation:** capex = cash from operations − free cash flow (Screener's own definition of FCF). Also CWIP
÷ net block, both by year.

**Earnings-quality gap:** Σ(net profit − cash from operations) ÷ Σ net profit over 5 years. Positive means profit ran
ahead of cash.

**Margin position:** the trailing-12-month operating margin's percentile among the fiscal years on record, and the
direction of the last two quarters against the same quarters a year earlier.

**Lenders** (peer_stats.is_lender) get none of this. ROCE, operating margin, capex and cash-conversion tests do not
describe a bank's or NBFC's economics; Screener's "operating margin" for a lender is a financing margin.
"""
from __future__ import annotations

import statistics

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.fundamental.consolidated import choose
from app.fundamental.calculations.display import shown

KEYS = ["bs_ratio_roce_percent", "pnl_sales", "pnl_opm", "pnl_net_profit", "pnl_pbt", "pnl_interest", "pnl_tax_pct", "pnl_depreciation",
        "cf_free_cash_flow", "cf_operating_cash_flow", "capital_work_in_progress", "fixed_assets", "borrowings", "equity_capital", "reserves", "qtr_opm"]


def _years(series: dict, key: str) -> list[tuple[str, float]]:
    """Fiscal-year values, oldest first (TTM left out)."""
    return sorted(((p, v) for p, v in series.get(key, []) if p.upper() != "TTM"), key=lambda pv: pv[0])


def _cagr(first: float, last: float, years: int) -> float | None:
    return (last / first) ** (1 / years) - 1 if first > 0 and last > 0 and years > 0 else None


def moat(series: dict, industry_opm_median: float | None, cap_rank: int | None) -> dict:
    roce = [v for _, v in _years(series, "bs_ratio_roce_percent")][-10:]
    opm = [v for _, v in _years(series, "pnl_opm")][-10:]
    sales = [v for _, v in _years(series, "pnl_sales")]
    fcf = dict(_years(series, "cf_free_cash_flow"))
    pat = dict(_years(series, "pnl_net_profit"))
    tests = []

    def add(key: str, label: str, passed: bool | None, evidence: str, points: int = 1):
        tests.append({"key": key, "label": label, "passed": passed, "evidence": evidence, "points": points})

    if len(roce) >= 5:
        hi = sum(1 for v in roce if v >= 15)
        add("returns", "ROCE at or above 15% (counts double)", hi >= 0.8 * len(roce),
            f"ROCE ≥ 15% in {hi} of {len(roce)} years (median {shown(statistics.median(roce), 0)}%)", 2)
        add("worst_year", "Returns held up in the worst year", min(roce) >= 10, f"Worst year {shown(min(roce), 0)}%")
    else:
        add("returns", "ROCE at or above 15% (counts double)", None, f"Only {len(roce)} years of ROCE on record", 2)
        add("worst_year", "Returns held up in the worst year", None, "Too few years")
    if len(opm) >= 5:
        sd = statistics.pstdev(opm)
        add("stable_margins", "Stable margins", sd <= 3, f"Operating margin {shown(statistics.median(opm), 0)}% ± {shown(sd, 1)} pts over {len(opm)} years")
    else:
        add("stable_margins", "Stable margins", None, "Too few years")
    med5 = statistics.median(opm[-5:]) if len(opm) >= 5 else None
    if med5 is not None and industry_opm_median is not None:
        add("margin_premium", "Margin premium over its industry", med5 - industry_opm_median >= 3,
            f"5-year median operating margin {shown(med5, 0)}% vs industry median {shown(industry_opm_median, 0)}%")
    else:
        add("margin_premium", "Margin premium over its industry", None, "No industry median or too few years")
    g5 = _cagr(sales[-6], sales[-1], 5) if len(sales) >= 6 else None
    r5 = statistics.mean(roce[-5:]) if len(roce) >= 5 else None
    if g5 is not None and r5 is not None:
        add("growth_with_returns", "Grows while keeping returns high", g5 >= 0.08 and r5 >= 15,
            f"Revenue {shown(g5 * 100, 0)}% a year over 5 years with ROCE averaging {shown(r5, 0)}%")
    else:
        add("growth_with_returns", "Grows while keeping returns high", None, "Too few years")
    common = sorted(set(fcf) & set(pat))[-5:]
    if len(common) >= 3 and sum(pat[p] for p in common) > 0:
        ratio = sum(fcf[p] for p in common) / sum(pat[p] for p in common)
        add("cash", "Profits turn into free cash", ratio >= 0.8, f"Free cash flow {shown(ratio * 100, 0)}% of profit over {len(common)} years")
    else:
        add("cash", "Profits turn into free cash", None, "Too few years, or losses")
    if cap_rank is not None:
        add("size", "Among the largest in its industry", cap_rank <= 5, f"#{cap_rank} by market cap in its industry group (top 5 passes)")
    else:
        add("size", "Among the largest in its industry", None, "No market cap on record")
    tested = [t for t in tests if t["passed"] is not None]
    points = sum(t["points"] for t in tests if t["passed"])
    of = sum(t["points"] for t in tested)
    label = None if of < 5 else "wide moat evidence" if points >= of - 1 else "some moat evidence" if points >= of / 2 else "little moat evidence"
    return {"tests": tests, "points": points, "of": of, "reading": label}


def roiic(series: dict, window: int = 3) -> list[dict]:
    pbt, intr, tax = dict(_years(series, "pnl_pbt")), dict(_years(series, "pnl_interest")), dict(_years(series, "pnl_tax_pct"))
    eq, res, debt = dict(_years(series, "equity_capital")), dict(_years(series, "reserves")), dict(_years(series, "borrowings"))
    roce = dict(_years(series, "bs_ratio_roce_percent"))
    years = sorted(set(pbt) & set(eq) & set(res))
    nopat = {y: (pbt[y] + intr.get(y, 0.0)) * (1 - (tax.get(y, 25.0) / 100)) for y in years}
    cap = {y: eq[y] + res[y] + debt.get(y, 0.0) for y in years}
    out = []
    for i in range(window, len(years)):
        a, b = years[i - window], years[i]
        d_cap, d_nopat = cap[b] - cap[a], nopat[b] - nopat[a]
        nm = cap[a] <= 0 or d_cap < 0.05 * cap[a]
        out.append({"from": a[:4], "to": b[:4], "roiic_pct": None if nm else round(d_nopat / d_cap * 100, 1), "n_m": nm,
                    "added_nopat": round(d_nopat), "added_capital": round(d_cap), "roce_pct": roce.get(b)})
    return out[-6:]


def capex(series: dict) -> list[dict]:
    cfo, fcf, dep = dict(_years(series, "cf_operating_cash_flow")), dict(_years(series, "cf_free_cash_flow")), dict(_years(series, "pnl_depreciation"))
    cwip, block = dict(_years(series, "capital_work_in_progress")), dict(_years(series, "fixed_assets"))
    out = []
    for y in sorted(set(cfo) & set(fcf))[-5:]:
        cx = cfo[y] - fcf[y]
        out.append({"year": y[:4], "capex": round(cx), "depreciation": round(dep[y]) if y in dep else None,
                    "capex_to_dep": round(cx / dep[y], 2) if dep.get(y) else None,
                    "cwip_to_block": round(cwip[y] / block[y], 3) if y in cwip and block.get(y) else None})
    return out


def earnings_gap(series: dict) -> dict | None:
    cfo, pat = dict(_years(series, "cf_operating_cash_flow")), dict(_years(series, "pnl_net_profit"))
    years = sorted(set(cfo) & set(pat))[-5:]
    total = sum(pat[y] for y in years)
    if len(years) < 3 or total <= 0:
        return None
    return {"years": len(years), "from": years[0][:4], "to": years[-1][:4], "gap": round(sum(pat[y] - cfo[y] for y in years) / total, 4),
            "by_year": [{"year": y[:4], "profit": round(pat[y]), "cfo": round(cfo[y])} for y in years]}


def margin_position(series: dict) -> dict | None:
    annual = [v for _, v in _years(series, "pnl_opm")]
    ttm = next((v for p, v in series.get("pnl_opm", []) if p.upper() == "TTM"), None)
    if ttm is None or len(annual) < 5:
        return None
    pct = round(sum(1 for v in annual if v <= ttm) / len(annual) * 100)
    q = sorted(series.get("qtr_opm", []), key=lambda pv: pv[0])
    qd = dict(q)
    direction = None
    if len(q) >= 6:
        last2 = q[-2:]
        prior = [qd.get(f"{int(p[:4]) - 1}{p[4:]}") for p, _ in last2]
        if all(x is not None for x in prior):
            below = [v < pv for (_, v), pv in zip(last2, prior)]
            direction = "down" if all(below) else "up" if not any(below) else "mixed"
    return {"ttm": ttm, "median": statistics.median(annual), "low": min(annual), "high": max(annual), "years": len(annual), "percentile": pct,
            "direction": direction, "quarters": [{"quarter": p, "opm": v} for p, v in q[-8:]]}


def series_for(db: Session, stock_id: str) -> dict | None:
    from app.fundamental.framework.peer_stats import _choose
    rows = db.execute(text("select company_id, metric_key, period, statement_type, value, retrieved_at from fa_metric_data_points "
                           "where company_id = :c and metric_key = any(:k)"), {"c": stock_id, "k": KEYS}).all()
    basis = choose({b: [r[2] for r in rows if r[1] == "pnl_net_profit" and r[3] == b and len(r[2] or "") == 10] for b in ("CONSOLIDATED", "STANDALONE")})
    s = _choose([r for r in rows if r[3] == basis]).get(stock_id)
    if s is not None:
        s["_basis_used"] = basis.lower()                       # type: ignore[assignment]
    return s


def for_stock(db: Session, stock) -> dict:
    from app.fundamental.framework import peer_stats
    s = series_for(db, stock.id) or {}
    lender = peer_stats.is_lender(db, stock)
    out = {"symbol": stock.id, "lender": lender, "basis": s.get("_basis_used"), "margin_position": margin_position(s) if not lender else None}
    if lender:
        return out
    ind = peer_stats.industry_stats(db, stock)
    opm_median = next((r["median"] for r in ind["ratios"] if r["key"] == "opm"), None)
    out.update({"moat": moat(s, opm_median, ind["rank"]["market_cap"]["rank"]), "roiic": roiic(s), "capex": capex(s),
                "earnings_gap": earnings_gap(s), "industry_group": ind["group"]})
    return out
