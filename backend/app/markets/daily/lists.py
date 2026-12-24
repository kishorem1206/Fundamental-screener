"""The lists of the Daily Market Intelligence page and the seven checks of its research shortlist, as limits on the rows of
session.py. The tables are filtered in the browser (frontend/src/pages/markets/daily/sections.tsx) with the same limits; change both."""
from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

STRONG_QUALITY, ENOUGH_SIGNS = 70, 60
NEAR_LINE = ("PRE_BREAKOUT", "DEVELOPING")
_LEAST, _MOST = float("-inf"), float("inf")


@dataclass(frozen=True)
class Chosen:
    """The limits a person can change on the page, as the page starts with them."""
    rvol: float = 2
    pv: str = "any"
    tight: bool = False
    near_high: bool = False
    frame: str = "1D"
    change: float = 3
    clv: float = 0.5
    rsi: bool = False
    breakout: bool = False
    score: float = 60


@dataclass(frozen=True)
class List:
    title: str
    limits: str  # in words, for the evidence
    rank: str  # a row without this figure is not in the table
    passes: Callable[[dict], bool]


def _v(r: dict, key: str, blank: float = 0) -> float:
    return blank if r.get(key) is None else r[key]


def _from(key: str, low: float = _LEAST, high: float = _MOST) -> Callable[[dict], bool]:
    """The figure is there and inside both limits."""
    return lambda r: r.get(key) is not None and low <= r[key] <= high


def _all(*tests: Callable[[dict], bool]) -> Callable[[dict], bool]:
    return lambda r: all(t(r) for t in tests)


def _above_usual_value(sign: int) -> Callable[[dict], bool]:
    return lambda r: _v(r, "change_pct") * sign > 0 and r.get("avg_turnover20_cr") is not None and _v(r, "turnover_cr") > r["avg_turnover20_cr"]


def _recovering(r: dict) -> bool:
    return r.get("low52_sessions_ago") is not None and 3 <= r["low52_sessions_ago"] <= 60 and _v(r, "from_low52_pct") >= 15


_SHARE = lambda r: not r["etf"]  # noqa: E731
_HIGH = "from_high52_pct"
FIXED: dict[str, dict[str, List]] = {
    "movers": {
        "value-up": List("Turnover ↑, price up", "traded value above its 20-day average and a rising price", "turnover_cr", _above_usual_value(1)),
        "value-down": List("Turnover ↑, price down", "traded value above its 20-day average and a falling price", "turnover_cr", _above_usual_value(-1)),
    },
    "highs": {
        "nh": List("New 52-week highs", "the day’s high above every high of the year before", "change_pct", lambda r: r.get("new_high52") is True),
        "nl": List("New 52-week lows", "the day’s low below every low of the year before", "change_pct", lambda r: r.get("new_low52") is True),
        "w1": List("Within 1% of 52w high", "close within 1% of the 52-week high", _HIGH, _from(_HIGH, -1)),
        "w3": List("Within 3%", "close within 3% of the 52-week high", _HIGH, _from(_HIGH, -3)),
        "w5": List("Within 5%", "close within 5% of the 52-week high", _HIGH, _from(_HIGH, -5)),
        "rec": List("Recovering from 52w lows", "52-week low 3 to 60 days ago and the close at least 15% above it", "from_low52_pct", _recovering),
        "hist": List("Near stored-history high", "close within 5% of the highest price stored, which starts in September 2023", "from_hist_high_pct", _from("from_hist_high_pct", -5)),
    },
    "closing": {
        "high": List("Closing near the high", "close in the top tenth of the day’s range", "clv", _from("clv", 0.8)),
        "low": List("Closing near the low", "close in the bottom tenth of the day’s range", "clv", _from("clv", high=-0.8)),
        "vs": List("High volume · strong close", "at least 1.5 times the usual volume and a close in the top fifth of the day’s range", "rvol", _all(_from("rvol", 1.5), _from("clv", 0.6))),
        "vw": List("High volume · weak close", "at least 1.5 times the usual volume and a close in the bottom fifth of the day’s range", "rvol", _all(_from("rvol", 1.5), _from("clv", high=-0.6))),
    },
    "accumulation": {
        "obv": List("OBV rising · price flat", "on-balance volume up by 3 days of usual volume in 20 days, price within 5%", "obv_days", _all(_SHARE, _from("obv_days", 3), _from("ret20", -5, 5))),
        "adl": List("A/D rising", "accumulation/distribution up by 2 days of usual volume in 20 days, in a sideways share", "adl_days", _all(_SHARE, _from("adl_days", 2), lambda r: r.get("consolidating") is True)),
        "dry": List("Volume dry-up", "volume of 5 days at most 60% of the 50-day average, a 20-day range of at most 12%, above the 50-day average", "dryup",
                    _all(_SHARE, _from("dryup", high=0.6), _from("range20_pct", high=12), lambda r: r.get("above_sma50") is True)),
        "contract": List("Range contraction", "daily swings at most 75% of those 20 days ago, a 20-day range of at most 15%", "atr_ratio", _all(_SHARE, _from("atr_ratio", high=0.75), _from("range20_pct", high=15))),
    },
    "delivery": {
        "pct": List("Delivery % rising", "delivery share of the last 10 days at least 5 points above the 40 before", "deliv_trend_pp", _all(_SHARE, _from("deliv_trend_pp", 5))),
        "qty": List("Delivery qty rising", "delivery quantity of the last 10 days at least 1.5 times the 40 before", "deliv_qty_ratio", _all(_SHARE, _from("deliv_qty_ratio", 1.5))),
        "up": List("Price ↑ · delivery ↑", "up over 5 days, delivery share up at least 3 points", "deliv_trend_pp", _all(_SHARE, lambda r: _v(r, "ret5") > 0, _from("deliv_trend_pp", 3))),
        "flat": List("Consolidating · delivery ↑", "a 10-day range of at most 8%, delivery share up at least 3 points", "deliv_trend_pp", _all(_SHARE, _from("range10_pct", high=8), _from("deliv_trend_pp", 3))),
        "down": List("Price ↓ · delivery ↑", "down over 5 days, delivery share up at least 3 points", "deliv_trend_pp", _all(_SHARE, lambda r: _v(r, "ret5") < 0, _from("deliv_trend_pp", 3))),
        "unusual": List("Unusually high delivery today", "the day’s delivery share at least 10 points and 2 standard deviations above its 60-day average", "deliv_vs_usual_pp",
                        _all(_SHARE, _from("deliv_vs_usual_pp", 10), _from("deliv_z", 2))),
    },
}
_PV = {"up-up": "price up on rising volume", "down-up": "price down on rising volume", "up-down": "price up on falling volume", "down-down": "price down on falling volume"}
_FRAMES = {"1D": ("change_pct", "rvol", "clv", "on the day"), "1W": ("wk_change", "wk_rvol", "wk_clv", "over 5 days"), "1M": ("mo_change", "mo_rvol", "mo_clv", "over 21 days")}


def _unusual(c: Chosen) -> List:
    def moves(r: dict) -> bool:
        if r.get("change_pct") is None or r.get("vol_trend") is None:
            return False
        return f"{'up' if r['change_pct'] > 0 else 'down'}-{'up' if r['vol_trend'] >= 1 else 'down'}" == c.pv
    tests = [lambda r: c.rvol == 0 or _v(r, "rvol") > c.rvol]
    said = [f"more than {c.rvol:g} times the usual volume"] if c.rvol else []
    for on, test, text in ((c.pv != "any", moves, _PV.get(c.pv, "")), (c.tight, _from("range10_pct", high=8), "a 10-day range of at most 8%"), (c.near_high, _from("from_high20_pct", -3, 0), "within 3% below the 20-day high")):
        if on:
            tests.append(test)
            said.append(text)
    return List("Unusual volume", ", ".join(said) or "no limit is set", "rvol", _all(*tests))


def _expansion(c: Chosen) -> List:
    change, volume, close, when = _FRAMES[c.frame]
    tests = [_from(change, c.change), lambda r: _v(r, volume) >= max(c.rvol, 1.0001), _from(close, c.clv)]
    said = [f"up at least {c.change:g}% {when}", f"at least {max(c.rvol, 1):g} times the usual volume", f"closing strength of {c.clv:g} or more"]
    for on, test, text in ((c.rsi, _from("rsi", 50, 80), "RSI of 50 to 80"), (c.breakout, lambda r: r.get("breakout20") is True, "close above the 20-day high")):
        if on:
            tests.append(test)
            said.append(text)
    return List("Price and volume expansion", ", ".join(said), change, _all(*tests))


def find(part: str, name: str | None, c: Chosen) -> List | None:
    """The list on screen, None where a tab only ranks and has no limit of its own."""
    if part == "unusual":
        return _unusual(c)
    if part == "expansion":
        return _expansion(c)
    if part == "accumulation" and name == "score":
        return List("Early accumulation", f"a sideways share with an accumulation score of {c.score:g} or more", "acc_score", lambda r: _v(r, "acc_score", -1) >= c.score)
    return FIXED.get(part, {}).get(name or "")


def rows_of(found: List, rows: list[dict]) -> list[dict]:
    return [r for r in rows if r.get(found.rank) is not None and found.passes(r)]


# ── The research shortlist ──
# Each check reads one engine's own stored number, None where that engine has no reading. Nothing is blended into a score.

def _near_line(r: dict) -> bool | None:
    if r.get("tl_d_status") is None and r.get("tl_w_status") is None:
        return None
    return any(r.get(f"{k}_status") in NEAR_LINE and r.get(f"{k}_distance") is not None and 0 <= r[f"{k}_distance"] <= 3 for k in ("tl_d", "tl_w"))


def _stage(r: dict) -> bool | None:
    if r.get("stage") is None:
        return None
    return (r["stage"] == 1 and r.get("stage_near_breakout") is True) or r.get("sub_stage") in ("Early Stage 2", "Established Stage 2")


def _accumulation(r: dict) -> bool | None:
    if r.get("acc_score") is None:
        return False if r.get("consolidating") is False else None
    return r["acc_score"] >= ENOUGH_SIGNS


def _tight(r: dict) -> bool | None:
    if r.get("range20_pct") is None or r.get("from_high20_pct") is None:
        return None
    return r["range20_pct"] <= 12 and -5 <= r["from_high20_pct"] <= 0


# id: (name on the page, the check, the date key of its reading or None for this page's own session)
CHECKS: dict[str, tuple[str, Callable[[dict], bool | None], str | None]] = {
    "fund": ("Strong fundamentals", lambda r: None if r.get("quality") is None else r["quality"] >= STRONG_QUALITY, "fw_as_of"),
    "sector": ("Sector leading or improving", lambda r: None if r.get("sector_quadrant") is None else r["sector_quadrant"] in ("LEADING", "IMPROVING"), None),
    "rs": ("Beats Nifty 500", lambda r: None if r.get("rs20") is None else r["rs20"] > 0, None),
    "accum": ("Accumulation", _accumulation, None),
    "tight": ("Tightening near resistance", _tight, None),
    "trend": ("Approaching trendline breakout", _near_line, "tl_d_as_of"),
    "stage": ("Stage 1 near breakout or early Stage 2", _stage, "stage_as_of"),
}


def checks(row: dict, reading: dict | None) -> list[bool | None]:
    """The seven checks for one row of the session with the other engines' readings of the same stock."""
    r = row | (reading or {})
    return [test(r) for _, test, _ in CHECKS.values()]


def checked(rows: list[dict], readings: dict[str, dict]) -> dict[str, list[bool | None]]:
    """By stock, for every share the app knows. ETFs are left out, as on the page."""
    return {r["stock_id"]: checks(r, readings.get(r["stock_id"])) for r in rows if r["stock_id"] and not r["etf"]}
