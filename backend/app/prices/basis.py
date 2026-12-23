"""Is the stored price history on the same share count as Screener's page? Not on the first day of a split or bonus: the page
is restated at once, the stored closes only by that night's job. Every multiple of an old price over a restated EPS is then
wrong by the ratio (Bosch on 23 Dec 2026, a 20-for-1: "historical P/E" of over 1,000 times)."""
from __future__ import annotations

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.prices.store import LIVE

REASON = "Not given today: a split or bonus has just taken effect and the stored prices are adjusted for it tonight"


def on_old_share_count(db: Session, stock_id: str) -> bool:
    """The price on Screener's page, read in the last three days, is more than 25% away from the last final close before it."""
    row = db.execute(text(
        "select m.value, m.period::date from fa_metric_data_points m where m.company_id = :s and m.metric_key = 'sr_current_price' "
        "and m.source = 'SCREENER' and m.period::date >= current_date - 3 order by m.period desc, m.retrieved_at desc limit 1"), {"s": stock_id}).first()
    if row is None or not row[0]:
        return False
    close = db.execute(text("select close from price_bars_daily where stock_id = :s and bar_date <= :d and source <> all(:live) order by bar_date desc limit 1"),
                       {"s": stock_id, "d": row[1], "live": list(LIVE)}).scalar()
    return bool(close) and abs(float(row[0]) / float(close) - 1) > 0.25
