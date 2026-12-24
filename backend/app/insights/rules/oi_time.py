"""Open interest over a period: chosen strikes, all options of an expiry, and futures beside the price."""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass

from .. import render as say
from ..contract import Finding, Gap, Past, Row
from .oi_held import LABELS, enough


@dataclass(frozen=True)
class Strand:
    """One line of the Multi-strike chart at its first and last known point. `name` can be the user's own words, so it is a value, never sent to a model."""
    name: str
    first: float
    last: float
    first_at: str
    last_at: str


FROM_NOTHING = 10  # times its start from which a percentage says nothing


def _by(x: Strand) -> str:
    """A change as a share of the start, unless the line started almost empty."""
    return "from almost nothing" if x.last >= FROM_NOTHING * x.first else say.pct(x.last / x.first - 1)


def strike_lines(lines: list[Strand], window: str, cfg: dict[str, float]) -> Finding | None:
    """What grew most and what shrank most, in shares as on the chart. A line needs something open at its first point."""
    if not lines:
        return None
    moved = sorted(lines, key=lambda x: x.first - x.last)
    rows = [Row(x.name, f"{'+' if x.last > x.first else say.MINUS if x.last < x.first else ''}{say.shares(x.last - x.first)}", f"{say.shares(x.first)} to {say.shares(x.last)}, from {say.moment(x.first_at)}") for x in moved]
    make = lambda cls, values, weight="high": Finding("OI_STRIKE_LINES_001", cls, "lines", weight, "A", values, {}, rows, window=window)  # noqa: E731
    enough_ = [x for x in moved if abs(x.last / x.first - 1) * 100 >= cfg["oi_line_pct"]]
    up, down = next((x for x in enough_ if x.last > x.first), None), next((x for x in reversed(enough_) if x.last < x.first), None)
    grew = {"grew": up.name, "up": say.shares(up.last - up.first), "up_by": _by(up)} if up else {}
    shrank = {"shrank": down.name, "down": say.shares(down.last - down.first), "down_by": _by(down)} if down else {}
    if len(moved) == 1:
        x, net = moved[0], moved[0].last - moved[0].first
        if not up and not down:
            return make("ONE_LITTLE", {"name": x.name, "pct_signed": say.signed_pct(net / x.first)}, "medium")
        return make("ONE_ROSE" if up else "ONE_FELL", {"name": x.name, "net": say.shares(net), "by": _by(x)})
    if up and down:
        return make("BOTH_WAYS", grew | shrank)
    return make("GREW_MOST", grew) if up else make("SHRANK_MOST", shrank) if down else make("LITTLE_CHANGED", {}, "medium")


def over_time(side: str, total: float | None, past: Past | None, days: int | None, window: str, cfg: dict[str, float]) -> Finding | None:
    """The last total against closes equally far from expiry. Never against yesterday, because totals drop after every expiry."""
    if not total:
        return None
    rows = [Row("At the last close shown", say.grouped(total))]
    make = lambda cls, weight, grade, values=None: Finding("OI_OVER_TIME_001", cls, "totals", weight, grade, {"total": say.shares(total), **(values or {})}, {"side": side}, rows, side, window)  # noqa: E731
    if not (known := enough(past, cfg)) or days is None:
        return make("NO_HISTORY", "medium", "A")
    place, (low, high) = known.place(total), known.quarters()
    rows.append(Row("Middle half of past closes", f"{say.shares(low)} to {say.shares(high)}", known.note))
    when = {"when": "on expiry day" if not days else "one day before expiry" if days == 1 else f"{days} days before expiry"}
    return make(("LOWER_THAN_USUAL", "USUAL", "HIGHER_THAN_USUAL")[place + 1], "high" if place else "medium", "B", when)


@dataclass(frozen=True)
class FuturesDay:
    """Price and futures open interest of one day against the day before, in the same contracts."""
    day: str
    price: float | None  # changes, as fractions
    oi: float | None
    near_expiry: bool = False  # the last sessions of a month, when positions move to the next


def _read(d: FuturesDay, cfg: dict[str, float]) -> str | None:
    """The app's own limits, as in fno/analysis/screener.py."""
    if d.price is None or d.oi is None or abs(d.price) * 100 < cfg["pattern_price_pct"] or abs(d.oi) * 100 < cfg["pattern_oi_pct"]:
        return None
    return LABELS[d.oi > 0, d.price > 0]


def futures_action(d: FuturesDay | None, months: list[str], window: str, cfg: dict[str, float]) -> Finding | None:
    if d is None or d.price is None or d.oi is None:
        return None
    label = _read(d, cfg)
    rows = [Row("Price", say.signed_pct(d.price, 2)), Row("Futures open interest", say.signed_pct(d.oi), "expiry " + say.listed([say.short_day(m) for m in months]) if months else "")]
    if d.near_expiry:
        rows.append(Row("Monthly expiry", "near", "positions move to the next month these days"))
    if not label:
        return Finding("OI_FUTURES_ACTION_001", "TOO_SMALL", "last", "medium", "B", {"day": say.short_day(d.day), "price_signed": say.signed_pct(d.price, 2), "oi_signed": say.signed_pct(d.oi)}, {}, rows, window=window)
    cls = label.upper().replace(" ", "_").replace("-", "_")
    return Finding("OI_FUTURES_ACTION_001", cls, "last", "high", "C" if d.near_expiry else "B", {"day": say.short_day(d.day), "price": say.pct(d.price, 2), "oi": say.pct(d.oi)}, {"label": label}, rows, window=window)


def futures_over_time(days: list[FuturesDay], window: str, cfg: dict[str, float]) -> Finding | Gap | None:
    """How often each reading came up. Days without open interest by month are left out before this."""
    known = [d for d in days if d.price is not None and d.oi is not None]
    if not known:
        return None
    if len(known) < cfg["oi_span_days"]:
        return Gap("OI_FUTURES_OVER_TIME_001", "count of futures readings", f"the period has {len(known)} days with open interest by month, and {cfg['oi_span_days']:.0f} are needed", missing=False)
    counts = Counter(label for d in known if (label := _read(d, cfg)))
    readable = sum(counts.values())
    rows = [Row(label[0].upper() + label[1:], str(n)) for label, n in counts.most_common()] + [Row("Too small to read", str(len(known) - readable))]
    make = lambda cls, values=None, words=None: Finding("OI_FUTURES_OVER_TIME_001", cls, "days", "medium", "B", {"days": str(len(known)), **(values or {})}, words or {}, rows, window=window)  # noqa: E731
    if not readable:
        return make("NONE_READABLE")
    if readable < cfg["oi_span_read"]:
        return make("FEW_READABLE", {"readable": str(readable)})
    (label, n), *rest = counts.most_common()
    if n * 2 >= readable and not (rest and rest[0][1] == n):
        return make("MOSTLY_" + label.upper().replace(" ", "_").replace("-", "_"), {"readable": str(readable), "count": str(n)}, {"label": label})
    return make("MIXED", {"readable": str(readable)})
