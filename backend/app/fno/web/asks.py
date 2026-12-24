"""What the F&O pages may ask for. Shared by the routes (app.py) and the summaries of the pages (explain_pages.py)."""
from __future__ import annotations

from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, Field

from ..analysis.payoff import MAX_LEGS


class LegIn(BaseModel):
    right: Literal["CE", "PE", "FUT"]
    side: Literal["BUY", "SELL"]
    strike: float = Field(ge=0, lt=1e7)
    expiry: date
    lots: int = Field(ge=1, le=1000)
    lot_size: int = Field(ge=1, le=10_000_000)  # a draft's net quantity arrives as one lot
    entry: float = Field(ge=0, lt=1e7)
    iv: float | None = Field(default=None, gt=0, le=5)
    iv_shift: float = Field(default=0, ge=-5, le=5)


class PayoffIn(BaseModel):
    symbol: str
    spot: float = Field(gt=0, lt=1e7)
    now: datetime
    atm_iv: float | None = Field(default=None, gt=0, le=5)
    forwards: dict[date, float] = {}
    legs: list[LegIn] = Field(min_length=1, max_length=MAX_LEGS)
    days_ahead: int = Field(default=0, ge=0, le=2000)
    iv_shift: float = Field(default=0, ge=-0.5, le=0.5)
    target: float | None = Field(default=None, gt=0, lt=1e7)
    interval: float | None = Field(default=None, gt=0, lt=1e6)
    charged: bool = True
    booked: float = Field(default=0, ge=-1e10, le=1e10)


class LegsIn(BaseModel):
    symbol: str
    legs: list[LegIn] = Field(min_length=1, max_length=MAX_LEGS)


class ChartLeg(BaseModel):
    right: Literal["CE", "PE"]
    strike: float = Field(gt=0, lt=1e7)
    expiry: date
    lots: int = Field(ge=-100, le=100)  # sold ones are minus


class StrategyIn(BaseModel):
    """Fixed options, or with no legs a straddle that follows the at-the-money strike. No expiry means the nearest one."""
    expiry: date | None = None
    legs: list[ChartLeg] | None = Field(default=None, min_length=1, max_length=8)


class OiIn(BaseModel):
    expiries: list[date] | None = Field(default=None, max_length=40)  # none means the nearest one
    strikes: list[float] | None = Field(default=None, max_length=1000)  # none means every strike


class StrikesIn(OiIn):
    """Open interest of every strike at two moments, each as one of the times in `at`. No start means the close before."""
    start: str | None = Field(default=None, max_length=40)
    end: str | None = Field(default=None, max_length=40)


class IvIn(BaseModel):
    expiry: date | None = None
    strikes: list[float] | None = Field(default=None, max_length=5)  # none means at the money


Roll = Literal["week", "next_week", "month", "next_month"]


class RollingIn(BaseModel):
    """Open interest day by day of whatever was the current or next week or month then."""
    options: list[Roll] = Field(default=[], max_length=4)
    futures: list[Roll] = Field(default=[], max_length=2)


class ChartsIn(BaseModel):
    """The time charts wanted. Any that is left out is not worked out."""
    symbol: str
    every: Literal["1m", "5m", "15m", "30m", "1h", "1d"]
    years: int = Field(default=1, ge=1, le=5)  # for one point a day
    strategies: list[StrategyIn] = Field(default=[], max_length=16)
    oi: OiIn | None = None
    oi_change: OiIn | None = None
    pcr: OiIn | None = None
    by_strike: StrikesIn | None = None
    rolling: RollingIn | None = None  # for one point a day
    future_price: bool = False
    max_pain: IvIn | None = None
    futures: list[date] | None = Field(default=None, max_length=3)
    futures_change: list[date] | None = Field(default=None, max_length=3)
    iv: IvIn | None = None
    ivp: IvIn | None = None
    vix: bool = False


class Timing(BaseModel):
    """When a backtest opens and closes trades. The rest is checked by `backtest.Rules`."""
    min_days: int = Field(default=2, ge=1, le=60)
    max_days: int = Field(default=10, ge=1, le=60)
    exit_days: int = Field(default=0, ge=0, le=59)
    stop: float | None = Field(default=None, gt=0, le=20)
    target: float | None = Field(default=None, gt=0, le=20)
    hold: int | None = Field(default=None, ge=1, le=60)
    spread: float = Field(default=0.01, ge=0, le=0.2)
    signal: str = "any"


class BacktestIn(Timing):
    symbol: str
    since: date | None = None  # leave out trades opened before this day
    strategy: str
    deltas: list[float] = Field(min_length=1, max_length=4)


class CompareIn(Timing):
    symbol: str
    since: date | None = None
