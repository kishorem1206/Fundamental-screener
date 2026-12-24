"""What the lists hold: the Opportunities lists, one stock's place on them, and TradingView's screener."""
from __future__ import annotations

from .. import render as say
from ..contract import Finding, Row


def fullest(categories: dict[str, dict], group: list[str], market: dict | None) -> list[Finding]:
    """`group` holds the lists of the group on the page."""
    ranked = sorted(((c["qualifying"], c["title"]) for c in categories.values() if c["qualifying"]), key=lambda x: (-x[0], x[1]))
    if not ranked:
        return [Finding("OPP_LISTS_001", "EMPTY", "list", "high", "A")]
    rows = [Row(title, say.grouped(n)) for n, title in ranked[:6]]
    if market and market.get("condition"):
        rows.append(Row("The market, by the Market page", market["condition"].lower(), f"since {say.day(market['condition_since'])}" if market.get("condition_since") else ""))
    out = []
    if len(ranked) > 1:
        out.append(Finding("OPP_LISTS_001", "RANKED", "list", "high", "A", {"first": ranked[0][1], "first_count": say.grouped(ranked[0][0]), "second": ranked[1][1], "second_count": say.grouped(ranked[1][0])}, {}, rows))
    here = sorted(((categories[k]["qualifying"], categories[k]["title"]) for k in group if k in categories), key=lambda x: (-x[0], x[1]))
    if len(here) > 1 and here[0][0] and here[0] != ranked[0]:
        out.append(Finding("OPP_LISTS_001", "GROUP", "list", "medium", "A", {"first": here[0][1], "first_count": say.grouped(here[0][0])}, {}, [Row(t, say.grouped(n)) for n, t in here], about="group"))
    return out


def several(kinds: dict[str, set[str]], need: int) -> Finding:
    """`kinds` holds, for each stock, the kinds of list it stands high on."""
    n = sum(len(k) >= need for k in kinds.values())
    most = max((len(k) for k in kinds.values()), default=0)
    rows = [Row(f"On {i} kinds", say.grouped(sum(len(k) == i for k in kinds.values()))) for i in range(most, 0, -1)]
    return Finding("OPP_LISTS_001", "MANY_KINDS" if n else "NO_MANY", "kinds", "medium", "A", {"kinds": str(need)} | ({"count": "1 stock" if n == 1 else f"{say.grouped(n)} stocks"} if n else {}), {}, rows, about="kinds")


def place(found: dict[str, dict], categories: dict[str, dict], opened: str) -> list[Finding]:
    """`found` holds the stock's entry on each list it is on, `opened` the list it was opened from."""
    ranked = sorted((x["rank"], k) for k, x in found.items() if x.get("rank"))
    rows = [Row(categories[k]["title"], f"{n} of {categories[k]['qualifying']}", found[k]["label"]) for n, k in ranked] + [Row(categories[k]["title"], "not ranked", x["label"]) for k, x in found.items() if not x.get("rank")]
    if ranked:
        n, first = ranked[0]
        values = {"first": categories[first]["title"], "place": str(n), "listed": say.grouped(categories[first]["qualifying"])}
        out = [Finding("OPP_STOCK_001", "ON_SOME" if len(ranked) > 1 else "ON_ONE", "list", "high", "B", values | ({"count": str(len(ranked))} if len(ranked) > 1 else {}), {}, rows, about="place")]
    else:
        first = opened if opened in found else next(iter(found))
        out = [Finding("OPP_STOCK_001", "NOT_RANKED", "list", "high", "B", {"first": categories[first]["title"]}, {}, rows, about="place")]
    x = found.get(opened) or found[first]
    reasons = [Row("Reason", w) for w in x.get("why") or []]
    if x.get("pending"):
        out.append(Finding("OPP_STOCK_001", "WAITING", "open", "medium", "B", {"open": "; ".join(p.rstrip(".") for p in x["pending"])}, {}, reasons, about="open"))
    if x.get("invalidation"):
        out.append(Finding("OPP_STOCK_001", "FAILS", "open", "medium", "B", {"fails": "; or ".join(p.rstrip(".") for p in x["invalidation"][:2])}, {}, [Row("Would end it", p) for p in x["invalidation"]] if x.get("pending") else reasons, about="fails"))
    return out


def scan(rows: int, shown: int, filters: int, market: str) -> Finding:
    values = {"filters": "1 filter" if filters == 1 else f"{filters} filters" if filters else "the market chosen, without a filter"}
    evidence = [Row("Market", market), Row("Filters", str(filters))]
    if not rows:
        return Finding("TV_ROWS_001", "NONE", "list", "high", "C", values, {}, evidence)
    values["rows"] = say.grouped(rows)
    return Finding("TV_ROWS_001", "PART_SHOWN" if rows > shown else "ALL_SHOWN", "list", "high", "C", values | ({"shown": say.grouped(shown)} if rows > shown else {}), {}, evidence)


def level(r: dict | None) -> Finding | None:
    """The level of past highs that matters now, from the stored daily structure."""
    if not r or not r.get("state"):
        return None
    cls, broke = r["state"].upper(), r.get("break_date")
    values = {"level": say.grouped(r["top"], 2)} | ({"day": say.day(broke)} if broke else {"distance": say.pct(r["dist_pct"] / 100)})
    rows = [Row("Highs at this level", str(r["touches"]), f"{say.day(r['first_touch'])} to {say.day(r['last_touch'])}"), Row("Close from it", say.signed_pct(r["dist_pct"] / 100))]
    if broke:
        rows.append(Row("Closes above it", str(r["closes_above"])))
        if r.get("break_volume") is not None:
            rows.append(Row("Volume of the break", f"{r['break_volume']:.2f} times", "its 20-day average"))
    return Finding("TA_RANGE_BREAK_001", cls, "level", "medium", "B", values, {}, rows)
