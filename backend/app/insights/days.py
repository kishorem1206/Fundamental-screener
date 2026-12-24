"""Trading days: which are closed, and how many lie between two dates."""
from __future__ import annotations

import json
from collections.abc import Collection
from datetime import date, timedelta

from app.fno import DATA


def closed_days() -> Collection[str]:
    """NSE's holidays as the F&O side keeps them. Empty when it has not read them yet."""
    try:
        return json.loads((DATA / "calendar.json").read_text()).get("holidays", {}).get("data", {})
    except (FileNotFoundError, ValueError):
        return {}


def sessions_since(day: str, today: date, closed: Collection[str]) -> int:
    """Trading days after `day` and before today."""
    first = date.fromisoformat(day)
    days = (first + timedelta(days=n) for n in range(1, (today - first).days))
    return sum(d.weekday() < 5 and d.isoformat() not in closed for d in days)
