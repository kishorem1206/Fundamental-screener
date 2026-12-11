"""The hard rules (EWF, F&P). Each check returns the numbers it looked at, so the page can say why a count stands or
fails. Prices are wicks: highs for swing highs, lows for swing lows.

Impulse (points p0 … pm, s = +1 rising, −1 falling; the last point is the running leg's extreme):
  W2 stays inside the start of W1                 s·(p2 − p0) > 0
  W3 goes beyond the end of W1                     s·(p3 − p1) > 0                  once W3 is complete (m ≥ 4)
  W4 stays out of W1's territory                   s·(p4 − p1) > 0                  except in a contracting diagonal
  W3 is not the shortest of 1, 3, 5                fails when W3 < W1 and W5 > W3   (while W5 runs: a cap on W5)
Corrections (A from p0 to p1, direction sc):
  zigzag: B stays inside the start of A            B < 90 % of A makes a zigzag; a B of 90–161.8 % makes a flat
  any: B no larger than 161.8 % of A               beyond it, that A was no correction's A
A diagonal is the one exception to the overlap rule (F&P): a contracting wedge, W3 shorter than W1, W4 shorter than
W2 and (once known) W5 shorter than W3. Diagonals, running flats and truncated Cs are rare and only ever alternates.
Contracting triangle a-b-c-d-e (F&P; EWF lists contracting, ascending and descending among its four types, and the
last two are contracting triangles with one flat side, so equal ends are allowed):
  c does not go beyond the end of a, d not beyond the end of b, e not beyond the end of c
  b no larger than 161.8 % of a (HOUSE, the bound every correction here uses)
  EWF's fourth type, the expanding triangle, is not counted.
Double three W-X-Y (EWF: "a sideways combination of two corrective patterns joined by a connecting wave X"):
  Y no larger than 161.8 % of W (EWF: "Wave Y can not pass 161.8% of wave W"); while Y runs this is a cap on it
  X no larger than 161.8 % of W (HOUSE; EWF: "Wave X can be any corrective structure")
  W must hold a corrective number of lower-degree legs; counts.py checks that before it builds the count.
Triangles and double threes are rare here (simplest pattern first) and only ever alternates.
"""
from __future__ import annotations

from app.technical.elliott import settings as S


def _chk(rule: str, ok: bool, detail: str) -> dict:
    return {"rule": rule, "ok": bool(ok), "detail": detail}


def _pct(x: float) -> str:
    return f"{x * 100:.1f}%"


def impulse(p: list[float], s: int) -> tuple[list[dict], bool, float | None]:
    """(checks, is_diagonal, W5 cap price or None) for points p0 … pm of a count that starts an impulse at p0."""
    m = len(p) - 1
    L = [abs(p[k] - p[k - 1]) for k in range(1, m + 1)]
    L.insert(0, 0.0)                      # L[k] is wave k's length
    out: list[dict] = []
    diagonal = False
    cap = None
    if m >= 2:
        out.append(_chk("W2 stays inside the start of W1", s * (p[2] - p[0]) > 0,
                        f"W2 has retraced {_pct(L[2] / L[1])} of W1 (limit 100%)"))
    if m >= 4:
        out.append(_chk("W3 goes beyond the end of W1", s * (p[3] - p[1]) > 0,
                        f"W3 is {L[3] / L[1]:.2f}× W1 and {'ends beyond' if s * (p[3] - p[1]) > 0 else 'falls short of'} W1's end"))
        clear = s * (p[4] - p[1]) > 0
        if clear:
            out.append(_chk("W4 stays out of W1's territory", True, f"W4 ends {abs(p[4] - p[1]):,.2f} clear of W1's end"))
        else:
            contracting = L[3] < L[1] and L[4] < L[2] and (m < 6 or L[5] < L[3])
            diagonal = contracting
            out.append(_chk("W4 stays out of W1's territory" + (" (diagonal: overlap allowed)" if contracting else ""), contracting,
                            f"W4 overlaps W1 by {abs(p[4] - p[1]):,.2f}" + ("; the waves contract, as in a diagonal" if contracting
                                                                           else "; the waves do not contract, so this is no diagonal")))
    if m >= 5:
        if L[3] < L[1]:
            longer = L[5] > L[3]
            if m >= 6:
                out.append(_chk("W3 is not the shortest of 1, 3 and 5", not longer,
                                f"W1 {L[1]:,.2f}, W3 {L[3]:,.2f}, W5 {L[5]:,.2f}"))
            else:
                cap = p[4] + s * L[3]
                out.append(_chk("W3 is not the shortest of 1, 3 and 5", not longer,
                                f"W3 ({L[3]:,.2f}) is shorter than W1, so W5 may not pass {cap:,.2f} (W5 so far {L[5]:,.2f})"))
        else:
            out.append(_chk("W3 is not the shortest of 1, 3 and 5", True,
                            f"W3 ({L[3]:,.2f}) is at least as long as W1 ({L[1]:,.2f})"))
    return out, diagonal, cap


def correction(p: list[float]) -> tuple[list[dict], str, bool]:
    """(checks, pattern, rare) for points p0 … pm of a correction that starts at p0. Pattern: zigzag, flat_regular,
    flat_expanded or flat_running (the last needs a finished C)."""
    m = len(p) - 1
    a = abs(p[1] - p[0])
    out: list[dict] = []
    if m < 2 or a == 0:
        return out, "zigzag", False
    sc = 1 if p[1] > p[0] else -1
    b = abs(p[2] - p[1])
    r = b / a
    if r < S.FLAT_B_MIN:
        pattern = "zigzag"
        out.append(_chk("B stays inside the start of A", sc * (p[2] - p[0]) > 0, f"B has retraced {_pct(r)} of A (zigzag: below 90%)"))
    else:
        pattern = "flat_regular" if r <= S.EXPANDED_B else "flat_expanded"
        out.append(_chk("B no larger than 161.8% of A", r <= S.B_MAX, f"B is {_pct(r)} of A (flat: 90% or more)"))
    rare = False
    if m >= 4:
        beyond = sc * (p[3] - p[1]) > 0
        if pattern == "zigzag":
            out.append(_chk("C goes beyond the end of A", True,
                            "C ends beyond A's end" if beyond else "C stops short of A's end (a truncated C: rare)"))
            rare = not beyond
        elif pattern == "flat_expanded" and not beyond:
            pattern, rare = "flat_running", True
            out.append(_chk("C of a flat", True, "C stops short of A's end after a B beyond A's start (a running flat: rare)"))
    return out, pattern, rare


def triangle(p: list[float]) -> list[dict]:
    """Checks for points p0 … pm (m 4–6) of a contracting triangle whose wave a runs from p0 to p1."""
    m = len(p) - 1
    sa = 1 if p[1] > p[0] else -1
    L = [0.0] + [abs(p[k] - p[k - 1]) for k in range(1, m + 1)]
    out: list[dict] = []
    if L[1] == 0:
        return [_chk("wave a has length", False, "wave a has no length")]
    out.append(_chk("b no larger than 161.8% of a", L[2] / L[1] <= S.B_MAX, f"b is {_pct(L[2] / L[1])} of a"))
    if m >= 3:
        ok = sa * (p[3] - p[1]) <= 0
        out.append(_chk("c stays short of the end of a", ok, f"c is {_pct(L[3] / L[1])} of a and "
                        + ("stops short of a's end" if ok else "goes beyond a's end, so the waves do not contract")))
    if m >= 4:
        ok = sa * (p[4] - p[2]) >= 0
        out.append(_chk("d stays short of the end of b", ok, f"d is {_pct(L[4] / L[2])} of b and "
                        + ("stops short of b's end" if ok else "goes beyond b's end, so the waves do not contract")))
    if m >= 5:
        ok = sa * (p[5] - p[3]) <= 0
        out.append(_chk("e stays short of the end of c", ok, f"e is {_pct(L[5] / L[3])} of c and "
                        + ("stops short of c's end" if ok else "goes beyond c's end, so the waves do not contract")))
    return out


def double_three(p: list[float]) -> tuple[list[dict], float | None]:
    """(checks, Y cap price or None) for points p0 … pm (m 2–4) of a double three whose W runs from p0 to p1."""
    m = len(p) - 1
    s = 1 if p[1] > p[0] else -1
    L = [0.0] + [abs(p[k] - p[k - 1]) for k in range(1, m + 1)]
    out: list[dict] = []
    cap = None
    if L[1] == 0:
        return [_chk("wave W has length", False, "wave W has no length")], None
    out.append(_chk("X no larger than 161.8% of W", L[2] / L[1] <= S.B_MAX, f"X is {_pct(L[2] / L[1])} of W"))
    if m >= 3:
        if m == 3:
            cap = p[2] + s * S.Y_MAX * L[1]
        out.append(_chk("Y no larger than 161.8% of W", L[3] / L[1] <= S.Y_MAX,
                        f"Y is {_pct(L[3] / L[1])} of W" + (f"; it may not pass {cap:,.2f}" if cap is not None else "")))
    return out, cap
