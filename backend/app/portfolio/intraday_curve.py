"""A person's holdings through one trading day, every five minutes: the day's profit in rupees and per
cent, against the previous close or against the day's open, with Nifty 50 beside it.

Prices: Yahoo Finance five-minute bars for every listed holding and Nifty 50 (Yahoo keeps them for
several weeks), and Yahoo's daily close for the previous session. Quantities are the holdings as last
read from the broker; a past day uses today's quantities, so a stock bought or sold since then is
counted as if held all along. Mutual funds, cash, US shares and crypto have no NSE price through the
day and are left out.

  value(t)  = Σ quantity × last price at t (a stock that has not traded yet counts at its previous close)
  vs close  = value(t) − Σ quantity × previous close; per cent of that previous-close value
  vs open   = value(t) − value at 9:15 (the first prices of the day); per cent of the 9:15 value
Once the day is over, its 15:30 point uses NSE's official closing prices (the average of the last half
hour, as Yahoo's daily bar has them), so the line ends on the day's actual result.
"""
from __future__ import annotations

import hashlib
from datetime import date, datetime, time, timezone
from zoneinfo import ZoneInfo

import pandas as pd
from sqlalchemy.orm import Session

from app.infrastructure.database.models import PortfolioHolding
from app.infrastructure.redis.client import cache_get_json, cache_set_json
from app.logger import logger

IST = ZoneInfo("Asia/Kolkata")
SOURCES = ("KITE", "ZERODHA_SECONDARY", "DHAN", "UPSTOX", "GROWW", "DHAN_CSV", "ZERODHA_CSV", "CSV")   # broker holdings with an NSE symbol
NIFTY = "^NSEI"
OPEN, CLOSE = time(9, 15), time(15, 30)


def _holdings(db: Session, user_id: int) -> dict[str, float]:
    out: dict[str, float] = {}
    for symbol, qty in db.query(PortfolioHolding.symbol, PortfolioHolding.quantity).filter(
            PortfolioHolding.user_id == user_id, PortfolioHolding.source.in_(SOURCES), PortfolioHolding.symbol.isnot(None),
            PortfolioHolding.quantity > 0, PortfolioHolding.asset_class.in_(("EQUITY", "EQUITY_FUND", "GOLD", "DEBT"))):
        out[symbol.strip().upper()] = out.get(symbol.strip().upper(), 0.0) + float(qty)
    return out


def _download(tickers: list[str]) -> tuple[pd.DataFrame, pd.DataFrame]:
    import yfinance as yf

    bars = yf.download(tickers, period="8d", interval="5m", group_by="ticker", progress=False, threads=True, auto_adjust=False)
    daily = yf.download(tickers, period="15d", interval="1d", group_by="ticker", progress=False, threads=True, auto_adjust=False)
    return bars, daily


def _col(frame: pd.DataFrame, ticker: str, field: str) -> pd.Series:
    try:
        s = frame[ticker][field] if isinstance(frame.columns, pd.MultiIndex) else frame[field]
    except KeyError:
        return pd.Series(dtype=float)
    return (s.iloc[:, 0] if isinstance(s, pd.DataFrame) else s).dropna()


def curve(db: Session, user_id: int, day: date | None = None) -> dict:
    held = _holdings(db, user_id)
    if not held:
        return {"available": False, "reason": "No listed holdings from a broker to follow through the day."}
    key = hashlib.sha1(repr(sorted(held.items())).encode()).hexdigest()[:12]
    cache_key = f"pf:daycurve:v2:{user_id}:{key}:{day.isoformat() if day else 'latest'}"
    hit = cache_get_json(cache_key)
    if hit:
        return hit
    tickers = {f"{s}.NS": s for s in held}
    try:
        bars, daily = _download([*tickers, NIFTY])
    except Exception as exc:  # noqa: BLE001
        logger.warning("day curve: yahoo failed", error=str(exc))
        return {"available": False, "reason": "Yahoo Finance did not answer; try again in a minute."}

    nifty = _col(bars, NIFTY, "Close")
    sessions = sorted({ts.date() for ts in nifty.index})
    if not sessions:
        return {"available": False, "reason": "No intraday prices from Yahoo Finance right now."}
    day = day if day in sessions else sessions[-1]

    def on_day(s: pd.Series) -> pd.Series:
        return s[[ts.date() == day for ts in s.index]]

    grid = on_day(nifty).index
    prices, prev, opens, missing = {}, {}, {}, []
    for t, sym in tickers.items():
        closes = on_day(_col(bars, t, "Close")).reindex(grid).ffill()
        d = _col(daily, t, "Close")
        before = d[[ts.date() < day for ts in d.index]]
        if before.empty or closes.dropna().empty:
            missing.append(sym)
            continue
        prev[sym] = float(before.iloc[-1])
        prices[sym] = closes.fillna(prev[sym])
        first_open = on_day(_col(bars, t, "Open"))
        opens[sym] = float(first_open.iloc[0]) if not first_open.empty else prev[sym]
    if not prices:
        return {"available": False, "reason": "Yahoo Finance had no prices for your holdings that day."}

    qty = pd.Series({s: held[s] for s in prices})
    frame = pd.DataFrame(prices)
    value = (frame * qty).sum(axis=1)
    base = float((pd.Series(prev) * qty).sum())
    at_open = float((pd.Series(opens) * qty).sum())
    nd = _col(daily, NIFTY, "Close")
    nifty_prev = float(nd[[ts.date() < day for ts in nd.index]].iloc[-1]) if not nd.empty else None
    nifty_day = on_day(nifty)
    nifty_open = float(on_day(_col(bars, NIFTY, "Open")).iloc[0]) if not on_day(_col(bars, NIFTY, "Open")).empty else None

    def point(label: str, v: float, n: float | None) -> dict:
        return {"t": label, "value": round(v, 2), "pnl": round(v - base, 2), "pct": round((v / base - 1) * 100, 3),
                "pnl_open": round(v - at_open, 2), "pct_open": round((v / at_open - 1) * 100, 3) if at_open else None,
                "nifty_pct": round((n / nifty_prev - 1) * 100, 3) if n and nifty_prev else None,
                "nifty_pct_open": round((n / nifty_open - 1) * 100, 3) if n and nifty_open else None}

    # 9:15 is the day's first prices; each five-minute bar is placed at its end (the 9:15 bar closes at 9:20)
    points = [point("09:15", at_open, nifty_open)]
    for ts in grid:
        end = (pd.Timestamp(ts) + pd.Timedelta(minutes=5)).tz_convert(IST)
        if end.time() > CLOSE:
            continue
        points.append(point(end.strftime("%H:%M"), float(value.loc[ts]), float(nifty_day.loc[ts]) if ts in nifty_day.index else None))
    now = datetime.now(IST)
    live = day == now.date() and OPEN <= now.time() <= CLOSE
    official = False
    if not live and points and (day < now.date() or now.time() > CLOSE):
        # the day is over: end on NSE's official close (the average of the last half hour), which is what the
        # day's result is measured on, rather than on the last five-minute trade
        closes = {}
        for t, sym in tickers.items():
            if sym in prices:
                d = _col(daily, t, "Close")
                on = d[[ts.date() == day for ts in d.index]]
                closes[sym] = float(on.iloc[-1]) if not on.empty else float(prices[sym].iloc[-1])
        n_on = nd[[ts.date() == day for ts in nd.index]] if not nd.empty else nd
        end = point("15:30", float((pd.Series(closes) * qty).sum()), float(n_on.iloc[-1]) if not n_on.empty else None)
        points = [p for p in points if p["t"] != "15:30"] + [end]
        official = True
    out = {"available": True, "day": day.isoformat(), "sessions": [d.isoformat() for d in sessions][::-1], "live": live,
           "base_value": round(base, 2), "open_value": round(at_open, 2), "holdings": len(prices), "missing": missing, "points": points,
           "official_close": official,
           "as_of": datetime.now(timezone.utc).isoformat(timespec="seconds"),
           "source": "Yahoo Finance five-minute prices; previous close from Yahoo's daily bars",
           "note": "Holdings as last read from your broker. A past day uses today's quantities. Mutual funds, cash, US shares and crypto are not included."}
    cache_set_json(cache_key, out, 120 if live else 6 * 3600)
    return out
