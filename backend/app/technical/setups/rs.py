"""The RS Rating (1 to 99) on any past day, by the same formula as the CANSLIM page (canslim/score.py, rs_ratings), so a
stock has one figure across the app: twice the 3-month change plus the 6-month and the 12-month one, ranked against every
stock with a full year of prices. Windows are calendar days, each from the last close within ten days (price_stats.py).
"""
from __future__ import annotations

import threading
from datetime import date, timedelta

import numpy as np
import pandas as pd
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.fundamental.framework.price_stats import WINDOWS
from app.prices import breaks

RECENT = 12                    # sessions kept for one stock's reading: breakouts are looked for up to ten sessions back
STALE_DAYS = 10
WINDOW_DAYS = 400              # a year, the days a close may be old, and the sessions kept
WEIGHTS = {"3M": 2, "6M": 1, "1Y": 1}
_one_at_a_time = threading.Lock()


def ratings(bars: dict[str, pd.DataFrame], last: int | None = None) -> tuple[list[date], dict[str, np.ndarray]]:
    """(sessions, {stock_id: rating on each, NaN when under a year of prices}), for the `last` sessions or all of them.
    `bars` holds bar_date and adj_close, from each stock's last price break on."""
    if not bars:
        return [], {}
    ids = list(bars)
    wide = pd.concat({s: bars[s].set_index("bar_date")["adj_close"] for s in ids}, axis=1).sort_index()
    days = np.array(wide.index, dtype="datetime64[D]")
    v = wide.to_numpy(float)
    seen = np.maximum.accumulate(np.where(np.isfinite(v), np.arange(len(v))[:, None], -1), axis=0)      # the last session with a close

    def close_on(d: np.datetime64) -> np.ndarray:
        r = int(np.searchsorted(days, d, "right")) - 1
        if r < 0:
            return np.full(len(ids), np.nan)
        at = seen[r]
        fresh = (at >= 0) & ((d - days[at]).astype(int) < STALE_DAYS)
        return np.where(fresh, v[at, np.arange(len(ids))], np.nan)

    first = 0 if last is None else max(0, len(days) - last)
    out = np.full((len(days) - first, len(ids)), np.nan)
    for row, d in enumerate(days[first:]):
        now, total = close_on(d), 0.0
        for name, w in WEIGHTS.items():
            then = close_on(d - np.timedelta64(WINDOWS[name], "D"))
            total = total + w * (now / np.where(then > 0, then, np.nan) - 1)
        known = np.isfinite(total)
        n = int(known.sum())
        if n > 1:
            out[row, known] = 1 + np.rint(98 * np.searchsorted(np.sort(total[known]), total[known], "left") / (n - 1))
    return [d.item() for d in days[first:]], {s: out[:, i] for i, s in enumerate(ids)}


def closes(db: Session, since: date, until: date) -> dict[str, pd.DataFrame]:
    """{stock_id: bar_date and adj_close}, each from its last price break on. Every stock counts in the ranking, as on the
    CANSLIM page, also one no longer listed, too small for a setup, or stored only as a live price on some days."""
    df = pd.read_sql(text("select stock_id, bar_date, adj_close from price_bars_daily where bar_date between :a and :b order by stock_id, bar_date"),
                     db.connection(), params={"a": since, "b": until}, coerce_float=True)
    return {sid: g for sid, g in breaks.clean_frame(db, df).groupby("stock_id")}


def recent(db: Session, day: date, refresh: bool = False) -> dict:
    """{"days": the last sessions, "ratings": {stock_id: [...]}}, kept for the day: one stock cannot be rated alone."""
    from app.infrastructure.redis.client import cache_get_json, cache_set_json

    key = f"setups:rs:v1:{day}"

    def kept():
        try:
            return None if refresh else cache_get_json(key)
        except Exception:  # noqa: BLE001 — without the cache it is only slower
            return None

    if hit := kept():
        return hit
    with _one_at_a_time:                                             # a page opens a dozen stocks at once
        if hit := kept():
            return hit
        days, got = ratings(closes(db, day - timedelta(days=WINDOW_DAYS), day), RECENT)
        out = {"days": [str(d) for d in days], "ratings": {s: [None if x != x else int(x) for x in a] for s, a in got.items() if np.isfinite(a).any()}}
        try:
            cache_set_json(key, out, 6 * 3600)
        except Exception:  # noqa: BLE001
            pass
        return out


def along(days: list[str], values, dates: list[str]) -> np.ndarray:
    """A stock's ratings (one for each of `days`) set against its own bars; NaN where there is none."""
    at = {d: v for d, v in zip(days, values) if v is not None}
    return np.array([at.get(d, np.nan) for d in dates], float)
