"""One way of rounding a figure for a reader (user, 26 Dec 2026): a tie goes away from zero, judged on the figure as written in decimals.

Python's `round` takes a tie to the even digit and reads 12.35 as the 12.3499… the computer holds; the browser's `toFixed` does the second
only. So sales up from ₹48 Cr to ₹75 Cr, exactly 56.25%, were 56.3% in the table and 56.2% in the commentary beside it. The page has the
same rule in frontend/src/shared/lib/display.ts. Rounding is for display only: nothing is calculated from a rounded figure."""
from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal


def half_up(value: float, digits: int = 0) -> float:
    """The figure as shown, as a number: half_up(56.25, 1) is 56.3, half_up(-56.25, 1) is -56.3."""
    out = float(Decimal(repr(float(value))).quantize(Decimal(1).scaleb(-digits), rounding=ROUND_HALF_UP))
    return out or 0.0       # never -0.0


def shown(value: float | None, digits: int = 1, unit: str = "", signed: bool = False) -> str | None:
    """The canonical text of a figure: shown(156.3636, 1, "%") is "156.4%". None stays None: a missing figure is not a zero."""
    if value is None:
        return None
    return f"{half_up(value, digits):{'+' if signed else ''}.{digits}f}{unit}"
