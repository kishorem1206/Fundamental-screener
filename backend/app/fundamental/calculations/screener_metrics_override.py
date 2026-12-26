"""Screener.in as Primary Source of Truth for `analysis.metrics` — a
post-processing layer over `engine.py::MetricsCalculator.compute_all()`'s
already-computed output. Per the user's explicit instruction ("Screener
website primary source for all values, yfinance fallback if not
available"), this overwrites specific keys of the yfinance-computed
`metrics` dict IN PLACE with Screener-sourced equivalents, reusing the
Screener-primary engines already built this session
(`pnl_engine.py`, `balance_sheet_intelligence/{leverage,roce,snapshot}.py`)
rather than recomputing anything.

`engine.py::MetricsCalculator` itself is intentionally left completely
untouched — every key with no genuine Screener source below is simply never
touched here, so its original yfinance-computed value silently remains the
fallback. This also means `scoring.py` and all 34 `app/fundamental/sectors/*.py`
frameworks need zero code changes: they read `analysis.metrics` by the same
key names regardless of which function last wrote them.

Formula-mismatch policy (e.g. ROE: Screener/pnl_engine.py uses AVERAGE
shareholders' equity, engine.py used CLOSING equity; interest coverage:
Screener/pnl_engine.py uses (PBT+Interest)/Interest, engine.py used
EBIT/Interest): overridden outright, trusting Screener's own number, never
reverse-engineered to match engine.py's old formula — that's the literal
reading of "Screener is the primary source of truth for the value," and
avoids inventing a third, novel number nobody asked for. Every touched key
is recorded in `metrics["_metric_sources"]` (mirrors
`app/fundamental/sectors/ledger_bridge.py`'s `_ledger_metrics` internal-bookkeeping-key
convention) so the formula actually in effect is never silently hidden.

Never raises — any failure to reach/parse Screener data for one metric
leaves that key at its original yfinance value, matching every other calc
module's degrade-gracefully contract.
"""
from __future__ import annotations

from sqlalchemy.orm import Session

from app.fundamental.calculations.financial_companies import FINANCIAL
from app.logger import logger

# Metrics with NO Screener source anywhere in this codebase today — listed
# explicitly (mirrors `balance_sheet_intelligence/canonical_fields.py::
# STRUCTURALLY_ABSENT`'s style) so a genuine gap is documented, not silently
# glossed over. Not read by any code path; purely a reference for humans
# auditing this module (and for the docs pass, Milestone 5).
SCREENER_NOT_AVAILABLE: dict[str, str] = {
    "gross_margin": "From Screener's material cost since 23 Dec 2026 (screener_statements.py), as are EV/EBITDA, EV/sales, P/B and net debt.",
    "roa": "Calculated by engine.py from Screener's net profit and total assets.",
    "roic": "No Screener-sourced ROIC/DuPont decomposition anywhere this session.",
    "asset_turnover": "No Screener source.",
    "is_cyclical": "Cyclicality (coefficient-of-variation/peak-trough) not computed from Screener data.",
    "piotroski": "Piotroski F-Score not recomputed from Screener inputs this rollout.",
    "forward_pe": "No forward-estimate data on Screener's summary ratios strip (trailing P/E and book value only).",
    "peg_ratio": "No direct Screener PEG figure to override with — but see "
                 "`_recompute_peg_ratio_after_override()` below: whenever pe_ratio IS overridden, "
                 "peg_ratio is recomputed from that overridden P/E so the two stay consistent, "
                 "rather than left at engine.py's stale pre-override value.",
    "ev_to_fcf": "No enterprise-value data on Screener's summary ratios strip.",
    "p_fcf": "No enterprise-value data on Screener's summary ratios strip.",
    "fcf_yield": "cash_flow_intelligence has Screener-sourced FCF but no FCF/MarketCap ratio matching this key's exact shape yet — deferred to a follow-up milestone.",
    "fcf_cagr_3y": "cash_flow_intelligence never computes a CAGR on cash-flow figures that can cross zero (documented rule already in conversion.py) — deferred.",
    "fcf_margin": "No single-year FCF/Revenue ratio computed from Screener data yet — deferred.",
    "fcf_to_pat": "No single-year FCF/PAT ratio computed from Screener data yet (cash_flow_intelligence only has a cumulative multi-year conversion ratio) — deferred.",
    "cfo_to_pat": "Same as fcf_to_pat above — deferred.",
    "current_ratio": "Screener's .ratios() endpoint structurally has no current/quick/cash ratio at all — confirmed live. Matches working_capital.py's own existing, documented decision to stay 100% yfinance here.",
    "quick_ratio": "Same as current_ratio above.",
    "cash_ratio": "Same as current_ratio above.",
    "implied_pe_series": "No Screener equivalent — a yfinance current-price/EPS-history-specific methodology.",
    "normalized_eps": "No Screener equivalent computed this rollout.",
}


METHOD = "2026-12-26b"    # growth rates, averages and trends need their full years, days are one set (Screener's), net debt counts current investments and not leases; the change log says so when two runs differ in it


def _set(metrics: dict, sources: dict, key: str, value, source: str = "SCREENER") -> None:
    """Only overwrites when `value` is a real number — never replaces a
    working yfinance value with a Screener-sourced None (that would make
    the fallback WORSE than doing nothing, the opposite of this module's
    purpose)."""
    if value is None:
        return
    if sources.get(key) == "NSE":   # NSE's own figure (the market cap) outranks Screener's (15 Nov 2026); the P/E does not (23 Dec 2026)
        return
    metrics[key] = value
    sources[key] = source


_GROWTH_WIDGET_METRIC_KEYS = {
    ("revenue_cagr", "10y"): "screener_revenue_cagr_10y",
    ("revenue_cagr", "5y"): "screener_revenue_cagr_5y",
    ("revenue_cagr", "3y"): "screener_revenue_cagr_3y",
    ("pat_cagr", "10y"): "screener_pat_cagr_10y",
    ("pat_cagr", "5y"): "screener_pat_cagr_5y",
    ("pat_cagr", "3y"): "screener_pat_cagr_3y",
}


def _apply_pnl_overrides(metrics: dict, sources: dict, db: Session, company_id: str, sector_name: str | None) -> None:
    """P&L-sourced overrides (CAGRs, PAT margin, ROE, interest coverage) —
    all reused, never recomputed, from `pnl_engine.py::compute_pnl_analysis()`,
    itself already fully Screener-primary (reads exclusively from the
    `pnl_*` ledger, populated by `pnl_history_client.py` scraping Screener's
    `.profit_loss()`).

    CAGR windows get a THIRD tier ahead of `pnl_engine.py`'s own calculation:
    Screener's own displayed "Compounded Sales/Profit Growth" widget value
    (`pnl_history_client.py`'s `screener_revenue_cagr_*`/`screener_pat_cagr_*`
    ledger rows), read via `_sr_value`-style latest-snapshot lookup. This
    matters specifically for `pat_cagr` on a loss-to-profit turnaround
    (Pine Labs, live 2026-09-16): `pnl_engine.py::_cagr_window` returns None
    whenever a window endpoint is <= 0, but Screener's widget still shows a
    number for that case — trusting it outright beats leaving the panel
    blank. `pnl_engine.py`'s own calculated CAGR remains the fallback for
    any window/company the widget scrape didn't cover (e.g. "10y" for most
    companies, since Screener only shows that column past a 10-year listing
    history)."""
    from app.fundamental.calculations.pnl_engine import compute_pnl_analysis
    from app.infrastructure.database import metric_store

    try:
        for (engine_key, window), widget_metric_key in _GROWTH_WIDGET_METRIC_KEYS.items():
            row = metric_store.get_latest_period_value(db, company_id, widget_metric_key, statement_type="CONSOLIDATED")
            if row is not None and row.value is not None:
                _set(metrics, sources, f"{engine_key}_{window}", float(row.value), source="SCREENER_WIDGET")
    except Exception as e:
        # Isolated from the pnl_engine.py calculated fallback below — a DB
        # hiccup reading the widget snapshot must not block the calculated
        # CAGR from still being applied.
        logger.warning("screener_metrics_override: growth widget lookup failed, "
                        "falling back to pnl_engine's calculated CAGR", company_id=company_id, error=str(e))

    pnl = compute_pnl_analysis(db, company_id, sector_name=sector_name)
    if not pnl or not pnl.get("growth"):
        return

    growth = pnl.get("growth") or {}
    for engine_key, pnl_growth_key in (
        ("revenue_cagr", "sales_cagr"), ("pat_cagr", "profit_cagr"), ("eps_cagr", "eps_cagr"),
    ):
        windows = growth.get(pnl_growth_key) or {}
        # Only 3y/5y/10y overridden — pnl_engine.py's 7y window has no
        # engine.py counterpart key to overwrite (no `revenue_cagr_7y`
        # anywhere in scoring.py/SectorMetric declarations/types.ts).
        for window in ("3y", "5y", "10y"):
            key = f"{engine_key}_{window}"
            # Widget value (set above) already wins when present — never
            # let the calculated fallback clobber it.
            if key in sources and sources[key] == "SCREENER_WIDGET":
                continue
            _set(metrics, sources, key, windows.get(window))

    if metrics.get("revenue_cagr_3y") is not None:
        metrics["growth_on_record"] = None          # said only where there is no 3-year rate

    npm_current = (pnl.get("margins") or {}).get("npm", {}).get("current")
    _set(metrics, sources, "pat_margin", npm_current)

    # Screener's own ROE where its headline strip has one: the owners' profit before exceptional items ÷ average equity.
    # The P&L engine's yearly series uses the same profit where Screener's breakdown is stored.
    roe = pnl.get("roe") or {}
    try:
        strip = _sr_value(db, company_id, "sr_roe_percent")
    except Exception as e:  # noqa: BLE001 - a failed read of the strip must not lose the engine's figure or the coverage below
        logger.warning("screener_metrics_override: headline ROE not read", company_id=company_id, error=str(e))
        strip = None
    _set(metrics, sources, "roe", strip if strip is not None else roe.get("latest"))
    by_year = {f"FY{p[:4]}": v for p, v in sorted((roe.get("by_year") or {}).items()) if len(p) == 10}
    if len(by_year) >= 2:
        from app.fundamental.calculations.engine import average_of_last, trend_direction
        recent = dict(list(by_year.items())[-5:])
        vals = list(recent.values())
        _set(metrics, sources, "roe_series", recent)
        _set(metrics, sources, "roe_trend", trend_direction(vals))
        for key, n in (("roe_3y_avg", 3), ("roe_5y_avg", 5)):       # None too: the calculator's own average is on another definition
            metrics[key], sources[key] = average_of_last(vals, n), "SCREENER"

    interest_coverage_latest = (pnl.get("interest_coverage") or {}).get("latest")
    _set(metrics, sources, "interest_coverage", interest_coverage_latest)


def _apply_balance_sheet_overrides(metrics: dict, sources: dict, db: Session, company_id: str, sector_name: str | None) -> None:
    """ROCE, D/E, net-debt/EBITDA, EBITDA/EBIT margin, and the latest-period
    DSO/DIO flip — all reused from `balance_sheet_intelligence`'s own
    already-computed output.

    Deliberately calls the package's full `compute_balance_sheet_intelligence()`
    orchestrator here (not just `leverage.compute_leverage()`/`roce.compute_roce()`
    directly, as first considered) — replicating its statement-type-fallback
    + period-selection + EBIT/EBITDA-cascade-reuse logic independently in
    this module would risk silent drift from the real implementation for a
    performance saving (one extra read-only, no-LLM, no-network function
    call) its own docstring already calls negligible ("nothing here is an
    expensive LLM call worth caching"). `yfinance_metrics=metrics` reuses
    the SAME dict this function is overriding — `compute_balance_sheet_intelligence()`
    only READS `cash_series`/`current_liabilities_series` off it, never
    mutates it."""
    from app.fundamental.calculations.balance_sheet_intelligence import compute_balance_sheet_intelligence
    from app.fundamental.calculations.pl_intelligence.cascade import build_income_cascade

    bsi = compute_balance_sheet_intelligence(db, company_id, sector_name=sector_name, yfinance_metrics=metrics)
    if not bsi or not bsi.get("period"):
        return

    dm = bsi.get("derived_metrics") or {}
    _set(metrics, sources, "debt_to_equity", dm.get("debt_to_equity"))
    _set(metrics, sources, "net_debt_to_ebitda", dm.get("net_debt_to_ebitda"))
    if dm.get("net_debt") is not None:      # the same balance sheet as the ratio, not last March's
        _set(metrics, sources, "net_debt", round(dm["net_debt"] * 1e7, 2))

    _apply_days(metrics, sources, bsi.get("working_capital") or {})

    cascade = build_income_cascade(db, company_id, statement_type=bsi["statement_type"])
    period = bsi["period"]
    cascade_period = cascade.get(period) or {}
    if not cascade_period.get("revenue") and cascade:
        # a half-year balance sheet has no P&L period of its own: the latest full year's (Screener's operating
        # profit), not Yahoo's EBITDA, so the report carries one EBITDA definition (15 Nov 2026)
        cascade_period = cascade[max(cascade)]
    ebitda, ebit, revenue = cascade_period.get("ebitda"), cascade_period.get("ebit"), cascade_period.get("revenue")
    if dm.get("net_debt_to_ebitda") is None and ebitda and metrics.get("net_debt") is not None:
        # no cash figure for the balance-sheet period: the latest annual net debt over the same year's
        # operating profit (₹ Cr → ₹), so the ratio's EBITDA is the report's one EBITDA definition
        _set(metrics, sources, "net_debt_to_ebitda", round(float(metrics["net_debt"]) / (ebitda * 1e7), 2),
             source="ANNUAL_NET_DEBT / SCREENER_OPERATING_PROFIT")
    if revenue:
        if ebitda is not None:
            _set(metrics, sources, "ebitda_margin", round(ebitda / revenue * 100, 2))
        if ebit is not None:
            _set(metrics, sources, "ebit_margin", round(ebit / revenue * 100, 2))


_DAYS = (("dso", "receivable_days", "receivable_days_series", "receivable_days_trend", True), ("dio", "inventory_days", "inventory_days_series", "inventory_days_trend", True),
         ("dpo", "payable_days", "payable_days_series", "payable_days_trend", False), ("ccc", "cash_conversion_cycle", "ccc_series", "ccc_trend", True))


def _apply_days(metrics: dict, sources: dict, wc: dict) -> None:
    """Receivable, inventory and payable days, the cash cycle, their years, averages and directions, all from the one set the balance
    sheet section shows. Until 26 Dec 2026 only the first two were replaced: Lohia Corp's report held Screener's 150 inventory days
    (on material cost) beside its own 30 payable days and an 83.5-day cycle (on sales); Screener prints 53 and 126."""
    from app.fundamental.calculations.engine import average_of_last, flip_trend, trend_direction

    last = wc.get("latest_period")
    if not last or not any((wc.get("latest_cross_check") or {}).get(k, {}).get("screener_latest") is not None for k in ("dso", "dio", "dpo", "ccc")):
        return      # nothing of Screener's on file: the calculator's own set stays, which is on one definition throughout
    for label, key, series_key, trend_key, lower_is_better in _DAYS:
        by_year = {f"FY{y}": v for p, v in (wc.get(f"{label}_series") or {}).items() if v is not None and (y := "".join(c for c in p[:6] if c.isdigit())[:4])}
        recent = dict(sorted(by_year.items())[-5:])
        vals = list(recent.values())
        trend = trend_direction(vals[-3:])
        metrics[key] = (wc.get(f"{label}_series") or {}).get(last)
        metrics[series_key], metrics[trend_key] = recent, flip_trend(trend) if lower_is_better else trend
        if f"{key}_3y_avg" in metrics:
            metrics[f"{key}_3y_avg"] = average_of_last(vals, 3)
        sources[key] = "SCREENER" if ((wc.get("latest_cross_check") or {}).get(label) or {}).get("screener_latest") is not None else wc.get("dpo_source_latest") or "CALCULATED"


# An industrial company's measures: for a lender or an insurer "operating profit" is before the cost of its deposits or its
# claims, borrowings are its raw material and there is no stock or debtor cycle (23 Dec 2026: Kotak was shown an operating
# margin of -10%, LIC Housing a 1,252% cash conversion).
_NOT_FOR_FINANCIALS = (
    "gross_margin", "ebitda_margin", "ebit_margin", "ev_to_ebitda", "ev_to_sales", "enterprise_value", "ev_to_fcf", "p_fcf", "fcf_yield",
    "fcf_to_pat", "cfo_to_pat", "fcf_margin", "fcf_cagr_3y", "ebitda_cagr_3y", "net_debt", "net_debt_to_ebitda", "current_ratio", "quick_ratio", "cash_ratio",
    "inventory_days", "receivable_days", "payable_days", "cash_conversion_cycle", "asset_turnover", "capex_to_revenue", "roic",
    "working_capital_latest", "wc_to_revenue_latest", "nopat_margin_latest", "capital_turnover_latest", "nopat_margin_3y_avg", "capital_turnover_3y_avg",
    "fcf_to_pat_3y_avg", "fcf_to_pat_5y_avg", "net_debt_to_ebitda_3y_avg", "net_debt_to_ebitda_5y_avg", "interest_coverage_3y_avg", "ebitda_margin_3y_avg",
    "ebitda_margin_5y_avg", "asset_turnover_3y_avg", "inventory_days_3y_avg", "receivable_days_3y_avg", "gross_margin_3y_avg", "gross_margin_5y_avg",
)
_SERIES_NOT_FOR_FINANCIALS = (
    "gross_margin_series", "ebitda_margin_series", "ebit_margin_series", "ebitda_series", "net_debt_series", "net_debt_ebitda_series", "int_cov_series",
    "curr_ratio_series", "quick_ratio_series", "cash_ratio_series", "inventory_days_series", "receivable_days_series", "payable_days_series", "ccc_series",
    "cfo_to_pat_series", "fcf_to_pat_series", "roic_series", "nopat_margin_series", "capital_turnover_series",
)


def _drop_industrial_measures(metrics: dict, sector_name: str | None) -> None:
    """A lender's interest coverage stays (its scorer has a lender's scale for it); an insurer has none."""
    if sector_name not in FINANCIAL:
        return
    for key in _NOT_FOR_FINANCIALS:
        metrics[key] = None
    for key in _SERIES_NOT_FOR_FINANCIALS:
        metrics[key] = {}
    for key in ("ebitda_margin_trend", "fcf_trend", "inventory_days_trend", "receivable_days_trend", "payable_days_trend", "ccc_trend", "wc_to_revenue_trend"):
        metrics[key] = "INSUFFICIENT_DATA"
    if sector_name == "Insurance":
        metrics["interest_coverage"] = metrics["debt_to_equity"] = None
        metrics["d_e_series"] = {}
    metrics["measures_left_out"] = "industrial measures do not describe a lender or an insurer"


def _sr_value(db: Session, company_id: str, metric_key: str) -> float | None:
    """Reads the most recent `sr_*` summary-ratio snapshot (Milestone 1's
    ingestion, statement_type="CONSOLIDATED" — a fixed label for these).

    Correction (2026-09-21): this used to claim Screener's summary-ratios
    strip "isn't standalone/consolidated-specific" — disproven live on
    Apollo Hospitals (`screener_client.py::ingest_company_summary()`'s
    docstring has the full writeup): P/E was 83.0 fetched standalone vs.
    62.3 fetched consolidated, matching Screener's own consolidated page
    exactly. The ingestion side now fetches the consolidated page for real,
    so the "CONSOLIDATED" label here is accurate rather than a name
    slapped on standalone-sourced data. Uses `get_latest_period_value()`,
    the same "most recent value on record" primitive `ledger_bridge.py`
    already uses, since these rows are snapshot-dated (today's date)
    rather than fiscal-year-dated."""
    from app.infrastructure.database import metric_store

    row = metric_store.get_latest_period_value(db, company_id, metric_key, statement_type="CONSOLIDATED")
    return float(row.value) if row is not None and row.value is not None else None


def _apply_statement_ratios(metrics: dict, sources: dict, db: Session, company_id: str, sector_name: str | None) -> None:
    """Three ratios the industry frameworks ask for that nothing worked out: every contractor, capital-goods maker and developer
    read "not available" for them while the inputs stood in the same report (23 Dec 2026)."""
    from app.fundamental.calculations import screener_statements
    from app.infrastructure.database import metric_store

    stmts = None if sector_name in FINANCIAL else screener_statements.load(db, company_id)
    if stmts is None:
        return
    days = metric_store.get_latest_period_value(db, company_id, "bs_ratio_working_capital_days", statement_type=stmts["basis"])
    if days is not None and days.value is not None:
        _set(metrics, sources, "working_capital_days", float(days.value))
    sheet = stmts["rows"].get(stmts["balance_date"]) or {}
    debt, worth = screener_statements.net_debt(sheet, sector_name in screener_statements.LEASES_ARE_DEBT), screener_statements.net_worth(sheet)
    if debt is not None and worth and worth > 0:
        _set(metrics, sources, "net_debt_to_equity", round(debt / worth, 2))
    year = stmts["rows"][stmts["years"][-1]]
    if year.get("cfo") is not None and (year.get("ebitda") or 0) > 0:
        _set(metrics, sources, "ocf_to_ebitda", round(year["cfo"] / year["ebitda"] * 100, 1))


def _apply_valuation_overrides(metrics: dict, sources: dict, db: Session, company_id: str) -> None:
    """P/E (Screener's, always), dividend yield, and the market cap and P/B where nothing better is there."""
    from app.fundamental.calculations import screener_pe

    # `sr_market_cap` is in crore like every ledger row; `metrics["market_cap"]` is in rupees.
    market_cap_cr = _sr_value(db, company_id, "sr_market_cap")
    _set(metrics, sources, "market_cap", market_cap_cr * 1e7 if market_cap_cr is not None else None)
    _set(metrics, sources, "dividend_yield", _sr_value(db, company_id, "sr_dividend_yield"))
    screener_pe.apply_to_metrics(metrics, sources, db, company_id)

    # market cap ÷ Screener's latest equity is already there (screener_statements.py), at today's price. The strip's own
    # price ÷ book value, of the day it was read, fills in when no balance sheet is on file.
    if metrics.get("pb_ratio") is None:
        current_price, book_value = _sr_value(db, company_id, "sr_current_price"), _sr_value(db, company_id, "sr_book_value")
        if current_price is not None and book_value and book_value > 0:
            _set(metrics, sources, "pb_ratio", round(current_price / book_value, 4))


def _apply_roce(metrics: dict, sources: dict, db: Session, company_id: str) -> None:
    from app.fundamental.calculations import screener_roce

    if not screener_roce.apply_to_metrics(metrics, sources, db, company_id):
        # no ROCE from Screener, no ROCE: a figure of our own would sit beside Screener's under one name
        for key in ("roce", "roce_3y_avg", "roce_5y_avg", "roce_peak", "roce_trough", "roce_cycle_position"):
            metrics[key] = None
        metrics["roce_series"], metrics["roce_trend"] = {}, "INSUFFICIENT_DATA"


def _recompute_peg_ratio_after_override(metrics: dict, sources: dict) -> None:
    """PEG = P/E / EPS 3-Year CAGR, meaningful only when both are positive
    — same formula and guard as `engine.py::MetricsCalculator.peg_ratio()`.

    Must run AFTER `_apply_valuation_overrides()` has (possibly) replaced
    `metrics["pe_ratio"]` with Screener's consolidated-basis figure:
    `engine.py` computes its own `peg_ratio` once, up front, from its own
    pre-override yfinance `trailing_pe` — leaving that stale value in place
    would silently show a PEG built from a P/E the report no longer
    displays. Same class of stale/inconsistent-number bug the Apollo
    Hospitals P/E investigation found live (2026-09-21: standalone-sourced
    83.0x P/E persisted under a "CONSOLIDATED" label, vs. the real 62.3x
    consolidated figure — see `screener_client.py::ingest_company_summary()`
    and `_sr_value()`'s docstrings above for the full writeup).

    Only touches `peg_ratio` when `pe_ratio` was actually overridden this
    run (`"pe_ratio" in sources`) — when Screener had no P/E to offer,
    `engine.py`'s own PEG is already internally consistent with its own
    `pe_ratio` and is left untouched, matching this module's "never touch
    a key with no genuine Screener-sourced replacement" contract."""
    if "pe_ratio" not in sources:
        return
    pe = metrics.get("pe_ratio")
    eps_growth_3y = metrics.get("eps_cagr_3y")
    if pe is None or eps_growth_3y is None or pe <= 0 or eps_growth_3y <= 0:
        metrics["peg_ratio"] = None
        sources.pop("peg_ratio", None)
        return
    _set(metrics, sources, "peg_ratio", round(pe / eps_growth_3y, 2), source="CALCULATED_FROM_SCREENER_PE")


def apply_screener_primary_overrides(
    metrics: dict,
    db: Session,
    company_id: str,
    sector_name: str | None = None,
) -> dict:
    """Mutates and returns `metrics` (the already-computed
    `MetricsCalculator.compute_all()` output) in place. Call this AFTER all
    Screener ingestion for this pipeline run has completed (the
    "sector_analysis" stage's ingestion block in orchestrator.py) — calling
    it any earlier (e.g. at the "ratio_calculations" stage, where
    `compute_metrics()` itself runs) would find no fresh Screener ledger
    data yet for a brand-new company's first analysis."""
    if metrics is None:
        return metrics

    sources: dict[str, str] = metrics.get("_metric_sources") or {}

    try:
        _apply_pnl_overrides(metrics, sources, db, company_id, sector_name)
    except Exception as e:
        logger.warning("screener_metrics_override: P&L overrides failed, keeping yfinance values",
                        company_id=company_id, error=str(e))

    try:
        _apply_balance_sheet_overrides(metrics, sources, db, company_id, sector_name)
    except Exception as e:
        logger.warning("screener_metrics_override: balance sheet overrides failed, keeping yfinance values",
                        company_id=company_id, error=str(e))

    try:
        _apply_valuation_overrides(metrics, sources, db, company_id)
    except Exception as e:
        logger.warning("screener_metrics_override: valuation overrides failed, keeping yfinance values",
                        company_id=company_id, error=str(e))

    try:
        _apply_statement_ratios(metrics, sources, db, company_id, sector_name)
    except Exception as e:
        logger.warning("screener_metrics_override: statement ratios failed", company_id=company_id, error=str(e))

    # its own step, not part of the balance-sheet one: ROCE does not depend on a balance sheet being on file
    try:
        _apply_roce(metrics, sources, db, company_id)
    except Exception as e:
        logger.warning("screener_metrics_override: ROCE override failed", company_id=company_id, error=str(e))

    try:
        _recompute_peg_ratio_after_override(metrics, sources)
    except Exception as e:
        logger.warning("screener_metrics_override: PEG recompute failed, keeping engine.py's original value",
                        company_id=company_id, error=str(e))

    _drop_industrial_measures(metrics, sector_name)
    metrics["_method"] = METHOD

    if sources:
        metrics["_metric_sources"] = sources
    return metrics
