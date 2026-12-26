"""Screener.in's statements as the base of an analysis's figures (the app's rule: "Screener for statements"), for the
company and for its peers.

The metric calculator (engine.py) was written for Yahoo's statements. On 23 Dec 2026 that gave wrong or empty figures:
  * Yahoo stopped sending total revenue and EPS for Indian companies, so every revenue-based figure vanished;
  * it gives Infosys and HCLTech in US dollars, which were read as rupees (EV/EBITDA 925.6x);
  * its debt includes acceptances and leases, so Coromandel's net debt (₹6,106 Cr) exceeded its borrowings (₹1,506 Cr);
  * its revenue for lenders is net of interest (LIC Housing ₹8,550 Cr against ₹28,838 Cr of income).

`rebase()` puts Screener's yearly figures into the same structure, so the calculator and everything after it are
unchanged. Yahoo is kept only for what Screener does not publish (current assets and current liabilities, which only the
current, quick and cash ratios read), converted to rupees first when Yahoo reports in another currency.

Definitions, the same ones the report's P&L and balance-sheet sections use:
  EBITDA        Screener's operating profit: before other income, depreciation, interest and tax. None for a lender or an
                insurer, where it means nothing.
  EBIT          EBITDA less depreciation
  net debt      borrowings, without lease liabilities, less cash, bank balances and current investments, on the same date
                (`net_debt_parts`). Screener counts leases as borrowings and does not separate current investments, so both come
                from the balance sheet filed with NSE; without it, borrowings less cash. An airline's leases pay for its
                aircraft, so they stay in
  EV            market cap + borrowings + outside shareholders' interest − cash equivalents − current investments. Leases stay
                in: EBITDA is before the rent they replace
  EV/EBITDA     EV ÷ the last four quarters' EBITDA
  P/B           market cap ÷ (equity capital + reserves) of the latest balance sheet, i.e. Screener's book value per share
  owners' profit   net profit after the outside shareholders' part ("Profit for EPS"); "Profit for PE" also leaves out
                exceptional items, and is what Screener divides by for its P/E and ROE
"""
from __future__ import annotations

import copy
from datetime import date

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.fundamental.bie.latest import LATEST_FILED
from app.fundamental.calculations.financial_companies import FINANCIAL
from app.fundamental.consolidated import choose

CR = 1e7
CONSOLIDATED, STANDALONE = "CONSOLIDATED", "STANDALONE"
YEARS = 5

_KEYS = {
    "pnl_sales": "sales", "pnl_operating_profit": "ebitda", "pnl_depreciation": "depreciation", "pnl_interest": "interest",
    "pnl_other_income": "other_income", "pnl_pbt": "pbt", "pnl_net_profit": "net_profit", "pnl_eps": "eps", "pnl_dividend_payout": "payout",
    "pnl_sched_material_cost": "material_cost", "pnl_sched_minority_share": "minority_share",
    "pnl_sched_profit_for_eps": "owners_profit", "pnl_sched_profit_for_pe": "profit_for_pe",
    "total_assets": "total_assets", "equity_capital": "equity_capital", "reserves": "reserves", "borrowings": "borrowings", "investments": "investments",
    "bs_sched_cash_equivalents": "cash", "bs_sched_inventories": "inventory", "bs_sched_trade_receivables": "receivables",
    "bs_sched_trade_payables": "payables", "bs_sched_non_controlling_int": "outside_interest",
    "bs_sched_long_term_borrowings": "long_term_borrowings", "bs_sched_lease_liabilities": "leases", "bs_sched_loans_n_advances": "loans",
    "cf_operating_cash_flow": "cfo", "cf_investing_cash_flow": "cfi", "cf_financing_cash_flow": "cff", "cf_free_cash_flow": "fcf",
    "cf_sched_inv_fixed_assets_purchased": "capex",
}


LEASES_ARE_DEBT = frozenset({"Aviation"})
_FILED = {"BorrowingsCurrent": "filed_debt_short", "BorrowingsNoncurrent": "filed_debt_long", "CashAndCashEquivalents": "filed_cash",
          "BankBalanceOtherThanCashAndCashEquivalents": "filed_bank", "CurrentInvestments": "current_investments",
          "OtherCurrentFinancialLiabilities": "filed_other_short", "OtherNoncurrentFinancialLiabilities": "filed_other_long"}


def filed_balance(db: Session, company_id: str, basis: str) -> dict[str, dict[str, float]]:
    """{balance-sheet date: {field: ₹ Cr}} of the lines net debt needs, from the company's results filed with NSE."""
    rows = db.execute(text(
        "select distinct on (key, period_end) key, period_end, value_num from bie_facts where company_id = :c and fact_type = 'financial' "
        "and statement_type = :b and key = any(:k) and coalesce(dimension, '') = '' and period_type = 'INSTANT' and value_num is not null "
        f"and verification_status = 'VERIFIED' order by key, period_end, {LATEST_FILED}"), {"c": company_id, "b": basis, "k": list(_FILED)}).all()
    out: dict[str, dict[str, float]] = {}
    for key, end, value in rows:
        out.setdefault(end.isoformat(), {})[_FILED[key]] = float(value) / CR
    return out


def load(db: Session, company_id: str) -> dict | None:
    """{"basis", "years": [ascending fiscal year ends], "rows": {period: {field: ₹ Cr}}, "ttm": {field: ₹ Cr}, "balance_date"}
    or None when Screener's annual results are not on file.

    One basis throughout: consolidated, unless the company files none or stopped filing it (app.fundamental.consolidated)."""
    rows = db.execute(text(
        "select distinct on (statement_type, metric_key, period) statement_type, metric_key, period, value from fa_metric_data_points "
        "where company_id = :c and source = 'SCREENER' and metric_key = any(:k) and value is not null "
        "and statement_type in ('CONSOLIDATED', 'STANDALONE') and (period = 'TTM' or period ~ '^[0-9]{4}-[0-9]{2}-[0-9]{2}$') "
        "order by statement_type, metric_key, period, retrieved_at desc nulls last"), {"c": company_id, "k": list(_KEYS)}).all()
    by: dict[str, dict[str, dict[str, float]]] = {CONSOLIDATED: {}, STANDALONE: {}}
    for basis, key, period, value in rows:
        by[basis].setdefault(period, {})[_KEYS[key]] = float(value)
    fiscal = {b: [p for p, r in t.items() if p != "TTM" and "sales" in r] for b, t in by.items()}
    if not any(fiscal.values()):
        return None
    basis = choose(fiscal)
    table = by[basis]
    for period, lines in filed_balance(db, company_id, basis).items():
        if period in table:
            table[period].update(lines)
    years = sorted(p for p, r in table.items() if p != "TTM" and "sales" in r)
    return {"basis": basis, "years": years, "rows": {p: r for p, r in table.items() if p != "TTM"}, "ttm": table.get("TTM", {}),
            "balance_date": max((p for p, r in table.items() if p != "TTM" and "reserves" in r), default=None)}


def owners_profit(row: dict) -> float | None:
    """The year's net profit after the outside shareholders' part, before any exceptional-item adjustment."""
    if row.get("owners_profit") is not None:
        return row["owners_profit"]
    if row.get("net_profit") is None:
        return None
    return row["net_profit"] + (row.get("minority_share") or 0.0)     # stored negative


def shares_cr(row: dict) -> float | None:
    """The year's shares on today's basis (crore): owners' profit ÷ EPS, which Screener restates for splits and bonuses.
    None in a loss year, or when the two are too small to give a count."""
    profit, eps = owners_profit(row), row.get("eps")
    return profit / eps if profit and eps and profit > 0 and eps > 0 else None


def share_counts(stmts: dict, shares_now_cr: float | None = None) -> dict[str, float]:
    """{fiscal year end: crore shares on today's basis}. Exact where Screener's breakdown of the profit is on file. Without
    it, the whole group's profit ÷ EPS counts too many shares for a group with outside shareholders, so every year is scaled
    by today's issued shares ÷ the latest year's count when the two are more than 3% apart (Godrej Industries: 65 crore
    implied, 33.7 crore issued)."""
    counts = {y: n for y in stmts["years"] if (n := shares_cr(stmts["rows"][y]))}
    exact = any(stmts["rows"][y].get("owners_profit") is not None for y in counts)
    if counts and shares_now_cr and not exact:
        k = shares_now_cr / counts[max(counts)]
        if 0.2 < k < 0.97:
            counts = {y: n * k for y, n in counts.items()}
    return counts


def per_share(stmts: dict, shares_now_cr: float | None = None) -> list[tuple[str, float | None, float | None]]:
    """[(fiscal year end, EPS, book value per share)] on today's share basis, oldest first. Fiscal years only: a half-year
    balance sheet is not a year's book value. A loss year takes the nearest year's share count."""
    counts = share_counts(stmts, shares_now_cr)
    out = []
    for y in stmts["years"]:
        row = stmts["rows"][y]
        shares = counts.get(y) or next((counts[k] for k in sorted(counts, key=lambda k: abs(int(k[:4]) - int(y[:4])))), None)
        worth = net_worth(row)
        out.append((y, row.get("eps"), worth / shares if worth is not None and shares else None))
    return out


def net_worth(row: dict) -> float | None:
    """₹ Cr: the owners' equity, i.e. equity capital + reserves."""
    return None if row.get("equity_capital") is None or row.get("reserves") is None else row["equity_capital"] + row["reserves"]


def net_debt_parts(row: dict, leases_are_debt: bool = False) -> dict | None:
    """{"net_debt", "borrowings", "leases", "cash", "current_investments"} in ₹ Cr, or None unless borrowings and cash are both known
    for that date. `leases`: what Screener's borrowings hold beyond the borrowings filed, left out here; None when nothing was.
    `current_investments`: None when the filed balance sheet is not on file, so they could not be counted; zero when Screener's
    investments, current and long-term together, are zero.

    Lohia Corp, Sep 2026: borrowings 135 − cash 29 was printed as net debt of ₹106 crore; the company, with ₹210 crore in current
    investments and ₹19 crore of leases, reports net cash of ₹123 crore."""
    owed = row.get("borrowings")
    if owed is None:
        return None
    filed = [row.get(k) for k in ("filed_debt_short", "filed_debt_long", "filed_cash", "filed_bank", "current_investments")]
    whole = all(v is not None for v in filed)
    leases = None
    if not leases_are_debt:
        if whole and owed > filed[0] + filed[1]:
            # leases are filed under "other financial liabilities": a gap larger than that line is something else, and stays
            gap = owed - filed[0] - filed[1]
            if gap <= (row.get("filed_other_short") or 0.0) + (row.get("filed_other_long") or 0.0) + 1:
                leases = gap
        if leases is None and row.get("leases") and row["leases"] <= owed:
            leases = row["leases"]
    cash = filed[2] + filed[3] if whole else row.get("cash")
    if cash is None:
        return None
    borrowings, invested = owed - (leases or 0.0), row.get("current_investments")
    if invested is None and row.get("investments") == 0:
        invested = 0.0
    return {"net_debt": round(borrowings - cash - (invested or 0.0), 2), "borrowings": round(borrowings, 2), "leases": round(leases, 2) if leases else None,
            "cash": round(cash, 2), "current_investments": None if invested is None else round(invested, 2)}


def net_debt(row: dict, leases_are_debt: bool = False) -> float | None:
    """₹ Cr; see `net_debt_parts`."""
    parts = net_debt_parts(row, leases_are_debt)
    return parts["net_debt"] if parts else None


def net_debt_unknown(stmts: dict, leases_are_debt: bool = False) -> set[str]:
    """The year ends whose net debt cannot stand beside the others: investments are on the books, how much of them is current is not
    known, and for another date it is. One method for one series (Lohia Corp: ₹124 Cr owed at March 2026 with ₹157 Cr of
    investments left out, beside net cash of ₹124 Cr in September with them counted)."""
    parts = {p: net_debt_parts(r, leases_are_debt) for p, r in stmts["rows"].items() if p in stmts["years"] or p == stmts["balance_date"]}
    known = {p for p, x in parts.items() if x and x["current_investments"]}
    return {p for p, x in parts.items() if x and x["current_investments"] is None} if known else set()


def currency_factor(financial_data: dict, stmts: dict | None) -> float | None:
    """What one unit of Yahoo's statements is worth in rupees. 1 for a company that reports in rupees. For one that reports
    in another currency (Infosys, HCLTech: US dollars), Screener's total assets ÷ Yahoo's for the same year end. None when
    that cannot be worked out: Yahoo's statement figures are then left out rather than shown in the wrong unit."""
    info = financial_data.get("company_info") or {}
    currency = info.get("financial_currency")
    if currency in (None, "", "INR"):
        return 1.0
    yahoo = (financial_data.get("balance") or {}).get("total_assets") or {}
    for year in reversed((stmts or {}).get("years", [])):
        ours, theirs = stmts["rows"][year].get("total_assets"), yahoo.get(f"FY{year[:4]}")
        if ours and theirs:
            return ours * CR / theirs
    return None


def rebase(financial_data: dict, stmts: dict | None, financial_company: bool = False, leases_are_debt: bool = False) -> dict:
    """A copy of `financial_data` whose yearly income, balance-sheet and cash-flow series are Screener's, in rupees."""
    data = copy.deepcopy(financial_data)
    factor = currency_factor(financial_data, stmts)
    if factor != 1.0:
        for block in ("income", "balance", "cash_flow"):
            for name, series in (data.get(block) or {}).items():
                per_share = name in ("diluted_eps", "basic_eps")
                data[block][name] = {} if factor is None or per_share else {y: None if v is None else v * factor for y, v in series.items()}
        data["quarterly"] = {}
        for k in ("trailing_eps", "book_value", "forward_eps", "price_to_book", "ev_to_ebitda", "ev_to_revenue", "price_to_sales", "enterprise_value"):
            (data.get("market") or {}).pop(k, None)
    if not stmts:
        return data

    years, rows = stmts["years"][-YEARS:], stmts["rows"]
    yahoo_cash = [v for _, v in sorted(((data.get("balance") or {}).get("cash") or {}).items()) if v is not None]

    def series(get) -> dict[str, float]:
        out = {}
        for y in years:
            v = get(rows[y])
            if v is not None:
                out[f"FY{y[:4]}"] = v
        return out

    def rupees(field: str) -> dict[str, float]:
        return series(lambda r: None if r.get(field) is None else r[field] * CR)

    def less(a: str, b: str):
        return lambda r: None if r.get(a) is None or r.get(b) is None else (r[a] - r[b]) * CR

    def gross(r: dict) -> float | None:
        m, s = r.get("material_cost"), r.get("sales")
        return (s - m) * CR if m and s and 0.05 * s < m < s else None        # an airline's or a software firm's materials are next to nothing: no 99% "gross margin"

    # a developer's stock is netted off its material cost: ₹1,178 Cr on sales of ₹19,657 Cr one year, minus ₹5,638 Cr the next
    # (Godrej Industries, printed as a gross margin of 94%). Where it was not positive in one of the last three years, none is a margin
    netted = any((rows[y].get("material_cost") or 1) <= 0 for y in list(years)[-3:])

    income = data.setdefault("income", {})
    income.update({
        "revenue": rupees("sales"), "net_income": rupees("net_profit"), "interest_expense": rupees("interest"),
        "tax_provision": series(less("pbt", "net_profit")), "diluted_eps": series(lambda r: r.get("eps")), "basic_eps": series(lambda r: r.get("eps")),
        "gross_profit": {} if financial_company or netted else series(gross),
        "ebitda": {} if financial_company else rupees("ebitda"),
        "ebit": {} if financial_company else series(less("ebitda", "depreciation")),
    })
    balance = data.setdefault("balance", {})
    unknown = net_debt_unknown(stmts, leases_are_debt)
    balance.update({"total_assets": rupees("total_assets"), "total_debt": rupees("borrowings"),
                    "total_equity": series(lambda r: None if net_worth(r) is None else net_worth(r) * CR),
                    "net_debt": {f"FY{y[:4]}": owed * CR for y in years if y not in unknown and (owed := net_debt(rows[y], leases_are_debt)) is not None}})
    for name, field in (("cash", "cash"), ("inventory", "inventory"), ("receivables", "receivables"), ("payables", "payables"),
                        ("long_term_debt", "long_term_borrowings")):
        ours = rupees(field)
        if ours or any("cash" in rows[y] for y in years):     # the breakdown was read: a line Screener leaves out is not on the balance sheet
            balance[name] = ours
    cash_flow = data.setdefault("cash_flow", {})
    if any(rows[y].get("cfo") is not None for y in years):
        cash_flow.update({"operating_cash_flow": rupees("cfo"), "free_cash_flow": rupees("fcf"), "investing_cash_flow": rupees("cfi"),
                          "financing_cash_flow": rupees("cff"), "depreciation_amortization": rupees("depreciation")})
        capex = rupees("capex")
        if capex:
            cash_flow["capital_expenditure"] = capex
    data["market"] = market_ratios(data.get("market") or {}, stmts, financial_company, yahoo_cash[-1] / CR if yahoo_cash else None)
    data["statements"] = {"source": "SCREENER", "basis": stmts["basis"], "years": [f"FY{y[:4]}" for y in years], "balance_date": stmts["balance_date"],
                          "net_debt_unknown": [f"FY{y[:4]}" for y in years if y in unknown]}
    diagnostics = data.setdefault("diagnostics", {})
    labels = [f"FY{y[:4]}" for y in years]
    diagnostics.update({
        "is_stale": bool(labels) and labels[-1] < f"FY{date.today().year - 1}",
        "years_available": labels, "years_count": len(labels), "revenue_years": labels, "latest_fy": labels[-1] if labels else None,
        "bs_years": sorted(balance["total_assets"]), "cf_years": sorted(cash_flow.get("operating_cash_flow") or {}),
        "missing_fields": [f for f, have in (("gross_profit", income["gross_profit"] or financial_company), ("ebitda", income["ebitda"] or financial_company),
                                             ("total_debt", balance["total_debt"]), ("free_cash_flow", cash_flow.get("free_cash_flow")),
                                             ("interest_expense", income["interest_expense"])) if not have],
    })
    return data


def market_ratios(market: dict, stmts: dict, financial_company: bool = False, other_cash: float | None = None) -> dict:
    """P/B, EV, EV/EBITDA and EV/sales from the market cap (NSE's) and Screener's latest balance sheet and four quarters.
    `other_cash` (₹ Cr) stands in where Screener's cash line has not been read yet; without either there is no EV."""
    out = dict(market)
    cap = out.get("market_cap")
    for k in ("price_to_book", "enterprise_value", "ev_to_ebitda", "ev_to_revenue"):
        out[k] = None
    if not cap or not stmts["balance_date"]:
        return out
    cap = float(cap) / CR
    latest = stmts["rows"][stmts["balance_date"]]
    worth = net_worth(latest)
    if worth and worth > 0:
        out["price_to_book"] = round(cap / worth, 4)
        if out.get("shares_outstanding"):
            out["book_value"] = round(worth * CR / float(out["shares_outstanding"]), 2)
    if stmts["ttm"].get("eps") is not None:
        out["trailing_eps"] = stmts["ttm"]["eps"]
    payout = stmts["rows"][stmts["years"][-1]].get("payout")
    if payout is not None:
        out["payout_ratio"] = payout / 100
    cash = latest["cash"] if latest.get("cash") is not None else other_cash
    if cash is None and latest.get("filed_cash") is not None:
        cash = latest["filed_cash"] + (latest.get("filed_bank") or 0.0)
    if financial_company or latest.get("borrowings") is None or cash is None:
        return out
    ev = cap + latest["borrowings"] - cash - (latest.get("current_investments") or 0.0) + (latest.get("outside_interest") or 0.0)
    flow = stmts["ttm"] if stmts["ttm"].get("ebitda") is not None else stmts["rows"][stmts["years"][-1]]
    out["enterprise_value"] = ev * CR
    if ev > 0 and (flow.get("ebitda") or 0) > 0:
        out["ev_to_ebitda"] = round(ev / flow["ebitda"], 2)
    if ev > 0 and (flow.get("sales") or 0) > 0:
        out["ev_to_revenue"] = round(ev / flow["sales"], 2)
    return out


def apply(financial_data: dict, db: Session, company_id: str, sector_name: str | None) -> tuple[dict, dict | None]:
    """`rebase` for one company; returns (financial data, the statements used or None). Where the caller has not put NSE's
    own quote in, the market cap is the one on file for the stock: NSE's last close × issued shares, refreshed every night."""
    market = financial_data.get("market") or {}
    if (market.get("sources") or {}).get("market_cap") != "NSE":
        cap = db.execute(text("select market_cap from stocks where id = :s"), {"s": company_id}).scalar()
        if cap:
            financial_data = {**financial_data, "market": {**market, "market_cap": float(cap), "sources": {**(market.get("sources") or {}), "market_cap": "NSE"}}}
    stmts = load(db, company_id)
    return rebase(financial_data, stmts, sector_name in FINANCIAL, sector_name in LEASES_ARE_DEBT), stmts
