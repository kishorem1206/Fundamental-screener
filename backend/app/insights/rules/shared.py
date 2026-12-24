"""Rules every page uses: how old the figures are, how much is there, how far the price moved, what a list holds and what disagrees."""
from __future__ import annotations

from collections import Counter
from collections.abc import Collection

from .. import render as say
from ..contract import Finding, Gap, Row, Source
from ..registry import PAIRS

YEAR = 252  # sessions, for turning yearly volatility into a usual move


def freshness(sources: list[Source], behind: int, cfg: dict[str, float]) -> list[Finding]:
    """`behind` counts sessions finished after the newest figures; 0 when an older day was asked for on purpose."""
    dated = [s for s in sources if s.as_of]
    rows = [Row(s.name, say.moment(s.as_of) if s.as_of else "no date", "running" if s.provisional else "") for s in sources]
    make = lambda cls, values, words=None: Finding("SH_FRESHNESS_001", cls, "limits", "medium", "A", values, words or {}, rows)  # noqa: E731
    out = [make("UNKNOWN", {}, {"source": s.name}) for s in sources if not s.as_of]
    if not dated:
        return out
    if all(s.dated for s in dated):
        return [*out, make("DATED", {"dates": say.listed([f"{s.name} of {say.day(s.as_of)}" for s in dated])})]
    main = dated[0]
    if len({s.as_of[:10] for s in dated}) > 1:
        out.append(make("MIXED_DATES", {"dates": say.listed([f"{s.name} {say.short_day(s.as_of)}" for s in dated])}))
    if behind > cfg["stale_sessions"]:
        out.append(make("STALE", {"as_of": say.moment(main.as_of), "behind": str(behind)}, {"source": main.name}))
    else:
        out.append(make("PROVISIONAL" if main.provisional else "FINAL", {"as_of": say.moment(main.as_of)}, {"source": main.name}))
    return out


def coverage(asked: list[str], gaps: list[Gap], cfg: dict[str, float]) -> Finding | None:
    """Silent when nothing is missing. A reading that means nothing here is not missing."""
    gone = list(dict.fromkeys(g.part for g in gaps if g.missing))
    if not gone:
        return None
    total = max(len(set(asked)), len(gone))
    thin = (total - len(gone)) / total * 100 < cfg["coverage_thin_pct"]
    return Finding("SH_COVERAGE_001", "THIN" if thin else "PARTIAL", "limits", "medium", "A", {"missing": str(len(gone)), "asked": str(total)}, {"names": say.listed(gone)})


def price_window(start: float | None, end: float | None, volatility: float | None, sessions: float, window: str, cfg: dict[str, float]) -> Finding | None:
    """`volatility` is yearly, as a fraction. `sessions` is the length of the window, a part of 1 within a day."""
    if not start or end is None:
        return None
    moved = end / start - 1
    usual = volatility / YEAR ** 0.5 * sessions ** 0.5 if volatility and sessions > 0 else None
    way = "ROSE" if moved > 0 else "FELL"
    if moved == 0 or (usual and abs(moved) < cfg["price_little"] * usual):
        cls = "LITTLE_CHANGED"
    else:
        cls = way + ("_LARGE" if usual and abs(moved) >= cfg["price_large"] * usual else "")
    values = {"start": say.grouped(start, 2), "end": say.grouped(end, 2), "pct": say.pct(moved, 2), "pct_signed": say.signed_pct(moved, 2)}
    values = {k: v for k, v in values.items() if k != ("pct" if cls == "LITTLE_CHANGED" else "pct_signed")}
    rows = [Row("Start", say.grouped(start, 2)), Row("End", say.grouped(end, 2)), Row("Change", say.signed_pct(moved, 2))]
    if usual:
        rows.append(Row("Usual move for this time", say.pct(usual, 2), f"this one is {abs(moved) / usual:.1f} times that"))
    return Finding("SH_PRICE_WINDOW_001", cls, "overview", "high", "A", values, {}, rows, window=window)


def list_mix(classes: list[str | None], everyone: int, cfg: dict[str, float]) -> Finding:
    """`classes` holds the class of each row that passes the filters, None where it is not rated."""
    counts = Counter(c or "not rated" for c in classes).most_common()
    n, values = len(classes), {"shown": say.grouped(len(classes)), "all": say.grouped(everyone)}
    rows = [Row(name, say.grouped(c), say.pct(c / n)) for name, c in counts]
    if n == 0:
        return Finding("SH_LIST_MIX_001", "EMPTY", "list", "high", "A")
    if n < cfg["list_few_rows"]:
        return Finding("SH_LIST_MIX_001", "TOO_FEW", "list", "high", "A", values, {}, rows)
    group, count = counts[0]
    cls = "ALL_SAME" if count == n else "MOSTLY" if count / n * 100 >= cfg["list_mostly_pct"] else "MIXED"
    if cls != "ALL_SAME":
        values["count"] = say.grouped(count)
    figure = any(c.isdigit() for c in group)  # a name such as "Stage 2" is a value, because words hold no digits
    return Finding("SH_LIST_MIX_001", cls, "list", "high", "A", values | ({"group": group} if figure else {}), {} if figure else {"group": group}, rows)


def list_sectors(shown: list[str | None], everyone: list[str | None], filtered_by_sector: bool, cfg: dict[str, float], whole: str = "all stocks") -> list[Finding]:
    """Sectors with at least twice their usual share, largest first. `everyone` is the index chosen on the page, or all stocks; `whole` names it. Stocks without a sector are left out of both shares."""
    here, there = Counter(s for s in shown if s), Counter(s for s in everyone if s)
    n, total = sum(here.values()), sum(there.values())
    if filtered_by_sector or n < cfg["list_few_rows"]:
        return []
    out = []
    for sector, count in here.most_common():
        share, usual = count / n, there[sector] / total
        if count >= cfg["sector_rows"] and usual and share / usual >= cfg["sector_times"]:
            rows = [Row("In this list", say.pct(share), f"{count} of {n}"), Row(f"In {whole}", say.pct(usual), f"{there[sector]} of {total}")]
            out.append(Finding("SH_LIST_SECTOR_001", "OVER_REPRESENTED", "list", "medium", "B", {"share": say.pct(share), "usual": say.pct(usual), "whole": whole}, {"sector": sector}, rows))
    return out


def conflicts(findings: list[Finding]) -> list[dict]:
    """Links between findings that already have ids. Only the pairs in the registry are compared."""
    out = []
    for p in PAIRS:
        for a in (f for f in findings if f.rule == p.first):
            for b in (f for f in findings if f.rule == p.second):
                fits = any(a.cls.startswith(x) and b.cls.startswith(y) for x, y in p.when)
                if fits and "C" not in (a.grade, b.grade) and a.window == b.window and (a.about == b.about or not p.same_side):
                    out.append({"kind": p.kind, "of": [a.id, b.id], "told_by": b.id if p.told_by == b.rule else a.id if p.told_by == a.rule else None})
    return out


def report_gate(check: dict | None, figures: Collection[str]) -> tuple[set[str], list[Finding], list[str]]:
    """Figures to take out before any rule reads them, the finding that says so, and a limit when nothing was checked."""
    if not check:
        return set(), [], ["These figures have not been checked against a second source yet."]
    bad = [c for c in check.get("checks", []) if c.get("status") == "MISMATCH" and c.get("figure") in figures]
    if not bad:
        return set(), [], []
    names = [c["figure"] for c in bad]
    rows = [Row(c["figure"], ", ".join(f"{k}: {v}" for k, v in (c.get("values") or {}).items())) for c in bad]
    text = say.listed(names) + (" is" if len(names) == 1 else " are")
    return set(names), [Finding("SH_REPORT_GATE_001", "HELD_BACK", "limits", "high", "A", {"figures": text}, {}, rows)], []
