"""Every threshold the rules use, with its default, allowed range and meaning, in the pattern of convergence/settings.py.
Where each came from (the app, a definition, a measurement or a choice) stands beside the rule in registry.py."""
from __future__ import annotations

import hashlib

METHOD_VERSION = "1.0"

# key: (default, lowest allowed, highest allowed, group, label)
DEFAULTS: dict[str, tuple[float, float, float, str, str]] = {
    "stale_sessions": (1, 1, 10, "Shared", "Finished sessions the figures may be behind before they are called old"),
    "coverage_thin_pct": (70, 50, 95, "Shared", "Under this share of readings made, coverage is thin, %"),
    "price_little": (0.32, 0.1, 1, "Shared", "A price move under this part of the usual one is little changed"),
    "price_large": (1.64, 1, 3, "Shared", "A price move of this many usual ones is large"),
    "list_few_rows": (20, 5, 100, "Shared", "Fewer rows than this and a list is not described"),
    "list_mostly_pct": (50, 34, 90, "Shared", "One class holding this share is most of the list, %"),
    "sector_times": (2, 1.2, 5, "Shared", "A sector stands out at this many times its usual share"),
    "sector_rows": (5, 2, 20, "Shared", "Rows a sector needs before it is named"),
    "oi_little_pct": (1, 0.1, 5, "Open interest", "A net change under this share of the starting open interest is little changed, %"),
    "oi_far": (0.5, 0.2, 0.9, "Open interest", "Balance from which one side moved far more (0.5 is three times the other)"),
    "oi_even": (0.1, 0.02, 0.3, "Open interest", "Balance under which both sides moved about the same (0.1 is 1.2 times)"),
    "oi_few_strikes": (10, 5, 30, "Open interest", "Fewer strikes than this and shares of additions are not given"),
    "oi_past_days": (60, 30, 250, "Open interest", "Past days needed before a size is called usual"),
    "oi_named_pct": (10, 3, 30, "Open interest", "Share of a side's additions from which a strike is named, %"),
    "oi_closed_pct": (5, 1, 25, "Open interest", "Closed positions from this share of the starting count are mentioned, %"),
    "oi_short_minutes": (15, 5, 60, "Open interest", "Minutes at the end that are compared with the whole window"),
    "oi_day_done": (925, 900, 930, "Open interest", "Minute of the day from which a session counts as complete (925 is 3:25 pm)"),
    "oi_history_days": (731, 366, 1827, "Open interest", "Calendar days of past closes that a day is compared with"),
    "oi_mostly_pct": (75, 60, 95, "Open interest", "Share of a side's additions on one side of the price from which they are mostly there, %"),
    "oi_lead_pct": (5, 1, 20, "Open interest", "Lead a strike needs over the next before it is called the largest, % of its own open interest"),
    "oi_total_strikes": (15, 8, 40, "Open interest", "Strikes with open interest needed before the share of the top three is given"),
    "pcr_little": (0.02, 0.01, 0.2, "Open interest", "The put-call ratio moving less than this is little changed"),
    "pattern_price_pct": (1, 0.25, 5, "Open interest", "Price change needed before price and open interest are read together, %"),
    "pattern_oi_pct": (3, 0.5, 15, "Open interest", "Open interest change needed before price and open interest are read together, %"),
    "oi_line_pct": (5, 1, 25, "Open interest", "Change a line needs before it is named, %"),
    "oi_span_days": (20, 5, 60, "Open interest", "Days a period needs before its futures readings are counted"),
    "oi_span_read": (5, 2, 20, "Open interest", "Days with a clear reading needed before the most common one is named"),
    "vix_little": (0.25, 0.05, 2, "Open interest", "India VIX moving less than this many points is little changed"),
    "vix_past_days": (60, 30, 250, "Open interest", "Past closes needed to place India VIX in its year"),
}


def defaults() -> dict[str, float]:
    return {k: float(v[0]) for k, v in DEFAULTS.items()}


def version(cfg: dict[str, float]) -> str:
    """"1.0" on the defaults; "1.0-ab12cd" when any value differs."""
    changed = sorted((k, v) for k, v in cfg.items() if v != DEFAULTS[k][0])
    return METHOD_VERSION + (f"-{hashlib.sha1(repr(changed).encode()).hexdigest()[:6]}" if changed else "")
