"""Figures the report compares with the price, worked out on the official close (app/prices/official_close.py). Pure functions, used by the
sections as they are read and by a corrected revision of a saved report, so both do the same sum on the unrounded close."""
from __future__ import annotations

from app.fundamental.calculations.display import half_up


def methods(rows: list[dict], price: float | None) -> list[dict]:
    """The fair-value table's rows with their distance from the price."""
    out = []
    for row in rows:
        r = {k: v for k, v in row.items() if k not in ("upside_pct", "margin_of_safety_pct", "price_above_value_pct")}
        value = r.get("value")
        if value and price:
            r["upside_pct"] = half_up((value / price - 1) * 100, 1)
            # margin of safety: how far below the value the price is; none when the price is above it
            r["margin_of_safety_pct"] = half_up((1 - price / value) * 100, 1) if value > price else None
            r["price_above_value_pct"] = half_up((price / value - 1) * 100, 1) if price > value else None
        out.append(r)
    return out


def consensus(entry: dict, close: dict | None) -> dict:
    """A third party's target against the report's close, not against the price that party's page showed when it was read."""
    target, price = entry.get("target_price_mean"), (close or {}).get("price")
    if not target or not price:
        return entry
    return {**entry, "implied_upside_pct": (target / price - 1) * 100, "compared_with": {"price": price, "on": close.get("session") or close.get("as_of"), "kind": close.get("price_kind")}}


def market_cap(full: dict, close: dict | None) -> float | None:
    """₹: the close times the shares the analysis was made on. None when they are not on file."""
    market = full.get("market") or {}
    shares, price = market.get("shares_outstanding"), (close or {}).get("price")
    return float(shares) * float(price) if shares and price else None


def put_in(full: dict, close: dict | None, market: dict | None) -> dict:
    """A saved report as it reads on the official close. Nothing stored is changed, and nothing is scored again: the multiples stay as they were
    worked out, and where that was at another market value `multiples_at` says which: a report made while the market was open (`price`), or one
    whose market value came from another count of the shares (`price` None)."""
    info = full.get("company_info")
    if not isinstance(info, dict) or not close or close.get("price") is None:
        return full
    before = info.get("current_price") if isinstance(info.get("current_price"), dict) else {}
    if before.get("price_kind"):
        return full
    info = {**info, "current_price": close}
    cap = market_cap({"market": market or {}}, close)
    if cap:
        info["market_cap"] = cap
        used = (full.get("metrics") or {}).get("market_cap")
        if used and abs(used / cap - 1) > 0.0005 and round(used / 1e7) != round(cap / 1e7):
            info["multiples_at"] = {"market_cap": used, "price": before.get("price") if abs((before.get("price") or 0) - close["price"]) > 0.004 else None, "at": before.get("as_of")}
    return {**full, "company_info": info}


def deep_methods(deep: dict | None, close: dict | None) -> bool:
    """The deep report's methods beside the report's own price: a deep report rebuilt on a later day holds that day's price, which this report
    must not show. True where it was put right (in place)."""
    if not deep or not close or close.get("price_kind") not in ("OFFICIAL_CLOSE", "PRIOR_CLOSE") or str(deep.get("price_date") or "")[:10] <= str(close["session"]):
        return False
    deep["price"], deep["price_date"] = close["price"], close["session"]
    base = deep.get("base") or {}
    if base.get("average"):
        base["gap"] = base["average"] / close["price"] - 1
    return True
