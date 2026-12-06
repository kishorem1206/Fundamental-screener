"""Arithmetic the statements must satisfy (plan Phase 2), on Screener's lines, per statement type and period.

| Check | Difference | Denominator | PASS | WARNING | REJECT |
| balance sheet, liabilities side | TA - (equity + reserves + borrowings + other liabilities); banks: + deposits | TA | <= max(rounding, 0.5%) | <= 5% | > 5% |
| balance sheet, assets side | TA - (fixed assets + CWIP + investments + other assets) | TA | same | same | same |
| cash flow | (CFO + CFI + CFF) - net cash flow | largest of the four | <= max(rounding, 1%) | <= 5% | > 5% |
| P&L | revenue - expenses - operating profit (financing format: - interest too) | revenue | <= max(rounding, 0.5%) | <= 5% | > 5% |
| 4 quarters vs year | sum of the 4 quarters - the year | the year | <= max(rounding, 2%) | above; never REJECT (restatements) | - |
Screener's "Total Liabilities" is the balance-sheet total (it includes equity), so the liabilities side is
checked from its components.
"""
from __future__ import annotations

from datetime import date

from sqlalchemy.orm import Session

from app.fundamental.validation.checks.common import amounts, classify, load_statements, rounding_allowance, unusable
from app.fundamental.validation.result import CheckResult

_LIABILITIES = ("equity_capital", "reserves", "borrowings", "other_liabilities")
_BANK_LIABILITIES = ("equity_capital", "reserves", "deposits", "borrowing", "other_liabilities")
_ASSETS = ("fixed_assets", "capital_work_in_progress", "investments", "other_assets")
_CASH = ("cf_operating_cash_flow", "cf_investing_cash_flow", "cf_financing_cash_flow")
_PNL = ("pnl_sales", "pnl_expenses", "pnl_operating_profit")
_FLOWS = (("qtr_sales", "pnl_sales"), ("qtr_expenses", "pnl_expenses"), ("qtr_operating_profit", "pnl_operating_profit"),
          ("qtr_net_profit", "pnl_net_profit"))
KEYS = tuple(dict.fromkeys(("total_assets", *_LIABILITIES, *_BANK_LIABILITIES, *_ASSETS, *_CASH, "cf_net_cash_flow", *_PNL,
                            "pnl_interest", "pnl_net_profit", *(q for q, _ in _FLOWS))))


def _sum_check(check: str, company_id: str, stype: str, period: str, lines, parts: tuple[str, ...], total: str,
               pass_pct: float, reject_pct: float) -> CheckResult:
    got, missing, bad = amounts(lines, (*parts, total))
    if got is None:
        return unusable(check, company_id, stype, period, missing, bad)
    diff = abs(got[total] - sum(got[p] for p in parts))
    status, ratio, limit = classify(diff, got[total], rounding_allowance(len(parts) + 1), pass_pct, reject_pct)
    return CheckResult(check, status, company_id, stype, period, difference=round(diff, 4), denominator=got[total],
                       ratio=ratio, tolerance=limit, details={"parts": {p: got[p] for p in parts}, "total": total})


def balance_sheet(company_id: str, groups) -> list[CheckResult]:
    out = []
    for (stype, period), lines in sorted(groups.items()):
        if "total_assets" not in lines:
            continue
        bank = "deposits" in lines
        out.append(_sum_check("bs_identity_bank" if bank else "bs_identity", company_id, stype, period, lines,
                              _BANK_LIABILITIES if bank else _LIABILITIES, "total_assets", 0.005, 0.05))
        out.append(_sum_check("bs_assets_total", company_id, stype, period, lines, _ASSETS, "total_assets", 0.005, 0.05))
    return out


def cash_flow(company_id: str, groups) -> list[CheckResult]:
    out = []
    for (stype, period), lines in sorted(groups.items()):
        if "cf_net_cash_flow" not in lines and not any(k in lines for k in _CASH):
            continue
        got, missing, bad = amounts(lines, (*_CASH, "cf_net_cash_flow"))
        if got is None:
            out.append(unusable("cash_flow", company_id, stype, period, missing, bad))
            continue
        diff = abs(sum(got[k] for k in _CASH) - got["cf_net_cash_flow"])
        denominator = max(abs(v) for v in got.values())
        status, ratio, limit = classify(diff, denominator, rounding_allowance(4), 0.01, 0.05)
        out.append(CheckResult("cash_flow", status, company_id, stype, period, difference=round(diff, 4), denominator=denominator,
                               ratio=ratio, tolerance=limit, details=got))
    return out


def pnl(company_id: str, groups) -> list[CheckResult]:
    """Revenue - expenses = operating profit; Screener's financing format (lenders) also takes interest off.
    Both forms are tried and the closer one is reported, with its name."""
    out = []
    for (stype, period), lines in sorted(groups.items()):
        if "pnl_sales" not in lines:
            continue
        got, missing, bad = amounts(lines, _PNL)
        if got is None:
            out.append(unusable("pnl", company_id, stype, period, missing, bad))
            continue
        forms = {"operating": abs(got["pnl_sales"] - got["pnl_expenses"] - got["pnl_operating_profit"])}
        interest, _, _ = amounts(lines, ("pnl_interest",))
        if interest:
            forms["financing"] = abs(got["pnl_sales"] - interest["pnl_interest"] - got["pnl_expenses"] - got["pnl_operating_profit"])
        form = min(forms, key=forms.get)
        diff = forms[form]
        status, ratio, limit = classify(diff, got["pnl_sales"], rounding_allowance(3 + (form == "financing")), 0.005, 0.05)
        out.append(CheckResult("pnl", status, company_id, stype, period, difference=round(diff, 4), denominator=got["pnl_sales"],
                               ratio=ratio, tolerance=limit, details={**got, **(interest or {}), "form": form}))
    return out


def _quarter_ends(year_end: str) -> list[str]:
    d = date.fromisoformat(year_end)
    ends, y, m = [], d.year, d.month
    for _ in range(4):
        last = (date(y + (m == 12), m % 12 + 1, 1) - date.resolution)
        ends.append(last.isoformat())
        m -= 3
        if m <= 0:
            m, y = m + 12, y - 1
    return ends


def quarters_vs_year(company_id: str, groups) -> list[CheckResult]:
    """The four quarters of a year add up to the year, for flow lines; only when all four are on file.
    A gap is a WARNING at most: companies restate quarters."""
    out = []
    for (stype, period), lines in sorted(groups.items()):
        ends = _quarter_ends(period)
        for qkey, ykey in _FLOWS:
            if ykey not in lines:
                continue
            check = f"quarters_vs_year:{ykey[4:]}"
            quarters = [groups.get((stype, e), {}).get(qkey) for e in ends]
            if any(q is None for q in quarters):
                continue          # not all four quarters on file: nothing to compare
            got, missing, bad = amounts({**{f"q{i}": q for i, q in enumerate(quarters)}, ykey: lines[ykey]}, ("q0", "q1", "q2", "q3", ykey))
            if got is None:
                out.append(unusable(check, company_id, stype, period, missing, bad))
                continue
            total = sum(got[f"q{i}"] for i in range(4))
            diff = abs(total - got[ykey])
            status, ratio, limit = classify(diff, got[ykey], rounding_allowance(5), 0.02, None)
            out.append(CheckResult(check, status, company_id, stype, period, difference=round(diff, 4), denominator=got[ykey],
                                   ratio=ratio, tolerance=limit, details={"quarters": dict(zip(ends, [got[f"q{i}"] for i in range(4)])), "year": got[ykey]}))
    return out


def run(db: Session, company_id: str) -> list[CheckResult]:
    groups = load_statements(db, company_id, KEYS)
    return [*balance_sheet(company_id, groups), *cash_flow(company_id, groups), *pnl(company_id, groups), *quarters_vs_year(company_id, groups)]
