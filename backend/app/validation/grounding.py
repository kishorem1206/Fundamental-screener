"""Is an extracted number actually in the text the model was given, and in what unit is it written there?

Brought forward from Phase 2 at the user's request (2026-12-05) after the batch-2 pilot: one model derived
an export figure (total minus domestic) that no page states, and another returned a slippage ratio that
was not in the text at all. Every number a model extracts must be printed in the text it was sent;
otherwise it is not stored.

Allowed differences are only the ones the prompts themselves ask for or that are pure formatting:
  - commas in any grouping (Indian 31,05,251 or western 3,105,251), brackets for negatives;
  - a decimal comma from OCR ("79362,78", "1,15%");
  - and only where the caller allows it (`scales`): x1000 / /1000 for prompts that ask for US$ billion
    as million or the reverse; x100 / /100 for a percentage printed as a fraction (0.0117 = 1.17 %) or
    converted to basis points. By default no scale change is accepted: a model that turns 12,273 million
    into "12.273" has changed the unit, which the stored unit would then misstate.
Nothing else: a number computed from other numbers is not grounded.

`amount_unit` then reads the unit an amount is written in, from where it sits on the page: a unit word
right after it ("493.73 crores"), else the nearest unit statement before it ("(All amounts in ₹ lakhs,
unless otherwise stated)", "Particulars (₹ crores)", "(In ₹ crore)"), else None (the caller decides).
"""
from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass

_NUMBER = re.compile(r"\(?-?\d[\d,]*(?:\.\d+)?\)?")
EXACT = (1.0,)
PERCENT = (1.0, 100.0, 0.01)
CONVERSIONS = (1.0, 1000.0, 0.001, 100.0, 0.01)   # prompts that ask for bn<->mn or %<->bps
_UNIT_WORD = r"(crores?|crs?\.?|millions?|mn|lakhs?|lacs?|thousands?|billions?|bn)"
_INLINE_UNIT = re.compile(r"^\s*" + _UNIT_WORD + r"\b", re.I)
# "(All amounts in ₹ million, unless ...)", "(In ` crore)", "(₹ in crores)", "Particulars (J crores)", "(in I million"
_DECLARATION = re.compile(
    r"\(\s*(?:all\s+amounts?\s+(?:are\s+)?in|amounts?\s+in|\S{1,3}\s+in|in)?\s*(?:\S{1,3}\s+)?" + _UNIT_WORD + r"\b",
    re.I)
_TO_CRORE = {"crore": 1.0, "million": 0.1, "lakh": 0.01, "thousand": 0.0001, "billion": 100.0}


@dataclass(frozen=True)
class NumberHit:
    value: float
    start: int
    end: int


def _values(token: str) -> list[float]:
    negative = token.startswith("(") and token.endswith(")")
    core = token.strip("()")
    out = []
    try:
        out.append(float(core.replace(",", "")))
    except ValueError:
        pass
    if re.fullmatch(r"-?\d+,\d{2}", core):   # an OCR decimal comma: "79362,78", "1,15"
        out.append(float(core.replace(",", ".")))
    if negative:
        out += [-v for v in out]
    return out


def find_numbers(text: str) -> list[NumberHit]:
    hits = []
    for m in _NUMBER.finditer(text or ""):
        for v in _values(m.group(0)):
            hits.append(NumberHit(v, m.start(), m.end()))
    return hits


def _close(a: float, b: float) -> bool:
    return abs(a - b) <= max(0.006, abs(b) * 1e-6)


def locate(value, hits: list[NumberHit], scales=EXACT) -> NumberHit | None:
    """Where `value` is printed (allowing only `scales`), or None if it isn't."""
    try:
        v = float(value)
    except (TypeError, ValueError):
        return None
    for scale in scales:
        for hit in hits:
            if _close(v, hit.value * scale):
                return hit
    return None


def is_grounded(value, text: str, scales=EXACT) -> bool:
    return locate(value, find_numbers(text), scales) is not None


def ground(extracted: dict, text: str, fields=None, scales=EXACT) -> tuple[dict, dict]:
    """(extracted with ungrounded numbers set to None, {field: dropped value}). Only numeric fields (all of
    them, or `fields`) are checked; text fields pass through. `scales` applies to every field; a caller
    with per-field rules checks fields separately."""
    hits = find_numbers(text)
    kept, dropped = dict(extracted or {}), {}
    for name, value in (extracted or {}).items():
        if fields is not None and name not in fields:
            continue
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            continue
        if locate(value, hits, scales) is None:
            kept[name] = None
            dropped[name] = value
    return kept, dropped


def _unit_name(word: str) -> str:
    w = word.lower().rstrip(".")
    if w.startswith("cr"):
        return "crore"
    if w.startswith("mi") or w == "mn":
        return "million"
    if w.startswith("la"):
        return "lakh"
    if w.startswith("th"):
        return "thousand"
    return "billion"


def amount_unit(text: str, hit: NumberHit) -> str | None:
    """The unit the amount at `hit` is written in: inline after it, else the nearest preceding statement."""
    after = _INLINE_UNIT.match(text[hit.end: hit.end + 12])
    if after:
        return _unit_name(after.group(1))
    last = None
    for m in _DECLARATION.finditer(text, 0, hit.start):
        last = m
    return _unit_name(last.group(1)) if last else None


def declared_units(text: str) -> Counter:
    """How often each unit is declared in a text (for a report-wide default)."""
    return Counter(_unit_name(m.group(1)) for m in _DECLARATION.finditer(text or ""))


def to_crore(value: float, unit: str) -> float:
    return value * _TO_CRORE[unit]
