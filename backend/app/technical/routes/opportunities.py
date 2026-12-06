"""Daily Technical Opportunity Dashboard (app/technical/opportunities): the five shortlists, and one stock's reasons for being on them."""
from __future__ import annotations

import gzip
import json

from fastapi import APIRouter, HTTPException, Request, Response

from app.infrastructure.database.client import get_db

router = APIRouter(tags=["opportunities"])


def _settings(request: Request):
    from app.technical.opportunities.rules import from_query

    try:
        return from_query(dict(request.query_params))
    except (ValueError, TypeError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


def _json(request: Request, data: dict) -> Response:
    body = json.dumps(data, separators=(",", ":"), default=str).encode()
    if "gzip" in request.headers.get("accept-encoding", ""):
        return Response(gzip.compress(body, compresslevel=5), media_type="application/json", headers={"Content-Encoding": "gzip", "Vary": "Accept-Encoding"})
    return Response(body, media_type="application/json")


@router.get("/opportunities")
def dashboard(request: Request):
    """All five categories (every qualifying stock, ranked), with scan times, freshness and market context. Query
    parameters override the thresholds in app/technical/opportunities/rules.py (e.g. ?upper_tf=1W&div_tf=4H)."""
    from app.technical.opportunities.build import cached

    cfg = _settings(request)
    db = get_db()
    try:
        return _json(request, cached(db, cfg))
    finally:
        db.close()


@router.get("/opportunities/stock/{symbol}")
def stock(symbol: str, request: Request):
    """One stock: every category it is listed in (with the qualifying conditions), its refinement read and score."""
    from app.technical.bollinger.refine import refine
    from app.technical.opportunities.build import cached, load

    cfg = _settings(request)
    db = get_db()
    try:
        data = cached(db, cfg)
        sym = symbol.upper()
        found = {key: next((x for x in c["items"] if x["sym"] == sym), None) for key, c in data["categories"].items()}
        st = next(iter(load(db, f"NSE:{sym}").values()), None)
        if st is None:
            raise HTTPException(status_code=404, detail=f"{sym} is not in the scan")
        conf = st.get("conf") or {}
        return _json(request, {"symbol": sym, "name": st["name"], "sector": st["sector"], "as_of": data["as_of"], "computed_at": data["computed_at"],
                               "scanned": data["scanned"], "categories": {k: v for k, v in found.items() if v},
                               "top": next((x for x in data.get("top") or [] if x["sym"] == sym), None), "structure": st.get("ds"),
                               "groups": data.get("groups"), "titles": {k: c["title"] for k, c in data["categories"].items()},
                               "confluence": conf, "rsi_score": st.get("rsi_conf"), "macd_score": st.get("macd_conf"),
                               "refine": refine(st["bb"], None, conf.get("status")) if st["bb"] else None,
                               "timeframes": {tf: {"bb": [c["signal"], c["direction"], c["detail"]],
                                                   "rsi": (st["rsi"].get(tf) or {}).get("metrics", {}).get("rsi"),
                                                   "rsi_signal": (st["rsi"].get(tf) or {}).get("signal"),
                                                   "macd_signal": (st["macd"].get(tf) or {}).get("signal"),
                                                   "last_completed": c["metrics"].get("last_completed")} for tf, c in st["bb"].items()}})
    finally:
        db.close()
