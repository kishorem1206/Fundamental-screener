"""Reverse DCF: the cash-flow growth today's price implies (R4, docs/analysis/trade-reference/IMPLEMENTATION_ROADMAP.md).

Built on the deep report's **own** Base-case DCF (app/fundamental/bie/valuation.py), from what that report stored.
Nothing in the deep report is changed or re-run. Stored inputs used:
  - the five forecast years' free cash flow to the firm (FCFF) and NOPAT;
  - each year's present value, so the report's own timing and part-year are kept;
  - the cost of capital, terminal growth and terminal return on capital;
  - the minority share and the assets added in the equity bridge;
  - the share count.

**The question.** Hold year 1 as the report forecasts it. Let free cash flow, and NOPAT with it, grow at one rate g
in years 2–5. Keep the report's terminal value formula:

    NOPAT₅ × (1 + g_T) × (1 − g_T ÷ ROC) ÷ (WACC − g_T)

What g makes the equity value equal today's market value? Solved by bisection.

**Outputs:**
  - implied_growth     g, as above;
  - model_growth       the report's own Base path, (FCFF₅ ÷ FCFF₁)^(1/4) − 1;
  - check_per_share    this function's value at the report's own path, which must equal the report's DCF per share.
                       It proves the reconstruction.

Not for lenders: the deep report has no free-cash-flow DCF for them.
"""
from __future__ import annotations

from datetime import date


def _ev(rows: list[dict], weights: list[float], tv_df: float, wacc: float, g_t: float, roc: float, g: float | None) -> float:
    """Enterprise value with the report's present-value weights. g=None: the report's own path; else year 1 as
    forecast and g a year after."""
    f1, n1 = rows[0]["fcff"], rows[0]["nopat"]
    fcffs = [r["fcff"] for r in rows] if g is None else [f1 * (1 + g) ** k for k in range(len(rows))]
    nopat_last = rows[-1]["nopat"] if g is None else n1 * (1 + g) ** (len(rows) - 1)
    tv = nopat_last * (1 + g_t) * (1 - max(g_t, 0.0) / roc) / (wacc - g_t)
    return sum(w * f for w, f in zip(weights, fcffs)) + tv_df * tv


def reverse_dcf(base: dict, valuation: dict, price: float, lo: float = -0.5, hi: float = 1.0) -> dict | None:
    """`base`: the report's Base scenario (rows, dcf_pv, dcf_ev, dcf); `valuation`: the report's valuation block."""
    rows, pv = base.get("rows") or [], base.get("dcf_pv") or []
    coc = valuation.get("cost_of_capital") or {}
    wacc, g_t, roc = coc.get("wacc"), coc.get("terminal_growth"), valuation.get("roc")
    bridge = valuation.get("equity_bridge") or {}
    shares = valuation.get("shares")
    if not rows or len(pv) != len(rows) or None in (wacc, g_t, roc, shares, base.get("dcf_ev")) or any(r.get("fcff") is None for r in rows):
        return None
    if rows[0]["fcff"] <= 0 or rows[0]["nopat"] <= 0 or not price:
        return None
    weights = [p / r["fcff"] for p, r in zip(pv, rows)]
    tv_pv = base["dcf_ev"] - sum(pv)
    tv_raw = rows[-1]["nopat"] * (1 + g_t) * (1 - max(g_t, 0.0) / roc) / (wacc - g_t)
    tv_df = tv_pv / tv_raw
    minority, added = bridge.get("minority", 0.0) or 0.0, bridge.get("added", 0.0) or 0.0
    to_equity = lambda ev: (ev * (1 - minority) + added) / shares            # noqa: E731  (the report's own bridge)
    check = to_equity(_ev(rows, weights, tv_df, wacc, g_t, roc, None))
    target_ev = (price * shares - added) / (1 - minority)
    f = lambda g: _ev(rows, weights, tv_df, wacc, g_t, roc, g) - target_ev     # noqa: E731
    model_growth = (rows[-1]["fcff"] / rows[0]["fcff"]) ** (1 / (len(rows) - 1)) - 1 if rows[-1]["fcff"] > 0 else None
    out = {"model_growth": model_growth, "check_per_share": check, "report_per_share": base.get("dcf"), "price": price,
           "wacc": wacc, "terminal_growth": g_t, "roc": roc, "years": len(rows)}
    if f(lo) > 0:
        return {**out, "implied_growth": None, "note": f"even {lo:.0%} a year would leave the value above the price"}
    if f(hi) < 0:
        return {**out, "implied_growth": None, "note": f"the price needs more than {hi:.0%} a year"}
    for _ in range(80):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if f(mid) < 0 else (lo, mid)
    return {**out, "implied_growth": (lo + hi) / 2, "note": None}


def _inputs(db, stock_id: str) -> dict | None:
    """The few stored numbers the reverse DCF needs, read from the deep report (build_report takes ~20 s)."""
    from app.fundamental.bie.report.builder import build_report
    r = build_report(db, stock_id, narrative=False)
    v = r.get("valuation") or {}
    if not v or "skipped" in v or v.get("is_lender") or "Base" not in (v.get("scenarios") or {}):
        return {"none": True}
    b = v["scenarios"]["Base"]
    return {"base": {"rows": [{"fcff": x.get("fcff"), "nopat": x.get("nopat")} for x in b.get("rows") or []], "dcf_pv": b.get("dcf_pv"),
                     "dcf_ev": b.get("dcf_ev"), "dcf": b.get("dcf")},
            "valuation": {"cost_of_capital": v.get("cost_of_capital"), "roc": v.get("roc"), "shares": v.get("shares"),
                          "equity_bridge": {k: (v.get("equity_bridge") or {}).get(k) for k in ("minority", "added")}},
            "report_price": v.get("price")}


def _key(stock_id: str, built) -> str:
    return f"rdcf:inputs:v1:{stock_id}:{built.isoformat() if hasattr(built, 'isoformat') else built}"


def _prepare(stock_id: str, key: str) -> None:
    from app.infrastructure.database.client import get_db
    from app.infrastructure.redis.client import cache_delete, cache_set_json
    db = get_db()
    try:
        cache_set_json(key, _inputs(db, stock_id), 60 * 24 * 3600)   # until the next build (the key carries the build time)
        db.commit()
    except Exception as exc:  # noqa: BLE001
        from app.logger import logger
        logger.warning("reverse DCF: inputs not prepared", stock_id=stock_id, error=str(exc))
        db.rollback()
    finally:
        db.close()
        cache_delete(key + ":lock")


def for_stock(db, stock_id: str, price: float, wait: bool = False) -> dict | None:
    """From the deep report on record (never rebuilt here). None when there is no deep report, or no DCF (lenders).
    The inputs are read once per build and cached; until then {"status": "preparing"} (read in the background)."""
    from app.fundamental.bie.jobs import built_at
    from app.infrastructure.redis.client import cache_get, cache_get_json, cache_set
    built = built_at(db, stock_id)
    if built is None:
        return None
    key = _key(stock_id, built)
    inp = cache_get_json(key)
    if inp is None:
        if wait:
            _prepare(stock_id, key)
            inp = cache_get_json(key)
        else:
            if not cache_get(key + ":lock"):
                cache_set(key + ":lock", "1", 300)
                import threading
                threading.Thread(target=_prepare, args=(stock_id, key), name=f"rdcf-{stock_id}", daemon=True).start()
            return {"status": "preparing"}
    if not inp or inp.get("none"):
        return None
    out = reverse_dcf(inp["base"], inp["valuation"], price)
    if out:
        out["report_built"] = (built.date() if hasattr(built, "date") else built).isoformat() if hasattr(built, "isoformat") else str(built)[:10]
        out["report_price"] = inp.get("report_price")
        out["as_of"] = date.today().isoformat()
    return out
