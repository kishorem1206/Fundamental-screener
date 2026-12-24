"""What the stored tests and past closes amount to, in one place, so a page and its summary use the same words."""
from __future__ import annotations

FEW = 20  # trades below which a backtest is not judged
LOW, HIGH = 0.25, 0.75  # share of past days with a lower volatility


def volatility(percentile: float) -> str:
    return "LOW" if percentile < LOW else "USUAL" if percentile <= HIGH else "HIGH"


def backtest(s: dict | None) -> str:
    """NONE, TOO_FEW, MADE_MONEY, LOST_MONEY or COULD_BE_LUCK. `range` is the 95% range of the average trade."""
    if not s:
        return "NONE"
    if not s["range"] or s["trades"] < FEW:
        return "TOO_FEW"
    low, high = s["range"]
    return "MADE_MONEY" if low > 0 else "LOST_MONEY" if high < 0 else "COULD_BE_LUCK"


def study(result: dict, group: str) -> dict | None:
    """What the stored test of the base rules showed for NIFTY or the ten stocks. PASSED is the bar the page states: the whole
    range above zero in the first nine months and the average above zero in the held-back three."""
    first, held = (result[part].get(group, {}).get("base") for part in ("dev", "held"))
    if not first or not held or not first["n"] or not held["n"]:
        return None
    means, ranges = (first["mean"], held["mean"]), (first["range"], held["range"])
    verdict = "PASSED" if first["range"][0] > 0 and held["mean"] > 0 else "LOST" if all(r[1] < 0 for r in ranges) else "NO_EDGE"
    return {"verdict": verdict, "average": "BELOW" if all(m < 0 for m in means) else "ABOVE" if all(m > 0 for m in means) else "MIXED"}
