"""Rupee amounts in the Indian grouping the screens use: ₹1,37,993 Cr, not ₹137,993 Cr."""
from __future__ import annotations

from app.fundamental.calculations.display import half_up


def grouped(value: float, decimals: int = 0) -> str:
    """12345678.9 -> "1,23,45,679"."""
    value = half_up(value, decimals)
    sign, text = ("−" if value < 0 else ""), f"{abs(value):.{decimals}f}"
    whole, _, frac = text.partition(".")
    if len(whole) > 3:
        head, tail = whole[:-3], whole[-3:]
        pairs = []
        while head:
            pairs.insert(0, head[-2:])
            head = head[:-2]
        whole = ",".join([*pairs, tail])
    return sign + whole + (f".{frac}" if frac else "")


def crore(value: float, decimals: int = 0) -> str:
    """₹ crore: crore(-8855.2) -> "−₹8,855 Cr"."""
    text = grouped(value, decimals)
    return f"−₹{text[1:]} Cr" if text.startswith("−") else f"₹{text} Cr"
