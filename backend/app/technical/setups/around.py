"""What some methods read beside a stock's own bars. Each method names what it needs (its NEEDS), so the others pay nothing.

  rs        the RS Rating at each close (rs.py)
  market    the Nifty 500 at each close. The app's index history begins in September 2023; before that the past-results test
            uses the average daily change of all stocks, joined on to it
  group     the share of the stock's industry above its 50-day average, %, for industries of MIN_GROUP stocks or more
  results   its quarters as Screener prints them: profit per share and sales against the same quarter a year before, each with
            the day the figures had to be public by (45 days after the quarter, 60 after the year's last one)

`live` gives today's, kept for the day; `past` gives every day the past-results test walks.
"""
from __future__ import annotations

from collections import defaultdict
from collections.abc import Callable
from datetime import date, timedelta

import numpy as np
import pandas as pd
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.fundamental.calculations.statement_type_resolution import choose_basis
from app.fundamental.framework.screener_series import ANNUAL_LAG_DAYS, QUARTER_LAG_DAYS
from app.prices.store import LIVE
from app.technical.setups import rs

INDEX = "Nifty 500"
MIN_GROUP = 5
KEPT = 12                      # sessions kept for today's readings: breakouts are looked for up to ten sessions back
_QUARTER = {"qtr_eps": "eps", "qtr_net_profit": "profit", "qtr_sales": "sales"}


def along(days: list[str], values, dates: list[str]) -> np.ndarray:
    return rs.along(days, values, dates)


# ── the market ───────────────────────────────────────────────────────────────────────────────────────────────────────
def index_closes(db: Session, since: date | str) -> tuple[list[str], list[float]]:
    rows = db.execute(text("select bar_date, close from index_bars_daily where index_name = :i and bar_date >= :d and source_url <> all(:live) order by bar_date"),
                      {"i": INDEX, "d": since, "live": list(LIVE)}).all()
    return [str(r.bar_date) for r in rows], [float(r.close) for r in rows]


def joined(days: list[str], closes: list[float], bars: dict[str, pd.DataFrame]) -> tuple[list[str], list[float]]:
    """The index, carried back before its first day by the average daily change of all stocks. Changes beyond 25% in a day
    are bad prints and are not counted."""
    wide = pd.concat({s: g.set_index("bar_date")["close"] for s, g in bars.items()}, axis=1).sort_index()
    wide.index = [str(d) for d in wide.index]
    moves = wide.pct_change(fill_method=None)
    mean = moves.where(moves.abs() < 0.25).mean(axis=1)
    before = [d for d in wide.index if d <= days[0]] if days else list(wide.index)
    if len(before) < 2:
        return days, closes
    line = np.cumprod(1 + mean.loc[before].fillna(0).to_numpy())
    line = line / line[-1] * (closes[0] if days else 100.0)
    return before[:-1] + (days or before[-1:]), [*line[:-1], *(closes or line[-1:])]


AVERAGES = {"sma20": (20, "20-day average"), "ema21": (21, "21-day exponential average"), "sma50": (50, "50-day average"), "sma200": (200, "200-day average")}
RISING_OVER = 20


def market_now(db: Session, day: date, average: str) -> dict | None:
    """The Nifty 500 against the average a method asks the market to be above: shown beside its list, never a check on a stock."""
    from app.technical.opportunities.structure import ema, sma
    days, closes = index_closes(db, day - timedelta(days=450))
    n, name = AVERAGES[average]
    if len(closes) < n + RISING_OVER:
        return None
    a = (ema if average.startswith("ema") else sma)(np.array(closes), n)
    return {"index": INDEX, "as_of": days[-1], "close": round(closes[-1], 2), "average": round(float(a[-1]), 2), "name": name, "above": bool(closes[-1] > a[-1]), "rising": bool(a[-1] > a[-1 - RISING_OVER])}


# ── the industry ─────────────────────────────────────────────────────────────────────────────────────────────────────
def industries(db: Session) -> dict[str, str]:
    return dict(db.execute(text("select id, industry from stocks where is_active and id like 'NSE:%' and industry is not null")).all())


def group_shares(closes: dict[str, pd.DataFrame], industry: dict[str, str], last: int | None = None) -> tuple[list[str], dict[str, np.ndarray]]:
    """(sessions, {industry: share of its stocks above their 50-day average on each, %}). `closes` holds bar_date and adj_close."""
    ids = [s for s in closes if s in industry]
    if not ids:
        return [], {}
    wide = pd.concat({s: closes[s].set_index("bar_date")["adj_close"] for s in ids}, axis=1).sort_index()
    if last is not None:
        wide = wide.tail(last + 60)
    v = wide.ffill(limit=5)
    mean = v.rolling(50, min_periods=50).mean().to_numpy()
    v = v.to_numpy(float)
    known, above = np.isfinite(mean) & np.isfinite(v), v > mean
    first = 0 if last is None else max(0, len(wide) - last)
    out, names = {}, np.array([industry[s] for s in ids])
    for name in sorted(set(names)):
        at = names == name
        n = known[:, at].sum(axis=1)
        with np.errstate(invalid="ignore", divide="ignore"):
            out[name] = np.where(n >= MIN_GROUP, (above & known)[:, at].sum(axis=1) / n * 100, np.nan)[first:]
    return [str(d) for d in wide.index[first:]], out


# ── quarterly results ────────────────────────────────────────────────────────────────────────────────────────────────
def _public_by(period: str) -> str:
    return (date.fromisoformat(period) + timedelta(days=ANNUAL_LAG_DAYS if period[5:7] == "03" else QUARTER_LAG_DAYS)).isoformat()


def _against(now: float | None, then: float | None) -> float | None:
    return (now / then - 1) * 100 if now is not None and then is not None and then > 0 else None


def growth(table: dict[str, dict[str, float]]) -> list[dict]:
    """{quarter: {eps, profit, sales}} to the growth of each quarter that has the one a year before. A profit after a loss has
    no rate; `turned` says so."""
    out = []
    for q in sorted(table):
        then, now = table.get(f"{int(q[:4]) - 1}{q[4:]}"), table[q]
        if then is None:
            continue
        a, b = (now.get("eps"), then.get("eps")) if now.get("eps") is not None and then.get("eps") is not None else (now.get("profit"), then.get("profit"))
        if a is None or b is None:
            continue
        out.append({"quarter": q, "public": _public_by(q), "profit_growth": _against(a, b), "sales_growth": _against(now.get("sales"), then.get("sales")), "turned": bool(a > 0 >= b),
                    "profit": bool(a > 0 and (now.get("profit") is None or now["profit"] > 0))})
    return out


def results(db: Session, stock_id: str | None = None) -> dict[str, list[dict]]:
    """{stock_id: its quarters, oldest first}, one basis throughout as elsewhere in the app; the newest read of a figure wins."""
    rows = db.execute(text("select company_id, metric_key, period, statement_type, value from fa_metric_data_points where source = 'SCREENER' and metric_key = any(:k) and value is not null "
                           "and length(period) = 10" + (" and company_id = :s" if stock_id else "") + " order by retrieved_at"), {"k": list(_QUARTER), "s": stock_id}).all()
    tables: dict[str, dict[str, dict]] = defaultdict(lambda: {"CONSOLIDATED": {}, "STANDALONE": {}})
    for sid, key, period, basis, value in rows:
        if basis in tables[sid]:
            tables[sid][basis].setdefault(period, {})[_QUARTER[key]] = float(value)
    return {sid: growth(t[choose_basis({b: [p for p, r in q.items() if "sales" in r] for b, q in t.items()}, 8)]) for sid, t in tables.items()}


# ── put together ─────────────────────────────────────────────────────────────────────────────────────────────────────
Beside = Callable[[str], dict]


def _groups_today(db: Session, day: date, refresh: bool) -> dict:
    from app.infrastructure.redis.client import cache_get_json, cache_set_json
    key = f"setups:groups:v1:{day}"
    try:
        if not refresh and (hit := cache_get_json(key)):
            return hit
    except Exception:  # noqa: BLE001 — without the cache it is only slower
        pass
    days, got = group_shares(rs.closes(db, day - timedelta(days=130), day), industries(db), KEPT)
    out = {"days": days, "shares": {k: [None if v != v else round(float(v), 1) for v in a] for k, a in got.items()}}
    try:
        cache_set_json(key, out, 6 * 3600)
    except Exception:  # noqa: BLE001
        pass
    return out


def live(db: Session, day: date, needs: frozenset[str], stock_id: str | None = None, refresh: bool = False) -> Beside:
    """What a stock's bars are read with at the last closes. `stock_id`: only this one will be asked for."""
    have: dict[str, Callable[[str], object]] = {}
    if "rs" in needs:
        got = rs.recent(db, day, refresh=refresh)
        have["rs"] = lambda sid: (got["days"], got["ratings"].get(sid, []))
    if "market" in needs:
        line = index_closes(db, day - timedelta(days=450))
        have["market"] = lambda sid: line
    if "group" in needs:
        g, industry = _groups_today(db, day, refresh), industries(db)
        have["group"] = lambda sid: (g["days"], g["shares"].get(industry.get(sid), []))
    if "results" in needs:
        quarters = results(db, stock_id)
        have["results"] = lambda sid: [{**q, "public": min(q["public"], str(day))} for q in quarters.get(sid, [])]       # it is stored, so it is public
    return lambda sid: {k: f(sid) for k, f in have.items()}


def past(db: Session, since: str, until: date, bars: dict[str, pd.DataFrame], needs: frozenset[str]) -> Beside:
    """The same for every day from `since` on."""
    have: dict[str, Callable[[str], object]] = {}
    if needs & {"rs", "group"}:
        closes = rs.closes(db, date.fromisoformat(since), until)
    if "rs" in needs:
        days, rated = rs.ratings(closes)
        named = [str(d) for d in days]
        have["rs"] = lambda sid: (named, [None if v != v else v for v in rated.get(sid, [])])
    if "market" in needs:
        line = joined(*index_closes(db, since), bars)
        have["market"] = lambda sid: line
    if "group" in needs:
        industry = industries(db)
        on, shares = group_shares(closes, industry)
        have["group"] = lambda sid: (on, [None if v != v else float(v) for v in shares.get(industry.get(sid), [])])
    if "results" in needs:
        quarters = results(db)
        have["results"] = lambda sid: quarters.get(sid, [])
    return lambda sid: {k: f(sid) for k, f in have.items()}
