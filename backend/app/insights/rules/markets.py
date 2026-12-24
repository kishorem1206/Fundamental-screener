"""Rules for the Markets pages: the day, sectors, what a list holds, rotation, rates, foreign money and results. None names a share."""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass

from .. import render as say
from ..contract import Finding, Gap, Past, Reading, Row
from ..registry import RULES

LARGE, BROAD, SLOW, WEEKS = "Nifty 50", "Nifty 500", "200", "52"
FEW_MEMBERS, WIDE, THIN = 10, 60, 40  # members needed, and the page's breadth levels in %
QUADRANTS = {"LEADING": "Leading", "IMPROVING": "Improving", "WEAKENING": "Weakening", "LAGGING": "Lagging"}
FALLING = ("Breakdown", "Downtrend")
MOST_NAMES = 5
BARS = {"1D": "day", "1W": "week", "1M": "month"}


def _add(r: Reading, rule: str, cls: str, part: str, weight: str = "medium", values: dict | None = None, words: dict | None = None, rows: list[Row] | None = None, about: str = "") -> None:
    r.findings.append(Finding(rule, cls, part, weight, RULES[rule].grade, values or {}, words or {}, rows or [], about=about))


def moved(v: float) -> str:
    """A change already in %."""
    return say.signed(v, 2) + "%"


def of(v: float) -> str:
    return f"{v:.1f}%"


def count(n: int, one: str, many: str = "") -> str:
    return f"{say.grouped(n)} {one if n == 1 else many or one + 's'}"


def some(names: list[str]) -> str:
    """At most five names, then how many more."""
    rest = len(names) - MOST_NAMES
    return say.listed([*names[:MOST_NAMES], f"{rest} more"] if rest > 0 else names)


def _place(past: list[float], value: float, cfg: dict[str, float], what: str) -> tuple[int | None, Row | None]:
    """Where a value lies among its own past: -1, 0 or 1. None with too few days."""
    if len(past) < cfg["mk_past_days"]:
        return None, None
    p = Past(tuple(past), "")
    low, high = p.quarters()
    return p.place(value), Row("Middle half of past days", f"{low:.1f} to {high:.1f}" if what == "%" else f"{say.signed(low, 2)} to {say.signed(high, 2)}", f"{len(past)} days, {what}")


# ── The day ──

@dataclass(frozen=True)
class Move:
    """What an index did on the day, in %."""
    name: str
    change: float


def advance(r: Reading, up: int, down: int, same: int, past: list[float], index: Move | None, cfg: dict[str, float], part: str = "market") -> None:
    """`past`: the share that rose, in %, on each earlier day of the same list."""
    r.asked.append("rising and falling shares")
    if not up + down:
        return r.gaps.append(Gap("MK_BREADTH_001", "rising and falling shares", "no share of this list has a change for the day"))
    share = up / (up + down) * 100
    at, row = _place(past, share, cfg, "%")
    rows = [Row("Rose", say.grouped(up)), Row("Fell", say.grouped(down)), Row("Unchanged", say.grouped(same)), Row("Share that rose", of(share), "of those that rose or fell"), *([row] if row else [])]
    _add(r, "MK_BREADTH_001", "NO_HISTORY" if at is None else ("FEW_ROSE", "USUAL", "MANY_ROSE")[at + 1], part, "high", {"advances": say.grouped(up), "declines": say.grouped(down)}, {}, rows)
    if index and up != down and index.change and round(index.change, 2) and (index.change > 0) != (up > down):
        _add(r, "MK_BREADTH_001", "INDEX_UP" if index.change > 0 else "INDEX_DOWN", "conflicts", "high", {"index": index.name, "move": say.pct(index.change / 100, 2)}, {}, [Row(index.name, moved(index.change)), *rows[:2]], "index")


def size_gap(r: Reading, large: float | None, broad: float | None, past: list[float], cfg: dict[str, float], part: str = "market") -> None:
    """`past`: Nifty 50 less Nifty 500 on each earlier day, in points."""
    r.asked.append("large companies against the rest")
    if large is None or broad is None:
        return r.gaps.append(Gap("MK_SIZE_GAP_001", "large companies against the rest", "one of the two indices has no change for the day"))
    at, row = _place(past, large - broad, cfg, "points")
    cls = "NO_HISTORY" if at is None else ("REST_AHEAD", "TOGETHER", "LARGE_AHEAD")[at + 1]
    if (cls, large > broad) in (("LARGE_AHEAD", False), ("REST_AHEAD", True)):
        cls = "TOGETHER"  # an outer quarter that still lies on the other side of zero
    _add(r, "MK_SIZE_GAP_001", cls, part, "medium", {"large": LARGE, "broad": BROAD, "n50": moved(large), "n500": moved(broad)}, {},
         [Row(LARGE, moved(large)), Row(BROAD, moved(broad)), Row("Difference", say.signed(large - broad, 2), "points"), *([row] if row else [])])


def averages(r: Reading, now: dict | None, before: dict | None, past: list[float], broad: float | None, cfg: dict[str, float], part: str = "breadth", partial: str = "") -> None:
    """`now` and `before`: above_20, above_50 and above_200 in % on the day and five sessions earlier. `past`: earlier five-session changes in points, by size."""
    r.asked.append("shares above their averages")
    if partial or not now or now.get("above_200") is None:
        return r.gaps.append(Gap("MK_AVERAGES_001", "share above the averages", partial or "it has not been worked out for this list on that day"))
    then = before if before and before.get("above_200") is not None else None
    rows = [Row(f"Above the {n}-day average", of(now[f"above_{n}"]), f"{of(then[f'above_{n}'])} five sessions before" if then and then.get(f"above_{n}") is not None else "") for n in (20, 50, 200) if now.get(f"above_{n}") is not None]
    values = {"above": of(now["above_200"]), "slow": SLOW}
    if not then or len(past) < cfg["mk_past_days"]:
        return _add(r, "MK_AVERAGES_001", "NO_HISTORY", part, "medium", values, {}, rows)
    move, large = now["above_200"] - then["above_200"], Past(tuple(past), "").quarters()[1]
    rows.append(Row("A quarter of past changes were larger than", f"{large:.1f}", f"points, {len(past)} days"))
    if broad is not None:
        rows.append(Row(BROAD, moved(broad), "over the same five sessions"))
    big = abs(move) > large
    _add(r, "MK_AVERAGES_001", ("BROADENING" if move > 0 else "NARROWING") if big else "LITTLE_CHANGED", part, "medium", values | ({"move": f"{abs(move):.1f}"} if big else {"signed": say.signed(move, 1)}), {}, rows)


def lists(r: Reading, by_name: dict[str, dict]) -> None:
    """The lists of the breadth page side by side, by the share above the 200-day average."""
    ranked = sorted(((n, b["above_200"]) for n, b in by_name.items() if b and b.get("above_200") is not None), key=lambda x: -x[1])
    if len(ranked) > 1:
        (first, high), (last, low) = ranked[0], ranked[-1]
        _add(r, "MK_AVERAGES_001", "LISTS", "lists", "medium", {"count": str(len(ranked)), "high_name": first, "high": of(high), "low_name": last, "low": of(low), "slow": SLOW}, {}, [Row(n, of(v)) for n, v in ranked], "lists")


def highs_lows(r: Reading, highs: int, lows: int, part: str = "market") -> None:
    cls = "NONE" if not highs + lows else "EVEN" if highs == lows else "MORE_HIGHS" if highs > lows else "MORE_LOWS"
    values = {"NONE": {}, "EVEN": {"highs": say.grouped(highs)}}.get(cls, {"highs": say.grouped(highs), "lows": say.grouped(lows)})
    _add(r, "MK_HIGHS_LOWS_001", cls, part, "medium", values | {"weeks": WEEKS}, {}, [Row("52-week highs", say.grouped(highs)), Row("52-week lows", say.grouped(lows))])


def sectors(r: Reading, moves: list[tuple[str, str, float, bool]], without: int) -> None:
    """`moves`: sector, its index, the day's change in %, whether it is only the closest index."""
    r.asked.append("sectors")
    if len({i for _, i, _, _ in moves}) < 2:
        return r.gaps.append(Gap("MK_SECTORS_001", "sectors", "fewer than two sectors have an index value for the day"))
    ranked = sorted(moves, key=lambda m: -m[2])
    same = lambda one: say.listed([m[0] for m in ranked if m[1] == one[1]])  # noqa: E731 — sectors that share an index moved alike
    if without:
        r.gaps.append(Gap("MK_SECTORS_001", "change of every sector", f"{count(without, 'sector')} {'has' if without == 1 else 'have'} no NSE index value for the day", False))
    rising = sum(m[2] > 0 for m in moves)
    _add(r, "MK_SECTORS_001", "RANKED" if rising else "NONE_ROSE", "sectors", "medium", {"best_move": moved(ranked[0][2]), "worst_move": moved(ranked[-1][2]), "sectors": str(len(moves))} | ({"rising": str(rising)} if rising else {}),
         {"best": same(ranked[0]), "worst": same(ranked[-1])}, [Row(s, moved(v), i + (", closest index" if near else "")) for s, i, v, near in ranked])


def passing(r: Reading, title: str, limits: str, changes: list[float | None], everyone: int) -> None:
    """`changes`: the day's change of each share that passes."""
    r.asked.append("the list on screen")
    up, down = sum((c or 0) > 0 for c in changes), sum((c or 0) < 0 for c in changes)
    rows = [Row("Limits", limits), Row("Rose", say.grouped(up)), Row("Fell", say.grouped(down))]
    values = {"all": say.grouped(everyone), "list": title}
    if not changes:
        return _add(r, "MK_PARTICIPATION_001", "NONE", "list", "high", values, {}, rows[:1])
    cls = "ALL_ROSE" if up == len(changes) else "ALL_FELL" if down == len(changes) else "SOME"
    _add(r, "MK_PARTICIPATION_001", cls, "list", "high", values | {"count": say.grouped(len(changes))} | ({"up": say.grouped(up)} if cls == "SOME" else {}), {}, rows)


def shortlist(r: Reading, met: list[list[bool | None]], names: list[str], least: int, need: list[int]) -> None:
    """`met`: the seven checks of each share. `need`: checks that must be met, by place."""
    r.asked.append("the shortlist")
    if not met:
        return r.gaps.append(Gap("MK_SHORTLIST_001", "shortlist", "no share is left after the filters"))
    passed = sum(sum(c is True for c in checks) >= least and all(checks[i] is True for i in need) for checks in met)
    by_number = Counter(sum(c is True for c in checks) for checks in met)
    tally = [(name, sum(c[i] is True for c in met), sum(c[i] is None for c in met)) for i, name in enumerate(names)]
    rows = [Row(f"{n} checks met", say.grouped(by_number[n])) for n in range(len(names), 2, -1)]
    rows += [Row(name, say.grouped(yes), f"no reading for {say.grouped(blank)}" if blank else "") for name, yes, blank in tally]
    if need:
        rows.append(Row("Must be met", say.listed([names[i] for i in need])))
    _add(r, "MK_SHORTLIST_001", "SOME" if passed else "NONE", "list", "high", {"all": say.grouped(len(met)), "met": str(least), "check": min(tally, key=lambda t: t[1])[0]} | ({"count": say.grouped(passed)} if passed else {}), {}, rows)


# ── Structure ──

def condition(r: Reading, name: str | None, since: str | None, decided_by: str, facts: list[str]) -> None:
    r.asked.append("market condition")
    if not name:
        return r.gaps.append(Gap("MS_CONDITION_001", "market condition", "it has not been worked out yet"))
    values = {"since": f" since {say.day(since)}" if since else ""}
    _add(r, "MS_CONDITION_001", "NAMED" if decided_by else "NAMED_ONLY", "condition", "high", values | ({"rule": decided_by} if decided_by else {}), {"name": name}, [Row(f"Fact {i}", f) for i, f in enumerate(facts, 1)])


def condition_days(r: Reading, by: list[dict]) -> None:
    if by:
        most = max(by, key=lambda c: c["days"])
        _add(r, "MS_CONDITION_001", "MOST_DAYS", "condition", "medium", {"days": say.grouped(sum(c["days"] for c in by)), "count": say.grouped(most["days"])}, {"name": most["condition"]},
             [Row(c["condition"], count(c["days"], "day")) for c in sorted(by, key=lambda c: -c["days"])])


def rotation(r: Reading, rows: list[dict], group: str, benchmark: str, timeframe: str, new_bars: int) -> None:
    """`rows` as view.reading gives them, for the group chosen on the page."""
    r.asked.append("rotation")
    rows = sorted((x for x in rows if x["quadrant"] in QUADRANTS), key=lambda x: x["rank"])
    if not rows:
        return r.gaps.append(Gap("MS_ROTATION_001", "rotation", "no index of this group has a reading"))
    n = Counter(x["quadrant"] for x in rows)
    standing = [Row(x["label"], QUADRANTS[x["quadrant"]], f"rank {x['rank']}, {x['price_state'] or 'no price state'}") for x in rows]
    _add(r, "MS_ROTATION_001", "COUNTS", "rotation", "high", {"benchmark": benchmark, "all": str(len(rows))} | {k.lower(): str(n[k]) for k in QUADRANTS}, {"group": group}, standing)
    if len(rows) > 3:
        _add(r, "MS_ROTATION_001", "TOP", "rotation", "medium", {"names": say.listed([x["label"] for x in rows[:3]])}, {}, [Row(x["label"], f"rank {x['rank']}", f"RS-Ratio {x['rs_ratio']:.2f}") for x in rows[:3]], "top")
    if new := [x for x in rows if x["weakening"] == "NEW"]:
        _add(r, "MS_ROTATION_001", "NEW_WEAKENING", "rotation", "medium", {"names": some([x["label"] for x in new]), "bars": count(new_bars, BARS[timeframe])}, {}, [Row(x["label"], f"rank {x['rank']}") for x in new], "new")
    if odd := [x for x in rows if x["quadrant"] == "LEADING" and x["price_state"] in FALLING]:
        _add(r, "MS_ROTATION_001", "AHEAD_FALLING", "conflicts", "high", {"names": some([x["label"] for x in odd]), "benchmark": benchmark}, {}, [Row(x["label"], x["price_state"], f"rank {x['rank']}") for x in odd], "falling")


def one_index(r: Reading, x: dict, since: str | None, ranked: int, benchmark: str) -> None:
    r.asked.append("rotation")
    if x["quadrant"] not in QUADRANTS:
        return r.gaps.append(Gap("MS_ROTATION_001", "rotation", "this index is the benchmark itself", False))
    rows = [Row("RS-Ratio", f"{x['rs_ratio']:.2f}"), Row("RS-Momentum", f"{x['rs_momentum']:.2f}"), Row("Price state", x["price_state"] or "none")]
    _add(r, "MS_ROTATION_001", "ONE", "rotation", "high", {"benchmark": benchmark, "name": x["label"], "since": f" since {say.day(since)}" if since else "", "rank": str(x["rank"]), "all": str(ranked)}, {"quadrant": QUADRANTS[x["quadrant"]]}, rows)
    if x["quadrant"] == "LEADING" and x["price_state"] in FALLING:
        _add(r, "MS_ROTATION_001", "ONE_FALLING", "conflicts", "high", {"benchmark": benchmark}, {"state": x["price_state"]}, rows, "falling")


def members(r: Reading, name: str, against: list[float | None]) -> None:
    """`against`: each member's one-month return less the index's."""
    r.asked.append("members")
    known = [v for v in against if v is not None]
    if not known:
        return r.gaps.append(Gap("MS_BREADTH_INDEX_001", "comparison with its members", "the app does not store the members of this index"))
    ahead = sum(v > 0 for v in known)
    share = ahead / len(known) * 100
    cls = "FEW_MEMBERS" if len(known) < FEW_MEMBERS else "BROAD" if share >= WIDE else "NARROW" if share < THIN else "MIXED"
    rows = [Row("Did better than the index", str(ahead), of(share)), Row("Did not", str(len(known) - ahead))]
    if gone := len(against) - len(known):
        rows.append(Row("Without a month of prices", str(gone)))
    _add(r, "MS_BREADTH_INDEX_001", cls, "breadth", "medium", {"ahead": str(ahead), "members": str(len(known)), "name": name}, {}, rows)


def spells(r: Reading, lasted: list[dict]) -> None:
    r.asked.append("how long a quadrant lasts")
    known = sorted((x for x in lasted if x["quadrant"] in QUADRANTS and x["median_bars"] is not None), key=lambda x: x["median_bars"])
    if len(known) < 2:
        return r.gaps.append(Gap("MS_SPELLS_001", "length of a quadrant", "too little history is stored"))
    rows = [Row(QUADRANTS[x["quadrant"]], f"median {x['median_bars']:g} days", f"{x['spells']} runs, {x['reversed_in_5']:.0f}% over within 5 days") for x in known]
    days = lambda x: count(int(x["median_bars"] + 0.5), "day")  # noqa: E731 — a median of 2.5 days is over within 3
    if known[-1]["median_bars"] <= 5:
        return _add(r, "MS_SPELLS_001", "SHORT", "runs", "high", {"longest": days(known[-1])}, {}, rows)
    _add(r, "MS_SPELLS_001", "VARIED", "runs", "high", {"short": days(known[0]), "long": days(known[-1])}, {"short_name": QUADRANTS[known[0]["quadrant"]], "long_name": QUADRANTS[known[-1]["quadrant"]]}, rows)


# ── Macro ──

@dataclass(frozen=True)
class Series:
    """The last value of one series."""
    label: str
    value: float
    date: str
    old: bool


_RATES = (("REPO", "repo", "cpi_inflation", "repo rate against inflation"), ("BOND", "gsec_10y", "repo", "ten-year yield against the repo rate"), ("US", "gsec_10y", "us_10y", "ten-year yield against the US one"))


def rates(r: Reading, series: dict[str, Series]) -> None:
    for kind, one, two, part in _RATES:
        r.asked.append(part)
        a, b = series.get(one), series.get(two)
        if bad := [n for n, s in ((one, a), (two, b)) if s is None or s.old]:
            r.gaps.append(Gap("MC_RATES_001", part, f"{say.listed([series[n].label if n in series else 'a series' for n in bad])} is {'too old' if any(n in series for n in bad) else 'not stored'}"))
            continue
        gap = round(a.value, 2) - round(b.value, 2)
        cls = kind + ("_SAME" if not round(gap, 2) else "_ABOVE" if gap > 0 else "_BELOW")
        every = {"a": f"{a.value:.2f}%", "b": f"{b.value:.2f}%", "gap": f"{abs(gap):.2f}", "b_date": say.month(b.date)}
        used = [k for k in every if "{" + k + "}" in RULES["MC_RATES_001"].say[cls]]
        _add(r, "MC_RATES_001", cls, "rates", "high" if kind == "REPO" else "medium", {k: every[k] for k in used}, {}, [Row(s.label, f"{s.value:.2f}%", say.day(s.date)) for s in (a, b)], kind)


def _crore(v: float) -> str:
    return f"₹{say.grouped(abs(v))} crore"


def flows(r: Reading, what: str, days: list[tuple[str, float]], old: bool, biggest: list[tuple[str, float]], cfg: dict[str, float], least: int = 5) -> None:
    """`days`: day and net amount in ₹ crore, oldest first. `biggest`: sectors with the largest flows either way."""
    r.asked.append(f"foreign money in {what}")
    days = days[-int(cfg["mc_flow_days"]):]
    if len(days) < least or old:
        return r.gaps.append(Gap("MC_FLOWS_001", f"foreign money in {what}", "the last stored day is too old" if days and old else f"fewer than {least} days are stored"))
    total, sign = sum(v for _, v in days), days[-1][1] > 0
    into = sum(v > 0 for _, v in days)
    rows = [Row(f"Sum of {len(days)} days", say.signed(total), "₹ crore"), Row("Days with more in than out", str(into)), Row("Days with more out than in", str(sum(v < 0 for _, v in days))), Row("Last day", say.signed(days[-1][1]), f"₹ crore, {say.day(days[-1][0])}")]
    rows += [Row(s, say.signed(v), "₹ crore, last reports by sector") for s, v in biggest]
    run = next((i for i, (_, v) in enumerate(reversed(days)) if v == 0 or (v > 0) != sign), len(days))
    if total:
        _add(r, "MC_FLOWS_001", "NET_IN" if total > 0 else "NET_OUT", "flows", "high" if what == "shares" else "medium", {"amount": _crore(total), "days": str(len(days)), "end": say.day(days[-1][0])}, {"what": what}, rows, what)
    if run >= least:
        _add(r, "MC_FLOWS_001", "RUN_IN" if sign else "RUN_OUT", "flows", "medium", {"run": str(run)}, {"what": what}, [Row("First of these days", say.day(days[-run][0]))], what + " run")


def rupee(r: Reading, points: list[tuple[str, float]], start: str | None, old: bool) -> None:
    """Rupees per dollar over the same days as the flows."""
    inside = [p for p in points if start and p[0] >= start]
    if old or len(inside) < 2 or round(inside[0][1], 2) == round(inside[-1][1], 2):
        return
    (first, before), (last, now) = inside[0], inside[-1]
    _add(r, "MC_FLOWS_001", "RUPEE_WEAKER" if now > before else "RUPEE_STRONGER", "flows", "medium", {"now": f"₹{now:.2f}", "end": say.day(last), "before": f"₹{before:.2f}", "start": say.day(first)}, {},
         [Row("Change", say.signed_pct(now / before - 1, 2))], "rupee")


def old_readings(r: Reading, series: list[Series]) -> None:
    gone = sorted((s for s in series if s.old), key=lambda s: s.date)
    if not gone:
        return _add(r, "MC_FRESHNESS_001", "NONE", "old", "low", {}, {}, [Row("Readings", str(len(series)))])
    _add(r, "MC_FRESHNESS_001", "SOME", "old", "medium", {"names": some([f"{s.label} ({say.month(s.date)})" for s in gone])}, {}, [Row(s.label, say.day(s.date)) for s in gone])


def results(r: Reading, on: str, stocks: list[dict], today: str) -> None:
    """`stocks` as the page's day table has them. Whether one is held is not read here: it stays on the page."""
    r.asked.append("results")
    if not stocks:
        return r.gaps.append(Gap("RC_RESULTS_001", "results", f"no company is listed for {say.day(on)}", False))
    n, day = len(stocks), say.day(on)
    if on >= today:
        return _add(r, "RC_RESULTS_001", "DUE", "results", "medium", {"count": f"{n} {'company is' if n == 1 else 'companies are'}", "day": day}, {}, [Row("With an estimate", str(sum(s["eps_estimate"] is not None for s in stocks)))])
    done = [s for s in stocks if s["status"] == "DONE" and s["actual_eps"] is not None]
    known = [s["eps_surprise_pct"] for s in done if s["eps_surprise_pct"] is not None]
    if not done:
        return _add(r, "RC_RESULTS_001", "WAITING", "results", "medium", {"count": str(n), "day": day}, {}, [Row("Waiting", str(n))])
    rows = [Row("Reported", str(len(done)), f"of {n}"), Row("Comparable", str(len(known)))]
    values = {"reported": str(len(done)), "count": str(n), "day": day}
    if not known:
        return _add(r, "RC_RESULTS_001", "REPORTED_ONLY", "results", "medium", values, {}, rows)
    ahead = sum(v > 0 for v in known)
    _add(r, "RC_RESULTS_001", "REPORTED", "results", "medium", values | {"comparable": str(len(known)), "ahead": str(ahead)}, {},
         [*rows, Row("Ahead of the estimate", str(ahead)), Row("Behind it", str(sum(v < 0 for v in known)))])
