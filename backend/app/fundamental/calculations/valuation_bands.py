"""P/E and P/B against the stock's own history, with σ bands and a Z-score (R6,
docs/analysis/trade-reference/IMPLEMENTATION_ROADMAP.md).

**Weekly P/E and P/B.** Each week's last NSE close ÷ the EPS (and book value per share) of the latest fiscal year
whose results were out by then. A fiscal year counts from 60 days after it ends, the statutory deadline for annual
results; the same rule as the historical-multiple fair value.

**Per-share figures.** From `research_more.annual_per_share`, on today's share basis. EPS is Screener's (restated
for splits and bonuses). Book value per share is net worth ÷ the shares that EPS implies. The stored book value per
share is not used, because it is wrong before a split or bonus.

**Bands.** For each week, the mean and σ (population) of the **prior** 156 weekly values only, so no week sees its
own or later values. Bands start once 104 prior weeks exist. Z = (value − mean) ÷ σ.

Display only: no score uses this. The valuation score's own "P/E vs own history" component is unchanged.

**Limits:**
  - A re-rating (a business that changed) makes old bands misleading.
  - A loss year gives no P/E for the weeks it applies to.
  - Prices are adjusted for splits and bonuses only, not dividends.
  - The number of fiscal years behind the series is reported; fewer than 4 is flagged as coarse.
"""
from __future__ import annotations

import statistics
from datetime import date, timedelta

from sqlalchemy import text
from sqlalchemy.orm import Session

WINDOW, MIN_PRIOR, LAG_DAYS, SHOW_WEEKS = 156, 104, 60, 260


def weekly_closes(db: Session, stock_id: str) -> list[tuple[date, float]]:
    rows = db.execute(text("select distinct on (date_trunc('week', bar_date)) bar_date, close from price_bars_daily "
                           "where stock_id = :s and close is not null order by date_trunc('week', bar_date), bar_date desc"), {"s": stock_id}).all()
    return [(d, float(c)) for d, c in rows]


def multiples(closes: list[tuple[date, float]], annual: list[tuple[date, float | None, float | None]], which: int) -> list[tuple[date, float | None, date | None]]:
    """(week, multiple, fiscal year used). which: 1 = EPS (P/E), 2 = book value (P/B). None when not yet known or ≤ 0."""
    out = []
    for day, close in closes:
        known = [a for a in annual if a[0] + timedelta(days=LAG_DAYS) <= day and a[which] is not None]
        if not known:
            continue
        fy, base = known[-1][0], known[-1][which]
        out.append((day, close / base if base and base > 0 else None, fy))
    return out


def bands(series: list[tuple[date, float | None, date | None]]) -> list[dict]:
    """Each week with its value and the prior-156-week mean and σ bands (None until 104 prior values exist)."""
    out, prior = [], []
    for day, v, fy in series:
        window = prior[-WINDOW:]
        if len(window) >= MIN_PRIOR:
            m, sd = statistics.mean(window), statistics.pstdev(window)
            row = {"week": day.isoformat(), "value": v, "mean": m, "sd": sd, "z": (v - m) / sd if v is not None and sd > 0 else None}
        else:
            row = {"week": day.isoformat(), "value": v, "mean": None, "sd": None, "z": None}
        row["fy"] = fy.isoformat() if fy else None
        out.append(row)
        if v is not None:
            prior.append(v)
    return out


def summary(rows: list[dict]) -> dict | None:
    last = next((r for r in reversed(rows) if r["value"] is not None and r["mean"] is not None), None)
    if last is None:
        return None
    years = sorted({r["fy"] for r in rows if r["fy"] and r["value"] is not None})
    return {"week": last["week"], "value": last["value"], "mean": last["mean"], "sd": last["sd"], "z": last["z"],
            "weeks_in_window": min(WINDOW, sum(1 for r in rows if r["value"] is not None) - 1), "fiscal_years": len(years), "coarse": len(years) < 4}


def for_stock(db: Session, stock_id: str) -> dict:
    from app.reporting.research_more import annual_per_share
    annual = annual_per_share(db, stock_id)
    closes = weekly_closes(db, stock_id)
    out: dict = {"symbol": stock_id, "window_weeks": WINDOW, "min_prior_weeks": MIN_PRIOR, "lag_days": LAG_DAYS}
    for name, which in (("pe", 1), ("pb", 2)):
        rows = bands(multiples(closes, annual, which))
        out[name] = {"summary": summary(rows), "series": [{k: (round(v, 3) if isinstance(v, float) else v) for k, v in r.items()} for r in rows[-SHOW_WEEKS:]]}
    return out
