"""Factor context: three momentum factors as market-wide percentiles (R11, docs/analysis/trade-reference/IMPLEMENTATION_ROADMAP.md).

Shown beside the other readings and never fed into any score.

**Monthly closes.** The last NSE close of each calendar month, from the stored daily prices (adjusted for splits and
bonuses). The current month counts with its latest close. "Month −1" is the last completed month-end.

**The factors:**
  momentum_12_1   the return from month −12 to month −1. The latest month is skipped, the usual definition: the most
                  recent month tends to reverse.
  vol_adjusted    momentum_12_1 ÷ the annualised volatility of the same eleven monthly returns (std × √12). Return per
                  unit of risk; it ranks volatile names lower by design.
  residual        each stock's monthly returns over up to 36 months, regressed on the market (the equal-weight average
                  of every stock) and its industry (the equal-weight average of the other stocks in its NSE basic
                  industry, or its industry when fewer than 8). The residuals summed over months −12…−2, ÷ their
                  standard deviation: the part of the move that neither the market nor the industry explains. At least
                  24 months are needed.

  The market and industry averages are built from our own NSE prices. The Nifty index history only starts in Sep 2023,
  too short for a 36-month regression.

**Percentiles.** Each factor is ranked across every stock that has it, 0–100, where 100 is strongest.

**Computation.** Once a day on the first request (a few seconds for the whole market), under a lock, then cached in
Redis until the next day.
"""
from __future__ import annotations

import threading
from collections import defaultdict
from datetime import date

import numpy as np
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.prices import breaks

MONTHS = 40
MIN_INDUSTRY = 8
_LOCK = threading.Lock()


def monthly_closes(db: Session) -> dict[str, list[tuple[date, float]]]:
    rows = db.execute(text("""select distinct on (stock_id, date_trunc('month', bar_date)) stock_id, bar_date, close from price_bars_daily
                              where stock_id like 'NSE:%' and close is not null and bar_date >= current_date - make_interval(days => :d)
                              order by stock_id, date_trunc('month', bar_date), bar_date desc"""), {"d": MONTHS * 31}).all()
    out: dict[str, list[tuple[date, float]]] = defaultdict(list)
    first = breaks.starts(db)
    for sid, d, c in rows:
        if sid not in first or d >= first[sid]:
            out[sid].append((d, float(c)))
    return out


def momentum_12_1(closes: list[float]) -> float | None:
    """closes: month-end closes, oldest first, the last being the current month."""
    if len(closes) < 13 or closes[-13] <= 0:
        return None
    return closes[-2] / closes[-13] - 1


def vol_adjusted(closes: list[float]) -> float | None:
    m = momentum_12_1(closes)
    if m is None:
        return None
    seg = np.array(closes[-13:-1], dtype=float)
    r = seg[1:] / seg[:-1] - 1
    sd = float(np.std(r, ddof=1)) * np.sqrt(12)
    return m / sd if sd > 0 else None


def residual(stock: np.ndarray, market: np.ndarray, industry: np.ndarray | None) -> float | None:
    """Monthly returns aligned oldest first, the last being month −1. Regress on market (and industry), then sum the
    residuals of months −12…−2 (the last eleven before month −1… i.e. skipping month −1) ÷ the residuals' std."""
    ok = ~np.isnan(stock) & ~np.isnan(market) & (np.ones_like(stock, bool) if industry is None else ~np.isnan(industry))
    if ok.sum() < 24:
        return None
    y = stock[ok]
    cols = [np.ones(ok.sum()), market[ok]] + ([industry[ok]] if industry is not None else [])
    X = np.column_stack(cols)
    beta, *_ = np.linalg.lstsq(X, y, rcond=None)
    e = np.full(len(stock), np.nan)
    e[ok] = y - X @ beta
    sd = float(np.nanstd(e[ok], ddof=X.shape[1]))
    window = e[-12:-1]                         # months −12…−2: skip the latest completed month
    if sd <= 0 or np.isnan(window).sum() > 3:
        return None
    return float(np.nansum(window)) / sd


def percentiles(values: dict[str, float]) -> dict[str, int]:
    """Share of stocks at or below each value, 0–100."""
    ids = list(values)
    v = np.array([values[i] for i in ids])
    order = np.argsort(np.argsort(v, kind="mergesort"), kind="mergesort")
    n = len(v)
    return {i: int(round((order[k] + 1) / n * 100)) for k, i in enumerate(ids)} if n else {}


def compute(db: Session) -> dict:
    monthly = monthly_closes(db)
    groups = {sid: (bi, ind) for sid, bi, ind in db.execute(text("select id, basic_industry, industry from stocks where id like 'NSE:%'"))}
    # a common month grid (calendar months), month-end closes on it
    months = sorted({(d.year, d.month) for xs in monthly.values() for d, _ in xs})
    idx = {m: i for i, m in enumerate(months)}
    grid = {}
    for sid, xs in monthly.items():
        a = np.full(len(months), np.nan)
        for d, c in xs:
            a[idx[(d.year, d.month)]] = c
        grid[sid] = a
    with np.errstate(divide="ignore", invalid="ignore"):
        rets = {sid: a[1:] / a[:-1] - 1 for sid, a in grid.items()}
    stack = np.array(list(rets.values()))
    market = np.nanmean(stack, axis=0) if len(stack) else np.array([])
    members: dict[str, list[str]] = defaultdict(list)
    for sid in rets:
        bi, ind = groups.get(sid, (None, None))
        if bi:
            members[f"b:{bi}"].append(sid)
        if ind:
            members[f"i:{ind}"].append(sid)
    mom, vadj, res = {}, {}, {}
    for sid, a in grid.items():
        closes = [x for x in a.tolist() if not np.isnan(x)]
        if (m := momentum_12_1(closes)) is not None:
            mom[sid] = m
        if (v := vol_adjusted(closes)) is not None:
            vadj[sid] = v
        bi, ind = groups.get(sid, (None, None))
        peers = [p for p in members.get(f"b:{bi}", []) if p != sid]
        if len(peers) + 1 < MIN_INDUSTRY:
            peers = [p for p in members.get(f"i:{ind}", []) if p != sid]
        industry = np.nanmean(np.array([rets[p] for p in peers]), axis=0) if len(peers) >= MIN_INDUSTRY - 1 else None
        r = residual(rets[sid][:-1], market[:-1], industry[:-1] if industry is not None else None)   # through month −1
        if r is not None and np.isfinite(r):
            res[sid] = r
    out = {"as_of": max((xs[-1][0] for xs in monthly.values()), default=None), "stocks": len(grid),
           "momentum_12_1": {"n": len(mom), "pct": percentiles(mom), "value": {k: round(float(v), 4) for k, v in mom.items()}},
           "vol_adjusted": {"n": len(vadj), "pct": percentiles(vadj), "value": {k: round(float(v), 3) for k, v in vadj.items()}},
           "residual": {"n": len(res), "pct": percentiles(res), "value": {k: round(float(v), 3) for k, v in res.items()}}}
    out["as_of"] = out["as_of"].isoformat() if out["as_of"] else None
    return out


def universe(db: Session) -> dict:
    """Today's factor table, computed once a day and cached."""
    from app.infrastructure.redis.client import cache_get_json, cache_set_json
    key = f"factors:v1:{date.today().isoformat()}"
    hit = cache_get_json(key)
    if hit:
        return hit
    with _LOCK:
        hit = cache_get_json(key)
        if hit:
            return hit
        out = compute(db)
        cache_set_json(key, out, 26 * 3600)
        return out


def for_stock(db: Session, stock_id: str) -> dict:
    u = universe(db)
    row = {name: {"value": u[name]["value"].get(stock_id), "percentile": u[name]["pct"].get(stock_id), "n": u[name]["n"]}
           for name in ("momentum_12_1", "vol_adjusted", "residual")}
    return {"symbol": stock_id, "as_of": u["as_of"], **row}
