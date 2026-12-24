"""Thresholds for the opportunity categories. Every value can be overridden per request (routes/opportunities.py)."""
from __future__ import annotations

from dataclasses import asdict, dataclass, fields, replace

TIMEFRAMES = ("1M", "1W", "1D", "4H", "2H", "1H", "30M", "15M", "10M", "5M")


def given(value, missing):
    """`value`, or `missing` where there is none. A zero is a value: broken today, or exactly at the level."""
    return missing if value is None else value


@dataclass(frozen=True)
class Settings:
    top: int = 20                      # stocks shown per category before "View all"
    min_value_cr: float = 1.0          # liquidity: last daily traded value (close × volume), ₹ crore

    # 1. fresh upper band touch
    upper_tf: str = "1D"
    fresh_window: int = 3              # the current run of touching candles began within this many candles (1: the last only)
    ride_touches: int = 3              # more touches than this in the 10 candles before the run: an established ride, not fresh

    # 2. monthly lower band
    monthly_proximity_pct: float = 5.0 # "approaching": the current price within this % above the monthly lower band
    reversal_evidence: int = 2         # signs of recovery needed for "Reversal developing"

    # 3. RSI bullish divergence + MACD bullish cross below zero
    div_tf: str = "1D"
    div_max_age: int = 10              # candles since the divergence's second pivot
    cross_max_age: int = 5             # candles since the MACD cross (0 = the last completed candle)
    hidden_divergence: bool = False    # also accept hidden bullish divergence (regular is always ranked first)

    # 4. high confluence
    min_confluence: float = 65.0

    # 5. refined entry
    min_reward_risk: float = 1.0       # reference reward:risk from the bands below which a setup is "unfavourable"

    # added screens (screens.py)
    trend_tf: str = "1D"               # trendline breakout watch: the trendline engine's daily or weekly lines
    trend_max_dist: float = 8.0        # % below the line (or resistance) still counted as approaching
    volume_min_evidence: int = 2       # independent signs of participation needed for "volume buildup"
    squeeze_tf: str = "1D"
    squeeze_max_pct: float = 20.0      # bandwidth percentile at or below which the bands are in a squeeze
    rs_min_3m: float = 0.0             # 3-month excess return over the Nifty 500 a leader needs, in %
    retest_max_dist: float = 3.0       # how close (%) price must come back to a broken level to count as a retest
    top_families: int = 3              # Top Opportunities: how many distinct signal families count toward the rank
    min_struct_rr: float = 2.0         # favourable reward:risk: the structural ratio needed (swing low / broken level to resistance)
    max_risk_pct: float = 10.0         # ... and the furthest the invalidation may sit below the close, in %

    def checked(self) -> "Settings":
        if self.trend_tf not in ("1D", "1W"):
            raise ValueError("trend_tf must be 1D or 1W")
        for name in ("upper_tf", "div_tf", "squeeze_tf"):
            if getattr(self, name) not in TIMEFRAMES:
                raise ValueError(f"{name} must be one of {', '.join(TIMEFRAMES)}")
        if not 1 <= self.top <= 200:
            raise ValueError("top must be 1–200")
        return self

    def as_dict(self) -> dict:
        return asdict(self)


DEFAULT = Settings()


def from_query(params: dict) -> Settings:
    """Settings from query parameters; unknown keys are ignored, values are cast to each field's type."""
    known = {f.name: f.type for f in fields(Settings)}
    changes = {}
    for k, v in params.items():
        if k not in known or v in (None, ""):
            continue
        kind = known[k]
        changes[k] = (str(v).lower() in ("1", "true", "yes")) if kind in ("bool", bool) else int(v) if kind in ("int", int) else float(v) if kind in ("float", float) else str(v)
    return replace(DEFAULT, **changes).checked()
