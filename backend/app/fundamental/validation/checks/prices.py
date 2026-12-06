"""Daily price bars (price_bars_daily): OHLC order, positive prices, non-negative volume, unique ordered dates,
and how old the latest bar is."""
from __future__ import annotations

from datetime import date

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.fundamental.validation.result import PASS, REJECT, REQUIRES_RETRIEVAL, CheckResult

BARS = 300
STALE_DAYS = 6          # a weekend plus a holiday stays fresh


def check_bars(company_id: str, bars: list[tuple], today: date | None = None) -> list[CheckResult]:
    """`bars`: (bar_date, open, high, low, close, volume), any order."""
    if not bars:
        return [CheckResult("prices_fresh", REQUIRES_RETRIEVAL, company_id, reason="no_bars")]
    dates = [b[0] for b in bars]
    bad: list[dict] = []
    for d, o, h, lo, c, v in bars:
        prices = [x for x in (o, h, lo, c) if x is not None]
        problems = []
        if len(prices) < 4:
            problems.append("missing price")
        elif min(prices) <= 0:
            problems.append("price not positive")
        elif not (lo <= min(o, c) and max(o, c) <= h):
            problems.append("OHLC out of order")
        if v is not None and v < 0:
            problems.append("negative volume")
        if problems:
            bad.append({"date": str(d), "problems": problems})
    duplicates = len(dates) - len(set(dates))
    status = REJECT if bad or duplicates else PASS
    out = [CheckResult("prices_ohlc", status, company_id, reason=None if status == PASS else "bad_bars",
                       details={"bars": len(bars), "bad": bad[:10], "bad_count": len(bad), "duplicate_dates": duplicates})]
    age = ((today or date.today()) - max(dates)).days
    out.append(CheckResult("prices_fresh", PASS if age <= STALE_DAYS else REQUIRES_RETRIEVAL, company_id, period=str(max(dates)),
                           reason=None if age <= STALE_DAYS else "stale", details={"age_days": age}))
    return out


def run(db: Session, company_id: str) -> list[CheckResult]:
    rows = db.execute(text("select bar_date, open, high, low, close, volume from price_bars_daily where stock_id = :s "
                           "order by bar_date desc limit :n"), {"s": company_id, "n": BARS}).all()
    bars = [(r[0], *(float(x) if x is not None else None for x in r[1:])) for r in rows]
    return check_bars(company_id, bars)

