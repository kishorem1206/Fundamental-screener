"""How much each person actually uses the app.

The browser (frontend/src/app/usage.ts) counts time only while the tab is visible and the person
has moved, typed, clicked or scrolled in the last two minutes, and reports it about once a
minute with the page they were on. The server never credits more than the wall-clock time
since that person's previous report, so an inflated report cannot add time. Seconds are
kept per day, hour (IST) and page in `auth_usage`.
"""
from __future__ import annotations

import time
from collections import defaultdict
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import func, text
from sqlalchemy.orm import Session

from app.infrastructure.database.models import AuthUsage, AuthUser

IST = ZoneInfo("Asia/Kolkata")
MAX_REPORT = 120     # seconds one report may carry
_SLACK = 5
_last: dict[int, float] = {}

SECTIONS = {
    "combined": "Combined Score", "explore": "Full Analysis", "quick": "Quick Screener", "canslim": "CANSLIM", "stages": "Stage Screener",
    "trendlines": "Trendline Pressure", "technical": "Technical Screener", "setups": "Setups", "opportunities": "Opportunities", "assistant": "AI Assistant", "portfolio": "Portfolio",
    "market": "Market Structure", "macro": "Market & Macro", "daily": "Daily Market Intelligence", "fno": "F&O", "assumptions": "Assumptions", "admin": "Admin", "jobs": "Background jobs", "analysis": "Analysis report",
}


def credit(db: Session, user_id: int, seconds: int, section: str) -> int:
    """Adds the reported active seconds (capped by the time since this person's last report) to this hour's row."""
    now = time.monotonic()
    since = now - _last[user_id] + _SLACK if user_id in _last else 60
    _last[user_id] = now
    given = int(max(0, min(seconds, MAX_REPORT, since)))
    if not given:
        return 0
    section = section if section in SECTIONS else "other"
    at = datetime.now(IST)
    db.execute(text(
        "insert into auth_usage (user_id, day, hour, section, seconds) values (:u, :d, :h, :s, :n) "
        "on conflict (user_id, day, hour, section) do update set seconds = auth_usage.seconds + excluded.seconds"),
        {"u": user_id, "d": at.date(), "h": at.hour, "s": section, "n": given})
    db.commit()
    return given


def report(db: Session, days: int = 30) -> dict:
    """Per person: active time today, this week, the period and all time; days active; the busiest
    hours; the pages used; and one value per day of the period for a chart."""
    today = datetime.now(IST).date()
    start = today - timedelta(days=days - 1)
    rows = db.query(AuthUsage).filter(AuthUsage.day >= start).all()
    all_time = dict(db.query(AuthUsage.user_id, func.sum(AuthUsage.seconds)).group_by(AuthUsage.user_id).all())
    first_last = {u: (a, b) for u, a, b in db.query(AuthUsage.user_id, func.min(AuthUsage.day), func.max(AuthUsage.day)).group_by(AuthUsage.user_id)}
    per_day: dict[int, dict[date, int]] = defaultdict(lambda: defaultdict(int))
    per_hour: dict[int, list[int]] = defaultdict(lambda: [0] * 24)
    per_section: dict[int, dict[str, int]] = defaultdict(lambda: defaultdict(int))
    for r in rows:
        per_day[r.user_id][r.day] += r.seconds
        per_hour[r.user_id][r.hour] += r.seconds
        per_section[r.user_id][r.section] += r.seconds
    people = []
    for u in db.query(AuthUser).filter(AuthUser.status != "rejected").order_by(AuthUser.id):
        daily = per_day.get(u.id, {})
        period = sum(daily.values())
        active_days = sum(1 for s in daily.values() if s >= 60)
        first, last = first_last.get(u.id, (None, None))
        people.append({
            "id": u.id, "email": u.email, "name": u.name, "role": u.role, "status": u.status,
            "today": daily.get(today, 0), "week": sum(s for d, s in daily.items() if d > today - timedelta(days=7)),
            "period": period, "all_time": int(all_time.get(u.id) or 0), "active_days": active_days,
            "average_active_day": round(period / active_days) if active_days else 0,
            "first_day": first.isoformat() if first else None, "last_day": last.isoformat() if last else None,
            "daily": [daily.get(start + timedelta(days=i), 0) for i in range(days)],
            "hours": per_hour.get(u.id, [0] * 24),
            "sections": sorted(({"section": SECTIONS.get(k, "Other"), "seconds": v} for k, v in per_section.get(u.id, {}).items()),
                               key=lambda x: -x["seconds"]),
        })
    return {"days": days, "start": start.isoformat(), "end": today.isoformat(), "people": people}
