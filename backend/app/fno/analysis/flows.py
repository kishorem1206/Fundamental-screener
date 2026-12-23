"""Reads the daily FII, DII, Pro and Client figures: what each holds, what changed, and which way it leans.

Direction follows the rule Sensibull describes: a position and its change that point the same way are
bullish or bearish, and ones that disagree are indecisive. Sensibull does not publish how it tells mild
from strong, so the `BANDS` here are this app's own.
"""
from __future__ import annotations

from collections.abc import Mapping
from datetime import date, timedelta

# Net open interest as a share of everyone's: from the first figure it is medium, from the second strong.
BANDS = {"index_futures": (0.20, 0.50), "stock_futures": (0.06, 0.25), "index_options": (0.05, 0.20)}
CASH_BANDS = (1_000, 5_000)  # crore
SPLIT = ("NIFTY", "BANKNIFTY", "FINNIFTY", "MIDCPNIFTY")


def grade(size: float, bands: tuple[float, float]) -> str:
    return "Strong" if size >= bands[1] else "Medium" if size >= bands[0] else "Mild"


def lean(net: int, change: int | None) -> int:
    """1 when holding more bought contracts and adding to them, -1 for sold, 0 when the two disagree."""
    if not net or not change or (net > 0) != (change > 0):
        return 0
    return 1 if net > 0 else -1


def side(net: int, change: int | None, share: float, bands: tuple[float, float], flip: bool = False) -> dict:
    """`flip` for PE, where bought contracts expect a fall."""
    way = lean(net, change) * (-1 if flip else 1)
    view = None if change is None else ("Bearish", "Indecisive", "Bullish")[way + 1]
    return {"net": net, "change": change, "view": view, "strength": grade(share, bands) if way else None}


def options(ce: dict, pe: dict, ce_share: float, pe_share: float) -> dict:
    """CE and PE read together. Both bought expects a big move, both sold expects a quiet market."""
    net, change = ce["net"] - pe["net"], None if ce["change"] is None else ce["change"] - pe["change"]
    way = {"Bullish": 1, "Bearish": -1}
    c, p = way.get(ce["view"], 0), way.get(pe["view"], 0)
    view = (None if change is None else "Volatile" if (c, p) == (1, -1) else "Neutral" if (c, p) == (-1, 1)
            else "Bullish" if c + p > 0 else "Bearish" if c + p < 0 else "Indecisive")
    share = max(ce_share if c else 0, pe_share if p else 0)
    return {"net": net, "change": change, "view": view, "ce": ce, "pe": pe,
            "strength": grade(share, BANDS["index_options"]) if view in ("Bullish", "Bearish") else None}


def cash_side(buy: float | None, sell: float | None, net: float) -> dict:
    view = "Bullish" if net > 0 else "Bearish" if net < 0 else "Indecisive"
    return {"buy": buy, "sell": sell, "net": net, "view": view, "strength": grade(abs(net), CASH_BANDS) if net else None}


def _participant(now: Mapping, before: Mapping | None, totals: Mapping) -> dict:
    def part(segment: str, bands: str, flip: bool = False) -> tuple[dict, float]:
        net = now[segment][0] - now[segment][1]
        change = None if before is None else net - (before[segment][0] - before[segment][1])
        share = abs(net) / totals[segment] if totals[segment] else 0
        added = [None, None] if before is None else [now[segment][i] - before[segment][i] for i in (0, 1)]
        held = {"bought": now[segment][0], "sold": now[segment][1], "bought_change": added[0], "sold_change": added[1]}
        return {**side(net, change, share, BANDS[bands], flip), **held}, share
    ce, pe = part("index_ce", "index_options"), part("index_pe", "index_options", True)
    return {"index_futures": part("index_futures", "index_futures")[0], "stock_futures": part("stock_futures", "stock_futures")[0],
            "index_options": options(ce[0], pe[0], ce[1], pe[1])}


def _closes(rows: list[tuple]) -> dict[str, dict]:
    """day -> close and its change, from (day, close, ...) oldest first."""
    out, last = {}, None
    for d, close, *_ in rows:
        if close:
            out[d] = {"close": close, "change": close / last - 1 if last else None}
            last = close
    return out


def days(held: dict, closes: Mapping[str, list[tuple]]) -> list[dict]:
    """One entry per trading day, oldest first."""
    prices = {s: _closes(closes.get(s, [])) for s in ("NIFTY", "BANKNIFTY")}
    out, last = [], None
    for d in sorted(held["oi"].keys() | held["cash"].keys()):
        entry: dict = {"day": d, "nifty": prices["NIFTY"].get(d), "banknifty": prices["BANKNIFTY"].get(d),
                       "who": None, "fii_futures": None, "cash": None}
        if row := held["cash"].get(d):
            entry["cash"] = {"fii": cash_side(*row[:3]), "dii": cash_side(*row[3:6]), "source": row[6]}
        if now := held["oi"].get(d):
            # A day in between that was never fetched would hide part of the change, so none is shown.
            skipped = last and any((date.fromisoformat(last) + timedelta(n)).isoformat() not in held["asked"]
                                   for n in range(1, (date.fromisoformat(d) - date.fromisoformat(last)).days))
            before = held["oi"][last] if last and not skipped else None
            totals = {s: sum(p[s][0] for p in now.values()) for s in next(iter(now.values()))}
            entry["who"] = {w: _participant(now[w], before and before[w], totals) for w in now}
            traded = held["trades"].get(d, {})
            if whole := traded.get("INDEX FUTURES"):
                pick = lambda r: {"change": r[0] - r[2], "amount": r[1] - r[3]}
                entry["fii_futures"] = {**pick(whole), "split": [
                    {"name": s, **pick(traded[f"{s} FUTURES"])} for s in SPLIT if f"{s} FUTURES" in traded]}
            last = d
        out.append(entry)
    return out
