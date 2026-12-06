"""How old the data behind an assistant answer is (plan Phase 6).

Tools record the date of what they read (`stamp`); the reply then ends with a line the code writes, never the
model: "(data as of 4 Dec 2026)", naming each kind when kinds differ, and saying when one is older than its
policy allows. Ages are in calendar days, so a weekend and a market holiday fit inside the price policy.
Nothing is stamped when the date is not known (a live quote, a scan of a named index read live from Yahoo).
"""
from __future__ import annotations

from datetime import date, datetime

from sqlalchemy import text

from app.logger import logger

# kind -> (label, the most days old it may be before the note says so)
POLICY = {
    "prices": ("prices", 4),             # daily bars from the nightly job: a weekend and a holiday
    "scores": ("scores", 4),             # framework, CANSLIM, stage and trendline scores, refreshed nightly
    "full_analysis": ("full analysis", 30),
}


def _day(value) -> date | None:
    if value is None:
        return None
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    try:
        return date.fromisoformat(str(value)[:10])
    except ValueError:
        return None


def stamp(turn: dict, kind: str, as_of) -> None:
    """Record that this turn used data of `kind` dated `as_of`; a kind keeps its oldest and newest date."""
    day = _day(as_of)
    if day is None or kind not in POLICY:
        return
    seen = turn.setdefault("as_of", {})
    low, high = seen.get(kind, (day, day))
    seen[kind] = (min(low, day), max(high, day))


def latest_price_day(db) -> date | None:
    """The newest daily bar in the price store (what an All Stocks scan reads)."""
    try:
        return _day(db.execute(text("select max(bar_date) from price_bars_daily")).scalar())
    except Exception as e:  # noqa: BLE001 — a missing date only means no note
        logger.debug("assistant: no price date", error=str(e))
        return None


def _show(day: date) -> str:
    return f"{day.day} {day:%b %Y}"


def note(turn: dict, today: date | None = None) -> str:
    """The line the reply ends with, or "" when no tool this turn read dated data."""
    seen = turn.get("as_of") or {}
    if not seen:
        return ""
    today = today or date.today()
    old = [POLICY[k][0] for k, (low, _) in seen.items() if (today - low).days > POLICY[k][1]]

    def span(low: date, high: date) -> str:
        return _show(low) if low == high else f"{_show(low)} to {_show(high)}"

    if len(set(seen.values())) == 1:
        text_ = f"data as of {span(*next(iter(seen.values())))}"
    else:
        text_ = "data as of " + ", ".join(f"{POLICY[k][0]} {span(*d)}" for k, d in sorted(seen.items(), key=lambda x: x[1]))
    if old:
        text_ += f"; {' and '.join(old)} older than usual"
    return f"({text_})"
