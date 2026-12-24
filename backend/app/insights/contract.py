"""The shapes that pass between the rules and the panel."""
from __future__ import annotations

from dataclasses import dataclass, field
from statistics import quantiles

RECORD_VERSION = 1


@dataclass(frozen=True)
class Row:
    """One line of evidence, already written out."""
    label: str
    value: str
    note: str = ""


@dataclass
class Finding:
    """What one rule found. `values` are figures (blanks in a wording request); `words` hold no digits."""
    rule: str
    cls: str
    part: str  # the section it belongs to
    weight: str  # high, medium or low
    grade: str  # A, B or C, before a live count lowers it
    values: dict[str, str] = field(default_factory=dict)
    words: dict[str, str] = field(default_factory=dict)
    evidence: list[Row] = field(default_factory=list)
    about: str = ""  # CE or PE, so only like is compared with like
    window: str = ""
    id: str = ""


@dataclass(frozen=True)
class Past:
    """The same figure on earlier days that were alike, for saying whether today's is usual."""
    values: tuple[float, ...]
    note: str  # which days they are

    def quarters(self) -> tuple[float, float]:
        low, _, high = quantiles(self.values, n=4, method="inclusive")
        return low, high

    def place(self, value: float) -> int:
        """-1 in the lowest quarter, 1 in the highest, 0 between them."""
        low, high = self.quarters()
        return -1 if value < low else 1 if value > high else 0


@dataclass(frozen=True)
class Gap:
    """A reading that could not be made. `missing` is False where the data is there but the reading would mean nothing."""
    rule: str
    part: str
    reason: str
    missing: bool = True


@dataclass(frozen=True)
class Source:
    """Where figures come from. `as_of` is a day or a moment, None when it is not known."""
    name: str
    as_of: str | None
    provisional: bool = False
    dated: bool = False  # a statement or filing: its date is part of what it is, and it does not go stale with the next session


@dataclass
class Reading:
    """What a page's rules made of its figures. `asked` holds the readings tried, for the coverage rule."""
    findings: list[Finding] = field(default_factory=list)
    gaps: list[Gap] = field(default_factory=list)
    asked: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class Page:
    """The page and the choices it was asked with."""
    id: str
    title: str
    instrument: str
    window: str  # as it reads inside a sentence, for example "since the previous close"
    head: list[str]
    filters: dict
    data_timestamp: str
    live: bool = False
