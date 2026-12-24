"""One completed session's table for the Daily Market Intelligence page: every NSE share that traded,
with the measures the page ranks and filters by. Computed once per session and kept in Redis; the
page sorts and filters in the browser.

Sources:
  NSE's full bhavcopy (app/markets/daily/bhavcopy.py)  close, NSE's previous close, open/high/low, volume,
      turnover, trades, delivery quantity and %. Official, completed sessions only.
  stocks             company name, sector, basic industry, market cap
  index_constituents Nifty 50 / 100 / 200 / 500 membership today
  stage_watchlist    the app's watchlist
  index_bars_daily   Nifty 50 and Nifty 500 closes (official NSE index file; a live row is provisional)
  market_breadth_daily  % above the 20/50/200-day averages and 52-week highs/lows, as Market Structure
      computes them (simple averages, adjusted prices); not recomputed here
  nse_corporate_actions  split and bonus factors, so volumes and prices before an ex-date compare
      like for like

Formulas (all on completed sessions, the session itself excluded from its own averages):
  change %          close / NSE previous close − 1
  avg volume 20/50  mean adjusted volume of the 20 / 50 sessions before; needs 15 / 40 of them
  RVOL              volume / avg volume 20
  turnover ₹ cr     NSE turnover (₹ lakh) / 100
  delivery change   delivery % − the previous session's delivery %, in percentage points
  RSI 14            Wilder's RSI on adjusted closes (needs 30 sessions)
  5 / 20-day return adjusted close / adjusted close 5 / 20 sessions earlier − 1
  RS vs Nifty 500   20-day return − Nifty 500's 20-day return; positive means it did better
  CLV               ((close − low) − (high − close)) / (high − low): +1 closed at the high, −1 at the low;
                    blank when high = low (no range to place the close in)
  volume trend      mean volume of the last 5 sessions (this one included) / avg volume 20
  20-day high       highest adjusted high of the 20 sessions before; "near" is the close's distance below it
  10-day range      (highest high − lowest low of the last 10 sessions) / close
  above 20 / 50     close above its simple 20 / 50-session average (for the sector table)
  52-week high/low  Market Structure's rule: the adjusted high (low) beats the highest (lowest) of the 251
                    sessions before, with at least 200 of them traded
  stored-history high  highest adjusted high in the app's price store (from Sep 2023): not an all-time high
  accumulation      see app/markets/daily/accumulation.py (OBV, A/D, delivery trend, the early-accumulation score)
  weekly / monthly  the last 5 / 21 sessions as one bar: change against the close before it, RVOL against the
                    mean of the 4 / 3 blocks before, CLV on the block's high, low and close
"""
from __future__ import annotations

from datetime import date, datetime, timezone

import numpy as np
import pandas as pd
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.markets.daily import accumulation
from app.infrastructure.redis.client import cache_get, cache_get_json, cache_set, cache_set_json
from app.prices import breaks

HISTORY = 260                     # sessions loaded: a year, for the 52-week measures of later phases
SERIES_ORDER = ("EQ", "BE", "BZ", "SM", "ST", "SZ")
UNIVERSES = ("nifty-50", "nifty-100", "nifty-200", "nifty-500")
_TTL = 12 * 3600


def _gen() -> str:
    return cache_get("daily:session:gen") or "0"


def forget() -> None:
    """New sessions stored: the next request recomputes."""
    cache_set("daily:session:gen", str(int(_gen()) + 1), 30 * 86400)


def sessions(db: Session) -> list[date]:
    return [d for (d,) in db.execute(text("select distinct bar_date from nse_bhavcopy_daily order by bar_date"))]


def _rsi(closes: pd.DataFrame, period: int = 14) -> pd.Series:
    delta = closes.diff()
    gain, loss = delta.clip(lower=0), -delta.clip(upper=0)
    avg_gain = gain.ewm(alpha=1 / period, adjust=False, min_periods=period).mean()
    avg_loss = loss.ewm(alpha=1 / period, adjust=False, min_periods=period).mean()
    rs = avg_gain / avg_loss.replace(0, np.nan)
    rsi = 100 - 100 / (1 + rs)
    rsi = rsi.where(avg_loss != 0, 100.0)
    enough = closes.notna().sum() >= 30
    return rsi.iloc[-1].where(enough)


def _factors(db: Session, dates: list[date]) -> pd.DataFrame:
    """Per day and symbol, the product of split/bonus factors whose ex-date falls after that day (up to
    the last day): multiply a past price by it, divide a past volume by it."""
    rows = db.execute(text("""
        select s.symbol, a.ex_date, a.adjustment_factor from nse_corporate_actions a join stocks s on s.id = a.stock_id
        where a.action_type in ('SPLIT', 'BONUS') and a.adjustment_factor <> 1 and a.ex_date > :a and a.ex_date <= :b"""),
        {"a": dates[0], "b": dates[-1]}).all()
    idx = pd.Index(dates)
    out = {}
    for symbol, ex, factor in rows:
        col = out.setdefault(symbol, pd.Series(1.0, index=idx))
        col[idx < ex] *= float(factor)
    return pd.DataFrame(out, index=idx)


def build(db: Session, day: date | None = None, live: dict | None = None) -> dict:
    """`live` (app/prices/live.py LiveFeed.live_session): today's provisional rows from NSE's minute feed, appended
    after the stored sessions so every measure (RVOL, RSI, returns, 20-day high, sectors) is computed the same way."""
    all_days = sessions(db)
    if not all_days:
        return {"session": None, "rows": [], "reason": "No NSE bhavcopy stored yet: run python -m app.markets.daily.runner"}
    if live:
        day = live["day"]
        days = [d for d in all_days if d < day][-(HISTORY - 1):] + [day]
    else:
        day = max(d for d in all_days if d <= day) if day and any(d <= day for d in all_days) else all_days[-1]
        days = [d for d in all_days if d <= day][-HISTORY:]
    raw = pd.read_sql(text("""select bar_date, symbol, series, stock_id, prev_close, open, high, low, close, volume, turnover_lacs, trades,
                                     deliv_qty, deliv_pct from nse_bhavcopy_daily where bar_date >= :a and bar_date <= :b"""),
                      db.bind, params={"a": days[0], "b": days[-2] if live else day})
    if live:
        ids = dict(db.execute(text("select distinct on (symbol) symbol, stock_id from nse_bhavcopy_daily where stock_id is not null "
                                   "and bar_date >= :a order by symbol, bar_date desc"), {"a": days[-2] if len(days) > 1 else day}).all())
        today_rows = pd.DataFrame(live["rows"])
        today_rows["stock_id"] = today_rows["symbol"].map(ids)
        raw = pd.concat([raw, today_rows], ignore_index=True)
    raw["rank"] = raw["series"].map({s: i for i, s in enumerate(SERIES_ORDER)})
    raw = raw.sort_values("rank").drop_duplicates(["bar_date", "symbol"]).drop(columns="rank")
    for c in ("prev_close", "open", "high", "low", "close", "volume", "turnover_lacs", "trades", "deliv_qty", "deliv_pct"):
        raw[c] = pd.to_numeric(raw[c], errors="coerce")
    raw["bar_date"] = pd.to_datetime(raw["bar_date"]).dt.date

    pivot = lambda col: raw.pivot(index="bar_date", columns="symbol", values=col).reindex(days)  # noqa: E731
    close, volume, turnover, deliv_pct = pivot("close"), pivot("volume"), pivot("turnover_lacs"), pivot("deliv_pct")
    factors = _factors(db, days).reindex(columns=close.columns).fillna(1.0)
    symbols = dict(zip(raw["stock_id"], raw["symbol"]))
    for sid, b in breaks.latest(db).items():                     # days before an unexplained price break are not used
        if symbols.get(sid) in factors.columns and days[0] < b.day <= day:
            factors.loc[factors.index < b.day, symbols[sid]] = np.nan
    adj_close, adj_volume = close * factors, volume / factors
    adj_high, adj_low = pivot("high") * factors, pivot("low") * factors
    ext = _extended(adj_close, adj_high, adj_low, adj_volume)
    acc = accumulation.compute(adj_close, adj_high, adj_low, adj_volume, deliv_pct, pivot("deliv_qty") / factors).to_dict("index")
    hist_high = _stored_high(db, day)

    today = raw[raw["bar_date"] == day].set_index("symbol")
    prior = days[:-1]
    vol_before = adj_volume.loc[prior]
    avg20 = vol_before.tail(20).mean().where(vol_before.tail(20).notna().sum() >= 15)
    avg50 = vol_before.tail(50).mean().where(vol_before.tail(50).notna().sum() >= 40)
    turn20 = turnover.loc[prior].tail(20).mean() / 100
    deliv20 = deliv_pct.loc[prior].tail(20).mean()
    prev_day = prior[-1] if prior else None
    rsi = _rsi(adj_close)
    ret = lambda n: (adj_close.iloc[-1] / adj_close.iloc[-1 - n] - 1) * 100 if len(days) > n else pd.Series(dtype=float)  # noqa: E731
    ret5, ret20 = ret(5), ret(20)

    idx = _index_moves(db, days)
    n500_20 = idx.get("Nifty 500", {}).get("ret20")

    members = {}
    for u in UNIVERSES:
        for (sid,) in db.execute(text("select stock_id from index_constituents where index_id = :u and effective_to is null"), {"u": u}):
            members.setdefault(sid, []).append(u)
    watched = {sid for (sid,) in db.execute(text("select stock_id from stage_watchlist"))}
    etfs = {sym: name for sym, name in db.execute(text("select symbol, coalesce(nullif(underlying, ''), name) from nse_etfs"))}
    info = {r.id: r for r in db.execute(text("select id, company_name, sector, basic_industry, market_cap, market_cap_category from stocks"))}

    def num(v, digits=2):
        return None if v is None or (isinstance(v, float) and not np.isfinite(v)) or pd.isna(v) else round(float(v), digits)

    broke = {s for s, b in breaks.latest(db).items() if b.day == day}
    rows = []
    for symbol, t in today.iterrows():
        sid = t["stock_id"] if isinstance(t["stock_id"], str) else None
        s = info.get(sid)
        prev_close = None if sid in broke else t["prev_close"]          # not comparable today
        a20 = avg20.get(symbol)
        vol = t["volume"]
        prev_deliv = deliv_pct.at[prev_day, symbol] if prev_day is not None and symbol in deliv_pct.columns else None
        prev_vol = adj_volume.at[prev_day, symbol] if prev_day is not None and symbol in adj_volume.columns else None
        r20 = ret20.get(symbol) if len(ret20) else None
        rows.append({
            "symbol": symbol, "series": t["series"], "stock_id": sid, "name": s.company_name if s else (f"ETF · {etfs[symbol]}" if symbol in etfs else symbol),
            "etf": symbol in etfs,
            "sector": s.sector if s else None, "industry": s.basic_industry if s else None,
            "mcap_cr": num(s.market_cap, 0) if s and s.market_cap is not None else None, "mcap_class": s.market_cap_category if s else None,
            "universes": members.get(sid, []), "watch": sid in watched,
            "open": num(t["open"]), "high": num(t["high"]), "low": num(t["low"]), "close": num(t["close"]), "prev_close": num(prev_close),
            "change_pct": num((t["close"] / prev_close - 1) * 100) if prev_close else None,
            "volume": int(vol) if pd.notna(vol) else None, "avg_vol20": num(a20, 0), "avg_vol50": num(avg50.get(symbol), 0),
            "rvol": num(vol / a20) if pd.notna(vol) and a20 and pd.notna(a20) and a20 > 0 else None,
            "volume_change_pct": num((vol / prev_vol - 1) * 100) if pd.notna(vol) and prev_vol and pd.notna(prev_vol) and prev_vol > 0 else None,
            "turnover_cr": num(t["turnover_lacs"] / 100) if pd.notna(t["turnover_lacs"]) else None, "avg_turnover20_cr": num(turn20.get(symbol)),
            "trades": int(t["trades"]) if pd.notna(t["trades"]) else None,
            "deliv_qty": int(t["deliv_qty"]) if pd.notna(t["deliv_qty"]) else None, "deliv_pct": num(t["deliv_pct"]),
            "deliv_pct_prev": num(prev_deliv), "deliv_change_pp": num(t["deliv_pct"] - prev_deliv) if pd.notna(t["deliv_pct"]) and prev_deliv is not None and pd.notna(prev_deliv) else None,
            "deliv_avg20": num(deliv20.get(symbol)),
            "rsi": num(rsi.get(symbol), 1), "ret5": num(ret5.get(symbol)) if len(ret5) else None, "ret20": num(r20),
            "rs20": num(r20 - n500_20) if r20 is not None and pd.notna(r20) and n500_20 is not None else None,
            **{k: (None if v is None or (isinstance(v, float) and not np.isfinite(v)) else (bool(v) if isinstance(v, (bool, np.bool_)) else round(float(v), 3 if k.endswith("clv") else 2)))
               for k, v in ext.get(symbol, {}).items()},
            **_vs_history(hist_high.get(sid), t["high"], t["close"]),
            **_accumulation(acc.get(symbol), etf=symbol in etfs),
        })
    out = {"session": day.isoformat(), "previous_session": prev_day.isoformat() if prev_day else None, "sessions_stored": len(all_days),
           "first_session": all_days[0].isoformat(), "indices": idx, "breadth": _breadth(db, day), "sector_indices": _sector_indices(db, days), "rows": rows,
           "computed_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
           "source": "NSE full bhavcopy (official, completed session); breadth averages from Market Structure"}
    if live:
        out.update(provisional=True, live_as_of=live.get("as_of"), market_open=bool(live.get("open")),
                   source="NSE's live minute feed (provisional: last price, volume and value so far; open/high/low from NSE's MCP every "
                          "5 minutes; delivery comes with NSE's evening file); history from NSE's bhavcopy")
    return out


def _clv(c, h, lo):
    rng = h - lo
    return ((c - lo) - (h - c)) / rng.where(rng > 0)


def _block(close: pd.DataFrame, high: pd.DataFrame, low: pd.DataFrame, volume: pd.DataFrame, n: int, prior_blocks: int) -> dict[str, pd.Series]:
    """The last n sessions as one bar: change, RVOL against the prior blocks, CLV."""
    if len(close) < n * (prior_blocks + 1) + 1:
        return {}
    last = slice(-n, None)
    h, lo, c = high.iloc[last].max(), low.iloc[last].min(), close.iloc[-1]
    before = close.iloc[-n - 1]
    vol = volume.iloc[last].sum(min_count=max(1, n - 1))
    blocks = [volume.iloc[-n * (k + 2): -n * (k + 1)].sum(min_count=max(1, n - 1)) for k in range(prior_blocks)]
    avg = pd.concat(blocks, axis=1).mean(axis=1)
    return {"change": (c / before - 1) * 100, "rvol": vol / avg.where(avg > 0), "clv": _clv(c, h, lo)}


def _extended(close: pd.DataFrame, high: pd.DataFrame, low: pd.DataFrame, volume: pd.DataFrame) -> dict[str, dict]:
    """Phase 2 measures per symbol on the adjusted series: closing strength, volume trend, nearness to the
    20-day high, 10-day range, 52-week highs and lows, and weekly / monthly blocks."""
    c, h, lo = close.iloc[-1], high.iloc[-1], low.iloc[-1]
    prior_v = volume.iloc[:-1].tail(20)
    avg20 = prior_v.mean().where(prior_v.notna().sum() >= 15)
    out = {
        "clv": _clv(c, h, lo),
        "vol_trend": volume.tail(5).mean() / avg20.where(avg20 > 0),
        "high20": high.iloc[:-1].tail(20).max(),
    }
    out["from_high20_pct"] = (c / out["high20"] - 1) * 100
    out["breakout20"] = c > out["high20"]
    for n, need in ((20, 18), (50, 45)):   # simple averages, as Market Structure's breadth uses
        avg = close.tail(n).mean().where(close.tail(n).notna().sum() >= need)
        out[f"above{n}"] = (c > avg).where(avg.notna())
    ten_h, ten_l = high.tail(10).max(), low.tail(10).min()
    out["range10_pct"] = (ten_h - ten_l) / c * 100
    year_h, year_l = high.iloc[:-1].tail(251), low.iloc[:-1].tail(251)
    full = year_h.notna().sum() >= 200
    out["high52"] = pd.concat([year_h.max(), h], axis=1).max(axis=1).where(full)
    out["low52"] = pd.concat([year_l.min(), lo], axis=1).min(axis=1).where(full)
    out["new_high52"] = (h > year_h.max()) & full
    out["new_low52"] = (lo < year_l.min()) & full
    out["from_high52_pct"] = (c / out["high52"] - 1) * 100
    out["from_low52_pct"] = (c / out["low52"] - 1) * 100
    lows = low.tail(252).to_numpy(dtype=float)
    traded = ~np.isnan(lows).all(axis=0)
    where = np.full(lows.shape[1], np.nan)
    where[traded] = np.nanargmin(lows[:, traded], axis=0)
    out["low52_sessions_ago"] = pd.Series(len(lows) - 1 - where, index=low.columns).where(full)
    for name, n, k in (("wk", 5, 4), ("mo", 21, 3)):
        for field, series in _block(close, high, low, volume, n, k).items():
            out[f"{name}_{field}"] = series
    frame = pd.DataFrame(out)
    return {sym: row.to_dict() for sym, row in frame.iterrows()}


def _accumulation(m: dict | None, etf: bool = False) -> dict:
    if not m:
        return {}
    if etf:   # an ETF's volume is market makers and fund flows: no accumulation reading
        m = {**m, "acc_score": float("nan")}
    out = {}
    for k, v in m.items():
        if isinstance(v, (bool, np.bool_)):
            out[k] = bool(v)
        elif v is None or not np.isfinite(v):
            out[k] = None
        else:
            out[k] = round(float(v), 1 if k.startswith("acc_") else 2)
    out["acc_reasons"] = accumulation.reasons(out) if out.get("acc_score") is not None else None
    return out


def _stored_high(db: Session, day: date) -> dict[str, tuple[float, date]]:
    """Highest high per stock in the app's price store before `day` (completed bars only)."""
    # Yahoo's high is adjusted for splits and bonuses but not dividends, like the bhavcopy close it is compared with
    rows = db.execute(text("""select stock_id, max(high), min(bar_date) from price_bars_daily
                              where bar_date < :d and source not like 'live%' group by stock_id"""), {"d": day}).all()
    out = {sid: (float(h), since) for sid, h, since in rows if h is not None}
    first = {s: d for s, d in breaks.starts(db).items() if d < day}      # a high from before an unexplained price break is on another basis
    for sid, h in db.execute(text("""select p.stock_id, max(p.high) from price_bars_daily p join unnest(cast(:ids as text[]), cast(:days as date[])) as b(id, since)
                                     on p.stock_id = b.id and p.bar_date >= b.since where p.bar_date < :d and p.source not like 'live%' group by p.stock_id"""),
                             {"ids": list(first), "days": list(first.values()), "d": day}).all() if first else []:
        out[sid] = (float(h), first[sid])
    return out


def _vs_history(stored: tuple[float, date] | None, high, close) -> dict:
    if not stored or pd.isna(close):
        return {"hist_high": None, "from_hist_high_pct": None, "hist_since": None, "new_hist_high": None}
    top = max(stored[0], float(high)) if pd.notna(high) else stored[0]
    return {"hist_high": round(top, 2), "from_hist_high_pct": round((float(close) / top - 1) * 100, 2), "hist_since": stored[1].isoformat(),
            "new_hist_high": bool(pd.notna(high) and float(high) > stored[0])}


def _index_moves(db: Session, days: list[date]) -> dict:
    """Nifty 50 and 500 on the session, the session before, and 20 sessions before, by exact date, so a
    day missing from the index store shows as unavailable rather than stretching the window."""
    want = {"now": days[-1], "prev": days[-2] if len(days) > 1 else None, "back20": days[-21] if len(days) > 20 else None}
    out = {}
    for name in ("Nifty 50", "Nifty 500"):
        got = {d: (float(c), str(src)) for d, c, src in db.execute(text(
            "select bar_date, close, source_url from index_bars_daily where index_name = :n and bar_date = any(:d)"),
            {"n": name, "d": [d for d in want.values() if d]})}
        now, prev, back = (got.get(want[k]) if want[k] else None for k in ("now", "prev", "back20"))
        if now is None:
            out[name] = {"available": False, "note": f"NSE's index close for {days[-1]} is not stored yet"}
            continue
        out[name] = {"available": True, "close": now[0], "change_pct": round((now[0] / prev[0] - 1) * 100, 2) if prev else None,
                     "ret20": round((now[0] / back[0] - 1) * 100, 2) if back else None, "provisional": not now[1].startswith("http")}
    return out


def _sector_indices(db: Session, days: list[date]) -> dict:
    """Each NSE sector's official index (benchmarks.NSE_SECTOR_INDEX) on the session: change, 5- and 20-session return
    and RS against Nifty 500 (20-session return minus Nifty 500's), by exact session date. During market hours the
    session's row is the live job's provisional one."""
    from app.prices.benchmarks import BROAD_MARKET, NSE_SECTOR_INDEX

    want = {"now": days[-1], "prev": days[-2] if len(days) > 1 else None, "b5": days[-6] if len(days) > 5 else None,
            "b20": days[-21] if len(days) > 20 else None}
    names = sorted({n for n, _ in NSE_SECTOR_INDEX.values()} | {BROAD_MARKET})
    got: dict[str, dict[date, tuple[float, str]]] = {}
    for name, d, close, src in db.execute(text(
            "select index_name, bar_date, close, source_url from index_bars_daily where index_name = any(:n) and bar_date = any(:d)"),
            {"n": names, "d": [d for d in want.values() if d]}).all():
        got.setdefault(name, {})[d] = (float(close), str(src))

    def moves(name: str) -> dict | None:
        g = got.get(name, {})
        now = g.get(want["now"])
        if now is None:
            return None
        ret = lambda k: round((now[0] / g[want[k]][0] - 1) * 100, 2) if want[k] and want[k] in g else None  # noqa: E731
        return {"close": now[0], "change_pct": ret("prev"), "ret5": ret("b5"), "ret20": ret("b20"), "provisional": not now[1].startswith("http")}

    broad = moves(BROAD_MARKET) or {}
    out = {}
    for sector, (name, kind) in NSE_SECTOR_INDEX.items():
        m = moves(name)
        out[sector] = {"index": name, "kind": kind, **(m or {"close": None, "change_pct": None, "ret5": None, "ret20": None, "provisional": None}),
                       "available": m is not None}
        if m and m.get("ret20") is not None and broad.get("ret20") is not None:
            out[sector]["rs20"] = round(m["ret20"] - broad["ret20"], 2)
    return out


def _breadth(db: Session, day: date) -> dict:
    rows = db.execute(text("select universe, stocks, advances, declines, unchanged, above_20, above_50, above_200, new_highs, new_lows "
                           "from market_breadth_daily where bar_date = :d and universe = any(:u)"), {"d": day, "u": ["all", *UNIVERSES]}).all()
    return {r[0]: {"stocks": r[1], "advances": r[2], "declines": r[3], "unchanged": r[4], "above_20": _f(r[5]), "above_50": _f(r[6]),
                   "above_200": _f(r[7]), "new_highs": r[8], "new_lows": r[9]} for r in rows}


def _f(v):
    return None if v is None else float(v)


def _live() -> dict | None:
    """Today's provisional session from the running app's NSE minute feed, when today is not stored yet."""
    try:
        from app.prices.live import feed
        return feed.live_session()
    except Exception:  # noqa: BLE001 — no live feed (a script, or the feed is off): stored sessions only
        return None


def get(db: Session, day: date | None = None) -> dict:
    """The newest session (live while NSE's file for today is not out yet), or a chosen stored one. The cache key
    carries the newest stored session, so a newly stored NSE file shows at once, whoever stored it."""
    newest = db.execute(text("select max(bar_date) from nse_bhavcopy_daily")).scalar()
    if day is None:
        live = _live()
        if live and newest and live["day"] > newest and live["rows"]:
            key = f"daily:live:v2:{live['day'].isoformat()}:{(live.get('as_of') or '')[:16]}"
            hit = cache_get_json(key)
            if hit:
                return hit
            out = build(db, None, live)
            if out.get("session"):
                cache_set_json(key, out, 180)
            return out
    key = f"daily:session:v2:{_gen()}:{newest}:{day.isoformat() if day else 'latest'}"
    hit = cache_get_json(key)
    if hit:
        return hit
    out = build(db, day)
    if out.get("session"):
        cache_set_json(key, out, _TTL)
    return out
