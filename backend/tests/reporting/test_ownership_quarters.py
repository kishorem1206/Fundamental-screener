"""Shareholding filings as the report shows them: dates are stored as text, and not every filing is at a quarter's end."""
from __future__ import annotations

from app.reporting.research_context import _quarters


def test_a_first_filing_between_quarters_is_the_listing():
    rows, change = _quarters([("2026-09-30", 74.9, 5.0, 10.1), ("2026-07-31", 75.5, 4.0, 9.0)], "2026-07-31")
    assert [r["at_listing"] for r in rows] == [False, True] and rows[0]["public"] == 10.0 and change is None


def test_a_later_one_is_not_and_the_year_is_counted_by_date():
    """Adani Enterprises filed for 2026-07-31 too: the fifth row back is nine months ago, not a year."""
    dates = ["2026-09-30", "2026-07-31", "2026-06-30", "2026-03-31", "2025-12-31", "2025-09-30", "2025-06-30"]
    rows, change = _quarters([(d, 70.0 + i, 10.0, 5.0) for i, d in enumerate(dates)], "2017-06-30")
    assert rows[1]["between_quarters"] and not rows[1]["at_listing"]
    assert change["from"] == "2025-09-30" and change["promoter"] == -5.0


def test_a_missing_quarter_gives_no_change_over_a_year():
    assert _quarters([("2026-09-30", 70.0, 1.0, 1.0), ("2026-03-31", 71.0, 1.0, 1.0)], "2017-06-30")[1] is None
    assert _quarters([], None) == ([], None)
