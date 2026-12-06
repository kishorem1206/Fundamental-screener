"""Price-built chart types for the chart workspace (W2), computed on request from the chart's own candles; nothing is
stored. Each item carries the time of the candle that completed it (several items from one candle get +1 s, +2 s …
so times stay unique and in order, as Lightweight Charts needs).

  renko        bricks of `box` (default ATR 14 of the candles); a reversal needs two boxes (traditional Renko)
  line_break   N-line break (default 3): a new line when the close passes the last line's top or bottom; a reversal
               must pass the extreme of the last N lines
  kagi         the line turns when price reverses by `reversal` (default ATR 14); it is thick (yang) above the last
               shoulder and thin (yin) below the last waist
  pnf          point & figure on highs and lows: X columns rise, O columns fall, `box` (default ATR 14) and a
               reversal of `reversal` boxes (default 3)
  range        bars spanning exactly `box` (default ATR 14) from each candle's path open → high → low → close (or
               open → low → high → close on a down candle); built from candles, not trades, so approximate
  tpo          time price opportunity per session from the 5-minute candles: a letter for each 30-minute period
               (A = 09:15) at every price row it traded; point of control and the 70 % value area
  svp          session volume profile from the 5-minute candles: each candle's volume spread evenly over the rows
               its high–low covers (approximate: the candles hold no trades); point of control and value area
All prices are the chart's (stored close, split/bonus-adjusted; dividend view when asked).
"""
from __future__ import annotations

import math
from datetime import datetime, timedelta

from app.technical.bollinger import candles as cd
from app.technical.bollinger.sessions import ist
from app.technical.chart import candles as ch

TYPES = ("renko", "line_break", "kagi", "pnf", "range", "tpo", "svp")
PERIOD_MIN = 30                       # TPO letter period


def atr(cands: list[cd.Candle], n: int = 14) -> float | None:
    if len(cands) < n + 1:
        return None
    trs = []
    for prev, c in zip(cands, cands[1:]):
        trs.append(max(c.high - c.low, abs(c.high - prev.close), abs(c.low - prev.close)))
    return sum(trs[-n:]) / n


def nice(x: float) -> float:
    """Round a box size to 2 significant figures (0.05 at least) so bricks land on readable prices."""
    if x <= 0:
        return 0.05
    e = 10 ** math.floor(math.log10(x) - 1)
    return max(0.05, round(round(x / e) * e, 6))


class _Times:
    """Candle time for each new item, +1 s for each extra item from the same candle."""
    def __init__(self):
        self.last = None

    def __call__(self, t: int) -> int:
        if self.last is not None and t <= self.last:
            t = self.last + 1
        self.last = t
        return t


def renko(cands: list[cd.Candle], box: float) -> list[dict]:
    """Traditional Renko on closes. The last brick spans [lo, hi]: an up brick needs a close at or above hi + box, a
    down brick a close at or below lo − box, so a reversal needs two boxes from the brick's far end."""
    out, stamp = [], _Times()
    if not cands or box <= 0:
        return out
    lo = math.floor(cands[0].close / box) * box
    hi = lo + box
    for c in cands:
        t = ch.epoch(c.start)
        while c.close >= hi + box - 1e-9:
            out.append({"t": stamp(t), "o": round(hi, 4), "h": round(hi + box, 4), "l": round(hi, 4), "c": round(hi + box, 4), "up": True})
            lo, hi = hi, hi + box
        while c.close <= lo - box + 1e-9:
            out.append({"t": stamp(t), "o": round(lo, 4), "h": round(lo, 4), "l": round(lo - box, 4), "c": round(lo - box, 4), "up": False})
            lo, hi = lo - box, lo
    return out


def line_break(cands: list[cd.Candle], lines: int = 3) -> list[dict]:
    out, stamp = [], _Times()
    if not cands:
        return out
    first = cands[0]
    cur = [{"o": first.open, "c": first.close}]
    out.append({"t": stamp(ch.epoch(first.start)), "o": round(first.open, 4), "h": round(max(first.open, first.close), 4),
                "l": round(min(first.open, first.close), 4), "c": round(first.close, 4), "up": first.close >= first.open})
    for c in cands[1:]:
        last = cur[-1]
        hi, lo = max(last["o"], last["c"]), min(last["o"], last["c"])
        up_last = last["c"] >= last["o"]
        recent = cur[-lines:]
        top, floor = max(max(x["o"], x["c"]) for x in recent), min(min(x["o"], x["c"]) for x in recent)
        new = None
        if c.close > hi and (up_last or c.close > top):
            new = {"o": hi, "c": c.close}
        elif c.close < lo and (not up_last or c.close < floor):
            new = {"o": lo, "c": c.close}
        if new:
            cur.append(new)
            out.append({"t": stamp(ch.epoch(c.start)), "o": round(new["o"], 4), "h": round(max(new["o"], new["c"]), 4),
                        "l": round(min(new["o"], new["c"]), 4), "c": round(new["c"], 4), "up": new["c"] > new["o"]})
    return out


def kagi(cands: list[cd.Candle], reversal: float) -> list[dict]:
    """Points where the line turns, plus the running end. Each segment is thick (yang) once it rises above the last
    shoulder (the previous peak) and thin (yin) once it falls below the last waist (the previous trough); otherwise it
    keeps the thickness it had."""
    out, stamp = [], _Times()
    if not cands or reversal <= 0:
        return out
    direction, extreme = 0, cands[0].close
    pts = [(ch.epoch(cands[0].start), cands[0].close)]
    for c in cands[1:]:
        p, t = c.close, ch.epoch(c.start)
        if direction >= 0 and p > extreme:
            extreme, direction = p, 1
        elif direction <= 0 and p < extreme:
            extreme, direction = p, -1
        elif direction >= 0 and extreme - p >= reversal:
            pts.append((t, extreme)); extreme, direction = p, -1
        elif direction <= 0 and p - extreme >= reversal:
            pts.append((t, extreme)); extreme, direction = p, 1
    pts.append((ch.epoch(cands[-1].start), extreme))
    prev, thick, shoulder, waist = pts[0][1], True, None, None
    for t, v in pts[1:]:
        if v == prev:
            continue
        if shoulder is not None and v > shoulder:
            thick = True
        if waist is not None and v < waist:
            thick = False
        out.append({"t": stamp(t), "v": round(v, 4), "from": round(prev, 4), "thick": thick})
        if v > prev:
            shoulder = v
        else:
            waist = v
        prev = v
    return out


def pnf(cands: list[cd.Candle], box: float, reversal: int = 3) -> list[dict]:
    """Columns: X (rising) or O (falling), from `bottom` to `top` in boxes. Highs and lows drive the boxes."""
    out, stamp = [], _Times()
    if not cands or box <= 0:
        return out
    q = lambda x: math.floor(x / box) * box
    col = {"t": ch.epoch(cands[0].start), "up": True, "bottom": q(cands[0].low), "top": q(cands[0].high)}
    if col["top"] == col["bottom"]:
        col["top"] = col["bottom"] + box
    for c in cands[1:]:
        t = ch.epoch(c.start)
        if col["up"]:
            if q(c.high) > col["top"]:
                col["top"] = q(c.high); col["t"] = t
            elif col["top"] - q(c.low + box - 1e-9) >= reversal * box:
                out.append(col)
                col = {"t": t, "up": False, "top": col["top"] - box, "bottom": q(c.low + box - 1e-9)}
        else:
            if q(c.low + box - 1e-9) < col["bottom"]:
                col["bottom"] = q(c.low + box - 1e-9); col["t"] = t
            elif q(c.high) - col["bottom"] >= reversal * box:
                out.append(col)
                col = {"t": t, "up": True, "bottom": col["bottom"] + box, "top": q(c.high)}
    out.append(col)
    res = []
    for k in out:
        res.append({"t": stamp(k["t"]), "up": k["up"], "top": round(k["top"], 4), "bottom": round(k["bottom"], 4), "box": box,
                    "boxes": int(round((k["top"] - k["bottom"]) / box)) + 1})
    return res


def range_bars(cands: list[cd.Candle], size: float) -> list[dict]:
    out, stamp = [], _Times()
    if not cands or size <= 0:
        return out
    o = h = l = cands[0].open
    def path(c):
        return (c.open, c.high, c.low, c.close) if c.close >= c.open else (c.open, c.low, c.high, c.close)
    for c in cands:
        t = ch.epoch(c.start)
        for p in path(c):
            while True:
                h, l = max(h, p), min(l, p)
                if h - l < size:
                    break
                if p >= o:            # closed at the top of the range
                    cl = l + size
                    out.append({"t": stamp(t), "o": round(o, 4), "h": round(cl, 4), "l": round(l, 4), "c": round(cl, 4), "up": cl >= o})
                    o = h = l = cl
                else:
                    cl = h - size
                    out.append({"t": stamp(t), "o": round(o, 4), "h": round(h, 4), "l": round(cl, 4), "c": round(cl, 4), "up": cl >= o})
                    o = h = l = cl
    if h != l or not out:
        out.append({"t": stamp(ch.epoch(cands[-1].start)), "o": round(o, 4), "h": round(h, 4), "l": round(l, 4), "c": round(cands[-1].close, 4),
                    "up": cands[-1].close >= o, "forming": True})
    return out


def _sessions(five: list[cd.Candle], n: int) -> list[list[cd.Candle]]:
    days: dict = {}
    for c in five:
        days.setdefault(ist(c.start).date() if isinstance(c.start, datetime) else c.start, []).append(c)
    return [days[d] for d in sorted(days)][-n:]


def _row_size(sessions: list[list[cd.Candle]], rows: int) -> float:
    ranges = sorted(max(c.high for c in s) - min(c.low for c in s) for s in sessions if s)
    return nice(ranges[len(ranges) // 2] / rows) if ranges else 0.05


def _value_area(counts: dict[float, float], share: float = 0.7) -> tuple[float, float, float]:
    """Point of control and the value area (rows around it holding `share` of the total)."""
    prices = sorted(counts)
    poc = max(prices, key=lambda p: (counts[p], -abs(p - prices[len(prices) // 2])))
    total, i = sum(counts.values()), prices.index(poc)
    lo = hi = i
    got = counts[poc]
    while got < share * total and (lo > 0 or hi < len(prices) - 1):
        down = counts[prices[lo - 1]] if lo > 0 else -1
        up = counts[prices[hi + 1]] if hi < len(prices) - 1 else -1
        if up >= down:
            hi += 1; got += up
        else:
            lo -= 1; got += down
    return poc, prices[hi], prices[lo]


def profiles(five: list[cd.Candle], kind: str, sessions: int = 20, rows: int = 30) -> tuple[list[dict], float]:
    out = []
    ss = _sessions(five, sessions)
    row = _row_size(ss, rows)
    for s in ss:
        if not s:
            continue
        day = ist(s[0].start).date()
        counts: dict[float, float] = {}
        letters: dict[float, str] = {}
        if kind == "tpo":
            periods: dict[int, list[cd.Candle]] = {}
            first = ist(s[0].start).replace(hour=9, minute=15, second=0, microsecond=0)      # letter A = 09:15 IST
            for c in s:
                periods.setdefault(max(0, int((ist(c.start) - first).total_seconds() // (PERIOD_MIN * 60))), []).append(c)
            for k, g in sorted(periods.items()):
                letter = chr(ord("A") + k) if k < 26 else "?"
                lo, hi = min(c.low for c in g), max(c.high for c in g)
                p = math.floor(lo / row) * row
                while p <= hi + 1e-9:
                    key = round(p, 6)
                    counts[key] = counts.get(key, 0) + 1
                    letters[key] = letters.get(key, "") + letter
                    p += row
        else:
            for c in s:
                if not c.volume:
                    continue
                lo, hi = math.floor(c.low / row) * row, math.floor(c.high / row) * row
                n = int(round((hi - lo) / row)) + 1
                for j in range(n):
                    key = round(lo + j * row, 6)
                    counts[key] = counts.get(key, 0) + c.volume / n
        if not counts:
            continue
        poc, vah, val = _value_area(counts)
        out.append({"t": ch.epoch(day), "o": round(s[0].open, 4), "h": round(max(c.high for c in s), 4), "l": round(min(c.low for c in s), 4),
                    "c": round(s[-1].close, 4), "row": row, "poc": poc, "vah": vah, "val": val,
                    "rows": [{"p": p, "n": round(counts[p], 2), **({"letters": letters[p]} if kind == "tpo" else {})} for p in sorted(counts)]})
    return out, row


def build(db, stock_id: str, kind: str, tf: str, now: datetime, adj: bool = False, box: float | None = None,
          reversal: float | None = None, lines: int = 3, sessions: int = 20) -> dict:
    if kind in ("tpo", "svp"):
        five = ch.series(db, stock_id, "5m", now, adj=adj)
        items, row = profiles(five, kind, sessions)
        return {"type": kind, "items": items, "params": {"row": row, "sessions": sessions, "period_minutes": PERIOD_MIN if kind == "tpo" else None},
                "source": "5m candles", "note": None if items else "No intraday candles for this stock yet."}
    cands = ch.series(db, stock_id, tf, now, adj=adj)
    a = atr(cands) or 0.0
    size = nice(box if box else a) if (box or a) else 0.0
    params: dict = {"atr14": round(a, 4)}
    if kind == "renko":
        items = renko(cands, size); params["box"] = size
    elif kind == "line_break":
        items = line_break(cands, max(1, min(10, lines))); params["lines"] = lines
    elif kind == "kagi":
        rev = nice(reversal if reversal else a) if (reversal or a) else 0.0
        items = kagi(cands, rev); params["reversal"] = rev
    elif kind == "pnf":
        rev = int(reversal) if reversal else 3
        items = pnf(cands, size, rev); params.update(box=size, reversal=rev)
    elif kind == "range":
        items = range_bars(cands, size); params["box"] = size
    else:
        raise ValueError(f"unknown chart type {kind}")
    return {"type": kind, "items": items, "params": params, "source": f"{tf} candles", "note": None}
