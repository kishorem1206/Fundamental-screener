"""Saved draft portfolios: one JSON file on this computer, replaced whole on every change."""
from __future__ import annotations

import os
import threading
from datetime import date
from pathlib import Path
from typing import Annotated, Literal

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, ValidationError, model_validator

from ..analysis import drafts
from ..analysis.pricing import IST
from ..costs import MIN_SUPPORTED_DATE
from ..marketdata.models import DataUnavailable

Id = Annotated[str, Field(pattern=r"^[A-Za-z0-9-]{1,40}$")]
Name = Annotated[str, Field(min_length=1, max_length=80)]


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class OrderIn(Strict):
    id: Id
    symbol: str = Field(pattern=r"^[A-Z0-9&_-]{1,30}$")
    right: Literal["CE", "PE", "FUT"]
    strike: float = Field(ge=0, lt=1e7)
    expiry: date
    side: Literal["BUY", "SELL"]
    lots: int = Field(ge=1, le=10_000)
    lot_size: int = Field(ge=1, le=100_000)
    price: float = Field(ge=0, lt=1e7)
    at: AwareDatetime

    @model_validator(mode="after")
    def sensible(self) -> "OrderIn":
        if (self.right == "FUT") != (self.strike == 0):
            raise ValueError("options need a strike and futures have none")
        if self.at.astimezone(IST).date() < MIN_SUPPORTED_DATE:
            raise ValueError(f"charges are only known from {MIN_SUPPORTED_DATE:%d %b %Y}")
        return self


class StrategyIn(Strict):
    id: Id
    name: Name
    notes: str = Field(default="", max_length=10_000)
    orders: list[OrderIn] = Field(default=[], max_length=500)


class PortfolioIn(Strict):
    id: Id
    name: Name
    created: AwareDatetime
    updated: AwareDatetime
    strategies: list[StrategyIn] = Field(default=[], max_length=100)


class Drafts(Strict):
    revision: int = Field(default=0, ge=0)
    portfolios: list[PortfolioIn] = Field(default=[], max_length=200)

    @model_validator(mode="after")
    def distinct(self) -> "Drafts":
        for ids in ([p.id for p in self.portfolios], [s.id for p in self.portfolios for s in p.strategies]):
            if len(ids) != len(set(ids)):
                raise ValueError("two drafts share an id")
        return self

    def orders(self, portfolio: str | None) -> dict[str, list[drafts.Order]]:
        return {s.id: [drafts.Order(**o.model_dump(exclude={"id"})) for o in s.orders]
                for p in self.portfolios if portfolio in (None, p.id) for s in p.strategies}


class Changed(Exception):
    """The file was saved from another tab since this copy was read."""


class DraftStore:
    model: type[BaseModel] = Drafts
    what = "drafts"

    def __init__(self, path: Path) -> None:
        self.path, self._lock = path, threading.Lock()

    def load(self) -> Drafts:
        try:
            return self.model.model_validate_json(self.path.read_bytes())
        except FileNotFoundError:
            return self.model()
        except ValidationError as e:
            raise DataUnavailable(f"The saved {self.what} in {self.path.name} can't be read, so nothing was changed. "
                                  f"The copy before the last save is {self.path.name}.bak.") from e

    def save(self, new: Drafts) -> Drafts:
        with self._lock:
            if new.revision != self.load().revision:
                raise Changed
            new = new.model_copy(update={"revision": new.revision + 1})
            self.path.parent.mkdir(parents=True, exist_ok=True)
            part = self.path.with_suffix(".part")
            with part.open("w") as f:
                f.write(new.model_dump_json(indent=1))
                f.flush()
                os.fsync(f.fileno())
            if self.path.exists():
                self.path.with_suffix(".json.bak").write_bytes(self.path.read_bytes())
            os.replace(part, self.path)
            return new
