"""Cost engine — implements docs/05 exactly.

STT rates are dated, SEBI/NSE-verified constants and deliberately not
configurable, and so are the exchanges' own charges unless CostConfig names a
rate. The rest comes from CostConfig.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from .config import CostConfig
from .instruments import Side

# docs/06 rule: pre-Nov-2024 market data is unrepresentative (lot sizes,
# weekly-expiry universe) and must not be costed. Enforced on every Fill
# regardless of side, and again at the data loader and engine day loop.
MIN_SUPPORTED_DATE = date(2024, 11, 1)
# The dashboard's backtests are the one exception: they may use every stored year, at the rates of the day.
CHARGES_KNOWN_FROM = date(2021, 1, 1)

STT_CHANGE = date(2026, 4, 1)
STT_RATE_BEFORE = 0.0010  # post-Oct-2024 rate, verified
STT_RATE_AFTER = 0.0015   # Budget 2026 rate from Apr 1, 2026, verified

# (first day, rate), newest first. STT: Finance Acts 2023, 2024 and 2026.
OPTION_STT = ((STT_CHANGE, STT_RATE_AFTER), (date(2024, 10, 1), STT_RATE_BEFORE), (date(2023, 4, 1), 0.000625), (date.min, 0.0005))
# The exchanges' charge on option premium. NSE: circular NSE/FA/56129, the cut of 1 Apr 2024, the flat fee of 1 Oct 2024
# and NSE/FA/73061. BSE: the flat fee of 1 Oct 2024 and the rise announced for 1 Jan 2027; before that NSE's rate stands in.
CONFIG_TXN_FROM = date(2024, 10, 1)
OLD_OPTION_TXN = ((date(2024, 4, 1), 0.000495), (date(2023, 4, 1), 0.0005), (date.min, 0.00053))
OPTION_TXN = {"NSE": ((date(2026, 3, 1), 0.0003553), (CONFIG_TXN_FROM, 0.0003503), *OLD_OPTION_TXN),
              "BSE": ((date(2027, 1, 1), 0.000355), (CONFIG_TXN_FROM, 0.000325), *OLD_OPTION_TXN)}


def ensure_supported_date(day: date) -> None:
    if day < MIN_SUPPORTED_DATE:
        raise ValueError(
            f"{day} is before {MIN_SUPPORTED_DATE}: pre-Nov-2024 data is banned "
            "from backtests (docs/06-backtesting-and-validation.md)"
        )


def _on(rates: tuple[tuple[date, float], ...], day: date) -> float:
    return next(rate for first, rate in rates if day >= first)


def stt_rate_on(day: date) -> float:
    ensure_supported_date(day)
    return _on(OPTION_STT, day)


@dataclass(frozen=True)
class Fill:
    day: date
    side: Side
    premium_per_share: float
    shares: int  # lots * lot_size
    symbol: str = "NIFTY"  # tells which exchange charges for it

    def __post_init__(self) -> None:
        object.__setattr__(self, "side", Side(self.side))
        self._check_day()

    def _check_day(self) -> None:
        ensure_supported_date(self.day)

    @property
    def turnover(self) -> float:
        return self.premium_per_share * self.shares

    @property
    def exchange(self) -> str:
        return "BSE" if self.symbol == "SENSEX" else "NSE"


@dataclass(frozen=True)
class PastFill(Fill):
    """A fill in the dashboard's backtests, which may reach back to CHARGES_KNOWN_FROM."""

    def _check_day(self) -> None:
        if self.day < CHARGES_KNOWN_FROM:
            raise ValueError(f"charges are only known from {CHARGES_KNOWN_FROM}")


@dataclass(frozen=True)
class CostBreakdown:
    brokerage: float
    stt: float
    txn: float
    sebi: float
    gst: float
    stamp: float

    @property
    def total(self) -> float:
        return self.brokerage + self.stt + self.txn + self.sebi + self.gst + self.stamp


def _whole_rupees(duty: float) -> float:
    """Stamp duty is charged to the nearest rupee on each order."""
    return float(int(duty + 0.5))


def fill_costs(fill: Fill, cfg: CostConfig) -> CostBreakdown:
    """All charges for one executed order (one leg, one direction)."""
    turnover = fill.turnover
    stt = turnover * _on(OPTION_STT, fill.day) if fill.side is Side.SELL else 0.0
    own = cfg.txn_charge_rate if fill.day >= CONFIG_TXN_FROM else None
    txn = turnover * (_on(OPTION_TXN[fill.exchange], fill.day) if own is None else own)
    sebi = turnover * cfg.sebi_fee_rate
    gst = cfg.gst_rate * (cfg.brokerage_per_order + txn + sebi)
    stamp = _whole_rupees(turnover * cfg.stamp_duty_rate) if fill.side is Side.BUY else 0.0
    return CostBreakdown(
        brokerage=cfg.brokerage_per_order, stt=stt, txn=txn, sebi=sebi, gst=gst, stamp=stamp
    )


# Futures are taxed on the contract's full value, at their own rates (docs/05).
FUTURES_STT_BEFORE, FUTURES_STT_AFTER = 0.0002, 0.0005
FUTURES_TXN_RATE, FUTURES_STAMP_RATE = 0.0000183, 0.00002


def futures_costs(fill: Fill, cfg: CostConfig) -> CostBreakdown:
    """All charges for one futures order; `premium_per_share` is the futures price."""
    turnover = fill.turnover
    stt = FUTURES_STT_AFTER if fill.day >= STT_CHANGE else FUTURES_STT_BEFORE
    txn, sebi = turnover * (FUTURES_TXN_RATE if fill.exchange == "NSE" else 0.0), turnover * cfg.sebi_fee_rate
    return CostBreakdown(
        brokerage=cfg.brokerage_per_order, stt=turnover * stt if fill.side is Side.SELL else 0.0, txn=txn, sebi=sebi,
        gst=cfg.gst_rate * (cfg.brokerage_per_order + txn + sebi),
        stamp=_whole_rupees(turnover * FUTURES_STAMP_RATE) if fill.side is Side.BUY else 0.0)
