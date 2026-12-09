"""R12: score history. The month grid, point-in-time lookups (a month never sees a later week's value) and the 1- and
3-year changes."""
from datetime import date

from app.fundamental.framework import trajectory as tj


def test_month_ends_then_today():
    ends = tj.month_ends(date(2026, 3, 15), 3)
    assert ends == [date(2025, 12, 31), date(2026, 1, 31), date(2026, 2, 28), date(2026, 3, 15)]


def test_lookups_never_look_ahead():
    weeks = [(date(2026, 1, 2), 1), (date(2026, 1, 30), 2), (date(2026, 2, 6), 3)]
    assert tj._last_on_or_before(weeks, date(2026, 1, 31)) == 2          # 6 Feb is after the month-end
    assert tj._last_on_or_before(weeks, date(2025, 12, 31)) is None
    assert tj._last_on_or_before(weeks, date(2026, 2, 28)) == 3


def test_changes():
    rows = [{"month": f"m{i}", "quality": 80 + i * 0.1, "pe_z": -1 + i * 0.01, "pb_z": None, "close": 100 + i} for i in range(40)]
    one = tj._change(rows, 12)
    assert one["from"] == "m27" and one["quality"] == 1.2 and one["pe_z"] == 0.1 and one["pb_z"] is None
    assert one["price_pct"] == round((139 / 127 - 1) * 100, 1)
    assert tj._change(rows[:10], 12) is None
