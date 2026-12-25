"""Screener.in's own ROCE — the single source for every ROCE the app shows
(2026-10-06, user's instruction: "ROCE from Screener alone for all pages";
again on 23 Dec 2026: "PE, ROCE and promoter holdings should be same as in
Screener").

Screener prints it twice:
  * the headline at the top of the page (`sr_roce_percent`, to two decimals),
    for every company, lenders and insurers included;
  * the yearly "ROCE %" row of its Ratios section (`bs_ratio_roce_percent`,
    whole numbers), which banks and other lenders do not have.
The headline is the latest fiscal year's figure of the same row, so the two are
one number: the headline is used for the latest year, the row for earlier ones.

Before this module three different ROCE figures were in use for the same
company: Yahoo's EBIT / (total assets − current liabilities), the balance-sheet
engine's hybrid (Screener assets, Yahoo current liabilities) and the
framework's (PBT + interest) / average capital. Sigma Solve showed 32.6%, 48%
and 48.5% on three pages, and 76% against Screener's 52% for FY2023. A formula
of the app's own is never substituted: no Screener figure, no ROCE.

Consolidated when Screener has at least two consolidated years and they are as
recent as the standalone ones, otherwise standalone. One exception: a company
with a single, current consolidated year is shown on it when its group figure is
not the parent's (Lohia Corp, Dec 2026: 43.8% for the group, 59% and 48% for the
parent, printed as a fall in ROCE). One year has no trend, and none is shown.
"""
from __future__ import annotations

from sqlalchemy.orm import Session

from app.fundamental.calculations.statement_type_resolution import choose_basis
from app.infrastructure.database.models import MetricDataPoint

SOURCE_LABEL = "Screener.in (ROCE)"
_SAME = 1.0     # the headline and the whole-number row for one year never differ by more than rounding


def headline(db: Session, company_id: str) -> tuple[float, str, object] | None:
    """(ROCE %, day the page was read, time it was stored) from the top of Screener's page."""
    row = (db.query(MetricDataPoint.value, MetricDataPoint.period, MetricDataPoint.retrieved_at)
           .filter(MetricDataPoint.company_id == company_id, MetricDataPoint.metric_key == "sr_roce_percent",
                   MetricDataPoint.source == "SCREENER", MetricDataPoint.value.isnot(None))
           .order_by(MetricDataPoint.period.desc(), MetricDataPoint.retrieved_at.desc()).first())
    return (float(row[0]), row[1], row[2]) if row else None


def series(db: Session, company_id: str, accounts: str | None = None) -> dict:
    """{"basis": "CONSOLIDATED" | "STANDALONE" | None, "values": {"2026-03-31": 48.0, ...}} ascending by year. The latest
    year carries the headline's decimals. Empty for a lender or an insurer with no yearly row: see `latest`."""
    rows = (db.query(MetricDataPoint.period, MetricDataPoint.statement_type, MetricDataPoint.value, MetricDataPoint.retrieved_at)
            .filter(MetricDataPoint.company_id == company_id, MetricDataPoint.metric_key == "bs_ratio_roce_percent",
                    MetricDataPoint.source == "SCREENER", MetricDataPoint.value.isnot(None))
            .order_by(MetricDataPoint.retrieved_at.desc()).all())
    by_basis: dict[str, dict[str, float]] = {"CONSOLIDATED": {}, "STANDALONE": {}}
    for period, basis, value, _ in rows:
        if basis in by_basis and period and len(period) == 10:
            by_basis[basis].setdefault(period, float(value))  # newest read wins
    if accounts and len(by_basis.get(accounts) or {}) > 1:      # for a reader whose other figures are all on one basis
        return {"basis": accounts, "values": dict(sorted(by_basis[accounts].items()))}
    if not any(by_basis.values()):
        return {"basis": None, "values": {}}
    basis = choose_basis({b: list(v) for b, v in by_basis.items()}, 2)
    group, parent = by_basis["CONSOLIDATED"], by_basis["STANDALONE"]
    if basis == "STANDALONE" and group and max(group) >= max(parent) and abs(group[max(group)] - parent[max(parent)]) > _SAME:
        basis = "CONSOLIDATED"      # where the two agree, the parent's longer history stands for the group's
    values = dict(sorted(by_basis[basis].items()))
    top, last = headline(db, company_id), max(values)
    if top and abs(top[0] - values[last]) <= _SAME:
        values[last] = top[0]
    return {"basis": basis, "values": values}


def latest(db: Session, company_id: str) -> float | None:
    """The ROCE Screener shows now. The yearly row wins over a headline that was read before that year's results."""
    top, s = headline(db, company_id), series(db, company_id)["values"]
    if not s:
        return top[0] if top else None
    last = max(s)
    if top is None or abs(top[0] - s[last]) <= _SAME:
        return s[last]
    stored = (db.query(MetricDataPoint.retrieved_at).filter(MetricDataPoint.company_id == company_id, MetricDataPoint.source == "SCREENER",
                                                           MetricDataPoint.metric_key == "bs_ratio_roce_percent", MetricDataPoint.period == last)
              .order_by(MetricDataPoint.retrieved_at.desc()).first())
    return s[last] if stored and stored[0] > top[2] else top[0]


def apply_to_metrics(metrics: dict, sources: dict, db: Session, company_id: str) -> bool:
    """Sets every ROCE field of `metrics` from Screener: the latest value, the
    five-year series, its trend, the 3- and 5-year averages and the peak /
    trough / cycle position. Returns False (and touches nothing) when Screener
    has no ROCE for the company."""
    from app.fundamental.calculations.engine import trend_direction

    now = latest(db, company_id)
    if now is None:
        return False
    s = series(db, company_id)
    recent = {f"FY{p[:4]}": v for p, v in list(s["values"].items())[-5:]}
    vals = list(recent.values())
    fields: dict = {"roce": now, "roce_series": recent, "roce_3y_avg": None, "roce_5y_avg": None, "roce_peak": None, "roce_trough": None,
                    "roce_trend": "INSUFFICIENT_DATA", "roce_cycle_position": None}
    if vals:
        fields.update(roce_3y_avg=round(sum(vals[-3:]) / len(vals[-3:]), 2), roce_5y_avg=round(sum(vals) / len(vals), 2),
                      roce_peak=max(vals), roce_trough=min(vals))
    if len(vals) >= 2:
        fields["roce_trend"] = trend_direction(vals[-3:])  # last three years: a long turnaround series would read as volatile
        span = max(vals) - min(vals)
        fields["roce_cycle_position"] = round((vals[-1] - min(vals)) / span * 100, 1) if span > 0 else None
    for key, value in fields.items():
        metrics[key] = value
        sources[key] = "SCREENER"
    metrics["roce_basis"] = s["basis"]
    return True
