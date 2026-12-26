"""QoQ (sequential) and YoY growth over a quarterly `{period: value}` series
(periods are ISO quarter-end dates, e.g. "2026-03-31", as produced by
`quarterly_results_client.py`/`series.py::quarter_series()`).
"""
from __future__ import annotations

from datetime import date


def _pct_change(old: float | None, new: float | None) -> float | None:
    """None from or into a loss: BPCL's −1,873 to 4,863 is not "+359.6%", nor IndiGo's fall into a loss "−689.5%". The two
    amounts are shown instead."""
    if old is None or new is None or old <= 0 or new < 0:
        return None
    return round((new - old) / old * 100, 2)


def follows(before: str, after: str) -> bool:
    """`after` is the quarter right after `before` (quarter ends are 89 to 92 days apart)."""
    try:
        return 80 <= (date.fromisoformat(after) - date.fromisoformat(before)).days <= 100
    except ValueError:
        return False


def _neighbours(series: dict[str, float]) -> list[tuple[str, str]]:
    periods = sorted(series)
    return [(a, b) for a, b in zip(periods, periods[1:]) if follows(a, b)]


def unbroken(periods: list[str]) -> list[str]:
    """The latest run of quarters with none missing between them, oldest first."""
    run = sorted(periods)[-1:]
    for p in reversed(sorted(periods)[:-1]):
        if not follows(p, run[0]):
            break
        run.insert(0, p)
    return run


def qoq_growth(series: dict[str, float]) -> dict[str, float]:
    """{period: % change against the quarter just before it}. A quarter whose predecessor is not on file has none: with December
    missing, March was compared with September and called quarter on quarter (Lohia Corp, +22% for what was about +8%)."""
    out: dict[str, float] = {}
    for prev_period, cur_period in _neighbours(series):
        change = _pct_change(series.get(prev_period), series.get(cur_period))
        if change is not None:
            out[cur_period] = change
    return out


def qoq_delta_pp(series: dict[str, float]) -> dict[str, float]:
    """For a series that's ALREADY a percentage (e.g. OPM) — the raw
    percentage-point delta vs the immediately preceding period, not a
    percent-change-of-a-percent (which `qoq_growth()` would give)."""
    out: dict[str, float] = {}
    for prev_period, cur_period in _neighbours(series):
        prev_v, cur_v = series.get(prev_period), series.get(cur_period)
        if prev_v is None or cur_v is None:
            continue
        out[cur_period] = round(cur_v - prev_v, 2)
    return out


def yoy_delta_pp(series: dict[str, float]) -> dict[str, float]:
    """For a series that's ALREADY a percentage (e.g. OPM) — the raw
    percentage-point delta vs the same quarter one year earlier (date-
    matched like `yoy_growth()`, not `qoq_delta_pp()`'s positional
    "preceding period on record"), not a percent-change-of-a-percent.
    2026-09-29: added for quick_analysis's Yahoo-derived OPM trend, the
    same "margin is a ratio, not a growth rate" distinction
    `quarterly_growth.py::_block_avg_delta_pp()` makes for the full
    pipeline's 4-quarter-block version of this same question."""
    out: dict[str, float] = {}
    for period, value in series.items():
        try:
            d = date.fromisoformat(period)
        except ValueError:
            continue
        try:
            prior_year_date = d.replace(year=d.year - 1)
        except ValueError:
            continue
        prior_value = series.get(prior_year_date.isoformat())
        if prior_value is None or value is None:
            continue
        out[period] = round(value - prior_value, 2)
    return out


def yoy_growth(series: dict[str, float]) -> dict[str, float]:
    """{period: pct_change_vs_the_same_quarter_one_year_earlier}. Looked up
    by date (period minus 1 year), not a fixed 4-quarter index offset —
    a missing quarter in the ledger must not silently shift the comparison
    to the wrong quarter."""
    out: dict[str, float] = {}
    for period, value in series.items():
        try:
            d = date.fromisoformat(period)
        except ValueError:
            continue
        try:
            prior_year_date = d.replace(year=d.year - 1)
        except ValueError:
            # Feb 29 on a non-leap prior year — not a real concern for
            # quarter-end dates (always month-end), kept defensive anyway.
            continue
        prior_value = series.get(prior_year_date.isoformat())
        change = _pct_change(prior_value, value)
        if change is not None:
            out[period] = change
    return out


# Amounts that add up over the four quarters of a year. Per-share figures and rates do not.
ADDS_UP = ("sales", "expenses", "operating_profit", "other_income", "interest", "depreciation", "pbt", "net_profit")


def missing_quarter(period_before: str, period_after: str) -> str | None:
    """The one quarter end between two that stand half a year apart, else None."""
    try:
        a, b = date.fromisoformat(period_before), date.fromisoformat(period_after)
    except ValueError:
        return None
    if not 170 <= (b - a).days <= 190:
        return None
    month = a.month + 3
    year, month = (a.year + 1, month - 12) if month > 12 else (a.year, month)
    return date(year, month, 30 if month in (6, 9) else 31).isoformat()


def work_out_missing(raw: dict[str, dict[str, float]], annual: dict[str, dict[str, float]]) -> tuple[dict[str, dict[str, float]], dict[str, str]]:
    """({field: {period: value}} with a missing quarter filled in, {period: how}).

    A company that listed in July files June and September, and its prospectus carries no December quarter; the year less its other
    three quarters is that quarter. Done only when the year and all three quarters are on file, and only when the result looks like
    a quarter of that year: sales positive and between a third and three times the other quarters' average. The last quarter of a
    year often carries the year-end adjustments, but the missing one is then worked out from filed figures all the same."""
    sales = raw.get("sales") or {}
    periods = sorted(sales)
    filled = {f: dict(series) for f, series in raw.items()}
    how: dict[str, str] = {}
    for before, after in zip(periods, periods[1:]):
        gap = missing_quarter(before, after)
        if gap is None:
            continue
        d = date.fromisoformat(gap)
        year_end = date(d.year + (d.month > 3), 3, 31).isoformat()
        ends = [f"{int(year_end[:4]) - 1}-06-30", f"{int(year_end[:4]) - 1}-09-30", f"{int(year_end[:4]) - 1}-12-31", year_end]
        others = [e for e in ends if e != gap]
        year = (annual.get("sales") or {}).get(year_end)
        if year is None or any(e not in sales for e in others):
            continue
        rest = [sales[e] for e in others]
        value = year - sum(rest)
        if not 0 < sum(rest) / 9 <= value <= sum(rest):
            continue
        for field in ADDS_UP:
            series, whole = raw.get(field) or {}, (annual.get(field) or {}).get(year_end)
            if whole is not None and all(e in series for e in others):
                filled[field][gap] = round(whole - sum(series[e] for e in others), 2)
        if filled.get("operating_profit", {}).get(gap) is not None and "opm" in filled and filled["opm"]:
            filled["opm"][gap] = round(filled["operating_profit"][gap] / value * 100, 1 if value >= EXACT_MARGIN_SALES_CR else 0)
        how[gap] = f"FY{int(year_end[:4]) % 100:02d} less its other three quarters; not published by the company"
    return filled, how


def rounding_error_pp(old: float | None, new: float | None) -> float | None:
    """How far a growth rate can be off, in points, because Screener prints whole crores: 78 over 52 is +50.0%, but 77.5 to 78.5
    over 51.5 to 52.5 is anywhere from +47.6% to +52.4%."""
    if old is None or new is None or old <= 0.5 or new < 0 or old != int(old) or new != int(new):
        return None
    return round(((new + 0.5) / (old - 0.5) - (new - 0.5) / (old + 0.5)) * 50, 2)


def growth_errors(series: dict[str, float], quarter_on_quarter: bool) -> dict[str, float]:
    """{period: ± points} beside `qoq_growth` or `yoy_growth` of the same series."""
    pairs = _neighbours(series) if quarter_on_quarter else [
        (f"{int(p[:4]) - 1}{p[4:]}", p) for p in series if f"{int(p[:4]) - 1}{p[4:]}" in series]
    return {after: e for before, after in pairs if (e := rounding_error_pp(series.get(before), series.get(after))) is not None}


EXACT_MARGIN_SALES_CR = 200.0


def exact_margin(opm: dict[str, float], operating_profit: dict[str, float], sales: dict[str, float]) -> dict[str, float]:
    """Screener prints a quarter's margin as a whole number: Lohia Corp's 19.4% read as 19.0% beside the company's own 19.4%. Worked out to
    one decimal from the quarter's rupees where those carry it (sales of ₹200 Cr or more: rounding moves it by 0.3 points at most) and
    where it rounds to Screener's figure; else Screener's whole number stays."""
    out = dict(opm)
    for period, printed in opm.items():
        profit, sold = operating_profit.get(period), sales.get(period)
        if printed is None or profit is None or not sold or sold < EXACT_MARGIN_SALES_CR:
            continue
        exact = profit / sold * 100
        if abs(exact - printed) <= 0.8:
            out[period] = round(exact, 1)
    return out
