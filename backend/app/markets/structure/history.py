"""How sector leadership has behaved. Each event is identified from readings up to its own date.
Only then does the code look forward, to measure what followed.

Limits, shown on the page: about three years is one market period, sectors move together so
events are not independent, and nothing here was used to choose a threshold."""
from __future__ import annotations

import numpy as np
import pandas as pd
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.markets.structure import rs

_WATCHED = [(rs.IMPROVING, rs.LEADING), (rs.LEADING, rs.WEAKENING), (rs.WEAKENING, rs.LAGGING), (rs.LAGGING, rs.IMPROVING), (rs.WEAKENING, rs.LEADING), (rs.IMPROVING, rs.LAGGING)]
_HOLD = 10
_MONTH, _QUARTER = 21, 63
_TOP = 3


def _forward(close: pd.Series, base: pd.Series, bars: int) -> pd.Series:
    return ((close.shift(-bars) / close) / (base.shift(-bars) / base) - 1) * 100


def _rounded(v) -> float | None:
    return None if v is None or v != v else round(float(v), 2)


def transitions(rows: pd.DataFrame, base: pd.Series) -> dict:
    """What happened after each move between quadrants, against any day in the same sectors."""
    events, stays, normal_m, normal_q = [], [], [], []
    for _, f in rows.groupby("index_name"):
        f = f.sort_values("bar_date").set_index("bar_date")
        q, close = f["quadrant"], f["close"].astype(float)
        bench = base.reindex(close.index)
        ahead_m, ahead_q = _forward(close, bench, _MONTH), _forward(close, bench, _QUARTER)
        normal_m += ahead_m.dropna().tolist()
        normal_q += ahead_q.dropna().tolist()
        changed = (q != q.shift(1)).to_numpy()
        starts = np.nonzero(changed)[0]
        for a, b in zip(starts, list(starts[1:]) + [None]):
            if b is not None:
                stays.append({"quadrant": q.iloc[a], "bars": int(b - a)})
            if a == 0:
                continue
            still = bool((q.iloc[a:a + _HOLD + 1] == q.iloc[a]).all()) if a + _HOLD < len(q) else None
            events.append({"from": q.iloc[a - 1], "to": q.iloc[a], "held": still, "month": ahead_m.iloc[a], "quarter": ahead_q.iloc[a]})
    frame = pd.DataFrame(events)
    out = []
    for a, b in _WATCHED:
        e = frame[(frame["from"] == a) & (frame["to"] == b)]
        held = e["held"].dropna()
        out.append({"from": a, "to": b, "events": len(e), "held": _rounded(held.astype(float).mean() * 100) if len(held) else None, "mean_1m": _rounded(e["month"].mean()), "beat_1m": _rounded((e["month"].dropna() > 0).mean() * 100),
                    "mean_3m": _rounded(e["quarter"].mean()), "beat_3m": _rounded((e["quarter"].dropna() > 0).mean() * 100)})
    durations = pd.DataFrame(stays)
    lasted = [{"quadrant": q, "median_bars": _rounded(g["bars"].median()), "reversed_in_5": _rounded((g["bars"] <= 5).mean() * 100), "spells": len(g)} for q, g in durations.groupby("quadrant")]
    return {"transitions": out, "lasted": lasted, "normal": {"mean_1m": _rounded(np.mean(normal_m)), "beat_1m": _rounded(np.mean(np.array(normal_m) > 0) * 100), "mean_3m": _rounded(np.mean(normal_q)), "beat_3m": _rounded(np.mean(np.array(normal_q) > 0) * 100)}}


def regime_streaks(db: Session) -> dict:
    rows = pd.read_sql(text("select bar_date, condition from market_regime_daily order by bar_date"), db.bind)
    prices = pd.read_sql(text("select bar_date, close from index_bars_daily where index_name = 'Nifty 500' order by bar_date"), db.bind).set_index("bar_date")["close"].astype(float)
    if rows.empty:
        return {"days": [], "by_condition": [], "changes": []}
    ahead = (prices.shift(-_QUARTER) / prices - 1) * 100
    rows["ahead"] = rows["bar_date"].map(ahead)
    changed = rows[rows["condition"] != rows["condition"].shift(1)]
    by = [{"condition": c, "days": len(g), "mean_3m": _rounded(g["ahead"].mean()), "rose_3m": _rounded((g["ahead"].dropna() > 0).mean() * 100) if g["ahead"].notna().any() else None} for c, g in rows.groupby("condition")]
    return {"by_condition": by, "changes": [{"date": r.bar_date.isoformat(), "condition": r.condition} for r in changed.itertuples()][-30:][::-1], "days": [{"date": r.bar_date.isoformat(), "condition": r.condition} for r in rows.itertuples()]}


def rankings(rows: pd.DataFrame, labels: dict) -> list[dict]:
    """The top sectors at each month end."""
    last = rows.assign(month=pd.to_datetime(rows["bar_date"]).dt.to_period("M"))
    days = last.groupby("month")["bar_date"].max()
    out = []
    for day in days.tolist()[-36:]:
        f = last[last["bar_date"] == day].sort_values("rs_ratio", ascending=False)
        out.append({"date": day.isoformat(), "top": [labels.get(n, n) for n in f["index_name"].head(_TOP)], "bottom": [labels.get(n, n) for n in f["index_name"].tail(_TOP)]})
    return out[::-1]


def summary(db: Session, benchmark: str) -> dict:
    rows = pd.read_sql(text("""select r.index_name, r.bar_date, r.quadrant, r.close, r.rs_ratio from market_index_daily r join market_universe u on u.index_name = r.index_name
                               where r.benchmark = :b and r.timeframe = '1D' and u.group_name in ('SECTOR', 'THEME') and u.enabled order by r.bar_date"""), db.bind, params={"b": benchmark})
    if rows.empty:
        return {"from": None}
    base = pd.read_sql(text("select bar_date, close from index_bars_daily where index_name = :b order by bar_date"), db.bind, params={"b": benchmark}).set_index("bar_date")["close"].astype(float)
    labels = dict(db.execute(text("select index_name, label from market_universe")).all())
    return {"from": rows["bar_date"].min().isoformat(), "to": rows["bar_date"].max().isoformat(), "sectors": int(rows["index_name"].nunique()), **transitions(rows, base), "rankings": rankings(rows, labels), "regimes": regime_streaks(db)}
