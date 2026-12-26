"""Quarterly margin direction: the last four quarters' average against the four before, with the yearly labels' own band for "stable"
(`pl_intelligence/margin_trends.py`).
"""
from __future__ import annotations

import statistics

from app.fundamental.calculations.engine import safe_div
from app.fundamental.calculations.pl_intelligence.margin_trends import STABLE_BAND_PP


def net_margin_series(sales: dict[str, float], net_profit: dict[str, float]) -> dict[str, float]:
    """{period: net_profit/sales*100}, only for periods present in both."""
    out: dict[str, float] = {}
    for period, sale in sales.items():
        profit = net_profit.get(period)
        if profit is None:
            continue
        margin = safe_div(profit, sale)
        if margin is not None:
            out[period] = round(margin * 100, 2)
    return out


def _year_on_year(series: dict[str, float]) -> str:
    """The average of the last four quarters against the four before: a quarterly margin has seasons, so one quarter against
    another says little."""
    values = [v for _, v in sorted(series.items()) if v is not None]
    if len(values) < 8:
        return "INSUFFICIENT_DATA"
    swing = statistics.fmean(values[-4:]) - statistics.fmean(values[-8:-4])
    # two averages of four quarters each, not two points: the yearly rule (three years at least) answered "insufficient" for every company
    return "STABLE" if abs(swing) <= STABLE_BAND_PP else "EXPANSION" if swing > 0 else "COMPRESSION"


def compute_margin_trend(opm_series: dict[str, float], net_margin_series_: dict[str, float]) -> dict[str, str]:
    """For OPM and net margin: the last four quarters' average against the previous four's."""
    return {
        "opm_direction": _year_on_year(opm_series),
        "net_margin_direction": _year_on_year(net_margin_series_),
        "basis": "average of the last four quarters against the four before",
    }
