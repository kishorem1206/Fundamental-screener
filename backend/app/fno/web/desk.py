"""What the user keeps beside the drafts: ten watchlists, notes, names for groups of positions and P&L typed in by hand.

One JSON file on this computer. A group remembers which contracts belong to it, never quantities or prices.
"""
from __future__ import annotations

from datetime import date
from typing import Annotated, Literal

from pydantic import AfterValidator, Field, model_validator

from .drafts import DraftStore, Id, Name, Strict

LISTS = 10
Symbol = Annotated[str, Field(pattern=r"^[A-Z0-9&_-]{1,30}$")]


def _once(items: list) -> list:
    return list(dict.fromkeys(items))


class LegIn(Strict):
    symbol: Symbol
    right: Literal["CE", "PE", "FUT"]
    strike: float = Field(ge=0, lt=1e7)
    expiry: date
    lots: int = Field(ge=-10_000, le=10_000)  # sold ones are minus
    lot_size: int = Field(ge=1, le=100_000)

    @model_validator(mode="after")
    def sensible(self) -> "LegIn":
        if (self.right == "FUT") != (self.strike == 0) or not self.lots:
            raise ValueError("options need a strike, futures have none, and lots cannot be zero")
        return self


class WatchIn(Strict):
    """A name by itself when it has no legs, one contract with one leg, and with a name of its own a set followed as one price."""
    id: Id
    symbol: Symbol
    name: str = Field(default="", max_length=80)
    legs: list[LegIn] = Field(default=[], max_length=20)


class ListIn(Strict):
    name: Name
    items: list[WatchIn] = Field(default=[], max_length=500)


class NoteIn(Strict):
    id: Id
    symbol: Symbol
    day: date
    text: str = Field(min_length=1, max_length=2000)


class GroupIn(Strict):
    id: Id
    name: Name
    keys: Annotated[list[Annotated[str, Field(pattern=r"^[A-Z0-9&_|.:-]{5,80}$")]], Field(max_length=200), AfterValidator(_once)] = []


class VerdictIn(Strict):
    day: date  # the close it was written after
    verdict: str = Field(default="", max_length=5000)
    trades: str = Field(default="", max_length=5000)


def _ten(some: list) -> list:
    return [*some, *({"name": f"Watchlist {n}", "items": []} for n in range(len(some) + 1, LISTS + 1))]


class Desk(Strict):
    revision: int = Field(default=0, ge=0)
    lists: list[ListIn] = Field(default_factory=lambda: [ListIn(**x) for x in _ten([])], min_length=LISTS, max_length=LISTS)
    last: int = Field(default=0, ge=0, lt=LISTS)  # the list used last, which a star adds to
    notes: list[NoteIn] = Field(default=[], max_length=2000)
    groups: list[GroupIn] = Field(default=[], max_length=100)
    manual: dict[Symbol, Annotated[float, Field(ge=-1e10, le=1e10)]] = {}  # by underlying, in rupees

    verdicts: list[VerdictIn] = Field(default=[], max_length=5000)

    @model_validator(mode="before")
    @classmethod
    def older(cls, data: object) -> object:
        """Files from before 23 Dec 2026 held one watchlist of names. It becomes the first list."""
        if isinstance(data, dict) and isinstance(data.get("watchlist"), list) and "lists" not in data:
            names = _once(data["watchlist"])
            return {**{k: v for k, v in data.items() if k != "watchlist"}, "lists": _ten([{"name": "Watchlist 1", "items": [{"id": f"first-{i}", "symbol": s} for i, s in enumerate(names)]}])}
        return data

    @model_validator(mode="after")
    def distinct(self) -> "Desk":
        for some in (self.notes, self.groups, [i for one in self.lists for i in one.items]):
            if len({x.id for x in some}) != len(some):
                raise ValueError("two entries share an id")
        if len({v.day for v in self.verdicts}) != len(self.verdicts):
            raise ValueError("two verdicts are for the same day")
        return self


class DeskStore(DraftStore):
    model, what = Desk, "notes and watchlist"
