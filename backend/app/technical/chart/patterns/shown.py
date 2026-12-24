"""Candlestick and chart patterns on the completed candles of the shown window, for the chart and its summary."""
from __future__ import annotations

import math
from datetime import datetime

import numpy as np
from sqlalchemy.orm import Session

from app.technical.bollinger.sessions import IST
from app.technical.chart import candles as ch

from . import NOTE
from . import candles as cp
from . import charts as chp


def shown(db: Session, stock, tf: str, limit: int, to: int | None, since: int | None, want: set[str], adj: bool = False) -> dict:
    """`to` (replay): nothing at or after it is read. `want` holds "candles", "charts" or both."""
    full = ch.series(db, stock.id, tf, datetime.now(IST), adj=adj)
    if to is not None:            # replay: later candles are never read (Ichimoku's lagging line, confirmations)
        full = [c for c in full if ch.epoch(c.start) < to]
    inside, _ = ch.window(full, limit, to, since)
    done = [c for c in full if c.complete]
    if not inside or not done:
        return {"tf": tf, "candlestick": [], "chart": [], "note": NOTE}
    first_t, last_t = ch.epoch(inside[0].start), ch.epoch(inside[-1].start)
    ts = [ch.epoch(c.start) for c in done]
    arr = lambda f: np.array([getattr(c, f) for c in done], dtype=float)
    o, h, l, c = arr("open"), arr("high"), arr("low"), arr("close")
    v = np.array([math.nan if x.volume is None else x.volume for x in done], dtype=float)
    intraday = ch.is_intraday(tf)
    approx = np.array([intraday and (x.source != "NSE" or bool(x.partial)) for x in done])
    out = {"tf": tf, "candlestick": [], "chart": [], "note": NOTE}
    if "candles" in want:
        start = next((i for i, t in enumerate(ts) if t >= first_t), len(ts))
        for p in cp.detect(o, h, l, c, v, approx, start=start):
            if ts[p["first"]] >= first_t and ts[p["last"]] <= last_t:     # wholly inside the shown window
                out["candlestick"].append({**p, "t": ts[p["last"]], "t0": ts[p["first"]]})
    if "charts" in want:
        cfgs = None
        if tf in ("1D", "1W"):
            from app.technical.trendlines import settings as tl_settings
            cfgs, _ = tl_settings.configs(tl_settings.load(db))
        dates = [c_.start.isoformat() for c_ in done]
        for p in chp.detect(dates, o, h, l, c, v, tf, cfgs):
            if p.get("id") == "error":
                out.setdefault("errors", []).append(p["notes"][0])
                continue
            pts = [[ts[int(i)], round(float(pr), 4)] for i, pr in p["points"]]
            lines = [[[ts[int(i)], round(float(pr), 4)] for i, pr in ln] for ln in p["lines"]]
            levels = [{**lv, "price": round(float(lv["price"]), 4), "from": ts[int(lv["from"])]} for lv in p["levels"]]
            reach = max([q[0] for q in pts] + [q[0] for ln in lines for q in ln] or [0])
            if reach < first_t:
                continue
            lo_i = min([int(i) for i, _ in p["points"]] + [int(i) for ln in p["lines"] for i, _ in ln] or [len(done) - 1])
            if intraday and bool(approx[lo_i:].any()):
                p = {**p, "confidence": "lower", "notes": p["notes"] + ["Some candles are approximate (Yahoo or partial minute readings): highs and lows can be off."]}
            out["chart"].append({**p, "points": pts, "lines": lines, "levels": levels,
                                 "status_at": ts[p["status_at"]] if p.get("status_at") is not None else None})
    return out
