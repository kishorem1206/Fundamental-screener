"""What the Signals page shows for one symbol. The rules themselves are in bigmove.py."""
from __future__ import annotations

import numpy as np

from ..marketdata.candles import DAY, Candles, when_of
from ..marketdata.models import DataUnavailable
from .bigmove import FIRST_ENTRY, FLAT, LAST_ENTRY, SQUEEZE_WINDOW, Costs, Market, Trade


def trade_json(t: Trade) -> dict:
    return {"symbol": t.symbol, "side": t.side, "in": when_of(t.entry_minute).isoformat(), "out": when_of(t.exit_minute).isoformat(),
            "entry": round(t.entry, 2), "exit": round(t.exit, 2), "stop": round(t.stop, 2), "atr": round(t.atr, 2), "reason": t.reason,
            "best": round(t.best, 2), "big_move": t.big_move, "net": round(t.net, 2), "net_pct": round(100 * t.net_pct, 3)}


def picture(symbol: str, one: Candles, cost: Costs, sessions: int = 2, warm: int = 20) -> dict:
    """The chart, the checklist for the last closed 5-minute candle, and recent signals with how each ended."""
    days = np.unique(one.start // DAY)
    m = Market(symbol, one.where(one.start // DAY >= days[-warm:][0]))
    f, until = m.frame(5), int(m.one.start[-1]) + 1
    k = f.last_closed(until)
    if k < SQUEEZE_WINDOW + 25:
        raise DataUnavailable(f"{symbol} needs at least three days of candles before signals can be worked out.")
    trades = []
    for t in m.trades([s for s in m.base() if s.minute <= until], cost):
        still_open = t.reason == "close of day" and t.exit_minute == until and until % DAY < FLAT
        trades.append({**trade_json(t), "reason": "open" if still_open else t.reason})
    # A signal on the newest candle has no minute after it yet, so it can't be followed.
    fresh = [s for s in m.base() if s.minute == until]
    shown = np.flatnonzero(f.start // DAY >= days[-sessions:][0])
    shown = shown[shown <= k]
    number = lambda x: None if np.isnan(x) else round(float(x), 4)  # noqa: E731
    return {
        "symbol": symbol, "until": when_of(until).isoformat(), "closed": when_of(f.end[k]).isoformat(),
        "candles": [{"t": when_of(f.start[i]).isoformat(), "end": when_of(f.end[i]).isoformat(),
                     **{n: number(getattr(f, n)[i]) for n in ("open", "high", "low", "close", "mid", "upper", "lower")}} for i in shown],
        "checks": {name: {c: bool(v[k]) for c, v in f.conditions(side).items()} for name, side in (("long", 1), ("short", -1))},
        "now": {"close": number(f.close[k]), "upper": number(f.upper[k]), "lower": number(f.lower[k]), "rsi": number(f.rsi[k]),
                "atr": number(f.atr[k]), "hist": number(f.hist[k]), "hist_before": number(f.hist[k - 1]),
                "high_before": number(f.high[k - 1]), "low_before": number(f.low[k - 1])},
        "in_hours": bool(FIRST_ENTRY <= f.end[k] % DAY <= LAST_ENTRY),
        "fresh": [{"side": s.side, "at": when_of(s.minute).isoformat(), "price": s.price, "stop": s.stop} for s in fresh],
        "signals": trades[::-1],
    }
