"""Open interest held at every strike: where most of it is, how concentrated it is, and the put-call ratio. Always all strikes of the
chosen expiries, whatever strike range the page shows, as the page's own totals are."""
from __future__ import annotations

from dataclasses import dataclass, field
from math import log

from .. import render as say
from ..contract import Finding, Gap, Past, Row

SIDES = ("CE", "PE")


@dataclass(frozen=True)
class Held:
    """Open interest of every strike of the chosen expiries at two moments, in shares."""
    window: str
    strikes: list[float]
    was: dict[str, list[float]]  # CE and PE
    now: dict[str, list[float]]
    spot: float | None
    expiries: int
    past: dict[str, Past] = field(default_factory=dict)  # "pcr", "CE" and "PE" (share of the top three strikes)
    no_past: str = ""  # why there are none, when there are none


def enough(past: Past | None, cfg: dict[str, float]) -> Past | None:
    return past if past and len(past.values) >= cfg["oi_past_days"] else None


def _top(strikes: list[float], held: list[float]) -> list[tuple[float, float]]:
    """Largest first. Ties keep the lower strike first, as the page does."""
    return sorted(((k, v) for k, v in zip(strikes, held) if v > 0), key=lambda x: -x[1])


def _away(k: float, spot: float | None) -> str:
    return f"{say.signed_pct(k / spot - 1)} from the price" if spot else ""


def largest_total(h: Held, cfg: dict[str, float]) -> Finding | None:
    top = {s: _top(h.strikes, h.now[s]) for s in SIDES}
    if not all(top.values()):
        return None
    rows = []
    for side, found in top.items():
        k, v = found[0]
        lead = f"{say.pct((v - found[1][1]) / v)} ahead of {say.strike(found[1][0])}" if len(found) > 1 else ""
        rows.append(Row(f"Most {side}, {say.strike(k)}", say.grouped(v), ", ".join(t for t in (_away(k, h.spot), lead) if t)))
    ce, pe = top["CE"][0][0], top["PE"][0][0]
    cls = "SAME_STRIKE" if ce == pe else "BELOW_AND_ABOVE" if pe < ce else "INVERTED"
    values = {"strike": say.strike(ce)} if ce == pe else {"ce_strike": say.strike(ce), "pe_strike": say.strike(pe)}
    return Finding("OI_LARGEST_TOTAL_001", cls, "largest", "high", "A", values, {}, rows, window=h.window)


def total_concentration(h: Held, side: str, cfg: dict[str, float]) -> Finding | Gap | None:
    rule, part, top = "OI_TOTAL_CONCENTRATION_001", f"share of the three largest {side} strikes", _top(h.strikes, h.now[side])
    if not top:
        return None
    if h.expiries != 1:
        return Gap(rule, part, "it is worked out for one expiry at a time", missing=False)
    if len(top) < cfg["oi_total_strikes"]:
        return Gap(rule, part, "too few strikes have open interest", missing=False)
    total = sum(v for _, v in top)
    share = sum(v for _, v in top[:3]) / total
    rows = [Row(say.strike(k), say.grouped(v), f"{say.pct(v / total)} of all {side}") for k, v in top[:3]]
    make = lambda cls, weight, grade: Finding(rule, cls, "share", weight, grade, {"share": say.pct(share)}, {"side": side}, rows, side, h.window)  # noqa: E731
    if not (past := enough(h.past.get(side), cfg)):
        return make("NO_HISTORY", "low", "A")
    place, (low, high) = past.place(share), past.quarters()
    rows.append(Row("Usual share", f"{low * 100:.0f} to {high * 100:.0f}%", past.note))
    return make(("SPREAD_OUT", "USUAL", "CONCENTRATED")[place + 1], "medium" if place else "low", "B")


def dominant_shift(h: Held, side: str, cfg: dict[str, float]) -> Finding | None:
    """Silent when the strike is the same, or its lead is too small to call it the largest."""
    was, now = _top(h.strikes, h.was[side]), _top(h.strikes, h.now[side])
    if not was or not now or was[0][0] == now[0][0]:
        return None
    (old, _), (new, held) = was[0], now[0]
    if len(now) > 1 and (held - now[1][1]) / held * 100 < cfg["oi_lead_pct"]:
        return None
    at = {k: i for i, k in enumerate(h.strikes)}
    rows = [Row(say.strike(k), say.grouped(h.now[side][at[k]]), f"{say.grouped(h.was[side][at[k]])} at the start") for k in (old, new)]
    return Finding("OI_DOMINANT_STRIKE_SHIFT_001", "MOVED_UP" if new > old else "MOVED_DOWN", "largest", "medium", "B",
                   {"old_strike": say.strike(old), "new_strike": say.strike(new)}, {"side": side}, rows, side, h.window)


def pcr_level(ce: float, pe: float, past: Past | None, window: str, cfg: dict[str, float], over: str = "over all strikes") -> Finding | None:
    """`over` tells which strikes the ratio covers."""
    if not ce:
        return None
    ratio, rows = pe / ce, [Row("PE open interest", say.grouped(pe)), Row("CE open interest", say.grouped(ce))]
    make = lambda cls, weight, grade: Finding("OI_PCR_LEVEL_001", cls, "pcr", weight, grade, {"pcr": say.grouped(ratio, 2)}, {"over": over}, rows, window=window)  # noqa: E731
    if not (known := enough(past, cfg)):
        return make("NO_HISTORY", "low", "A")
    place, (low, high), lower = known.place(ratio), known.quarters(), sum(v < ratio for v in known.values) / len(known.values)
    rows += [Row("Middle half of past closes", f"{low:.2f} to {high:.2f}", known.note), Row("Lower on", say.pct(lower, 0), "of those closes")]
    return make(("LOW", "USUAL", "HIGH")[place + 1], "medium" if place else "low", "B")


def pcr_change(was: tuple[float, float], now: tuple[float, float], window: str, cfg: dict[str, float]) -> Finding | None:
    """(CE, PE) of the same contracts at both ends. The side named is the one whose own change moved the ratio more."""
    if not all((*was, *now)):
        return None
    start, end = was[1] / was[0], now[1] / now[0]
    rows = [Row("Start", say.grouped(start, 2)), Row("End", say.grouped(end, 2))] + [Row(f"{s} change", say.signed(b - a), say.signed_pct(b / a - 1)) for s, a, b in zip(SIDES, was, now)]
    make = lambda cls, weight: Finding("OI_PCR_CHANGE_001", cls, "pcr", weight, "A", {"pcr_start": say.grouped(start, 2), "pcr_end": say.grouped(end, 2)}, {}, rows, window=window)  # noqa: E731
    if round(abs(end - start), 6) < cfg["pcr_little"]:
        return make("LITTLE_CHANGED", "low")
    up = end > start
    by_ce, by_pe = -log(now[0] / was[0]), log(now[1] / was[1])  # the two add up to the ratio's own change
    ce = (by_ce > by_pe) if up else (by_ce < by_pe)
    return make(("ROSE" if up else "FELL") + ("_CE_FELL" if ce and up else "_CE_ROSE" if ce else "_PE_ROSE" if up else "_PE_FELL"), "medium")


@dataclass(frozen=True)
class Option:
    """One option since the previous close, for the page's "What traders did"."""
    right: str
    strike: float
    price: float | None
    price_before: float | None
    oi: float
    oi_before: float | None
    old: bool = False  # its last trade is minutes old


LABELS = {(True, True): "long build-up", (True, False): "short build-up", (False, True): "short covering", (False, False): "long unwinding"}


def strike_pattern(options: list[Option], side: str, window: str, cfg: dict[str, float]) -> Finding | None:
    """The option with the largest open interest change on this side, if its price moved enough to be read with it."""
    known = [o for o in options if o.right == side and o.oi_before and o.oi != o.oi_before]
    if not known:
        return None
    o = max(known, key=lambda x: (abs(x.oi - x.oi_before), -x.strike))
    if o.old or not o.price or not o.price_before:
        return None
    price, oi = o.price / o.price_before - 1, o.oi / o.oi_before - 1
    if abs(price) * 100 < cfg["pattern_price_pct"] or abs(oi) * 100 < cfg["pattern_oi_pct"]:
        return None
    rows = [Row("Its open interest", f"{say.grouped(o.oi_before)} to {say.grouped(o.oi)}", f"the largest {side} change"), Row("Its price", f"{say.grouped(o.price_before, 2)} to {say.grouped(o.price, 2)}")]
    return Finding("OI_STRIKE_PATTERN_001", f"OI_{'UP' if oi > 0 else 'DOWN'}_PRICE_{'UP' if price > 0 else 'DOWN'}", "pattern", "medium", "C",
                   {"strike": say.strike(o.strike), "oi_change": say.pct(oi), "price_change": say.pct(price)}, {"side": side, "label": LABELS[oi > 0, price > 0]}, rows, side, window)
