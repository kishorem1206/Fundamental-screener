"""Rules for the FII / DII pages: what each group holds, who stands opposite whom, and shares bought and sold. The view is the page's own
(fno/analysis/flows.py): what is held and what changed, read together. It is in the evidence, not in the sentence."""
from __future__ import annotations

from .. import render as say
from ..contract import Gap, Reading, Row
from .derivatives import add

PEOPLE = {"fii": "FII", "pro": "Pro", "client": "Client", "dii": "DII"}
SEGMENTS = {"index_futures": "index futures", "stock_futures": "stock futures", "ce": "index CEs", "pe": "index PEs"}
MEDIUM = 1_000  # crore, flows.CASH_BANDS
RUN = 3


def _of(d: dict, who: str, segment: str) -> dict:
    p = d["who"][who]
    return p["index_options"][segment] if segment in ("ce", "pe") else p[segment]


def _contracts(v: float) -> str:
    return say.shares(abs(v))


def _view(x: dict) -> str:
    return " ".join(p for p in (x["strength"], x["view"].lower() if x["strength"] else x["view"]) if p) if x["view"] else "no day before"


def listed(r: Reading, d: dict, who: list[str], segment: str) -> None:
    """One sentence for a segment, over the groups chosen."""
    nets = {PEOPLE[w]: _of(d, w, segment) for w in who}
    longs, shorts = [n for n, x in nets.items() if x["net"] > 0], [n for n, x in nets.items() if x["net"] < 0]
    rows = [Row(n, say.signed(x["net"]), " · ".join(t for t in (None if x["change"] is None else f"{say.signed(x['change'])} on the day", _view(x)) if t)) for n, x in nets.items()]
    if longs and shorts:
        add(r, "FL_VIEW_001", "LISTED", "held", "medium", {"longs": say.listed(longs), "shorts": say.listed(shorts)}, {"segment": SEGMENTS[segment]}, rows, segment)
    elif len(nets) > 1 and (longs or shorts):
        add(r, "FL_VIEW_001", "ALL_ONE", "held", "medium", {"who": say.listed(longs or shorts)}, {"segment": SEGMENTS[segment], "side": "bought" if longs else "sold", "other": "sold" if longs else "bought"}, rows, segment)


def one(r: Reading, d: dict, who: str, segment: str, weight: str = "high") -> None:
    x, name = _of(d, who, segment), PEOPLE[who]
    net, change = x["net"], x["change"]
    if not net:
        return
    before = None if change is None else net - change
    cls = "NO_EARLIER" if before is None else "SAME" if not change else "TURNED" if before * net < 0 else "GREW" if abs(net) > abs(before) else "SHRANK"
    rows = [Row("Bought less sold", say.signed(net), "contracts at the close"), *([Row("Change on the day", say.signed(change))] if change is not None else []), Row("The page’s view", _view(x), "from both together")]
    add(r, "FL_VIEW_001", cls, "held", weight, {"who": name, "net": _contracts(net)} | ({"change": _contracts(change)} if cls in ("GREW", "SHRANK") else {}), {"segment": SEGMENTS[segment], "side": "bought" if net > 0 else "sold", "other": "sold" if net > 0 else "bought"}, rows, f"{who} {segment}")


def opposite(r: Reading, d: dict, who: list[str], segments: list[str]) -> None:
    for s in segments:
        views = {PEOPLE[w]: d["who"][w][s] for w in who}
        up, down = ([n for n, x in views.items() if x["view"] == v and x["strength"] in ("Medium", "Strong")] for v in ("Bullish", "Bearish"))
        if up and down:
            add(r, "FL_OPPOSITE_001", "OPPOSITE", "sides", "medium", {"a": say.listed(up), "b": say.listed(down)}, {"segment": s.replace("_", " ")}, [Row(n, _view(views[n])) for n in (*up, *down)], s)


def crore(v: float) -> str:
    return f"₹{say.grouped(abs(v))} crore"


FUNDS = {"fii": "Foreign funds", "dii": "Indian funds"}


def cash(r: Reading, days: list[dict], window: str, runs: bool = True) -> None:
    """`days` hold `cash`, oldest first; days without it are left out and counted."""
    r.asked.append("shares bought and sold by funds")
    known = [d for d in days if d["cash"]]
    if len(known) < len(days) and known:
        r.gaps.append(Gap("FL_CASH_001", "sum of every day", f"{len(days) - len(known)} of {len(days)} days have no figures", False))
    if not known:
        return r.gaps.append(Gap("FL_CASH_001", "shares bought and sold by funds", "no figures are stored for that time"))
    nets = {}
    for w, name in FUNDS.items():
        each = [d["cash"][w]["net"] for d in known]
        net = nets[w] = sum(each)
        cls = "EVEN" if abs(net) < MEDIUM else "IN" if net > 0 else "OUT"
        rows = [Row("Net", f"{'−' if net < 0 else ''}{crore(net)}"), Row("Days in", str(sum(v > 0 for v in each)), f"of {len(each)}"), Row("Days out", str(sum(v < 0 for v in each)))] if len(each) > 1 else [Row("Net", f"{'−' if net < 0 else ''}{crore(net)}", say.day(known[0]["day"]))]
        add(r, "FL_CASH_001", cls, "cash", "high", {"who": name} | ({} if cls == "EVEN" else {"amount": crore(net)}), {"window": window}, rows, w)
        run = next((i for i, v in enumerate(reversed(each)) if v * each[-1] <= 0), len(each))
        if runs and len(each) >= 5 and run >= RUN:
            add(r, "FL_CASH_001", "RUN_IN" if each[-1] > 0 else "RUN_OUT", "cash", "medium", {"who": name, "run": str(run)}, {}, [Row(say.short_day(d["day"]), f"{'−' if d['cash'][w]['net'] < 0 else ''}{crore(d['cash'][w]['net'])}") for d in known[-run:][-6:]], f"{w} run")
    if nets["fii"] * nets["dii"] < 0 and min(map(abs, nets.values())) >= MEDIUM:
        add(r, "FL_CASH_001", "OPPOSITE", "conflicts", "medium", {"a": f"{'−' if nets['fii'] < 0 else '+'}{crore(nets['fii'])}", "b": f"{'−' if nets['dii'] < 0 else '+'}{crore(nets['dii'])}"}, {"window": window}, [Row(FUNDS[w], f"{'−' if v < 0 else ''}{crore(v)}") for w, v in nets.items()], "opposite")
