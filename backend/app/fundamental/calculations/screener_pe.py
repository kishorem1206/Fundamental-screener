"""Screener.in's own P/E: the single source for every P/E the app shows or scores (user, 23 Dec 2026: "PE, ROCE and
promoter holdings should be same as in Screener").

What Screener divides by is not the reported net profit. It is "Profit for PE": the last four quarters' profit after the
outside shareholders' part and before exceptional items. NSE's P/E, used until 23 Dec 2026, divides by the whole group's
profit, so a group with outside shareholders looked cheap: Godrej Industries 14.9x against Screener's 23.3x, Airtel 32.3x
against 37.1x, Indian Hotels 53.4x against 62.5x.

How a P/E is given for any day:
  * on the day Screener's page was read, the figure on that page;
  * on a later day, the page's market cap moved by the split-adjusted price ÷ the earnings Screener used. Those earnings are "Profit for PE" (TTM) where its
    breakdown is stored, otherwise the page's market cap ÷ the page's P/E. This is what Screener itself would show:
    its earnings change only with new results, and the results job re-reads the page the day after those are out.
A company for which Screener prints no P/E (a loss over the last four quarters) has none here either.
"""
from __future__ import annotations

from datetime import date

from sqlalchemy import text
from sqlalchemy.orm import Session

SOURCE_LABEL = "Screener.in (Stock P/E)"
_AGREE = 0.03  # the stored breakdown is used only when it agrees with the page's own P/E to 3%


def snapshots(db: Session, ids: list[str] | None = None) -> dict[str, dict]:
    """{stock_id: {"as_of", "market_cap" ₹ Cr, "price", "pe" as printed or None, "earnings" ₹ Cr or None}} from the newest
    read of each company's page. `ids` None means every company on file."""
    where = "and company_id = any(:ids)" if ids is not None else ""
    rows = db.execute(text(
        "select company_id, metric_key, period, value from (select company_id, metric_key, period, value, "
        "  row_number() over (partition by company_id, metric_key, period order by retrieved_at desc) as n, "
        "  max(period) filter (where metric_key = 'sr_market_cap') over (partition by company_id) as last "
        f"  from fa_metric_data_points where source = 'SCREENER' and metric_key in ('sr_market_cap', 'sr_pe_ratio', 'sr_current_price') {where}) q "
        "where n = 1 and period = last"), {"ids": ids} if ids is not None else {}).all()
    out: dict[str, dict] = {}
    for sid, key, period, value in rows:
        d = out.setdefault(sid, {"as_of": period, "market_cap": None, "price": None, "pe": None, "earnings": None})
        d[{"sr_market_cap": "market_cap", "sr_pe_ratio": "pe", "sr_current_price": "price"}[key]] = float(value)
    for d in out.values():
        if d["pe"] is not None and d["pe"] <= 0:
            d["pe"] = None
        if d["pe"] and d["market_cap"]:
            d["earnings"] = d["market_cap"] / d["pe"]
    exact = db.execute(text(
        "select distinct on (company_id) company_id, value from fa_metric_data_points where source = 'SCREENER' "
        f"and metric_key = 'pnl_sched_profit_for_pe' and period = 'TTM' {where} "
        "order by company_id, retrieved_at desc"), {"ids": ids} if ids is not None else {}).all()
    for sid, value in exact:
        d = out.get(sid)
        if d and d["earnings"] and value and abs(float(value) / d["earnings"] - 1) <= _AGREE:
            d["earnings"] = float(value)
    # Screener's market cap moved by the split-adjusted price since the page was read. Not NSE's price x our share count: that
    # count is refreshed weekly at best, and Granules' P/E came out 10% too low on shares it had since issued (23 Dec 2026).
    # Only for the companies asked for: the one reader of all of them (framework/valuation.py) moves its own caps the same way.
    dated = [(sid, d["as_of"]) for sid, d in out.items() if d["market_cap"]] if ids is not None else []
    if dated:
        for sid, then, now in db.execute(text(
                "select x.sid, "
                "(select close from price_bars_daily where stock_id = x.sid and bar_date <= cast(x.d as date) order by bar_date desc limit 1), "
                "(select close from price_bars_daily where stock_id = x.sid order by bar_date desc limit 1) "
                "from unnest(cast(:s as text[]), cast(:d as text[])) as x(sid, d)"), {"s": [a for a, _ in dated], "d": [b for _, b in dated]}):
            if then and now:
                out[sid]["market_cap_now"] = out[sid]["market_cap"] * float(now) / float(then)
    return out


def first_read(db: Session, ids: list[str]) -> dict[str, object]:
    """When Screener's page of each company was first read with a P/E: a report made before then printed another source's."""
    return dict(db.execute(text("select company_id, min(retrieved_at) from fa_metric_data_points where source = 'SCREENER' and metric_key = 'sr_pe_ratio' and company_id = any(:ids) group by company_id"), {"ids": ids}).all())


def current(db: Session, stock_id: str, market_cap_cr: float | None = None, snapshot: dict | None = None) -> dict:
    """{"pe", "as_of", "earnings", "reason"}; `pe` None with the reason when Screener has none."""
    snap = snapshot or snapshots(db, [stock_id]).get(stock_id)
    if not snap:
        return {"pe": None, "as_of": None, "earnings": None, "reason": "Screener's page for this company has not been read yet"}
    if not snap["pe"]:
        return {"pe": None, "as_of": snap["as_of"], "earnings": None, "reason": "Screener shows no P/E: a loss over the last four quarters"}
    pe, cap = snap["pe"], snap.get("market_cap_now") or market_cap_cr
    if snap["as_of"] != date.today().isoformat() and cap and snap["earnings"]:
        pe = round(cap / snap["earnings"], 2)
    return {"pe": pe, "as_of": snap["as_of"], "earnings": snap["earnings"], "reason": None}


def for_stock(db: Session, stock_id: str) -> dict:
    """`current` at the latest stored price."""
    return current(db, stock_id)


def apply_to_metrics(metrics: dict, sources: dict, db: Session, company_id: str) -> bool:
    """Sets `pe_ratio` (and the earnings yield, its inverse) from Screener. Returns False when Screener's page has never
    been read for the company: then, and only then, the figure already there stays, still labelled with its own source."""
    snap = snapshots(db, [company_id]).get(company_id)
    if snap is None:
        return False
    cap = metrics.get("market_cap")
    now = current(db, company_id, float(cap) / 1e7 if cap else None, snap)
    metrics["pe_ratio"], sources["pe_ratio"] = now["pe"], "SCREENER"
    metrics["pe_as_of"], metrics["pe_note"] = now["as_of"], now["reason"]
    metrics["earnings_yield"] = round(100 / now["pe"], 2) if now["pe"] else None
    sources["earnings_yield"] = "SCREENER"
    return True
