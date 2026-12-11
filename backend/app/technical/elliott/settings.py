"""Every number the Elliott engine uses, in one place.

Sources:
  EWF   elliottwave-forecast.com/elliott-wave-theory/ (read 10 Dec 2026): the Fibonacci tables per wave, the three
        impulse rules, the extension guideline.
  EWF-M elliottwave-forecast.com/trading/elliott-wave-analysis-mistakes/ (read 10 Dec 2026): simplest pattern first,
        several counts, confirmation from 2–3 indicators, higher timeframe for direction.
  F&P   Frost & Prechter, the standard canon: subdivisions, diagonals as the only overlap exception, channelling,
        alternation, the Elliott Wave Oscillator (SMA5 − SMA35 of the median price).
  HOUSE thresholds chosen while looking at the reference charts (docs/specs/elliott_wave_design.md). They are
        validated against the reference set, never fitted to forward returns.
"""
from __future__ import annotations

from dataclasses import dataclass, field

# ── swings (HOUSE) ──────────────────────────────────────────────────────────────────────────────────────────────────
# timeframe: (minor ATR multiple, intermediate ATR multiple, % floor, minimum candles between pivots, minimum history)
SWING = {
    "1M": (1.5, 3.0, 8.0, 2, 36),
    "1W": (2.0, 4.0, 5.0, 2, 52),
    "1D": (2.5, 5.0, 3.0, 3, 120),
    "4H": (2.5, 5.0, 1.5, 3, 150),
    "1H": (3.0, 6.0, 1.0, 3, 200),
}
SWING_DEFAULT = (2.5, 5.0, 2.0, 3, 120)          # any other chart timeframe (computed on request)
ATR_LEN = 14
ATR_MEDIAN_LEN = 50          # the threshold never falls below half the median ATR of the last 50 candles
MIN_SWINGS = 4               # fewer confirmed swings than this: not enough structure to count
ANCHORS = 10                 # counts start at one of the last 10 confirmed pivots of each degree
KEEP_SWINGS = 16             # swings kept in the stored reading, per degree

# ── Fibonacci relationships (EWF) ─────────────────────────────────────────────────────────────────────────────────────
# name: (ideal ratios, band where a ratio still fits a little). Outside the band the fit is 0; it is never a rule.
RATIOS = {
    "W2/W1": ((0.5, 0.618, 0.764, 0.854), (0.382, 0.886)),
    "W3/W1": ((1.618, 2.0, 2.618, 3.236), (1.236, 3.5)),
    "W4/W3": ((0.146, 0.236, 0.382), (0.1, 0.5)),            # EWF: "no more than 50%"; typical below 38.2%
    "W5/W1": ((0.618, 1.0, 1.618), (0.5, 1.9)),
    "W5/W0-3": ((0.382, 0.618), (0.3, 0.75)),                 # W5 against the whole 0→3 move
    "W5/W4": ((1.236, 1.618), (1.0, 2.0)),                    # "inverse 123.6–161.8% of wave 4"
    "B/A zigzag": ((0.5, 0.618, 0.764, 0.854), (0.382, 0.9)),
    "C/A zigzag": ((0.618, 1.0, 1.236, 1.618), (0.5, 1.75)),
    "B/A flat": ((0.9, 1.0, 1.236), (0.86, 1.4)),
    "C/A flat": ((0.618, 1.0, 1.236, 1.618), (0.5, 1.75)),
    "C/B flat": ((0.618, 1.0, 1.236), (0.5, 1.4)),
    # double three W-X-Y (EWF: "Wave X = 50%, 61.8%, 76.4% or 85.4% of wave W"; "Wave Y = 61.8%, 100% or 123.6% of W")
    "X/W": ((0.5, 0.618, 0.764, 0.854), (0.382, 1.0)),
    "Y/W": ((0.618, 1.0, 1.236), (0.5, 1.618)),
    # contracting triangle (F&P: alternate waves are typically related by 61.8%; EWF gives no triangle ratios)
    "c/a triangle": ((0.618,), (0.382, 1.0)),
    "d/b triangle": ((0.618,), (0.382, 1.0)),
    "e/c triangle": ((0.618,), (0.382, 1.0)),
}
FIT_FULL = 0.03              # a ratio within ±0.03 of an ideal fits fully, falling to 0.5 at the band's edge

# the levels drawn for the wave now forming: setup → [(ratio, label base, kind)]
W2_RETRACE = (0.5, 0.618, 0.764, 0.854)
W3_PROJECT = (1.618, 2.0, 2.618, 3.236)
W4_RETRACE = (0.146, 0.236, 0.382, 0.5)
W5_INVERSE_W4 = (1.236, 1.618)
AFTER_W5_RETRACE = (0.382, 0.5, 0.618)
B_RETRACE = (0.5, 0.618, 0.764, 0.854)
C_PROJECT = (0.618, 1.0, 1.236, 1.618)
PRIOR_RETRACE = (0.382, 0.5, 0.618)                       # a correction against the wave before it
X_RETRACE = (0.5, 0.618, 0.764, 0.854)                    # EWF: X against W
Y_PROJECT = (0.618, 1.0, 1.236)                           # EWF: Y against W, from X's end
TRI_NEXT = (0.618, 0.764)                                 # a triangle's d (e) against b (c): F&P 61.8%, HOUSE 76.4%
THRUST = (0.618, 1.0)                                     # EWF: the thrust "often about as long as the widest part"
# the core band used as the zone when no two independent relationships meet ("single relationship")
CORE = {"W2": (0.5, 0.618), "W3": (1.618, 2.0), "W4": (0.236, 0.382), "W5": (1.0, 1.0), "W5_DONE": (0.382, 0.5),
        "B": (0.5, 0.618), "C": (1.0, 1.0), "ABC_DONE": (0.382, 0.5),
        "X": (0.5, 0.618), "Y": (1.0, 1.0), "WXY_DONE": (0.382, 0.5),
        "TRI_D": (0.618, 0.764), "TRI_E": (0.618, 0.764), "TRI_DONE": (1.0, 1.0)}

# ── hard-rule bounds (EWF, F&P) ───────────────────────────────────────────────────────────────────────────────────────
FLAT_B_MIN = 0.9             # B at least 90% of A makes a flat; below it the correction is a zigzag
B_MAX = 1.618                # a B beyond 161.8% of A is no correction of that A
EXPANDED_B = 1.05            # B beyond 105% of A: expanded (or running, if C falls short of A's end)
Y_MAX = 1.618                # EWF: "Wave Y can not pass 161.8% of wave W"
CORRECTIVE_LEGS = (3, 7)     # a corrective wave holds 3 lower-degree legs (7 when it is itself a double three)

# ── zones and status (HOUSE) ──────────────────────────────────────────────────────────────────────────────────────────
CLUSTER_ATR = 0.5            # levels within max(0.5 ATR, 0.75 % of price) of each other cluster,
CLUSTER_PCT = 0.75
CLUSTER_MAX_PCT = 2.0        # never wider than 2 % of price (a monthly ATR would otherwise swallow a whole range)
ZONE_PAD_ATR = 0.25
HTF_WEIGHT = 1.5             # a higher timeframe's level counts 1.5 towards a zone's strength
APPROACH_ATR = 2.0           # Approaching: within 2 ATR or 3 % of the zone's near edge
APPROACH_PCT = 3.0
TURN_ATR = 1.0               # Turning: price has come back at least 1 ATR from an extreme made in or near the zone

# ── guideline score weights (sum 100) ─────────────────────────────────────────────────────────────────────────────────
WEIGHTS = {"fib": 40, "proportion": 10, "alternation": 10, "extension": 10, "momentum": 15, "volume": 5, "channel": 5, "context": 5}
RARE_FACTOR = 0.85           # diagonals, running flats, triangles and double threes: lower fit, alternates only while a
                             # common count exists (EWF-M: simplest pattern first)
ALT_MIN_SHARE = 0.5          # an alternate must score at least half the primary
CLOSE_CALL = 10              # an alternate within 10 points makes the primary a close call
MAX_ALTERNATES = 2
MAX_REJECTED = 3

DISCLAIMER = ("One reading of the swings, not a fact: alternates are shown. Zones and projections are reference levels, "
              "not targets or stops.")


@dataclass(frozen=True)
class Swing:
    minor: float
    intermediate: float
    floor_pct: float
    min_bars: int
    min_history: int


def swing(tf: str) -> Swing:
    return Swing(*SWING.get(tf, SWING_DEFAULT))


@dataclass
class Settings:
    """Overridable copy for tests and the inspect command; the engine reads the module constants through it."""
    ratios: dict = field(default_factory=lambda: dict(RATIOS))
    weights: dict = field(default_factory=lambda: dict(WEIGHTS))


DEFAULT = Settings()
