"""How far can a VIX-driven option model be trusted? Checked against real premiums.

Kite serves no history for expired contracts, so the signal study has to model
premiums. This module measures the model on the contracts that *are* available:
it compares modelled with traded 5-minute premiums, both in level and — what a
30-60 minute trade actually earns — in change over the holding period.

Clocks are compared, because they disagree about intraday decay:
  calendar: time runs evenly, including nights and weekends
  trading:  time runs only while the market is open (375 min x 252 days a year)
  blend:    the midpoint. Real premiums decay between the two extremes, so this is
            the study's base case and the other two bracket it.

Run: python -m app.fno.research.option_model_check data/market
"""
from __future__ import annotations

import csv
import math
import re
import sys
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from pathlib import Path

import numpy as np

from ..analysis.pricing import implied_vol, price, years_to_expiry

SESSION_MINUTES = 375
TRADING_MINUTES_PER_YEAR = SESSION_MINUTES * 252
OPEN_MINUTE = 9 * 60 + 15
CLOCKS = ("calendar", "trading", "blend")
# At-the-money implied volatility as a fraction of India VIX, read off the check below.
IV_TO_VIX = 0.92


@dataclass(frozen=True)
class Bar:
    ts: datetime  # bar start, IST
    open: float
    high: float
    low: float
    close: float
    volume: float = 0.0


def load_bars(path: Path) -> list[Bar]:
    with open(path, newline="") as f:
        return [
            Bar(datetime.fromisoformat(r["ts"]), float(r["open"]), float(r["high"]),
                float(r["low"]), float(r["close"]), float(r["volume"] or 0))
            for r in csv.DictReader(f)
        ]


class TradingClock:
    """Time to expiry under either clock, using the sessions seen in the data."""

    def __init__(self, days: list[date], last_expiry: date) -> None:
        known = sorted(set(days))
        d = known[-1] + timedelta(days=1)
        while d <= last_expiry:  # beyond the data: assume every weekday but Christmas trades
            if d.weekday() < 5 and (d.month, d.day) != (12, 25):
                known.append(d)
            d += timedelta(days=1)
        self.days = known
        self._index = {d: i for i, d in enumerate(known)}

    def years(self, now: datetime, expiry: date, clock: str) -> float:
        if clock == "calendar":
            return years_to_expiry(now, expiry)
        if clock == "blend":
            return 0.5 * (self.years(now, expiry, "calendar") + self.years(now, expiry, "trading"))
        if clock != "trading":
            raise ValueError(f"unknown clock {clock!r}")
        elapsed = min(max(now.hour * 60 + now.minute - OPEN_MINUTE, 0), SESSION_MINUTES)
        sessions = self._index[expiry] - self._index[now.date()]
        return max(sessions * SESSION_MINUTES + SESSION_MINUTES - elapsed, 0) / TRADING_MINUTES_PER_YEAR


def _fit(actual: np.ndarray, model: np.ndarray) -> dict[str, float]:
    err = model - actual
    return {
        "n": len(actual),
        "bias": float(err.mean()),
        "mae": float(np.abs(err).mean()),
        "corr": float(np.corrcoef(actual, model)[0, 1]),
        "slope": float(np.polyfit(model, actual, 1)[0]),
    }


@dataclass(frozen=True)
class Contract:
    """An expiry that was still trading when its premiums were downloaded."""

    index: str
    prefix: str
    expiry: date


CONTRACTS = (
    Contract("NIFTY", "NIFTY26DEC", date(2026, 12, 29)),     # 6-36 days to expiry
    Contract("SENSEX", "SENSEX26D24", date(2026, 12, 24)),   # weekly: 1-8 days to expiry
)


def run(data_dir: Path, contract: Contract, near: float = 0.01,
        hold_bars: tuple[int, ...] = (6, 12), iv_scale: float = IV_TO_VIX) -> dict:
    index = {b.ts: b for b in load_bars(data_dir / f"{contract.index}_5minute.csv")}
    vix = {b.ts: b.close / 100 for b in load_bars(data_dir / "INDIAVIX_5minute.csv")}
    expiry = contract.expiry
    clock = TradingClock([ts.date() for ts in index], expiry)
    rows = []
    for path in sorted(data_dir.glob(f"{contract.prefix}*_5minute.csv")):
        m = re.match(re.escape(contract.prefix) + r"(\d+)(CE|PE)_", path.name)
        strike, right = float(m[1]), m[2]
        bars = [b for b in load_bars(path) if b.ts in index and b.ts in vix and b.volume > 0]
        by_ts = {b.ts: b for b in bars}
        for b in bars:
            spot = index[b.ts].close
            if abs(spot / strike - 1) > near:
                continue
            row = {"ts": b.ts, "strike": strike, "right": right, "real": b.close, "vix": vix[b.ts],
                   "dte": (expiry - b.ts.date()).days}
            end = b.ts + timedelta(minutes=5)
            for c in CLOCKS:
                t = clock.years(end, expiry, c)
                fwd = spot * math.exp(0.065 * years_to_expiry(end, expiry))
                row[f"iv_{c}"] = implied_vol(right, b.close, fwd, strike, t)
                row[f"model_{c}"] = price(right, fwd, strike, t, iv_scale * vix[b.ts])
                for h in hold_bars:
                    later = b.ts + timedelta(minutes=5 * h)
                    if later in by_ts and later.time() < time(15, 25):
                        t2 = clock.years(later + timedelta(minutes=5), expiry, c)
                        f2 = index[later].close * math.exp(
                            0.065 * years_to_expiry(later + timedelta(minutes=5), expiry))
                        row[f"chg_{h}"] = by_ts[later].close - b.close
                        row[f"chg_{h}_{c}"] = price(right, f2, strike, t2, iv_scale * vix[later]) - row[f"model_{c}"]
            rows.append(row)

    out: dict = {"rows": len(rows), "from": str(min(r["ts"] for r in rows)),
                 "to": str(max(r["ts"] for r in rows)), "level": {}, "change": {}, "iv_ratio": {}}
    for c in CLOCKS:
        out["level"][c] = _fit(np.array([r["real"] for r in rows]), np.array([r[f"model_{c}"] for r in rows]))
        ratios = np.array([r[f"iv_{c}"] / r["vix"] for r in rows if r[f"iv_{c}"]])
        out["iv_ratio"][c] = {"median": float(np.median(ratios)), "p10": float(np.percentile(ratios, 10)),
                              "p90": float(np.percentile(ratios, 90))}
        for right in ("CE", "PE"):
            rr = np.array([r[f"iv_{c}"] / r["vix"] for r in rows if r[f"iv_{c}"] and r["right"] == right])
            out["iv_ratio"][c][right] = float(np.median(rr))
        for lo, hi in ((1, 1), (2, 3), (4, 5), (6, 10), (11, 20), (21, 40)):
            rr = [r[f"iv_{c}"] / r["vix"] for r in rows if r[f"iv_{c}"] and lo <= r["dte"] <= hi]
            out["iv_ratio"][c][f"dte_{lo}_{hi}"] = float(np.median(rr)) if rr else None
        for h in hold_bars:
            sel = [r for r in rows if f"chg_{h}_{c}" in r]
            out["change"][f"{c}_{h * 5}m"] = _fit(np.array([r[f"chg_{h}"] for r in sel]),
                                                  np.array([r[f"chg_{h}_{c}"] for r in sel]))
    return out


if __name__ == "__main__":
    import json

    folder = Path(sys.argv[1] if len(sys.argv) > 1 else "data/market")
    print(json.dumps({c.prefix: run(folder, c) for c in CONTRACTS}, indent=1))
