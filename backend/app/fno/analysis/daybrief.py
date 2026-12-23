"""What a trading day's close says, in plain sentences. Facts only: no forecast. No I/O.

The headings are those of Sensibull's Market Analysis page. Its page for 23 December 2026 describes the close of the 22nd:
"FII sold 800 Cr in futures" and "2500 Cr in cash" are the 796 and 2,534 crore stored here for that day. It gave no reading
of open interest, PCR or participants, because the 22nd was an expiry.
"""
from __future__ import annotations

from collections import defaultdict
from collections.abc import Sequence
from datetime import date

from . import signals
from .signals import Dated

AVERAGES, RANGE = (20, 50, 200), 20
TITLES = {"chart": "Chart", "oi": "Open Interest", "pcr": "PCR", "participants": "Participant Options Data", "futures": "FII Futures Data", "stocks": "FII Stock Data"}
PLAIN = {"Bullish": "bullish", "Bearish": "bearish", "Indecisive": "no clear side", "Neutral": "a quiet market", "Volatile": "a big move"}
WHO = (("fii", "FII"), ("pro", "Pro"), ("client", "Client"))


def digits(v: float, d: int = 0) -> str:
    """1234567.8 -> 12,34,568"""
    whole, _, part = f"{abs(v):.{d}f}".partition(".")
    head, tail = whole[:-3], whole[-3:]
    while head:
        head, tail = head[:-2], f"{head[-2:]},{tail}"
    return ("−" if v < 0 and float(f"{abs(v):.{d}f}") else "") + tail + (f".{part}" if part else "")


def signed(v: float) -> str:
    return ("+" if v > 0 else "") + digits(v)


def lakh(v: float) -> str:
    return f"{digits(v / 1e5, 1)} lakh"


def level(v: float) -> str:
    return digits(v, 0 if v == int(v) else 2)


def _join(names: Sequence[str]) -> str:
    return names[0] if len(names) == 1 else f"{', '.join(names[:-1])} and {names[-1]}"


def chart(symbol: str, bars: Sequence[Dated]) -> list[str]:
    """`bars` end with the day itself."""
    if len(bars) < 2:
        return []
    closes = [b[3] for _, b in bars]
    now, move = closes[-1], closes[-1] / closes[-2] - 1
    out = [f"{symbol} closed at {digits(now, 2)}, {'unchanged' if abs(move) < 0.00005 else f'{"up" if move > 0 else "down"} {abs(move) * 100:.2f}%'}."]
    means = {n: m for n in AVERAGES if (m := signals.average(closes, len(closes) - 1, n))}
    over, under = ([str(n) for n, m in means.items() if (now >= m) == up] for up in (True, False))
    if means:
        out.append(f"It is {' and '.join(f'{side} its {_join(some)}-day average{"s" if len(some) > 1 else ""}' for side, some in (('above', over), ('below', under)) if some)}.")
    if len(bars) > RANGE:
        past = [b for _, b in bars[-RANGE - 1:-1]]
        if now > max(b[1] for b in past):
            out.append(f"It closed above the highest price of the {RANGE} sessions before.")
        elif now < min(b[2] for b in past):
            out.append(f"It closed below the lowest price of the {RANGE} sessions before.")
    for frame, name in (("D", "Day"), ("W", "Week")):
        some = signals.group(bars, frame)
        found = [s["name"] for s in signals.at(some, len(some) - 1) if s["kind"] == "candle" and not s["more"]]
        if found:
            out.append(f"{name} candle{' so far' if signals.unfinished(bars[-1][0], frame) else ''}: {_join(found)}.")
    return out


def _sides(contracts: Sequence[tuple], expiry: str) -> dict[str, dict[float, int]]:
    held: dict[str, dict[float, int]] = {"CE": defaultdict(int), "PE": defaultdict(int)}
    for e, strike, side, _, _, oi, _ in contracts:
        if e == expiry:
            held[side][strike] += oi
    return held


def options(symbol: str, day: str, contracts: Sequence[tuple], before: Sequence[tuple]) -> tuple[list[str], list[str]]:
    """Sentences on open interest and on PCR, for the nearest expiry after the day."""
    ahead = sorted({c[0] for c in contracts if c[0] > day})
    if not ahead:
        return [], []
    expiry, over = ahead[0], any(c[0] == day for c in (*contracts, *before))  # the day before still lists what ended on the day
    now, was = _sides(contracts, expiry), _sides(before, expiry)
    total, old = ({s: sum(held.values()) for s, held in x.items()} for x in (now, was))
    if not all(total.values()):
        return [], []
    d = date.fromisoformat(expiry)
    name = f"{symbol}, {d.day} {d:%b} expiry"
    top = {s: max(held, key=lambda k: (held[k], -k)) for s, held in now.items()}
    oi = f"{name}: most CE open interest is at {level(top['CE'])} ({lakh(now['CE'][top['CE']])}), and most PE at {level(top['PE'])} ({lakh(now['PE'][top['PE']])})."
    pcr = f"{name}: {total['PE'] / total['CE']:.2f}"
    if not over and all(old.values()):
        added = [(s, *max((now[s][k] - was[s].get(k, 0), k) for k in now[s])) for s in ("CE", "PE")]
        if rows := [f"{level(k)} {s} (+{lakh(n)})" for s, n, k in added if n > 0]:
            oi += f" Most was added at {_join(rows)}."
        pcr += f", from {old['PE'] / old['CE']:.2f} the day before"
    if len(ahead) > 1:
        every = {s: sum(c[5] for c in contracts if c[0] > day and c[2] == s) for s in ("CE", "PE")}
        pcr += f". All expiries together: {every['PE'] / every['CE']:.2f}"
    if over:
        return ([f"{symbol} had an expiry on this day. Positions move to the next contract then, so changes in open interest and PCR say little.", oi],
                [f"{symbol}: read with care, this was an expiry day.", f"{pcr}."])
    return [oi], [f"{pcr}."]


def participants(flow: dict) -> list[str]:
    out = []
    for key, name in WHO:
        x = flow["who"][key]["index_options"]
        if x["view"]:
            sides = ", ".join(f"{s} {signed(x[s.lower()]['net'])} ({signed(x[s.lower()]['change'])} on the day)" for s in ("CE", "PE"))
            out.append(f"{name}: {PLAIN[x['view']]}{f', {x["strength"].lower()}' if x['strength'] else ''}. Net contracts held: {sides}.")
    return out


def futures(flow: dict) -> list[str]:
    x = flow["fii_futures"]
    did = lambda v: "bought" if v > 0 else "sold"  # noqa: E731
    parts = "; ".join(f"{p['name']} ₹{digits(abs(p['amount']))} Cr {did(p['amount'])}" for p in x["split"] if p["name"] in ("NIFTY", "BANKNIFTY") and round(p["amount"]))
    return [f"FII {did(x['amount'])} ₹{digits(abs(x['amount']))} Cr of index futures on balance{f' ({parts})' if parts else ''}."]


def stocks(flow: dict) -> list[str]:
    nets = [(name, flow["cash"][key]["net"]) for key, name in (("fii", "FII"), ("dii", "DII"))]
    return [f"{name} {'bought' if net > 0 else 'sold'} ₹{digits(abs(net))} Cr of shares on balance." for name, net in nets]


def brief(day: str, indices: dict[str, dict], flow: dict | None) -> list[dict]:
    """`indices`: symbol -> bars up to the day, and its contracts at that close and the one before. `flow` is that day's line of `flows.days`."""
    read = {s: options(s, day, x["contracts"], x["before"]) for s, x in indices.items()}
    flow = flow or {}
    lines = {"chart": [t for s, x in indices.items() for t in chart(s, x["bars"])], "oi": [t for a, _ in read.values() for t in a], "pcr": [t for _, b in read.values() for t in b],
             "participants": participants(flow) if flow.get("who") else [], "futures": futures(flow) if flow.get("fii_futures") else [], "stocks": stocks(flow) if flow.get("cash") else []}
    return [{"key": k, "title": TITLES[k], "lines": some or ["The figures of this day are not stored."]} for k, some in lines.items()]
