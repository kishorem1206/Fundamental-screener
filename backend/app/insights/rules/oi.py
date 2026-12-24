"""Open interest: what changed between two moments, on the strikes shown. Works on figures already read; fno/web/explain.py gathers them.

A rise means more positions are open. It never says who bought and who sold, so nothing here is called writing or a build-up."""
from __future__ import annotations

from dataclasses import dataclass, field

from .. import render as say
from ..contract import Finding, Gap, Past, Reading, Row
from . import oi_held
from .shared import price_window

SIDES = ("CE", "PE")
NEAR = 2  # strikes each side of the one at the money that count as close to the price
# (symbol, fewest and most days to expiry) -> readings, (lower, upper quarter) of the top-3 share of additions, and of the net change, in %.
# One-day changes of the nearest expiry on the 21 strikes the page shows, 5 May 2025 to 23 Dec 2026, without expiry days and the day
# after. Measured again every quarter; a new table raises the version of the rules that use it.
OI_USUAL: dict[tuple[str, int, int], tuple[int, tuple[float, float], tuple[float, float]]] = {
    ("NIFTY", 1, 2): (95, (45, 57), (9, 56)), ("NIFTY", 3, 4): (88, (44, 55), (8, 55)), ("NIFTY", 5, 7): (119, (42, 51), (22, 84)),
    ("SENSEX", 1, 2): (145, (39, 47), (36, 133)), ("SENSEX", 3, 4): (76, (42, 50), (18, 99)), ("SENSEX", 5, 7): (81, (41, 52), (81, 197)),
    ("BANKNIFTY", 1, 2): (19, (43, 60), (8, 22)), ("BANKNIFTY", 3, 4): (19, (43, 58), (4, 30)), ("BANKNIFTY", 5, 7): (52, (46, 57), (5, 24)),
    ("BANKNIFTY", 8, 14): (96, (51, 66), (3, 15)), ("BANKNIFTY", 15, 99): (199, (51, 64), (3, 16)),
}


@dataclass(frozen=True)
class Usual:
    readings: int
    top3: tuple[float, float]
    net: tuple[float, float]
    note: str


@dataclass(frozen=True)
class OiChange:
    """Open interest of the strikes shown at two moments, in shares, and what stood beside it."""
    symbol: str
    window: str  # as it reads in a sentence: "since the previous close"
    strikes: list[float]
    was: dict[str, list[float]]  # CE and PE
    now: dict[str, list[float]]
    every_strike: bool  # nothing is hidden by the strike range
    expiries: list[str]
    spot: tuple[float | None, float | None]
    volatility: float | None  # yearly, at the start, as a fraction
    sessions: float  # length of the window
    vix: tuple[float | None, float | None] = (None, None)
    vix_year: tuple[float, ...] = ()  # closes of the year before the end
    ends_expiry: bool = False  # one of the expiries ends on the last day of the window
    usual: Usual | None = None
    no_usual: str = ""  # why there is no usual size, when there is none
    # Within the day: the same strikes over a second window with the same end, as (words, start, end) per side.
    # `chosen` tells which of the two the page shows: the long one since the previous close, or the short one.
    other: tuple[str, dict[str, list[float]]] | None = None  # (words of the short window, counts at the other window's start)
    chosen: str = "long"
    atm: float | None = None  # the strike at the money at the end of the window
    near_past: dict[str, Past] = field(default_factory=dict)  # CE and PE: the share of additions close to the price on days like this one
    held: oi_held.Held | None = None  # every strike of the same expiries, for the put-call ratio and the largest strikes
    show_held: bool = False  # the page also draws all open interest


def usual_for(symbol: str, days: int, cfg: dict[str, float]) -> tuple[Usual | None, str]:
    """The usual size of a day's change this many days before expiry, or why there is none."""
    for (name, low, high), (n, top3, net) in OI_USUAL.items():
        if name == symbol and low <= days <= high:
            if n < cfg["oi_past_days"]:
                return None, f"only {n} past days this close to expiry are stored, and {cfg['oi_past_days']:.0f} are needed"
            return Usual(n, top3, net, f"{n} past days, {low} to {high} days before expiry" if high < 99 else f"{n} past days, {low} or more days before expiry"), ""
    return None, f"past changes of {symbol} have not been measured"


def _size(value: float, quarters: tuple[float, float]) -> int:
    return -1 if value < quarters[0] else 1 if value > quarters[1] else 0


def _way(net: float, base: float, cfg: dict[str, float]) -> int:
    """1 rose, -1 fell, 0 little changed."""
    return 0 if (abs(net) / base * 100 < cfg["oi_little_pct"] if base else not net) else 1 if net > 0 else -1


def net_change(x: OiChange, side: str, cfg: dict[str, float]) -> Finding | None:
    was, now = x.was[side], x.now[side]
    base, moves = sum(was), [b - a for a, b in zip(was, now)]
    net, added = sum(moves), sum(m for m in moves if m > 0)
    if not base and not net:
        return None
    rows = [Row("Open at the start", say.grouped(base)), Row("Added", say.signed(added)), Row("Closed", say.signed(net - added)), Row("Net change", say.signed(net), say.signed_pct(net / base) if base else "")]
    if not base:
        return Finding("OI_NET_CHANGE_001", "NEW", "totals", "high", "A", {"net": say.shares(net)}, {"side": side}, rows, side, x.window)
    way = _way(net, base, cfg)
    if not way:
        return Finding("OI_NET_CHANGE_001", "LITTLE_CHANGED", "totals", "medium", "A", {"net_signed": (say.MINUS if net < 0 else "+" if net else "") + say.shares(net), "pct_signed": say.signed_pct(net / base)}, {"side": side}, rows, side, x.window)
    cls, grade = "ROSE" if way > 0 else "FELL", "A"
    if x.usual:
        size = _size(abs(net) / base * 100, x.usual.net)
        cls, grade = cls + ("_SMALLER_THAN_USUAL", "_USUAL", "_LARGER_THAN_USUAL")[size + 1], "B"
        rows.append(Row("Usual size, up or down", f"{x.usual.net[0]:.0f} to {x.usual.net[1]:.0f}%", x.usual.note))
    return Finding("OI_NET_CHANGE_001", cls, "totals", "medium" if cls.endswith("SMALLER_THAN_USUAL") else "high", grade, {"net": say.shares(net), "pct": say.pct(net / base)}, {"side": side}, rows, side, x.window)


def side_balance(x: OiChange, cfg: dict[str, float]) -> Finding | None:
    """Silent when only one side moved: the two net changes already say it."""
    net = {s: sum(x.now[s]) - sum(x.was[s]) for s in SIDES}
    way = {s: _way(net[s], sum(x.was[s]), cfg) for s in SIDES}
    rows = [Row(f"{s} net change", say.signed(net[s])) for s in SIDES]
    make = lambda cls, values=None: Finding("OI_SIDE_BALANCE_001", cls, "overview", "high", "B", values or {}, {}, rows, window=x.window)  # noqa: E731
    if not any(way.values()):
        return make("LITTLE_CHANGED")
    if not all(way.values()):
        return None
    if way["CE"] != way["PE"]:
        return make("OPPOSITE_CE_ROSE" if way["CE"] > 0 else "OPPOSITE_PE_ROSE")
    both, balance = "BOTH_ROSE" if way["CE"] > 0 else "BOTH_FELL", abs(abs(net["PE"]) - abs(net["CE"])) / (abs(net["PE"]) + abs(net["CE"]))
    if balance < cfg["oi_even"]:
        return make(f"{both}_EVENLY")
    large, small = sorted(SIDES, key=lambda s: -abs(net[s]))
    return make(f"{both}_{large}_{'FAR_' if balance >= cfg['oi_far'] else ''}MORE", {"larger": say.shares(net[large]), "smaller": say.shares(net[small])})


def _moves(x: OiChange, side: str) -> tuple[list[tuple[float, float]], list[tuple[float, float]]]:
    """Strikes with rises, and with falls, largest first. Ties keep the lower strike first."""
    moved = [(k, b - a) for k, a, b in zip(x.strikes, x.was[side], x.now[side])]
    return sorted((m for m in moved if m[1] > 0), key=lambda m: -m[1]), sorted((m for m in moved if m[1] < 0), key=lambda m: m[1])


def _away(k: float, spot: float | None) -> str:
    return f"{say.signed_pct(k / spot - 1)} from the price" if spot else ""


def concentration(x: OiChange, side: str, cfg: dict[str, float]) -> Finding | Gap | None:
    rises, falls = _moves(x, side)
    rule, part, added = f"OI_{side}_CONCENTRATION_001", f"share of the top {side} strikes", sum(v for _, v in rises)
    if not rises:
        return None
    if added < -sum(v for _, v in falls):
        return Gap(rule, part, f"more {side} positions were closed than added", missing=False)
    if len(x.strikes) < cfg["oi_few_strikes"] or len(rises) < 4:
        return Gap(rule, part, "too few strikes are shown" if len(x.strikes) < cfg["oi_few_strikes"] else "only a few strikes added positions", missing=False)
    share = sum(v for _, v in rises[:3]) / added
    rows = [Row("Top three", say.pct(share), "of all additions"), Row(f"All {side} additions", say.signed(added))]
    if not x.usual:
        return Finding(rule, "NO_HISTORY", "strikes", "low", "A", {"share": say.pct(share)}, {}, rows, side, x.window)
    size = _size(share * 100, x.usual.top3)
    rows.append(Row("Usual share", f"{x.usual.top3[0]:.0f} to {x.usual.top3[1]:.0f}%", x.usual.note))
    return Finding(rule, ("SPREAD_OUT", "USUAL", "CONCENTRATED")[size + 1], "strikes", "medium" if size else "low", "B", {"share": say.pct(share)}, {}, rows, side, x.window)


def top_additions(x: OiChange, side: str, cfg: dict[str, float]) -> Finding | None:
    rises, falls = _moves(x, side)
    if not rises:
        return None
    added = sum(v for _, v in rises)
    named = [m for i, m in enumerate(rises[:3]) if i == 0 or m[1] / added * 100 >= cfg["oi_named_pct"]]
    rows = [Row(say.strike(k), say.signed(v), ", ".join(t for t in (f"{say.pct(v / added)} of additions", _away(k, x.spot[1])) if t)) for k, v in named]
    values = {f"{name}{i}": text for i, (k, v) in enumerate(named, 1) for name, text in (("k", say.strike(k)), ("v", say.shares(v)))}
    return Finding("OI_TOP_ADDITIONS_001", f"NAMED_{len(named)}", "strikes", "high" if added >= -sum(v for _, v in falls) else "low", "A", values, {"side": side}, rows, side, x.window)


def unwinding(x: OiChange, side: str, cfg: dict[str, float]) -> Finding | None:
    rises, falls = _moves(x, side)
    base, closed, added = sum(x.was[side]), -sum(v for _, v in falls), sum(v for _, v in rises)
    if not base or not falls or x.ends_expiry or not (closed / base * 100 >= cfg["oi_closed_pct"] or closed > added):
        return None
    top, spot = falls[:2], x.spot[1]
    where = "" if not spot else ", above the price" if all(k > spot for k, _ in top) else ", below the price" if all(k < spot for k, _ in top) else ""
    rows = [Row("Closed", say.grouped(closed), f"{say.pct(closed / base)} of the starting count")] + [Row(say.strike(k), say.signed(v), _away(k, spot)) for k, v in falls[:3]]
    return Finding("OI_UNWINDING_001", f"NOTABLE_{len(top)}", "strikes", "high" if closed > added else "medium", "A",
                   {"closed": say.shares(closed), "pct": say.pct(closed / base), **{f"k{i}": say.strike(k) for i, (k, _) in enumerate(top, 1)}}, {"side": side, "where": where}, rows, side, x.window)


def proximity(x: OiChange, side: str, cfg: dict[str, float]) -> Finding | None:
    """How much was added close to the price. Silent where the share of additions would mean nothing, as in `concentration`."""
    rises, falls = _moves(x, side)
    added = sum(v for _, v in rises)
    if not rises or added < -sum(v for _, v in falls) or len(x.strikes) < cfg["oi_few_strikes"] or len(rises) < 4 or x.atm not in x.strikes:
        return None
    at = x.strikes.index(x.atm)
    close = set(x.strikes[max(0, at - NEAR):at + NEAR + 1])
    share = sum(v for k, v in rises if k in close) / added
    rows = [Row(f"{say.strike(min(close))} to {say.strike(max(close))}", say.pct(share), f"of {say.signed(added)}")]
    make = lambda cls, weight, grade: Finding("OI_ATM_PROXIMITY_001", cls, "strikes", weight, grade, {"near": say.pct(share), "atm": say.strike(x.atm)}, {"side": side}, rows, side, x.window)  # noqa: E731
    if not (past := oi_held.enough(x.near_past.get(side), cfg)):
        return make("NO_HISTORY", "low", "A")
    place, (low, high) = past.place(share), past.quarters()
    rows.append(Row("Usual share", f"{low * 100:.0f} to {high * 100:.0f}%", past.note))
    return make(("AWAY_FROM_THE_PRICE", "USUAL", "NEAR_THE_PRICE")[place + 1], "medium" if place else "low", "B")


def position(x: OiChange, cfg: dict[str, float]) -> Finding | None:
    """Whether additions lie where they usually do: CE above the price and PE below it. A strike at the price counts as neither."""
    spot, rises = x.spot[1], {s: _moves(x, s)[0] for s in SIDES}
    if not spot or not all(rises.values()) or not (x.strikes[0] < spot < x.strikes[-1]):
        return None
    share = {s: sum(v for k, v in rises[s] if (k > spot if s == "CE" else k < spot)) / sum(v for _, v in rises[s]) for s in SIDES}
    outside = all(v * 100 >= cfg["oi_mostly_pct"] for v in share.values())
    rows = [Row("CE additions above the price", say.pct(share["CE"])), Row("PE additions below the price", say.pct(share["PE"]))]
    return Finding("OI_STRIKE_POSITION_001", "USUAL_SHAPE" if outside else "BOTH_SIDES", "strikes", "low", "A", {"share_above": say.pct(share["CE"]), "share_below": say.pct(share["PE"])}, {}, rows, window=x.window)


def price_context(price: Finding | None, balance: Finding | None) -> Finding | None:
    """The two findings side by side. Silent when the price or the balance gives no clear side."""
    if not price or not balance or price.cls == "LITTLE_CHANGED" or not balance.cls.startswith("BOTH_"):
        return None
    way, both = "ROSE" if price.cls.startswith("ROSE") else "FELL", balance.cls.split("_")
    if both[1] == "FELL":
        cls = f"PRICE_{way}_OI_FELL"
    elif both[2] in SIDES:
        cls = f"PRICE_{way}_{both[2]}_ADDED"
    else:
        return None
    return Finding("OI_PRICE_CONTEXT_001", cls, "overview", "low", "C", {"price_pct": price.values["pct"]}, {}, [*price.evidence[2:3], *balance.evidence], window=balance.window)


def window_compare(x: OiChange, side: str, cfg: dict[str, float]) -> Finding | None:
    """The window since the previous close against a shorter one with the same end."""
    if not x.other:
        return None
    short, started = x.other[0], sum(x.other[1][side])
    end = sum(x.now[side])
    long_base, short_base = (sum(x.was[side]), started) if x.chosen == "long" else (started, sum(x.was[side]))
    if not long_base or not short_base:
        return None
    long, brief = end - long_base, end - short_base
    day, now = _way(long, long_base, cfg), _way(brief, short_base, cfg)
    if not day or (x.chosen == "long" and day * now >= 0):  # beside the whole day, only a turn is worth a sentence
        return None
    cls = f"REVERSED_{'ROSE' if now > 0 else 'FELL'}" if day * now < 0 else f"{'SAME' if now else 'QUIET'}_{'ROSE' if day > 0 else 'FELL'}"
    values = {"day_pct": say.pct(long / long_base)} | ({"pct": say.pct(brief / short_base)} if cls.startswith("REVERSED") else {}) | ({} if cls.startswith("SAME") else {"short": short})
    rows = [Row("Since the previous close", say.signed(long), say.signed_pct(long / long_base)), Row(short[0].upper() + short[1:], say.signed(brief), say.signed_pct(brief / short_base))]
    return Finding("OI_WINDOW_COMPARE_001", cls, "compare", "medium", "B", values, {"side": side}, rows, side, x.window)


def vix_context(x: OiChange, cfg: dict[str, float]) -> Finding | None:
    start, end = x.vix
    if x.symbol != "NIFTY" or start is None or end is None:
        return None
    moved, year, place = round(end - start, 4), x.vix_year, ""
    way = "LITTLE_CHANGED" if abs(moved) < cfg["vix_little"] else "ROSE" if moved > 0 else "FELL"
    rows = [Row("Start", say.grouped(start, 2)), Row("End", say.grouped(end, 2), f"{say.signed(moved, 2)} points")]
    if len(year) >= cfg["vix_past_days"]:
        lower = sum(v < end for v in year) / len(year)
        place = "_LOW" if lower < 0.25 else "_HIGH" if lower > 0.75 else "_USUAL"
        rows.append(Row("Lower on", say.pct(lower, 0), f"of {len(year)} closes in the past year"))
    return Finding("OI_VIX_CONTEXT_001", way + place, "vix", "low" if way == "LITTLE_CHANGED" else "medium", "A", {"start": say.grouped(start, 2), "end": say.grouped(end, 2)}, {}, rows, window=x.window)


def scope(x: OiChange) -> Finding:
    values = {"count": str(len(x.strikes))} | ({} if x.every_strike else {"low": say.strike(x.strikes[0]), "high": say.strike(x.strikes[-1])})
    return Finding("OI_SCOPE_001", "ALL_STRIKES" if x.every_strike else "SHOWN_STRIKES", "limits", "medium", "A", values, {}, [Row("Expiries", say.listed([say.short_day(e) for e in x.expiries]))], window=x.window)


def take_ratio(take, h: oi_held.Held, cfg: dict[str, float]) -> None:
    ends = [tuple(sum(held[s]) for s in SIDES) for held in (h.was, h.now)]
    take("the change of the put-call ratio", oi_held.pcr_change(*ends, h.window, cfg))
    take("the put-call ratio", oi_held.pcr_level(*ends[1], h.past.get("pcr"), h.window, cfg), wanted=True)


def read_held(x: OiChange, options: list[oi_held.Option] | None, no_options: str, show_change: bool, cfg: dict[str, float]) -> Reading:
    """Every finding for the Open interest tab: what is held first, then what changed if the page shows that."""
    out, h = Reading(), x.held

    def take(part: str, made: Finding | Gap | None, wanted: bool = False) -> None:
        out.asked.append(part)
        if isinstance(made, Finding):
            out.findings.append(made)
        elif isinstance(made, Gap):
            out.gaps.append(made)
        elif wanted:
            out.gaps.append(Gap("", part, "no figures are stored for it"))

    values = {"count": str(len(h.strikes)), "shown": str(len(x.strikes)), "low": say.strike(x.strikes[0]), "high": say.strike(x.strikes[-1])}
    out.findings.append(Finding("OI_SCOPE_001", "HELD_AND_CHANGE" if show_change else "HELD", "limits", "medium", "A", values if show_change else {"count": values["count"]}, {}, [Row("Expiries", say.listed([say.short_day(e) for e in x.expiries]))], window=x.window))
    take("the largest strikes", oi_held.largest_total(h, cfg), wanted=True)
    for side in SIDES:
        take(f"share of the three largest {side} strikes", oi_held.total_concentration(h, side, cfg))
    take_ratio(take, h, cfg)
    if show_change:
        for side in SIDES:
            take(f"shift of the largest {side} strike", oi_held.dominant_shift(h, side, cfg))
            take(f"{side} net change", net_change(x, side, cfg), wanted=True)
        if not x.usual and x.no_usual:
            out.gaps.append(Gap("OI_NET_CHANGE_001", "size words", x.no_usual, missing=False))
    if options is not None:
        for side in SIDES:
            take(f"what the largest {side} change did", oi_held.strike_pattern(options, side, x.window, cfg))
    elif no_options:
        take("price and open interest of single options", Gap("OI_STRIKE_PATTERN_001", "price and open interest of single options", no_options))
    take("the price", price_window(*x.spot, x.volatility, x.sessions, x.window, cfg), wanted=True)
    if x.symbol == "NIFTY":
        take("India VIX", vix_context(x, cfg), wanted=True)
    if h.no_past:
        out.gaps.append(Gap("OI_PCR_LEVEL_001", "past levels", h.no_past, missing=False))
    return out


def read_change(x: OiChange, cfg: dict[str, float]) -> Reading:
    """Every finding for the OI change page, in the order they are shown."""
    out = Reading()

    def take(part: str, made: Finding | Gap | None, wanted: bool = False) -> None:
        """`wanted` marks a reading that has no reason to be silent, so silence means its data is missing."""
        out.asked.append(part)
        if isinstance(made, Finding):
            out.findings.append(made)
        elif isinstance(made, Gap):
            out.gaps.append(made)
        elif wanted:
            out.gaps.append(Gap("", part, "no figures are stored for it"))

    out.findings.append(scope(x))
    price, balance = price_window(*x.spot, x.volatility, x.sessions, x.window, cfg), side_balance(x, cfg)
    take("the price", price, wanted=True)
    take("the balance of the sides", balance)
    take("the price beside open interest", price_context(price, balance))
    for side in SIDES:
        take(f"largest {side} additions", top_additions(x, side, cfg))
        take(f"share of the top {side} strikes", concentration(x, side, cfg))
        take(f"{side} additions close to the price", proximity(x, side, cfg))
        take(f"{side} positions closed", unwinding(x, side, cfg))
    take("additions above and below the price", position(x, cfg))
    for side in SIDES:
        net = net_change(x, side, cfg)
        if net and not balance and net.cls != "LITTLE_CHANGED":
            net.part = "overview"  # only this side moved, so it is the main point
        take(f"{side} net change", net, wanted=True)
    if h := x.held:
        take_ratio(take, h, cfg)
        if x.show_held:
            take("the largest strikes", oi_held.largest_total(h, cfg), wanted=True)
            for side in SIDES:
                take(f"shift of the largest {side} strike", oi_held.dominant_shift(h, side, cfg))
    if x.symbol == "NIFTY":
        take("India VIX", vix_context(x, cfg), wanted=True)
    for side in SIDES:
        take(f"{side} against the longer window", window_compare(x, side, cfg))
    if not x.usual and x.no_usual:
        out.gaps.append(Gap("OI_NET_CHANGE_001", "size words", x.no_usual, missing=False))
    if x.held and x.held.no_past:
        out.gaps.append(Gap("OI_PCR_LEVEL_001", "past levels", x.held.no_past, missing=False))
    return out
