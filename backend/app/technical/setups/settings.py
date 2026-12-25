"""Every number the setups use, in one place.

Sources:
  REF   the user's saved reference pages (Mindful Finance, "Qullamaggie breakout", 24 Dec 2026)
  FW    financialwisdomtv.com, "Qullamaggie breakout setup: case study" (read 24 Dec 2026). It reports Qullamaggie's
        rules second-hand; its results come from the year's 100 best stocks, so they are not used here.
  MREF  the user's saved reference pages (Mindful Finance, "Minervini VCP", 24 Dec 2026)
  ART   finermarketpoints.com, "What is a VCP pattern" (read 24 Dec 2026). Its success rates are not used here.
  TV    tradingview.com, "Minervini VCP Pattern - Indian Context" by kingshukghosh71 (read 24 Dec 2026): its trend rules
  LREF  the user's saved reference pages (Mindful Finance, "Livermore pivot", 25 Dec 2026)
  LPDF  the user's file "Jesse Livermore breakout strategy" (25 Dec 2026)
  ZREF  the user's saved reference pages (Mindful Finance, "Zanger momentum", 25 Dec 2026)
  KTL   TraderLion, "Cycle of Price Action" by Oliver Kell (the page the user saved, 25 Dec 2026). It gives no numbers but the averages
  KREF  the user's saved reference pages (Mindful Finance, "Kell price cycle", 25 Dec 2026)
  ZPDF  the user's file "Dan Zanger momentum strategy blueprint" (25 Dec 2026)
  HREF  the user's saved reference pages (Mindful Finance, "Harris pullback", 25 Dec 2026)
  HPDF  the user's file "Charles Harris swing trading pullback strategy" (25 Dec 2026)
  BREF  the user's saved reference pages (Mindful Finance, "Blueprint swing" and "Blueprint guide", 25 Dec 2026)
  USER  chosen by the user on 24 and 25 Dec 2026. 25 Dec: "take each and every stock into consideration", so no method leaves
        a stock out for its daily range, traded value or price; those limits are 0 and can be raised on the page
  HOUSE ours, where the sources give no number. Set by what the words mean, never fitted to forward returns.
"""
from __future__ import annotations

from dataclasses import dataclass, fields, replace
from typing import ClassVar


TITLES = {"qullamaggie": "Qullamaggie breakout", "minervini": "Minervini VCP", "livermore": "Livermore pivot", "zanger": "Zanger momentum", "kell": "Kell price cycle", "harris": "Harris pullback", "blueprint": "Blueprint swing"}          # in the order of the page

BOUNDS: dict[str, tuple[float, float]] = {
    "min_adr_pct": (0, 15), "min_value_cr": (0, 500), "min_move_pct": (10, 200), "move_sessions": (21, 126),
    "min_base": (3, 20), "short_base": (3, 20), "max_base": (15, 90), "min_held": (0, 0.9), "tight_ratio": (0.3, 1.5), "dry_ratio": (0.3, 1.5),
    "min_signs": (0, 3), "near_pct": (0.5, 15), "extended_pct": (1, 20), "breakout_days": (1, 10), "volume_ratio": (1, 5),
    "max_risk_adr": (0.5, 5),
}

MINERVINI_BOUNDS: dict[str, tuple[float, float]] = {
    "min_value_cr": (0, 500), "min_price": (0, 5000), "min_rs": (1, 99), "below_high_pct": (5, 60), "above_low_pct": (0, 200), "min_move_pct": (10, 200),
    "move_sessions": (21, 252), "min_base": (10, 60), "max_base": (30, 130), "dip_ranges": (0.5, 3), "min_dip_pct": (1, 10), "min_recovery": (0, 1), "min_dips": (1, 6),
    "max_first_pct": (10, 60), "max_last_pct": (3, 30), "dry_ratio": (0.3, 1.5), "near_pct": (0.5, 15), "extended_pct": (1, 20), "breakout_days": (1, 10), "volume_ratio": (1, 5),
    "max_risk_pct": (3, 20),
}


LIVERMORE_BOUNDS: dict[str, tuple[float, float]] = {
    "min_value_cr": (0, 500), "min_price": (0, 5000), "min_group_pct": (0, 100), "move_sessions": (21, 252), "min_base": (5, 60), "max_base": (30, 130), "min_tight": (3, 15), "max_tight": (5, 30),
    "tight_ranges": (1, 5), "dry_ratio": (0.3, 1.5), "warning_days": (1, 15), "heavy_volume": (1, 5), "near_pct": (0.5, 15), "extended_pct": (1, 20), "breakout_days": (1, 10), "volume_ratio": (1, 5), "max_risk_pct": (3, 15),
}

ZANGER_BOUNDS: dict[str, tuple[float, float]] = {
    "min_value_cr": (0, 500), "min_price": (0, 5000), "min_growth_pct": (0, 300), "max_result_age": (100, 400), "min_rs": (1, 99), "move_sessions": (21, 252), "min_base": (5, 60), "short_base": (3, 60), "max_base": (30, 130),
    "pole_pct": (10, 100), "max_tight_pct": (5, 30), "upper_part": (0.3, 0.9), "dry_ratio": (0.3, 1.5), "near_pct": (0.5, 15), "extended_pct": (1, 20), "breakout_days": (1, 10), "volume_ratio": (1, 5), "max_risk_pct": (3, 15),
}

KELL_BOUNDS: dict[str, tuple[float, float]] = {
    "min_value_cr": (0, 500), "min_price": (0, 5000), "min_rs": (1, 99), "move_sessions": (21, 252), "pivot_sessions": (3, 15), "off_low": (1, 15), "touch_ranges": (0, 1), "away_ranges": (0.5, 3), "touch_days": (3, 20), "min_base": (5, 60), "max_base": (30, 130),
    "tight_sessions": (3, 10), "tight_ranges": (1, 6), "close_ranges": (0.5, 5), "stretch_pct": (5, 50), "stretch_ranges": (2, 10), "drop_ranges": (1.5, 10), "max_result_age": (100, 400), "near_pct": (0.5, 15), "extended_pct": (1, 20), "breakout_days": (1, 10), "volume_ratio": (1, 5), "max_risk_pct": (3, 15),
}

BLUEPRINT_BOUNDS: dict[str, tuple[float, float]] = {
    "min_value_cr": (0, 500), "min_price": (0, 5000), "min_rs": (1, 99), "early_sessions": (10, 126), "near_high_pct": (5, 60), "flat_pct": (0, 5), "move_sessions": (21, 252), "max_base": (30, 130), "min_base": (3, 60), "max_depth_pct": (10, 60),
    "fast_adr_pct": (0, 15), "near_ranges": (0, 2), "away_ranges": (0.5, 5), "trigger_days": (1, 5), "week": (3, 20), "close_top": (0.1, 0.6), "tail_share": (0.2, 0.9), "max_body": (0.1, 0.8), "gap_pct": (0, 5), "gap_ranges": (0, 2), "open_low": (0.05, 0.6),
    "gap_close_top": (0.1, 0.7), "tight_range": (0.2, 1.5), "tight_days": (3, 20), "trigger_stop": (0.3, 3), "other_stop": (0.3, 4), "max_risk_pct": (3, 15), "trigger_tight": (0.2, 2), "other_tight": (0.2, 3), "gap_window": (10, 250),
    "gap_volume": (1, 10), "max_gap_pct": (0, 10), "extended_pct": (1, 20), "breakout_days": (1, 10), "volume_ratio": (1, 5),
}

HARRIS_BOUNDS: dict[str, tuple[float, float]] = {
    "min_value_cr": (0, 500), "min_price": (0, 5000), "min_rs": (1, 99), "move_sessions": (21, 252), "max_base": (20, 130), "min_recovery": (0.2, 1), "min_pullback_pct": (1, 30), "deep_from": (1, 40), "deep_to": (5, 60), "near_support_pct": (0.5, 10),
    "close_top": (0.1, 0.5), "tail_body": (0.5, 5), "gap_pct": (0.1, 5), "gap_ranges": (0, 2), "tight_range": (0.3, 1), "tight_days": (3, 20), "trigger_days": (1, 5), "dry_ratio": (0.3, 1.5), "min_reward": (0.5, 10), "max_result_age": (100, 400),
    "extended_pct": (1, 20), "breakout_days": (1, 10), "volume_ratio": (1, 5), "max_risk_pct": (2, 15),
}


class Limits:
    """What the settings of every method share."""
    bounds: ClassVar[dict[str, tuple[float, float]]]

    def with_(self, **changes) -> "Limits":
        """A copy with some values changed; None is ignored. Raises ValueError for an unknown name or a value out of range."""
        names = {f.name: type(getattr(self, f.name)) for f in fields(self)}
        out = {}
        for k, v in changes.items():
            if v is None:
                continue
            if k not in names:
                raise ValueError(f"unknown setting {k}")
            lo, hi = self.bounds[k]
            if not lo <= v <= hi:
                raise ValueError(f"{k} must be between {lo:g} and {hi:g}")
            out[k] = names[k](v)
        return replace(self, **out)


@dataclass(frozen=True)
class Qullamaggie(Limits):
    bounds: ClassVar = BOUNDS
    # who is looked at
    min_adr_pct: float = 0.0            # USER   average daily range over 20 sessions (FW: above 5)
    min_value_cr: float = 0.0           # USER   median traded value a day over 20 sessions, Rs crore (FW: $10 million)
    # the rise before the rest
    min_move_pct: float = 30.0          # FW, USER   (REF: 25)
    move_sessions: int = 63             # REF    the rise is looked for in the three months before the rest
    # the rest
    min_base: int = 10                  # FW, USER  two weeks (24 Dec 2026: "2 weeks to 2 months, shorter if very tight")
    short_base: int = 5                 # HOUSE  the shorter rest allowed when very tight: all three tightness signs
    max_base: int = 45                  # FW, USER  two months
    min_held: float = 0.5               # HOUSE  "holds most of the prior gain"
    tight_ratio: float = 0.85           # REF    later daily ranges at or under 85% of the earlier ones
    dry_ratio: float = 0.8              # HOUSE  later volume under 80% of the 50-day average when the rest began
    min_signs: int = 2                  # REF    two of: higher lows, narrower range, quieter volume
    # the breakout level
    near_pct: float = 4.0               # REF    this close under the level is "ready"
    extended_pct: float = 5.0           # REF    further than this above the level is "well past"
    breakout_days: int = 5              # HOUSE  a breakout stays listed this many sessions
    volume_ratio: float = 1.5           # HOUSE  "increased volume": against the 50-day average
    max_risk_adr: float = 1.5           # HOUSE  the reference stop, in average daily ranges


@dataclass(frozen=True)
class Minervini(Limits):
    bounds: ClassVar = MINERVINI_BOUNDS
    # who is looked at
    min_value_cr: float = 0.0           # USER   (TV: 100,000 shares)
    min_price: float = 0.0              # USER   Rs (TV: 50, to leave out penny stocks)
    # the uptrend: price > 50-day > 150-day > 200-day average, all three rising (common.py, stage_two)
    min_rs: int = 70                    # MREF, ART  the app's RS Rating; both call 90 and over better
    below_high_pct: float = 25.0        # TV     within this of the highest high of a year
    above_low_pct: float = 30.0         # TV     at least this above the lowest low of a year
    # the rise before the rest
    min_move_pct: float = 30.0          # ART
    move_sessions: int = 126            # HOUSE  the rise is looked for in the six months before the rest
    # the rest and its pullbacks
    min_base: int = 10                  # USER   two weeks, as in the first method (ART: four)
    max_base: int = 65                  # ART    twelve weeks, "occasionally longer": thirteen
    dip_ranges: float = 1.25            # HOUSE  a pullback is a fall of at least this many average daily ranges
    min_dip_pct: float = 3.0            # ART    and at least this: its smallest last pullback
    min_recovery: float = 0.5           # HOUSE  a pullback is over once this share of the fall is won back
    min_dips: int = 2                   # MREF, ART  each smaller than the one before, and each low higher than the last
    max_first_pct: float = 35.0         # HOUSE  ART gives 10 to 25% as typical; past this the rise is broken, not resting
    max_last_pct: float = 10.0          # MREF   (ART: 3 to 8%)
    dry_ratio: float = 0.8              # HOUSE  volume since the last pullback began, against the 50-day average when the rest began
    # the breakout level
    near_pct: float = 5.0               # MREF
    extended_pct: float = 5.0           # MREF
    breakout_days: int = 5              # HOUSE  as for the first method
    volume_ratio: float = 1.4           # ART    "40 to 50% above average"
    max_risk_pct: float = 8.0           # ART, TV  the reference stop is never further away than this


@dataclass(frozen=True)
class Livermore(Limits):
    bounds: ClassVar = LIVERMORE_BOUNDS
    # who is looked at
    min_value_cr: float = 0.0           # USER
    min_price: float = 0.0              # USER
    # a longer rise (above a rising 200-day average) and stronger than the market: no numbers, see livermore.py
    min_group_pct: float = 50.0         # HOUSE  LPDF asks for a leading sector and a "sister stock"; shown, not needed
    # the rest
    move_sessions: int = 126            # HOUSE  the rise before the rest is looked for in six months; shown only
    min_base: int = 10                  # USER   two weeks, as in the other methods
    max_base: int = 65                  # HOUSE  thirteen weeks, as in the second method
    # the pivotal point: the top of the last narrow area
    min_tight: int = 3                  # HOUSE  "tight doji or small-range candles", in the plural
    max_tight: int = 15                 # HOUSE  longer than three weeks is the rest itself
    tight_ranges: float = 2.0           # HOUSE  the whole area within this many average daily ranges
    dry_ratio: float = 0.8              # HOUSE  as in the other methods
    # warning candles
    warning_days: int = 5               # HOUSE  "the latest candles"
    heavy_volume: float = 1.5           # HOUSE  "heavy volume": against the 50-day average
    # the breakout level
    near_pct: float = 5.0               # LREF
    extended_pct: float = 5.0           # LPDF   never more than 5 to 10% past the pivot; the nearer figure
    breakout_days: int = 5              # HOUSE  as for the other methods
    volume_ratio: float = 1.5           # HOUSE  "rising volume"
    max_risk_pct: float = 10.0          # LREF, LPDF  "never more than ten percent"


@dataclass(frozen=True)
class Zanger(Limits):
    bounds: ClassVar = ZANGER_BOUNDS
    # who is looked at
    min_value_cr: float = 0.0           # USER
    min_price: float = 0.0              # USER   (ZPDF: "prefers higher-priced")
    # the business
    min_growth_pct: float = 50.0        # ZREF, ZPDF  profit per share and sales, both, against the same quarter a year before
    max_result_age: int = 200           # HOUSE  days since the quarter ended; an older result says nothing about now
    # the leader: 50-day > 150-day > 200-day average (ZREF), price above the 50-day (ZPDF)
    min_rs: int = 90                    # ZREF
    # the rest
    move_sessions: int = 126            # HOUSE  as in the other methods
    min_base: int = 10                  # USER   two weeks (ZPDF: a flat base lasts three to seven)
    short_base: int = 5                 # USER   the shorter rest allowed only when very tight (24 Dec 2026): here a flag, which ZPDF puts at 3 to 15 days
    pole_pct: float = 25.0              # HOUSE  "a vertical pole": the rise before a flag, within a month
    max_base: int = 65                  # HOUSE  as in the other methods
    max_tight_pct: float = 15.0         # ZPDF   "10 to 15% deep at most": the whole rest, or its last pullback (the handle)
    upper_part: float = 0.67            # ZPDF   the handle lies in the upper third of the cup
    dry_ratio: float = 0.8              # HOUSE  as in the other methods
    # the breakout level
    near_pct: float = 5.0               # ZREF
    extended_pct: float = 5.0           # ZREF, ZPDF
    breakout_days: int = 5              # HOUSE
    volume_ratio: float = 2.0           # ZPDF   "at least double"
    max_risk_pct: float = 8.0           # ZPDF   7 to 8%


@dataclass(frozen=True)
class Kell(Limits):
    bounds: ClassVar = KELL_BOUNDS
    # who is looked at. The averages are the 10- and 20-day exponential ones, with the 50- and 200-day beside them (KTL)
    min_value_cr: float = 0.0           # USER
    min_price: float = 0.0              # USER
    min_rs: int = 70                    # KREF
    move_sessions: int = 126            # HOUSE  as in the other methods
    # the turns of the cycle; each is mirrored on the way down
    pivot_sessions: int = 5             # HOUSE  "short-term resistance": the highest high of a week
    off_low: int = 3                    # HOUSE  a pop comes "a few trading sessions" after the low (KTL)
    away_ranges: float = 1.0            # HOUSE  a pullback needs a move first: a close this many daily ranges above the averages
    touch_ranges: float = 0.25          # HOUSE  back "into the averages": the low this close to them, in daily ranges
    touch_days: int = 10                # HOUSE  a pullback that has not turned up by then is a base
    min_base: int = 10                  # USER, KTL   two weeks ("just a couple of weeks")
    max_base: int = 65                  # HOUSE  as in the other methods
    stretch_pct: float = 15.0           # KREF   this far from the 10-day average is an extension
    stretch_ranges: float = 3.0         # HOUSE  or this many average daily ranges, so a calm stock can be stretched too
    drop_ranges: float = 2.25           # KTL    the same below the average: under the two lows its charts mark as reversal extensions, 2.4 (NVDA, Dec 2022) and 2.9 (ELF, Oct 2023)
    max_result_age: int = 200           # HOUSE  as in Zanger's method; growth is shown, not needed
    # an entry point worth listing
    tight_sessions: int = 5             # HOUSE
    tight_ranges: float = 2.0           # HOUSE  "price and moving averages tighten": a week from high to low, in daily ranges. The usual week spans 2.2
    close_ranges: float = 1.0           # HOUSE  "close to its short-term average, not stretched" (KREF)
    near_pct: float = 5.0               # HOUSE  as in the other methods
    extended_pct: float = 5.0           # HOUSE
    breakout_days: int = 5              # HOUSE
    volume_ratio: float = 1.5           # HOUSE  "volume confirms", no number given
    max_risk_pct: float = 8.0           # HOUSE


@dataclass(frozen=True)
class Harris(Limits):
    bounds: ClassVar = HARRIS_BOUNDS
    # who is looked at: leaders above a rising 50-day average (HPDF)
    min_value_cr: float = 0.0           # USER   (HPDF: "substantial daily volume", no number)
    min_price: float = 0.0              # USER
    min_rs: int = 70                    # HREF
    move_sessions: int = 126            # HOUSE  as in the other methods; also how far back an earlier high is looked for
    # the fall
    max_base: int = 60                  # HREF   the old high is the highest of 60 sessions: its reward figures of 24 Dec 2026 come out exactly
    min_recovery: float = 0.5           # HOUSE  a pullback is over once this share of it is won back, as in the second method
    min_pullback_pct: float = 3.0       # HREF
    deep_from: float = 12.0             # HPDF   12 to 20%, best between 16 and 18; shown, not needed, as HREF lists smaller ones too
    deep_to: float = 20.0               # HPDF
    near_support_pct: float = 3.0       # HREF
    dry_ratio: float = 0.8              # HOUSE  "low volume on pullbacks"
    # the candle
    close_top: float = 0.33             # HOUSE  "close at or near the high": in the top third of the day
    tail_body: float = 1.5              # HREF
    gap_pct: float = 0.5                # BREF   a gap down, at least this
    gap_ranges: float = 0.3             # BREF   and at least this share of an average daily range
    tight_range: float = 0.67           # BREF   a tight day: at most two thirds of an average one
    tight_days: int = 10                # BREF   and the narrowest of ten
    trigger_days: int = 3               # HOUSE  the candle counts for its own day and the two after it
    max_result_age: int = 200           # HOUSE  as in Zanger's method; growth is shown, not needed
    # what follows it
    min_reward: float = 2.0             # HREF   the way back to the high against the way to the stop; shown, not needed
    extended_pct: float = 5.0           # HOUSE  as in the other methods
    breakout_days: int = 5              # HOUSE
    volume_ratio: float = 1.5           # HOUSE  as in the other methods; HPDF asks for volume on the candle itself, not here
    max_risk_pct: float = 8.0           # HPDF   7 to 8%; also "pass" when the candle spans more


@dataclass(frozen=True)
class Blueprint(Limits):
    bounds: ClassVar = BLUEPRINT_BOUNDS
    # who is looked at
    min_value_cr: float = 0.0           # USER
    min_price: float = 0.0              # USER
    min_rs: int = 70                    # BREF
    # the cycle: BREF names the phases, the measures are ours. They give the reference's phase for each of its 47 names we follow
    early_sessions: int = 63            # HOUSE  phase 2 is early for a quarter of a year after the 50-day average crossed the 200-day one
    near_high_pct: float = 25.0         # HOUSE  "near highs": as in Minervini's trend rules
    flat_pct: float = 1.0               # HOUSE  a 200-day average that fell less than this over 20 sessions is flat
    # the rest
    move_sessions: int = 126            # HOUSE  as in the other methods; only told, no rise is asked for
    max_base: int = 66                  # BREF   its base days and depths of 24 Dec 2026 come out when the high is looked for this far back
    min_base: int = 10                  # BREF   two weeks; "the course prefers three to four"
    max_depth_pct: float = 35.0         # BREF
    # the average
    fast_adr_pct: float = 4.0           # BREF   from here on the 10-day average counts as well
    near_ranges: float = 0.5            # HOUSE  "touches, and closes around or above": half an average day; agrees with the average the reference names
    away_ranges: float = 1.0            # BREF   a close at most one average day above the 10-day average
    # the candle
    trigger_days: int = 1               # BREF   "on the latest bar"
    week: int = 5                       # BREF   "last week's lows"
    close_top: float = 0.33             # BREF   top third
    tail_share: float = 0.5             # BREF
    max_body: float = 0.45              # BREF
    gap_pct: float = 0.5                # BREF
    gap_ranges: float = 0.3             # BREF
    open_low: float = 0.25              # BREF   opened in the bottom quarter
    gap_close_top: float = 0.4          # BREF   closed in the top 40%
    tight_range: float = 2 / 3          # BREF
    tight_days: int = 10                # BREF
    # the stop
    trigger_stop: float = 1.0           # BREF   average days, a trigger bar
    other_stop: float = 1.5             # BREF   the other two
    max_risk_pct: float = 6.0           # BREF
    trigger_tight: float = 2 / 3        # BREF   what it likes; shown
    other_tight: float = 1.0            # BREF
    # shown, not needed
    gap_window: int = 90                # BREF
    gap_volume: float = 2.0             # BREF
    # what follows it
    max_gap_pct: float = 0.5            # BREF   the order is cancelled when the day opens further past the level
    extended_pct: float = 5.0           # HOUSE  as in the other methods
    breakout_days: int = 5              # HOUSE
    volume_ratio: float = 1.5           # HOUSE  as in the other methods; BREF gives none


# ── the score that orders the list ───────────────────────────────────────────────────────────────────────────────────
CHECK_POINTS = 70.0        # HOUSE for the share of checks passed
LENGTH_POINTS = 30.0       # USER  "the lengthier the wait, the more score" (24 Dec 2026, both methods 25 Dec); the 70 to 30 split is HOUSE

# ── how past breakouts are judged (history.py) ───────────────────────────────────────────────────────────────────────
FAST_ADR_PCT = 10.0        # FW    above this range the exit is the 10-day average, otherwise the 20-day
COST_PCT = 0.5             # HOUSE taxes, charges and slippage for one buy and one sell
FORWARD = (20, 60)         # HOUSE sessions after the breakout, compared with every other stock over the same days
