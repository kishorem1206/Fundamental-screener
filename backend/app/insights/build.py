"""Turns a page's findings into the record the panel shows: ids, links, sections, limits and a fingerprint."""
from __future__ import annotations

import hashlib
from dataclasses import asdict
from datetime import datetime

from . import render as say
from . import settings
from .contract import RECORD_VERSION, Finding, Gap, Page, Reading, Source
from .registry import RULES, SECTIONS
from .rules import shared

WEIGHTS = ("high", "medium", "low")
MOST_MEANINGS = 2
PRIVATE = ("pf.", "fno.my.", "fno.strategy")  # pages with the person's own holdings, orders or trades: fixed text only


# What is not compared with the past, by the part of a gap.
UNPLACED = {"size words": "No change is called usual or unusual here", "past levels": "Levels are not compared with the past here"}


def _unplaced(gaps: list[Gap]) -> list[str]:
    """Why nothing is called usual. One sentence when changes and levels have the same reason."""
    why = {part: next((g.reason for g in gaps if g.part == part), None) for part in UNPLACED}
    if len(set(why.values())) == 1:
        return [f"Nothing is called usual or unusual here: {reason}." for reason in set(why.values()) if reason]
    return [f"{UNPLACED[part]}: {reason}." for part, reason in why.items() if reason]


def _lowered(grade: str, live: bool) -> str:
    """A running count or an open session lowers a rule by one grade."""
    return {"A": "B", "B": "C"}.get(grade, grade) if live else grade


def record(page: Page, reading: Reading, sources: list[Source], cfg: dict[str, float], now: datetime, behind: int = 0, limits: list[str] | None = None) -> dict:
    ctx, order = {"instrument": page.instrument, "window": page.window}, SECTIONS[page.id]
    names = [name for name, _ in order]
    findings = sorted((f for f in reading.findings if f.part != "limits"), key=lambda f: (names.index(f.part), WEIGHTS.index(f.weight)))
    for i, f in enumerate(findings, 1):
        f.id = f"F{i}"
    links = shared.conflicts(findings)
    text = lambda f: say.fill(RULES[f.rule].say[f.cls], f, ctx)  # noqa: E731
    for link in links:
        if link["kind"] == "conflicts" and (own := next((f for f in findings if f.id == link["told_by"]), None)):
            own.part = "conflicts"  # its own sentence already states both sides

    fixed = [f for f in reading.findings if f.part == "limits"]
    fixed += [f for f in (*shared.freshness(sources, behind, cfg), shared.coverage(reading.asked, reading.gaps, cfg)) if f]
    said = [text(f) for f in fixed] + (limits or [])
    said += _unplaced(reading.gaps)
    said += [f"The {g.part} is not given: {g.reason}." for g in reading.gaps if not g.missing and g.part not in UNPLACED]

    top = sorted(findings, key=lambda f: WEIGHTS.index(f.weight))
    means = list(dict.fromkeys(m for f in top if f.weight != "low" and (m := RULES[f.rule].means)))[:MOST_MEANINGS]
    against = {f.id: [i for link in links if link["kind"] == "conflicts" and f.id in link["of"] for i in link["of"] if i != f.id] for f in findings}
    shape = [(f.rule, RULES[f.rule].version, f.cls, f.about, f.part) for f in findings]
    private = page.id.startswith(PRIVATE) or any(RULES[f.rule].private for f in findings)
    return {
        "page": page.id, "record_version": RECORD_VERSION, "method": settings.version(cfg), "title": page.title, "instrument": page.instrument, "head": page.head,
        "scope": "private" if private else "public", "filters": page.filters, "ctx": ctx, "data_timestamp": page.data_timestamp, "data_time": say.moment(page.data_timestamp), "live": page.live,
        "made_at": now.isoformat(timespec="seconds"), "sources": [asdict(s) for s in sources],
        "findings": [_shown(f, text(f), against[f.id], page.live) for f in findings],
        "sections": [{"id": name, "title": title, "findings": ids} for name, title in order if (ids := [f.id for f in findings if f.part == name])],
        "links": [{"kind": link["kind"], "of": link["of"]} for link in links], "means": means, "limits": list(dict.fromkeys(said)),
        "not_said": [asdict(g) for g in reading.gaps],
        "fingerprint": hashlib.sha1(repr((page.id, shape)).encode()).hexdigest()[:16],
    }


def _shown(f: Finding, text: str, against: list[str], live: bool) -> dict:
    r = RULES[f.rule]
    return {"id": f.id, "rule": f.rule, "rule_version": r.version, "class": f.cls, "part": f.part, "weight": f.weight, "grade": _lowered(f.grade, live), "about": f.about,
            "text": text, "limit": r.limit, "against": against, "values": f.values, "words": f.words, "evidence": [asdict(row) for row in f.evidence]}
