"""How figures, times and sentences are written: Indian grouping, lakh and crore, a real minus sign, times as on the F&O pages."""
from __future__ import annotations

from datetime import date, datetime
from types import SimpleNamespace

from .contract import Finding

MINUS = "−"


def grouped(v: float, d: int = 0) -> str:
    """1234567.5 -> 12,34,568. A figure that rounds to zero carries no sign."""
    text = f"{abs(v):.{d}f}"
    whole, _, rest = text.partition(".")
    head, tail = whole[:-3], whole[-3:]
    parts = [head[max(i - 2, 0):i] for i in range(len(head), 0, -2)][::-1]
    return (MINUS if v < 0 and float(text) else "") + ",".join([*parts, tail]) + (f".{rest}" if rest else "")


def signed(v: float, d: int = 0) -> str:
    text = grouped(v, d)
    return text if text.startswith(MINUS) or not float(f"{abs(v):.{d}f}") else "+" + text


def shares(v: float) -> str:
    """A size without its sign: 3.73 crore, 76.6 lakh, 45,500."""
    v = abs(v)
    return f"{v / 1e7:.2f} crore" if round(v / 1e5, 1) >= 100 else f"{v / 1e5:.1f} lakh" if v >= 1e5 else grouped(v)


def pct(v: float, d: int = 1) -> str:
    """A share given as a fraction, without its sign. A real but tiny one does not read as zero."""
    low = 10 ** -d
    return f"under {low:.{d}f}%" if 0 < abs(v) * 100 < low / 2 else f"{abs(v) * 100:.{d}f}%"


def signed_pct(v: float, d: int = 1) -> str:
    return signed(v * 100, d) + "%"


def strike(v: float) -> str:
    return grouped(v, 0 if float(v).is_integer() else 2)


def day(iso: str) -> str:
    d = date.fromisoformat(iso[:10])
    return f"{d.day} {d:%b %Y}"


def short_day(iso: str) -> str:
    d = date.fromisoformat(iso[:10])
    return f"{d.day} {d:%b}"


def clock(iso: str) -> str:
    t = datetime.fromisoformat(iso)
    return f"{t.hour % 12 or 12}:{t.minute:02d} {'am' if t.hour < 12 else 'pm'}"


def moment(iso: str) -> str:
    """A day, or a day and a time."""
    return day(iso) if len(iso) == 10 else f"{short_day(iso)}, {clock(iso)}"


def listed(names: list[str]) -> str:
    return names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1] if names else ""


def fill(template: str, f: Finding, ctx: dict[str, str]) -> str:
    """The sentence with its figures."""
    return template.format(ctx=SimpleNamespace(**ctx), **f.words, **f.values)


def blanked(template: str, f: Finding, ctx: dict[str, str]) -> str:
    """The sentence as a model would get it: words filled in, every figure left as a blank such as {F2.net}."""
    names = SimpleNamespace(**{k: f"{{ctx.{k}}}" for k in ctx})
    return template.format(ctx=names, **f.words, **{k: f"{{{f.id}.{k}}}" for k in f.values})
