"""Generic provenance-ledger bridge — 2026-09-12. Injects every available
ledger value for a sector's declared "not from yfinance" metrics into
financial_data["_ledger_metrics"], so SectorFramework.extract_sector_metrics()
(app/fundamental/sectors/base.py) surfaces them automatically without every sector
needing its own banking_data_bridge.py-style override.

Built while wiring the earnings-call transcript source (attrition_rate,
utilization_rate, deal_wins_tcv for IT Services) — without this, those
values would land in fa_metric_data_points but never actually appear in a
sector_analysis result, the same class of gap Stage 8 found and fixed for
NBFCs (NBFCSector._compute_special_metric). Rather than write another
one-off per-sector override, this generalizes the mechanism once.

Confidence-gated the same way banking_data_bridge.py already is: a
LOW-confidence row stays visible via the provenance API but never silently
becomes an authoritative displayed/scored value. banking_data_bridge.py's
own "_banking_authoritative_metrics" mechanism is untouched — this is
additive, not a replacement, to avoid touching working, tested code.
"""
from __future__ import annotations

import re
from datetime import date, timedelta

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.fundamental.calculations.period_labels import quarter_before
from app.fundamental.sectors.plausibility import problem
from app.infrastructure.database import metric_store
from app.logger import logger

LEDGER_BRIDGE_KEY = "_ledger_metrics"
LEDGER_NOTES_KEY = "_ledger_notes"          # {metric: "September 2026, investor presentation"} for the Sector section
_SOURCE_WORDS = {"NSE_INVESTOR_PRESENTATION": "investor presentation", "NSE_PRESS_RELEASE": "results press release", "NSE_CONCALL": "results call",
                 "BSE_EARNINGS_CALL": "results call", "NSE_ANNUAL_REPORT": "annual report", "NSE_XBRL": "results filed with NSE", "NSE_RESULTS_FILING": "results filed with NSE",
                 "NSE_COMPANY_DISCLOSURE": "company filing with NSE", "SCREENER": "Screener", "CALCULATED": "worked out from filed figures",
                 "TRAI_REPORT": "TRAI", "CEA_REPORT": "Central Electricity Authority", "PPAC_REPORT": "PPAC", "BSE_FILING_OCR": "results filed with BSE",
                 "NSE_FILING_OCR": "results filed with NSE"}
_SCORABLE_CONFIDENCE = {"HIGH", "MEDIUM"}


# Sector metric -> quarterly ledger key (Quarterly Sector KPI Extraction Engine)
# used as a FALLBACK when no annual/other value exists for the sector metric —
# so the operating KPIs read from NSE filings actually reach the sector score,
# not just the Quarterly tab. Only LEVEL/RATE metrics whose quarterly figure is
# comparable to the metric's scoring thresholds belong here; absolute FLOW
# metrics (e.g. real-estate pre_sales_value: a quarter of bookings vs annual
# thresholds) deliberately do not.
QUARTERLY_FALLBACKS: dict[str, str | tuple[str, ...]] = {
    # hospitals / pharma
    "bed_occupancy_pct": "qtr_healthcare_bed_occupancy", "arpob": "qtr_healthcare_arpob",
    "alos_days": "qtr_healthcare_alos", "arpp": "qtr_healthcare_arpp",
    "operational_beds": "qtr_healthcare_operational_beds", "us_revenue_pct": "qtr_healthcare_us_revenue_pct",
    # hotels
    "occupancy_rate": "qtr_hotels_occupancy", "arr": "qtr_hotels_arr", "revpar": "qtr_hotels_revpar",
    # oil & gas
    "grm": "qtr_oilgas_grm",
    # FMCG / consumer durables / automobile / chemicals
    "volume_growth_yoy": "qtr_volume_growth_yoy", "price_mix_growth": "qtr_fmcg_price_mix_growth",
    "premiumization_pct": "premiumization_pct",
    # capital goods / defence (order-book rates and ratios; absolute INR Cr flows excluded)
    "order_inflow_growth": ("qtr_capgoods_order_inflow_growth_yoy", "qtr_util_order_inflow_growth_yoy"),
    "order_book_to_revenue": ("qtr_capgoods_order_backlog_to_ttm_revenue", "qtr_util_order_backlog_to_ttm_revenue"),
    "book_to_bill": ("qtr_capgoods_book_to_bill", "qtr_util_book_to_bill"), "export_order_pct": "qtr_capgoods_export_order_pct",
    "international_backlog_pct": "qtr_capgoods_international_backlog_pct",
    "aftermarket_order_pct": "qtr_capgoods_aftermarket_order_pct",
    "capacity_utilization": ("qtr_capgoods_capacity_utilization", "qtr_svc_capacity_utilization"),
    # IT services (rates/levels; an annual/transcript value on file wins)
    "cc_revenue_growth": "qtr_it_cc_growth_yoy", "attrition_rate": ("qtr_it_attrition", "qtr_svc_attrition"),
    "utilization_rate": "qtr_it_utilization", "deal_wins_tcv": "qtr_it_deal_tcv",
    "revenue_per_employee": "qtr_it_revenue_per_employee", "client_concentration_top10": "qtr_it_top10_client_pct",
    "client_concentration_top5": "qtr_it_top5_client_pct", "offshore_effort_pct": "qtr_it_offshore_effort_pct",
    "north_america_revenue_pct": "qtr_it_north_america_pct", "bfsi_revenue_pct": "qtr_it_bfsi_pct",
    "million_dollar_clients": "qtr_it_million_dollar_clients", "large_deal_tcv": "qtr_it_large_deal_tcv",
    # services / logistics / aviation / infrastructure
    "headcount": "qtr_svc_headcount", "plf_load_factor": "qtr_svc_load_factor", "yield_per_pkm": "qtr_svc_yield",
    "cask": "qtr_svc_cask", "asset_utilization": "qtr_svc_capacity_utilization",
    # telecom (an annual value on file wins)
    "arpu": "qtr_tel_arpu", "subscriber_growth_yoy": "qtr_tel_subscriber_growth_yoy",
    "ebitda_minus_capex_margin": "qtr_tel_ebitda_minus_capex_margin", "churn_pct": "qtr_tel_churn",
    "data_usage_gb_per_sub": "qtr_tel_data_usage_gb", "tenancy_ratio": "qtr_tel_tenancy", "data_revenue_pct": "qtr_tel_data_revenue_pct",
    "market_share_mobile_pct": "qtr_tel_market_share_mobile_pct",
    "wireless_broadband_share_pct": "qtr_tel_wireless_broadband_share_pct",
    # power (rates/levels; thermal PLF only feeds `plf` so solar/wind are never scored on a thermal scale)
    "plf": "qtr_pow_plf", "td_losses": "qtr_pow_td_loss", "regulated_capacity_pct": "qtr_pow_ppa_contracted_pct",
    "availability_pct": "qtr_pow_availability", "cuf_pct": "qtr_pow_cuf",
    "transmission_availability_pct": "qtr_pow_transmission_availability", "atc_loss_pct": "qtr_pow_atc_loss",
    "collection_efficiency_pct": ("qtr_pow_collection_efficiency", "qtr_util_collection_efficiency"),
    "waste_processed_kt": "qtr_util_waste_processed_kt", "treatment_capacity_mld": "qtr_util_treatment_capacity_mld", "capacity_growth_yoy": "qtr_pow_capacity_growth_yoy",
    # retail / real estate (rates only)
    "store_count_growth": "qtr_retail_store_count_growth_yoy", "sssg": "qtr_retail_sssg",
    "collections_growth_yoy": "qtr_realty_collections_growth_yoy",
}
# market_share is per-sector (one metric name, sector-specific quarterly keys)
_MARKET_SHARE_KEYS = ("qtr_consumer_durables_market_share", "qtr_automobile_market_share")


# Sector metric -> the same figure in the company's results filed with NSE, used only when the ledger has no usable value
_FROM_NSE_FILING = {"solvency_ratio": "solvency_ratio", "combined_ratio": "combined_ratio", "loss_ratio": "claims_ratio",
                    "gwp_growth": "premium_growth", "gross_npa": "gross_npa", "net_npa": "net_npa"}


def _quarterly_value(db: Session, company_id: str, sector_metric: str):
    mapped = QUARTERLY_FALLBACKS.get(sector_metric)
    keys = ([mapped] if isinstance(mapped, str) else list(mapped)) if mapped else (
        list(_MARKET_SHARE_KEYS) if sector_metric == "market_share" else [])
    for key in keys:
        for statement_type in ("CONSOLIDATED", "STANDALONE"):
            row = metric_store.get_latest_period_value(db, company_id, key, statement_type=statement_type)
            if row is not None:
                return row
    return None


def _orders_to_sales(db: Session, company_id: str) -> tuple[float, str] | None:
    """Order backlog ÷ the four quarters' sales up to its date, where only the backlog was stored. The ratio is otherwise worked out
    as a filing is read, so a backlog read by hand had none (BEL and L&T, 24 Dec 2026)."""
    from app.fundamental.calculations.quarterly_intelligence.series import quarter_series

    filed = filed_order_book(db, company_id)
    for key in ("qtr_capgoods_order_backlog", "qtr_util_order_backlog"):
        for statement_type in ("CONSOLIDATED", "STANDALONE"):
            row = metric_store.get_latest_period_value(db, company_id, key, statement_type=statement_type)
            if row is None or row.confidence not in _SCORABLE_CONFIDENCE or filed and row.period < filed[0].isoformat():
                continue        # none, or a later quarter's stands in the company's filings
            sales = quarter_series(db, company_id, "qtr_sales", statement_type)
            last4 = [p for p in sorted(sales) if p <= row.period][-4:]
            if len(last4) < 4 or last4[-1] != row.period or (date.fromisoformat(last4[-1]) - date.fromisoformat(last4[0])).days > 290:
                continue
            if (ttm := sum(sales[p] for p in last4)) > 0:
                return round(float(row.value) / ttm, 2), f"{date.fromisoformat(row.period):%B %Y}, order backlog ÷ the last four quarters' sales"
    return _filed_orders_to_sales(db, company_id)


_WHOLE_BOOK = re.compile(r"^(?:current|total|overall|global|consolidated|closing|company|group)\b", re.I)


def filed_order_book(db: Session, company_id: str) -> tuple[date, float, str, date] | None:
    """(quarter end, ₹ Cr, kind of filing, day filed): the order book the company states in its own filings (`bie_facts`, each checked
    against its page). The latest quarter's results release or presentation comes before the call, where the figure is rounded; the book
    of one segment is not the company's."""
    rows = db.execute(text(
        "select value_num, period_end, attributes->>'filing_kind', attributes->>'scope' from bie_facts where company_id = :c and fact_type = 'sector_kpi' "
        "and key = 'order_book' and value_num > 0 and unit = 'INR crore' and verification_status = 'VERIFIED' and period_end is not null"), {"c": company_id}).all()
    of_a_part = {value for value, _, _, scope in rows if scope and not _WHOLE_BOOK.match(scope)}      # Voltas's Segment B, repeated on the call
    stated = [(quarter_before(filed), kind != "transcript", filed, float(value), kind) for value, filed, kind, _ in rows
              if value not in of_a_part and (filed - quarter_before(filed)).days <= 75]
    if not stated:
        return None
    quarter, _, filed, book, kind = max(stated, key=lambda x: x[:4])
    return quarter, book, kind or "company filing", filed


def _filed_orders_to_sales(db: Session, company_id: str) -> tuple[float, str] | None:
    """The same ratio from that filed order book. Lohia Corp's ₹1,993.6 crore stood in the store while the report said "not measured"
    (Dec 2026)."""
    found = filed_order_book(db, company_id)
    if found is None:
        return None
    quarter, book, kind, filed = found
    for basis in ("CONSOLIDATED", "STANDALONE"):
        if (sales := _sales_of_year_to(db, company_id, basis, quarter)) and sales > 0:
            return round(book / sales, 2), (f"{quarter:%B %Y}: order book of ₹{book:,.10g} crore ({kind}, {filed:%d %b %Y}) ÷ "
                                            f"₹{sales:,.0f} crore of sales in the four quarters to then")
    return None


def _sales_of_year_to(db: Session, company_id: str, basis: str, end: date) -> float | None:
    """₹ Cr: sales of the four quarters to `end`. A newly listed company never published one of them; then the last full year, plus the
    quarters since, less the same quarters of the year before, which is the same sum."""
    from app.fundamental.calculations.period_labels import year_before
    from app.fundamental.calculations.quarterly_intelligence.series import quarter_series

    quarters = {date.fromisoformat(p): v for p, v in quarter_series(db, company_id, "qtr_sales", basis).items()}
    last = [end]
    while len(last) < 4:
        last.append(quarter_before(last[-1]))
    if all(q in quarters for q in last):
        return sum(quarters[q] for q in last)
    years = {date.fromisoformat(r.period): float(r.value) for r in reversed(metric_store.get_metric_history(db, company_id, "pnl_sales", statement_type=basis))
             if r.value is not None and len(r.period) == 10}
    fy = max((y for y in years if y <= end), default=None)
    if fy is None:
        return None
    since = [q for q in last if q > fy]
    if fy < last[-1] or any(q not in quarters or year_before(q) not in quarters for q in since):
        return None
    return years[fy] + sum(quarters[q] - quarters[year_before(q)] for q in since)


def _note(row) -> str:
    """Period and source in words. A figure for only part of the business says so ("the India business, not the whole company")."""
    try:
        end = date.fromisoformat(row.period)
        # rows of before 23 Dec 2026 carry the day a call was filed
        when = f"{(end if (end + timedelta(days=1)).day == 1 else quarter_before(end)):%B %Y}"
    except ValueError:
        when = row.period
    part = re.search(r"\((the [^)]*, not the whole company)\)", row.source_document or "")
    return ", ".join(x for x in (when, _SOURCE_WORDS.get(row.source, ""), part.group(1) if part else "") if x)


def inject_ledger_bridge(financial_data: dict, db: Session, company_id: str, metric_ids: list[str]) -> dict:
    """Populate financial_data["_ledger_metrics"] with the authoritative
    ledger value for every metric_id in `metric_ids` that has one on file
    (skips anything missing or LOW-confidence — stays a real N/A, not a
    guess). Merges into any existing dict rather than overwriting."""
    values: dict[str, float] = {}
    notes: dict[str, str] = financial_data.setdefault(LEDGER_NOTES_KEY, {})
    for metric_id in metric_ids:
        row, quarterly = metric_store.get_latest_period_value(db, company_id, metric_id), _quarterly_value(db, company_id, metric_id)
        # the later of the two (23 Dec 2026): a figure from an earlier call or annual report used to hide the newest quarter's
        if quarterly is not None and quarterly.confidence in _SCORABLE_CONFIDENCE and (row is None or quarterly.period > row.period):
            row = quarterly
        if row is not None and row.confidence in _SCORABLE_CONFIDENCE:
            if (why := problem(db, metric_id, row)) is not None:
                logger.warning("Stored figure withheld", company_id=company_id, reason=why)
                continue
            values[metric_id] = float(row.value)
            notes[metric_id] = _note(row)
    if "order_book_to_revenue" in metric_ids and "order_book_to_revenue" not in values and (found := _orders_to_sales(db, company_id)):
        values["order_book_to_revenue"], notes["order_book_to_revenue"] = found
    missing = [m for m in metric_ids if m in _FROM_NSE_FILING and m not in values]
    if missing:
        from app.fundamental.ratios.calculator import filed_figures
        filed = filed_figures(db, company_id)
        values |= {m: filed[_FROM_NSE_FILING[m]] for m in missing if _FROM_NSE_FILING[m] in filed}
    existing = financial_data.get(LEDGER_BRIDGE_KEY, {})
    existing.update(values)
    financial_data[LEDGER_BRIDGE_KEY] = existing
    return financial_data
