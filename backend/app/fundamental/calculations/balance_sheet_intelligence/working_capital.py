"""Working capital / liquidity ratios (spec §32-34).

**Source priority (rewritten 2026-09-23, explicit user directive — "Screener's
consolidated values should be the first preference and yfinance should be
the fallback"): Screener's `.ratios()` value is authoritative for EVERY
fiscal year it covers, overriding yfinance's value for that same year, not
just the latest one. yfinance-sourced multi-year series (`app/fundamental/calculations/
engine.py::MetricsCalculator`, persisted on `FundamentalAnalysis.metrics`)
only fill in years Screener genuinely has nothing for.

This module originally (same day) merged Screener in as a single-latest-
period override, on the belief Screener's `.ratios()` endpoint only ever
exposes the latest year. That belief was wrong — the user's own screenshot
of Screener's Ratios tab showed 11 years of Debtor Days/Cash Conversion
Cycle/ROCE%, and `ingest_ratios()` was already rewritten earlier this
session to fetch that full history via `openscreener`'s `ratios_history()`
(see `snapshot.screener_ratios_history()`'s own docstring) — the ledger had
the full multi-year data sitting in it all along; this module just wasn't
reading past the latest point. Now every fiscal year Screener covers is
merged in, not just one.

DSO/DPO here use CLOSING balances over TOTAL revenue (not average balances
over credit sales/purchases — neither source separates either) — the
spec's own documented fallback, disclosed via `METHODOLOGY` on every
output so no downstream consumer misrepresents it as the CFO framework's
preferred formula.

**`single_period_fallback[label] = True`** means "the LATEST period's value
came from Screener" (kept as a latest-period-only flag for the existing
UI/PDF "Screener (preferred)" badge — see `latest_cross_check` for the full
per-year picture isn't exposed today, only the latest year's yfinance-vs-
Screener comparison is). `latest_cross_check[label]` carries both raw
values for the latest year plus `divergence_pct`.

Current Ratio has no equivalent Screener source and never will: confirmed
against the vendored `openscreener` parser's `_LABEL_MAP` that Screener's
Ratios page has no "Current Ratio" row at all (it only carries Debtor/
Inventory/Payable Days, Cash Conversion Cycle, Working Capital Days, ROCE,
ROE), and Screener's raw balance-sheet section doesn't split current vs.
non-current assets/liabilities either — so there is no Screener-sourced
number to prefer. Current Ratio is genuinely yfinance-only."""
from __future__ import annotations

import re

METHODOLOGY = "CLOSING_BALANCE_OVER_TOTAL_REVENUE"

# yfinance-blend series key -> Screener .ratios() history field (see
# canonical_fields.CANONICAL_FIELD_TO_RATIOS_KEY)
_CROSS_CHECK_PAIRS = (
    ("dso", "receivable_days_series", "debtor_days"),
    ("dio", "inventory_days_series", "inventory_days"),
    ("dpo", "payable_days_series", "days_payable"),
    ("ccc", "ccc_series", "cash_conversion_cycle"),
)

_YEAR_RE = re.compile(r"(\d{4})")


def _fiscal_year(period: str) -> str | None:
    """"2026-03-31" and "FY2026" both -> "2026" — yfinance-sourced series
    key by the latter, Screener/ledger periods by the former (same
    convention `snapshot.fiscal_year()` already documents; duplicated here
    as a tiny pure regex rather than importing snapshot.py, keeping this
    module's "no cross-module coupling" discipline intact)."""
    match = _YEAR_RE.search(period)
    return match.group(1) if match else None


def _key_for_year(series: dict, year: str) -> str | None:
    for key in series:
        if _fiscal_year(key) == year:
            return key
    return None


def _value_for_year(series: dict, year: str | None) -> float | None:
    if year is None:
        return None
    for key, value in series.items():
        if _fiscal_year(key) == year:
            return value
    return None


def _merge_screener_primary(yfinance_series: dict, screener_series: dict) -> dict:
    """Merge two period-keyed series, Screener winning for every fiscal
    year it covers. A Screener value lands on the SAME key yfinance
    already uses for that fiscal year when one exists (keeps the merged
    series internally consistent, one key per year) — otherwise it's
    added under Screener's own period key, extending the series with a
    year yfinance didn't have at all."""
    merged = dict(yfinance_series)
    year_to_key: dict[str, str] = {}
    for key in yfinance_series:
        year = _fiscal_year(key)
        if year is not None:
            year_to_key.setdefault(year, key)
    for period, value in screener_series.items():
        year = _fiscal_year(period)
        if year is None:
            continue
        merged[year_to_key.get(year, period)] = value
    return merged


def compute_working_capital_blend(metrics: dict, screener_ratios_history: dict, nse_payable_days: dict | None = None) -> dict:
    """`metrics` is the persisted `MetricsCalculator.compute_all()` output
    (`FundamentalAnalysis.metrics`) — passed in by the orchestrator, never
    fetched here (this package has no yfinance access of its own, matching
    every other module's "no DB/network access outside snapshot.py"
    discipline, extended here to "no yfinance access outside the pipeline's
    existing `compute_metrics()` call"). `screener_ratios_history` is
    `snapshot.screener_ratios_history()`'s output: {canonical_field:
    {period: value}} for every year Screener has, merged in year-by-year
    as the primary source per the module docstring's "Source priority"
    note."""
    dso_yf = dict(metrics.get("receivable_days_series") or {})
    dio_yf = dict(metrics.get("inventory_days_series") or {})
    dpo_yf = dict(metrics.get("payable_days_series") or {})
    ccc_yf = dict(metrics.get("ccc_series") or {})
    current_ratio_series = metrics.get("curr_ratio_series") or {}
    quick_ratio_series = metrics.get("quick_ratio_series") or {}
    cash_ratio_series = metrics.get("cash_ratio_series") or {}

    nse_payable_days = nse_payable_days or {}
    yfinance_by_label = {"dso": dso_yf, "dio": dio_yf, "dpo": dpo_yf, "ccc": ccc_yf}
    # Payable days: Screener first (its cycle includes them), then the filed trade payables (NSE XBRL), then Yahoo.
    base_by_label = {**yfinance_by_label, "dpo": _merge_screener_primary(dpo_yf, nse_payable_days)}
    all_series = {
        label: _merge_screener_primary(base_by_label[label], screener_ratios_history.get(ratios_key, {}))
        for label, _series_key, ratios_key in _CROSS_CHECK_PAIRS
    }

    # Screener's cash conversion cycle leaves payables out in a year it has no payable days for (service companies:
    # TANLA FY26 cycle 82 = debtor days 82), yet a payable-days figure from another source used to be shown beside it
    # (88.30 from Yahoo) as if the cycle had netted it. Such a year now either nets the filed payable days (the cycle
    # becomes Screener's figure minus them) or, with only Yahoo's unverified figure, shows no payable days at all.
    screener_ccc = screener_ratios_history.get("cash_conversion_cycle", {})
    screener_dpo_years = {_fiscal_year(k) for k in screener_ratios_history.get("days_payable", {})}
    nse_dpo_by_year = {_fiscal_year(k): v for k, v in nse_payable_days.items()}
    ccc_nets_filed_payables: list[str] = []
    ccc_excludes_payables: list[str] = []
    for period, cycle in screener_ccc.items():
        year = _fiscal_year(period)
        if year is None or year in screener_dpo_years or cycle is None:
            continue
        ccc_key = _key_for_year(all_series["ccc"], year)
        dpo_key = _key_for_year(all_series["dpo"], year)
        if year in nse_dpo_by_year and ccc_key is not None:
            all_series["ccc"][ccc_key] = round(cycle - nse_dpo_by_year[year], 2)
            ccc_nets_filed_payables.append(year)
        elif dpo_key is not None:
            all_series["dpo"].pop(dpo_key)
            ccc_excludes_payables.append(year)

    # Reconcile the OVERALL latest fiscal year onto ONE shared key across
    # all 4 series. Each series above was merged independently, so two
    # metrics can land on different key formats for the SAME year (e.g.
    # DSO reuses yfinance's "FY2026" because yfinance had DSO data, while
    # CCC gets Screener's ISO "2026-03-31" because yfinance had no CCC
    # series at all) — a raw `max()`/`.get(latest_period)` lookup across
    # series would then silently miss real data in whichever series uses
    # the "other" format for that year (confirmed by a real test failure
    # while building this: the CCC-recompute block below couldn't find a
    # DIO value that was genuinely there, just under a different key).
    all_years = {_fiscal_year(k) for s in all_series.values() for k in s if _fiscal_year(k) is not None}
    latest_year = max(all_years) if all_years else None
    latest_period = None
    if latest_year is not None:
        for series in all_series.values():
            latest_period = _key_for_year(series, latest_year)
            if latest_period is not None:
                break
        for series in all_series.values():
            existing_key = _key_for_year(series, latest_year)
            if existing_key is not None and existing_key != latest_period:
                series[latest_period] = series.pop(existing_key)

    latest_cross_check: dict[str, dict] = {}
    single_period_fallback: dict[str, bool] = {}
    if latest_period is not None:
        for label, _series_key, ratios_key in _CROSS_CHECK_PAIRS:
            yfinance_value = _value_for_year(yfinance_by_label[label], latest_year)
            screener_value = _value_for_year(screener_ratios_history.get(ratios_key, {}), latest_year)
            divergence_pct = None
            if yfinance_value is not None and screener_value is not None and yfinance_value:
                divergence_pct = round(abs(yfinance_value - screener_value) / abs(yfinance_value) * 100, 2)
            latest_cross_check[label] = {
                "yfinance": yfinance_value,
                "screener_latest": screener_value,
                "divergence_pct": divergence_pct,
            }
            if screener_value is not None:
                single_period_fallback[label] = True

    dso_series, dio_series, dpo_series, ccc_series = (
        all_series["dso"], all_series["dio"], all_series["dpo"], all_series["ccc"],
    )
    # CCC itself may need recomputing for the latest period when DIO/DSO/DPO
    # are all available (from either source) but Screener doesn't carry
    # cash_conversion_cycle directly for this year: CCC = DIO + DSO - DPO.
    if latest_period is not None and "ccc" not in single_period_fallback and latest_period not in ccc_series:
        dio_v, dso_v, dpo_v = dio_series.get(latest_period), dso_series.get(latest_period), dpo_series.get(latest_period)
        if dio_v is not None and dso_v is not None and dpo_v is not None:
            ccc_series = {**ccc_series, latest_period: round(dio_v + dso_v - dpo_v, 2)}
            single_period_fallback["ccc"] = True

    # Flat "latest value" convenience fields — same series, just the most
    # recent point pulled out to a fixed key, needed by the metric-ledger
    # sync (which can only dual-write a fixed dot-path, not a
    # dynamically-keyed-by-period series) and generally convenient for any
    # other consumer that just wants "the current number."
    ratio_latest_period = max(current_ratio_series.keys(), default=None)

    return {
        "methodology": METHODOLOGY,
        "latest_period": latest_period,
        "dso_series": dso_series,
        "dio_series": dio_series,
        "dpo_series": dpo_series,
        "ccc_series": ccc_series,
        "current_ratio_series": current_ratio_series,
        "quick_ratio_series": quick_ratio_series,
        "cash_ratio_series": cash_ratio_series,
        "latest_cross_check": latest_cross_check,
        "single_period_fallback": single_period_fallback,
        "ccc_latest": ccc_series.get(latest_period) if latest_period else None,
        # how the latest cycle treats payables: "screener" (Screener's own, payables included), "filed_payables"
        # (Screener's cycle less the NSE-filed payable days), "excludes_payables" (Screener has none for the year)
        "ccc_payables_basis": (None if latest_period is None or _fiscal_year(latest_period) not in
                               {_fiscal_year(k) for k in screener_ccc} else
                               "filed_payables" if _fiscal_year(latest_period) in ccc_nets_filed_payables else
                               "screener" if _fiscal_year(latest_period) in screener_dpo_years else "excludes_payables"),
        "dpo_source_latest": (None if latest_period is None or dpo_series.get(latest_period) is None else
                              "Screener" if _fiscal_year(latest_period) in screener_dpo_years else
                              "NSE XBRL trade payables" if _fiscal_year(latest_period) in nse_dpo_by_year else "Yahoo Finance"),
        "current_ratio_latest": current_ratio_series.get(ratio_latest_period) if ratio_latest_period else None,
        "quick_ratio_latest": quick_ratio_series.get(ratio_latest_period) if ratio_latest_period else None,
        "cash_ratio_latest": cash_ratio_series.get(ratio_latest_period) if ratio_latest_period else None,
    }


def filed_cycle(blend: dict, year_end: str) -> dict | None:
    """The card's own cycle and supplier days for the year when they rest on the company's filing. The blend names a year "FY2026"
    when Yahoo's series are on file and "2026-03-31" when they are not."""
    latest = blend.get("latest_period")
    if blend.get("ccc_payables_basis") != "filed_payables" or not latest or _fiscal_year(latest) != _fiscal_year(year_end):
        return None
    return {"cycle": blend.get("ccc_latest"), "payable_days": (blend.get("dpo_series") or {}).get(latest)}


def compare_measures(ratios: dict, sheet: dict[str, float | None], sales: float | None, filed: dict | None = None) -> dict | None:
    """Screener's two working-capital figures for one year, and why they differ.

    Cash conversion cycle = receivable days + inventory days − payable days. Receivables are set against sales; stock and suppliers
    against what the materials cost, which is why the days are longer than the same rupees over sales.
    Working capital days = (all current assets except cash, bank balances and investments − all current liabilities, short-term loans
    included) ÷ sales × 365. Checked 26 Dec 2026 against the balance sheets 259 companies filed with NSE for March 2026: within two
    days of Screener's figure for 90% of them.

    `ratios`: Screener's figures for the year. `sheet`: ₹ Cr at the same date (inventory, receivables, payables, short_loans,
    other_liabilities, other_assets, loans_given). `filed`: {"cycle", "payable_days"} for a year in which Screener has no supplier days and
    the company's own filing does: the cycle printed is then the one that takes them off, the same as the card's (ten companies on
    26 Dec 2026 showed both, TANLA 25.9 and 82 days). None unless both figures are on file."""
    days, cycle = ratios.get("working_capital_days"), ratios.get("cash_conversion_cycle")
    if filed and ratios.get("days_payable") is None and filed.get("cycle") is not None and filed.get("payable_days") is not None:
        ratios, cycle = {**ratios, "days_payable": filed["payable_days"]}, filed["cycle"]
    else:
        filed = None
    if days is None or cycle is None:
        return None
    parts = [ratios.get(k) for k in ("debtor_days", "inventory_days", "days_payable")]
    out: dict = {"working_capital_days": days, "cash_conversion_cycle": cycle, "receivable_days": parts[0], "inventory_days": parts[1], "payable_days": parts[2],
                 "adds_up": None if None in parts else abs(parts[0] + parts[1] - parts[2] - cycle) <= 1.5, "payables_from": "the company's own filing" if filed else "Screener" if parts[2] is not None else None}
    trade = [sheet.get(k) for k in ("receivables", "inventory", "payables")]
    if sales and sales > 0 and None not in trade:
        tied = trade[0] + trade[1] - trade[2]
        whole = days * sales / 365
        out.update(trade_amount=round(tied), trade_days_of_sales=round(tied / sales * 365), whole_amount=round(whole), other_amount=round(whole - tied),
                   sales=round(sales), other={k: round(sheet[k]) for k in ("other_liabilities", "short_loans", "other_assets", "loans_given") if sheet.get(k)})
    return out


ADVANCES_GAP_DAYS = 30.0


def whole_measure_reading(measures: dict | None) -> dict | None:
    """What a low or negative "working capital days" stands on. It nets customers' advances, other dues and short loans, so a small
    figure is not a quick trading cycle: when the cycle is well above it, say what is paying for the difference. `borrowed_from`
    names the largest item owed that is not trade."""
    if not measures or measures.get("other_amount") is None:
        return None
    gap = measures["cash_conversion_cycle"] - measures["working_capital_days"]
    owed = {k: v for k, v in (measures.get("other") or {}).items() if k in ("other_liabilities", "short_loans") and v > 0}
    if gap < ADVANCES_GAP_DAYS or not owed or measures["other_amount"] >= 0:
        return {"funded_by_others": False, "gap_days": round(gap), "borrowed_from": None}
    return {"funded_by_others": True, "gap_days": round(gap), "borrowed_from": max(owed, key=owed.get)}


def compute_working_capital_amounts(current_assets: float | None, current_liabilities: float | None,
                                     revenue: float | None) -> dict:
    """Gross/Net Working Capital in absolute terms (spec §32) — separate
    from the days-based ratios above since it needs raw current-assets/
    current-liabilities figures, not the derived ratio series."""
    gross_wc = current_assets
    net_wc = None
    if current_assets is not None and current_liabilities is not None:
        net_wc = round(current_assets - current_liabilities, 2)
    wc_pct_revenue = None
    if net_wc is not None and revenue:
        wc_pct_revenue = round(net_wc / revenue * 100, 2)
    return {
        "gross_working_capital": gross_wc,
        "net_working_capital": net_wc,
        "working_capital_pct_revenue": wc_pct_revenue,
    }
