"""More research cards (Mindful gaps A, B, D, F, G — 15 Nov 2026). Each reads what the app already stores; no model
call, nothing feeds a score. Shown in the Editorial report and on the analysis tabs (Sector, Overview, Scores).

  value_chain   the company's BRSR filing on NSE: what it sells (activities, products and their turnover share),
                who it sells to (types of customers, in the company's words), where (states, countries, exports),
                how (dealer share and concentration), what it buys and from whom (trading-house concentration,
                related-party purchases), where it operates (plants and offices) and its group (subsidiaries,
                associates, joint ventures).
  industry      the sector's revenue formula and drivers (deep report's framework), each marked as moving revenue,
                margin or both by a fixed rule; regulator volumes and the production index for the industry; the
                company's own operating measures (quarterly sector KPIs, presentation KPIs); and management's
                stated plans and guidance, quoted.
  growth_mix    the latest year's revenue growth split into organic and acquired: acquired = the last annual
                turnover, as stated in each completed acquisition's SEBI disclosure, of deals completed in the year.
  cycle         how revenue growth moves with India's real GDP growth (World Bank): slope and correlation over the
                years both exist.
  fair_values   Earnings Power Value (normalised operating profit after tax ÷ cost of capital, no growth, plus net
                cash) and historical-multiple fair values (median P/E × EPS, median P/B × book value over 5 years),
                each with upside and margin of safety; lenders get no EPV.
  trend_table   daily, weekly and monthly trend from the stored NSE prices (price vs two moving averages and the
                faster average's slope), plus each of the app's own screens' current reading.
"""
from __future__ import annotations

import re
import statistics
from datetime import date, timedelta

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.fundamental.calculations.plain_text import plain
from app.fundamental.interpretation.guidance_sense import said_ahead
from app.fundamental.bie.latest import LATEST_FILED
from app.fundamental.calculations import finance_arm
from app.fundamental.calculations.financial_companies import FINANCIAL, framework_sector
from app.fundamental.calculations.money import crore
from app.infrastructure.database.models import Stock
from app.logger import logger

LENDERS = FINANCIAL      # lenders and insurers


def _f(v, d: int = 2):
    return None if v is None else round(float(v), d)


# ── B. value chain ─────────────────────────────────────────────────────────────────────────────────────────────
def value_chain(db: Session, stock_id: str) -> dict | None:
    rows = db.execute(text(
        "select fact_type, key, dimension, value_num, value_text, period_end from bie_facts where company_id = :c "
        "and fact_type in ('business_profile', 'product', 'business_activity', 'concentration', 'footprint', 'group_entity') "
        "order by period_end desc"), {"c": stock_id}).all()
    if not rows:
        return None
    latest = max((r.period_end for r in rows if r.period_end), default=None)
    rows = [r for r in rows if r.period_end == latest or r.fact_type == "group_entity"]
    prof = {r.key: (r.value_num, r.value_text) for r in rows if r.fact_type == "business_profile"}
    conc = {r.key: _f(r.value_num, 4) for r in rows if r.fact_type == "concentration"}

    def pct(key):
        v = conc.get(key)
        return None if v is None else round(v * 100, 1)

    def share_rows(kind):
        return sorted(({"name": r.dimension, "share": round(float(r.value_num) * 100, 1)} for r in rows
                       if r.fact_type == kind and r.value_num is not None), key=lambda x: -x["share"])[:6]

    groups: dict[str, list[str]] = {}
    for r in rows:
        if r.fact_type == "group_entity" and r.dimension:
            kind = (r.value_text or "Other").strip()
            if r.dimension not in groups.setdefault(kind, []):
                groups[kind].append(r.dimension)
    exports = prof.get("PercentageOfContributionOfExportsInTheTotalTurnoverOfTheEntity", (None, None))[0]
    customers = (prof.get("ABriefOnTypesOfCustomersExplanatoryTextBlock", (None, None))[1] or "").strip()
    return {
        "period": latest.isoformat() if latest else None,
        # Lohia Corp files no BRSR: its card held only the annual report's subsidiaries and still said "BRSR filing on NSE"
        "source": "BRSR filing on NSE" if any(r.fact_type != "group_entity" for r in rows) else "the annual report",
        "described": any(r.fact_type != "group_entity" for r in rows),
        "sells": {"activities": share_rows("business_activity"), "products": share_rows("product")},
        "customers": {"text": customers[:600] + ("…" if len(customers) > 600 else "") or None,
                      "states": _f(prof.get("NumberOfStatesWhereMarketServedByTheEntity", (None,))[0], 0),
                      "countries": _f(prof.get("NumberOfCountriesWhereMarketServedByTheEntity", (None,))[0], 0),
                      "exports_pct": round(float(exports) * 100, 1) if exports is not None else None},
        "selling": {"dealer_sales_pct": pct("PercentageOfSalesToDealersOrDistributorsInTotalSales"),
                    "dealers": _f(conc.get("NumberOfDealersOrDistributorsToWhomSalesAreMade"), 0),
                    "top10_dealers_pct": pct("PercentageOfSalesToTopTenDealersOrDistributorsInTotalSalesToDealersOrDistributors"),
                    "related_sales_pct": pct("PercentageOfSalesToRelatedPartiesInTotalSalesForShareOfRelatedPartyTransactions")},
        "buying": {"trading_house_pct": pct("PercentageOfPurchasesFromTradingHousesInTotalPurchasesForConcentrationOfPurchases"),
                   "trading_houses": _f(conc.get("NumberOfTradingHousesWherePurchasesAreMade"), 0),
                   "top10_trading_pct": pct("PercentageOfPurchasesFromTopTenTradingHousesInTotalPurchasesFromTradingHouses"),
                   "related_purchases_pct": pct("PercentageOfPurchasesFromRelatedPartiesInTotalPurchasesForShareOfRelatedPartyTransactions")},
        "footprint": {r.dimension: _f(r.value_num, 0) for r in rows if r.fact_type == "footprint"},
        "group": {k: {"count": len(v), "names": v[:6]} for k, v in sorted(groups.items(), key=lambda kv: -len(kv[1]))},
    }


def stated_figures(db: Session, stock_id: str) -> dict | None:
    """Sales abroad, biggest customers, spares and service sales, the quarter's margin and contingent liabilities, as the company prints them."""
    from app.fundamental.bie.stated_figures import summary
    from app.fundamental.calculations.quarterly_intelligence import compute_quarterly_intelligence

    now = compute_quarterly_intelligence(db, stock_id).get("latest_quarter") or {}
    sales, operating = now.get("sales"), now.get("operating_profit")
    return summary(db, stock_id, round(operating / sales * 100, 2) if sales and operating is not None else None)


# ── A. industry drivers ────────────────────────────────────────────────────────────────────────────────────────
_MARGIN = re.compile(r"cost|margin|spread|utilisation|utilization|pass-through|intensity|credit cost|claims|combined ratio|"
                     r"cost-to-income|attrition|erosion|fuel|freight|input", re.I)
_BOTH = re.compile(r"price|realisation|realization|tariff|mix|yield|pricing|average revenue|average order", re.I)


_CASH = re.compile(r"working capital|collections|receivable|\bdues\b|inventory turns|capital adequacy|solvency ratio|^borrowings|net debt|debt per|"
                   r"channel stock|capex intensity|supplier and customer terms|under-recover", re.I)
_PROFIT = re.compile(r"bad loans|operating leverage|ebitda|R&D|cost of debt|attrition", re.I)
_FULLER = re.compile(r"utilisation|utilization|throughput", re.I)


def affects(driver: str) -> str:
    """Which line a driver moves, by a fixed rule on its wording: price-type drivers and plant use move both revenue and margin,
    cost-type drivers move margin, what is tied up or owed moves cash and debt, the rest (volumes, orders, share) move revenue."""
    if _CASH.search(driver):
        return "cash and debt"
    if _PROFIT.search(driver):
        return "margin"
    if _FULLER.search(driver):
        return "revenue and margin"
    if _BOTH.search(driver):
        return "revenue and margin"
    if _MARGIN.search(driver):
        return "margin"
    return "revenue"


def _framework_sector(db: Session, stock_id: str) -> str | None:
    """The framework the stock is read with, from its NSE classification. (It was read from the last completed analysis, so a
    lender's *first* report was put together as an industrial company's.)"""
    stock = db.get(Stock, stock_id)
    return framework_sector(stock) if stock is not None else None


def _same_measure(a: str | None, b: str | None) -> bool:
    """Every word of the shorter name stands in the longer one ("CASK ex fuel", "CASK ex-Fuel")."""
    x, y = (set(re.findall(r"[a-z0-9]+", (s or "").lower())) for s in (a, b))
    return bool(x and y) and (x <= y or y <= x)


def industry(db: Session, stock: Stock) -> dict:
    from app.fundamental.bie.sector import DRIVERS, driver_for

    formula, drivers = driver_for(stock.basic_industry, stock.industry, stock.sector)
    key = next((n for n in (stock.basic_industry, stock.industry, stock.sector) if n in DRIVERS), None)
    out: dict = {"framework": {"formula": formula, "for": key or "General", "drivers": [{"name": d, "affects": affects(d)} for d in drivers]}}

    try:
        from app.fundamental.bie.volumes import volumes_for
        v = volumes_for(db, stock.basic_industry, stock.industry, company_name=stock.company_name)
        out["volumes"] = None if not v else {"sector": v["sector"], "period": v["period"].isoformat(), "months": v["months"],
                                             "trend": v["trend"], "rows": v["rows"][:8]}
    except Exception as exc:  # noqa: BLE001
        db.rollback()
        logger.warning("research: volumes failed", stock_id=stock.id, error=str(exc))
        out["volumes"] = None
    try:
        from app.fundamental.bie.official_data import output_for
        o = output_for(db, stock.basic_industry, stock.industry)
        out["output"] = None if not o else {k: v for k, v in o.items() if k != "facts"}
    except Exception as exc:  # noqa: BLE001
        db.rollback()
        logger.warning("research: production index failed", stock_id=stock.id, error=str(exc))
        out["output"] = None

    # the company's own operating measures
    kpis = []
    try:
        from app.fundamental.calculations.quarterly_sector_kpis import compute_quarterly_sector_kpis
        q = compute_quarterly_sector_kpis(db, stock.id, _framework_sector(db, stock.id))
        for m in (q.get("metrics") or [])[:6]:
            series = m.get("series") or {}
            periods = sorted(p for p, v in series.items() if v is not None)
            if not periods:
                continue
            last = periods[-1]
            year_ago = next((p for p in periods if p[:4] == str(int(last[:4]) - 1) and p[5:] == last[5:]), None)
            kpis.append({"label": m.get("label"), "unit": m.get("unit"), "period": last, "value": series[last],
                         "year_ago": series.get(year_ago) if year_ago else None, "source": "Results and company filings"})
    except Exception as exc:  # noqa: BLE001
        db.rollback()
        logger.warning("research: sector KPIs failed", stock_id=stock.id, error=str(exc))
    # `segment is null` never matched a row (whole-company rows say "Company"), so these were missing from every report until
    # 23 Dec 2026. Only measures set beside last year's, and none that Screener or NSE already gives.
    from app.fundamental.sectors.reported_figures import headline_measures
    named = {(k["label"] or "").lower() for k in kpis}
    for m in headline_measures(db, stock.id):
        # IndiGo's seat-kilometres stood there twice, as "Available Seat-Km (ASK)" and as "ASK", with last year's figure on the second only
        if (twin := next((k for k in kpis if k["period"] == m["period"] and k["value"] == m["value"] and _same_measure(k["label"], m["label"])), None)):
            twin["year_ago"] = twin["year_ago"] if twin["year_ago"] is not None else m["year_ago"]
        elif m["label"].lower() not in named:
            kpis.append({"label": m["label"], "unit": m["unit"], "period": m["period"], "value": m["value"], "year_ago": m["year_ago"],
                         "source": f"Investor presentation, page {m['page']}" if m["page"] else "Investor presentation"})
    out["company_measures"] = kpis[:10]

    said = [{"topic": t, "text": x, "source": "Investor presentation"} for t, x in db.execute(text(
        "select topic, text from company_plans where stock_id = :s order by id desc limit 5"), {"s": stock.id}).all()]
    said += [{"topic": k.replace("_", " "), "text": re.sub(r"^\W+", "", quoted), "source": f"Earnings call, {day}" if day else "Earnings call"} for k, v, day in db.execute(text(
        "select key, value_text, coalesce(period_end::text, attributes->>'call_date') as day from bie_facts where company_id = :s and fact_type = 'guidance' "
        "and value_text is not null order by day desc nulls last limit 25"), {"s": stock.id}).all() if (quoted := said_ahead(k, v))][:5]
    out["management_says"] = said[:8]
    return out


# ── D. organic vs acquired growth; economic-cycle sensitivity ──────────────────────────────────────────────────
def _sales(db: Session, stock_id: str) -> dict[str, float]:
    from app.fundamental.calculations.pnl_engine import compute_pnl_analysis

    t = (compute_pnl_analysis(db, stock_id).get("table") or {}).get("sales") or {}
    return {y: float(v) for y, v in t.items() if v and re.fullmatch(r"\d{4}-\d{2}-\d{2}", y)}   # fiscal years only, not "TTM"


def growth_mix(db: Session, stock_id: str, sales: dict[str, float] | None = None) -> dict | None:
    sales = sales if sales is not None else _sales(db, stock_id)
    years = sorted(sales)
    if len(years) < 2:
        return None
    y0, y1 = years[-2], years[-1]
    start, end = date.fromisoformat(y0), date.fromisoformat(y1)
    deals = []
    for when, txt, attrs in db.execute(text(
            "select period_end, value_text, attributes from bie_facts where company_id = :c and fact_type = 'acquisition' "
            "and period_end > :a and period_end <= :b order by period_end"), {"c": stock_id, "a": start, "b": end}).all():
        a = attrs or {}
        if a.get("status") != "completed":
            continue
        deals.append({"date": when.isoformat(), "what": re.sub(r"^.*?informed the exchange (?:about|regarding|that)\s*", "", plain(txt) or "", flags=re.I)[:160],
                      "turnover_cr": round(a["target_turnover"] / 1e7, 1) if a.get("target_turnover") is not None else None,
                      "turnover_fy": a.get("turnover_fy"), "quote": a.get("turnover_quote")})
    growth = sales[y1] - sales[y0]
    known = [d["turnover_cr"] for d in deals if d["turnover_cr"] is not None]
    acquired = sum(known) if known else 0.0
    # an independent check: goodwill rising in the year means a business was bought (goodwill only arises on a
    # purchase; other intangibles include software built in-house),
    # whether or not NSE's feed files it as an acquisition (share-swap deals often go out as allotments)
    # One balance per date: the same year-end goodwill is filed again in later filings (the year's results, then the
    # next quarter's comparative), so the latest filing's figure is taken per date and dimension before adding
    # dimensions up. Summing every row double-counted it (Tanla FY26: 264.55 filed twice read as a ₹265 Cr rise).
    gw = {k: float(v) for k, v in db.execute(text(
        "select period_end, sum(value_num) from (select distinct on (period_end, dimension) period_end, value_num "
        "  from bie_facts where company_id = :c and statement_type = 'CONSOLIDATED' and key = 'Goodwill' "
        f"  and period_end in (:a, :b) and value_num is not null order by period_end, dimension, {LATEST_FILED}, id desc) one "
        "group by period_end"),
        {"c": stock_id, "a": start, "b": end}).all()}
    gw_change = round((gw[end] - gw[start]) / 1e7, 0) if start in gw and end in gw else None
    signal = None
    if gw_change is not None and gw_change > 0.005 * sales[y0] and not deals:
        signal = (f"Goodwill rose {crore(gw_change)} in the year, yet no completed acquisition is on NSE's "
                  "acquisition feed for it: part of the growth may be acquired, so the organic figure is an upper bound.")
    return {"year": y1, "previous": y0, "revenue_cr": sales[y1], "previous_cr": sales[y0],
            "goodwill_change_cr": gw_change, "signal": signal,
            "growth_pct": round(growth / sales[y0] * 100, 1),
            "acquired_cr": round(acquired, 1), "acquired_pct": round(acquired / sales[y0] * 100, 1),
            "organic_pct": round((growth - acquired) / sales[y0] * 100, 1),
            "deals": deals, "unpriced_deals": sum(d["turnover_cr"] is None for d in deals),
            "method": "Acquired = the last annual turnover stated in each completed deal's SEBI disclosure, for deals completed in the year; "
                      "a part-year of consolidation is not adjusted for."}


def cycle(db: Session, stock_id: str, sales: dict[str, float] | None = None) -> dict | None:
    sales = sales if sales is not None else _sales(db, stock_id)
    years = sorted(sales)
    growth = {int(b[:4]): sales[b] / sales[a] - 1 for a, b in zip(years, years[1:]) if sales[a] > 0}
    # a fiscal year ending March Y spends nine months in calendar year Y−1
    gdp = {d.year + 1: float(v) / 100 for d, v in db.execute(text("select on_date, value from macro_points where series = 'wb_gdp_growth'")).all()}
    pairs = [(gdp[y], g) for y, g in sorted(growth.items()) if y in gdp]
    if len(pairs) < 6:
        return None
    xs, ys = [p[0] for p in pairs], [p[1] for p in pairs]
    mx, my = statistics.mean(xs), statistics.mean(ys)
    sxx = sum((x - mx) ** 2 for x in xs)
    sxy = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    syy = sum((y - my) ** 2 for y in ys)
    slope = sxy / sxx if sxx else None
    corr = sxy / (sxx * syy) ** 0.5 if sxx and syy else None
    label = ("Moves with the economy" if corr is not None and corr >= 0.5 and slope and slope >= 1 else
             "Some link to the economy" if corr is not None and corr >= 0.3 else "Little link to the economy")
    return {"years": len(pairs), "from": min(y for y in growth if y in gdp), "to": max(y for y in growth if y in gdp),
            "slope": _f(slope), "correlation": _f(corr), "label": label,
            "method": "Revenue growth each fiscal year against India's real GDP growth (World Bank) for the calendar year it mostly falls in. "
                      "A slope of 2 means revenue growth has moved about two points for each point of GDP growth."}


# ── F. Earnings Power Value and historical-multiple fair values ────────────────────────────────────────────────
def annual_per_share(db: Session, stock_id: str) -> list[tuple[date, float | None, float | None]]:
    """Each fiscal year's (year end, EPS, book value per share), on today's share basis, oldest first.

    Book value per share is that year's net worth (equity capital + reserves) ÷ the shares implied by Screener's EPS (the
    owners' profit ÷ EPS), because Screener restates EPS for splits and bonuses. Until 23 Dec 2026 the whole group's profit
    was divided instead, which halved the book value of a group with outside shareholders (Godrej Industries ₹184 against
    ₹358), and the September half-year was shown as the year. Shared by the historical-multiple fair values and the
    own-history bands (R6)."""
    from app.fundamental.calculations import screener_statements

    stmts = screener_statements.load(db, stock_id)
    if not stmts:
        return []
    issued = db.execute(text("select shares_outstanding from stocks where id = :c"), {"c": stock_id}).scalar()
    return [(date.fromisoformat(y), eps, bv) for y, eps, bv in screener_statements.per_share(stmts, float(issued) / 1e7 if issued else None)]


def fair_values(db: Session, stock: Stock, price: float | None, deep_valuation: dict | None, lender: bool) -> dict:
    out: dict = {"price": price, "methods": []}

    def add(name, value, basis, note=None):
        row = {"method": name, "value": _f(value), "basis": basis, "note": note}
        if value and price:
            row["upside_pct"] = round((value / price - 1) * 100, 1)
            # margin of safety: how far below the value the price is; none when the price is above it
            row["margin_of_safety_pct"] = round((1 - price / value) * 100, 1) if value > price else None
            row["price_above_value_pct"] = round((price / value - 1) * 100, 1) if price > value else None
        out["methods"].append(row)

    # historical multiples: month-end NSE closes over five years ÷ the EPS and book value on record at the time
    # (each fiscal year's figures from two months after the year ends, when its results are out)
    from app.prices import basis
    if basis.on_old_share_count(db, stock.id):
        out["methods"] += [{"method": m, "value": None, "basis": basis.REASON, "note": None} for m in ("Historical P/E", "Historical P/B")]
        annual, closes = [], []
    else:
        annual = annual_per_share(db, stock.id)
        closes = db.execute(text(
            "select distinct on (date_trunc('month', bar_date)) bar_date, close from price_bars_daily where stock_id = :s and bar_date >= :d "
            "order by date_trunc('month', bar_date), bar_date desc"), {"s": stock.id, "d": date.today() - timedelta(days=365 * 5 + 31)}).all()
    pes, pbs = [], []
    for day, close in closes:
        known = [a for a in annual if a[0] + timedelta(days=60) <= day]
        if not known or not close:
            continue
        eps_then = next((a[1] for a in reversed(known) if a[1] is not None), None)
        bv_then = next((a[2] for a in reversed(known) if a[2] is not None), None)
        if eps_then and eps_then > 0:
            pes.append(float(close) / eps_then)
        if bv_then and bv_then > 0:
            pbs.append(float(close) / bv_then)
    eps = next((a[1] for a in reversed(annual) if a[1]), None)
    bvps = next((a[2] for a in reversed(annual) if a[2]), None)
    fy = annual[-1][0].year if annual else None
    for name, series, base, label in (("Historical P/E", pes, eps, "EPS"), ("Historical P/B", pbs, bvps, "book value per share")) if annual else ():
        if len(series) >= 24 and base and base > 0:
            med, q = statistics.median(series), statistics.quantiles(series, n=4)
            add(name, med * base, f"Median {name[-3:]} {med:.1f}× over {len(series)} month-ends × FY{str(fy)[2:]} {label} ₹{base:,.2f}",
                f"At the 25th–75th percentile multiple: ₹{q[0] * base:,.0f}–₹{q[2] * base:,.0f}")
        else:
            out["methods"].append({"method": name, "value": None, "basis": f"Fewer than 24 month-ends with a positive {label} on record", "note": None})

    # Earnings Power Value: today's operating profit with no growth
    if lender:
        out["methods"].append({"method": "Earnings Power Value", "value": None, "basis": "Not used for lenders: their operating profit is after interest", "note": None})
        return out
    v = deep_valuation or {}
    wacc = ((v.get("cost_of_capital") or {}).get("wacc"))
    shares, net_liquid, tax = v.get("shares"), v.get("net_liquid"), v.get("tax_rate")
    try:
        from app.fundamental.calculations.pl_intelligence.cascade import build_income_cascade
        from app.fundamental.consolidated import basis_of
        cascade = build_income_cascade(db, stock.id, statement_type=basis_of(db, stock.id))
    except Exception:  # noqa: BLE001
        db.rollback()
        cascade = {}
    years = [cascade[k] for k in sorted(cascade) if cascade[k].get("revenue") and cascade[k].get("ebit") is not None][-5:]
    if not (wacc and shares and tax is not None and net_liquid is not None and len(years) >= 3):
        out["methods"].append({"method": "Earnings Power Value", "value": None,
                               "basis": "Needs the deep report's cost of capital, share count and net cash, and three years of operating profit", "note": None})
        return out
    margin = statistics.mean(y["ebit"] / y["revenue"] for y in years)
    revenue = years[-1]["revenue"] * 1e7
    nopat = revenue * margin * (1 - tax)
    operations = nopat / wacc
    epv_equity = operations + net_liquid
    if epv_equity < 0.1 * operations:      # what is left after debt is a sliver (or less than nothing) of a large number: no value per share
        out["methods"].append({"method": "Earnings Power Value", "value": None, "note": None,
                               "basis": f"Not meaningful: today's profit with no growth is worth about {crore(operations / 1e7)}, and net borrowings are "
                                        f"{crore(-net_liquid / 1e7)}" + (" (a lending subsidiary's borrowings are included)" if finance_arm.find(db, stock.id) else "")})
        return out
    add("Earnings Power Value", epv_equity / shares,
        f"Average operating margin {margin * 100:.1f}% over {len(years)} years × revenue {crore(years[-1]['revenue'])}, after {tax * 100:.0f}% tax, "
        f"÷ cost of capital {wacc * 100:.1f}%, plus net liquid assets {crore(net_liquid / 1e7)} (cash, bank balances and current "
        f"investments less borrowings, latest filed year-end balance sheet; wider than the balance-sheet section's net debt)",
        "What today's profit is worth with no growth at all; the gap to the price is what the market pays for growth.")
    return out


# ── G. trend table and the app's own screens ───────────────────────────────────────────────────────────────────
_AVERAGES = {"1D": (50, 200, "Daily"), "1W": (10, 40, "Weekly"), "1M": (6, 12, "Monthly")}


def _trend(bars, fast: int, slow: int) -> dict | None:
    closes = [b.close for b in bars]
    if len(closes) < slow + 5:
        return None
    f_now, s_now = sum(closes[-fast:]) / fast, sum(closes[-slow:]) / slow
    f_then = sum(closes[-fast - 5:-5]) / fast
    price = closes[-1]
    rising = f_now > f_then
    state = ("Up" if price > f_now > s_now and rising else "Down" if price < f_now < s_now and not rising else "Sideways")
    return {"state": state, "close": round(price, 2), "fast": round(f_now, 2), "slow": round(s_now, 2),
            "fast_rising": rising, "as_of": str(bars[-1].timestamp)[:10] if hasattr(bars[-1], "timestamp") else None}


def _stage_detail(st: dict) -> str | None:
    """Why the Stage Screener flagged the stock. Its `near_breakout` is set by a Stage 2 breakout in the last 8 weeks or by
    a close within 10% of the 52-week high (app/technical/stages/runner.py), so the label names which one applies."""
    if not st.get("near_breakout"):
        return st.get("sub_stage")
    dist = st.get("high_distance_pct")
    if st.get("last_breakout"):
        return f"recent breakout ({st['last_breakout']})" + (f" · {dist:+.1f}% from 52-week high" if dist is not None else "")
    return f"near 52-week high ({dist:+.1f}%)" if dist is not None else "near 52-week high"


_STRENGTH = {"vs_market": "the market", "vs_sector": "its sector", "sector_percentile": "its place among peers", "resilience": "how it held in the market's fall",
             "drawdown_vs_market": "its deepest fall against the market's", "near_52_week_high": "nearness to its 52-week high"}
_COMBINED = {"fundamental_quality": "quality", "technical_stage": "trend", "relative_strength": "relative strength", "valuation": "valuation", "risk_reward": "reward against risk"}


def _missing(names: list[str]) -> str:
    return f"; not measured: {', '.join(names)}" if names else ""


def _strength_detail(comb: dict) -> str:
    return "0–100, against the market, its sector and its peers" + _missing([_STRENGTH[k] for k in comb.get("relative_strength_missing") or [] if k in _STRENGTH])


def _canslim_detail(can: dict) -> str:
    letters = can.get("letters") or {}
    return f"letters {''.join(k.upper() for k, v in letters.items() if v and v >= 70) or 'none'} at 70+" + _missing([k.upper() for k, v in letters.items() if v is None])


def _combined_detail(comb: dict) -> str | None:
    if not comb.get("research_class"):
        return None
    return comb["research_class"] + (f", {comb['confidence'].lower()} confidence" if comb.get("confidence") else "") + _missing([_COMBINED[k] for k in comb.get("combined_missing") or [] if k in _COMBINED])


def trend_table(stock: Stock, glance_out: dict | None) -> dict | None:
    if (glance_out or {}).get("withheld"):  # the first day of a split: every reading below would compare two share counts
        return None
    from app.technical.data.stored_bars import get_stored_ohlcv
    from app.technical.shared.errors import DataUnavailableError

    exchange, symbol = stock.id.split(":", 1)
    rows = []
    for tf, (fast, slow, label) in _AVERAGES.items():
        had = None
        try:
            bars = get_stored_ohlcv(exchange, symbol, tf)
            had, t = len(bars), _trend(bars, fast, slow)
        except DataUnavailableError:
            had, t = 0, None
        except Exception as exc:  # noqa: BLE001
            logger.warning("research: trend failed", stock_id=stock.id, timeframe=tf, error=str(exc))
            t = None
        unit = {"1D": "daily", "1W": "weekly", "1M": "monthly"}[tf]
        why = None if t or had is None else f"{had} {unit} prices on file; a {fast}/{slow} average needs {slow + 5}"      # never just "No data"
        rows.append({"timeframe": label, "averages": f"{fast}/{slow}", "bars": had, "needs": slow + 5, "why": why, **(t or {"state": None})})
    g = glance_out or {}
    comb, can, st = g.get("combined") or {}, g.get("canslim") or {}, g.get("stages") or {}
    trend_lines = {t["timeframe"]: t for t in g.get("trendlines") or []}
    screens = [
        {"screen": "Relative strength (framework score)", "reading": comb.get("relative_strength"), "detail": _strength_detail(comb)},
        {"screen": "CANSLIM", "reading": can.get("canslim"), "detail": _canslim_detail(can) if can else None},
        {"screen": "Stage Screener", "reading": f"Stage {st['stage']}" if st.get("stage") else None,
         "detail": _stage_detail(st) if st else None},
        {"screen": "Trendline Pressure (daily)", "reading": (trend_lines.get("1D") or {}).get("status"),
         "detail": f"line ₹{trend_lines['1D']['resistance']}" if (trend_lines.get("1D") or {}).get("resistance") else None},
        {"screen": "Trendline Pressure (weekly)", "reading": (trend_lines.get("1W") or {}).get("status"), "detail": None},
        {"screen": "Combined Score", "reading": comb.get("combined"), "detail": _combined_detail(comb)},
    ]
    return {"rows": rows, "screens": [s for s in screens if s["reading"] is not None]}
