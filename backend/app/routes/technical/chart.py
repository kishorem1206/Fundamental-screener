"""The chart workspace's data (docs/specs/tradingview/CONTRACTS.md). Read-only apart from the existing first-open step:
a stock with no intraday candles gets them from Yahoo now and joins the intraday watch list, exactly as the Bollinger
and MTF routes already do."""
from __future__ import annotations

import math
from datetime import datetime

import numpy as np
from fastapi import APIRouter, HTTPException, Query

from app.infrastructure.database.client import get_db

router = APIRouter(tags=["chart"])


def _live_state() -> dict:
    try:
        from app.prices.live import feed
        s = feed.state
        return {"running": bool(s.get("running")), "market_open": bool(s.get("market_open")), "updated_at": s.get("updated_at")}
    except Exception:  # noqa: BLE001
        return {"running": False, "market_open": False, "updated_at": None}


@router.get("/chart/{symbol:path}/candles")
def chart_candles(symbol: str, tf: str = "1D", limit: int = Query(1500, ge=1, le=5000), to: int | None = None,
                  since: int | None = None, adj: bool = False, upto: int | None = None):
    """`upto` (replay, W8): only what a replay at that moment may see; the last candle rebuilt from 5-minute candles."""
    from app.technical.chart.sector import resolve
    from app.technical.bollinger.sessions import IST
    from app.technical.chart import candles as ch

    if not ch.valid_tf(tf):
        raise HTTPException(status_code=400, detail=f"unknown timeframe {tf}: use 5M–375M in steps of 5, 1H–6H, ND, NW, 1M or NMO")
    db = get_db()
    try:
        stock = resolve(db, symbol)
        if stock is None or not (stock.id.startswith("NSE:") or stock.is_index):
            raise HTTPException(status_code=404, detail=f"{symbol} is not an NSE stock or index in the app")
        fetched = None
        intraday = ch.has_intraday(db, stock.id)
        if ch.is_intraday(tf) and not intraday and not stock.is_index:
            from app.technical.bollinger.backfill import backfill
            from app.technical.bollinger.universe import watch
            try:
                fetched = backfill(db, [stock.id])
            except Exception as exc:  # noqa: BLE001 — Yahoo unreachable: show what is stored, say why intraday is missing
                db.rollback()
                fetched = {"error": str(exc)[:200]}
            watch(db, stock.id, "opened")
            intraday = ch.has_intraday(db, stock.id)
        elif ch.is_intraday(tf) and not stock.is_index:
            from app.technical.bollinger.gapfill import fill_on_open
            from app.technical.bollinger.yahoo_bars import refresh_on_open
            fetched = fill_on_open(db, stock.id)        # days missed while the backend was off: once a day per stock
            refresh_on_open(db, stock.id)               # completed 5-minute candles from Yahoo (real OHLCV), once a minute
        full = ch.series(db, stock.id, tf, datetime.now(IST), adj=adj)
        if upto is not None:
            full = ch.as_of(db, stock.id, tf, full, upto, adj)
        cands, more = ch.window(full, limit, to, since)
        sources: dict[str, int] = {}
        for c in cands:
            sources[c.source] = sources.get(c.source, 0) + 1
        return {"stock_id": stock.id, "symbol": stock.symbol, "name": stock.company_name, "tf": tf, "is_index": stock.is_index,
                "adjusted": "none (index)" if stock.is_index else "split_bonus_dividend" if adj else "split_bonus", "intraday": intraday, "fetched_intraday": fetched,
                "candles": [ch.to_json(c) for c in cands], "sources": sources, "has_more": more,
                "corporate_actions": ch.corporate_actions(db, stock.id), "live": _live_state()}
    finally:
        db.close()


@router.get("/chart/indicators/catalog")
def chart_indicator_catalog():
    from app.technical.chart.studies import catalog
    return {"indicators": catalog()}


def _strategy_window(s: dict | None, first, last) -> dict | None:
    """The backtest runs over the whole history; the equity curve is cut to the candles shown."""
    if not s or first is None:
        return s
    return {**s, "equity": [e for e in s["equity"] if first <= e["t"] <= last]}


@router.get("/chart/{symbol:path}/indicators")
def chart_indicators(symbol: str, tf: str = "1D", specs: str = "[]", limit: int = Query(1500, ge=1, le=5000),
                     to: int | None = None, since: int | None = None, adj: bool = False, upto: int | None = None):
    """Each requested indicator computed on request over the timeframe's whole stored history (so its warm-up is
    right), then cut to the same window as /candles. `specs`: [{"key", "id", "params"}]. Nothing is stored."""
    import json
    import math

    import numpy as np

    from app.technical.chart.sector import resolve
    from app.technical.bollinger.sessions import IST
    from app.technical.chart import candles as ch
    from app.technical.chart.studies import STUDIES, Bars, compute

    if not ch.valid_tf(tf):
        raise HTTPException(status_code=400, detail=f"unknown timeframe {tf}: use 5M–375M in steps of 5, 1H–6H, ND, NW, 1M or NMO")
    try:
        wanted = json.loads(specs)
        assert isinstance(wanted, list)
    except Exception:  # noqa: BLE001
        raise HTTPException(status_code=400, detail="specs must be a JSON list of {key, id, params}")
    db = get_db()
    try:
        stock = resolve(db, symbol)
        if stock is None:
            raise HTTPException(status_code=404, detail=f"{symbol} not found")
        full = ch.series(db, stock.id, tf, datetime.now(IST), adj=adj)
        if upto is not None:          # replay (W8): as of that moment, the last candle rebuilt from 5-minute candles
            full = ch.as_of(db, stock.id, tf, full, upto, adj)
        elif to is not None:          # replay: later candles are never read (Ichimoku's lagging line, confirmations)
            full = [c for c in full if ch.epoch(c.start) < to]
        shown, _ = ch.window(full, limit, to, since)
        first = ch.epoch(shown[0].start) if shown else None
        last = ch.epoch(shown[-1].start) if shown else None
        bars = Bars(np.array([ch.epoch(c.start) for c in full], dtype=float), np.array([c.open for c in full]), np.array([c.high for c in full]),
                    np.array([c.low for c in full]), np.array([c.close for c in full]),
                    np.array([math.nan if c.volume is None else c.volume for c in full], dtype=float), ch.is_intraday(tf),
                    ctx={"db": db, "stock": stock, "tf": tf}, first_shown=len(full) - len(shown))

        def points(arr):
            return [{"t": int(t), "v": round(float(v), 6)} for t, v in zip(bars.t, arr)
                    if first is not None and first <= t <= last and not math.isnan(float(v)) and not math.isinf(float(v))]

        series, errors = {}, {}
        for spec in wanted[:20]:
            key, sid = str(spec.get("key")), spec.get("id")
            if sid not in STUDIES:
                errors[key] = "unknown indicator"
                continue
            try:
                got = compute(sid, bars, spec.get("params") or {})
            except Exception as exc:  # noqa: BLE001
                errors[key] = str(exc)[:200]
                continue
            inside = (lambda t: first is not None and t <= last + 1)
            series[key] = {"id": sid, "pane": got["pane"], "levels": got["levels"], "params": got["params"],
                           "lines": {k: points(v) for k, v in got.get("lines", {}).items()},
                           "histogram": {k: points(v) for k, v in got.get("histogram", {}).items()},
                           # W5: straight pieces, markers and a small table (legend)
                           "segments": [x for x in got.get("segments", []) if inside(x["t0"]) and x["t1"] >= (first or 0)],
                           "markers": [x for x in got.get("markers", []) if first is not None and first <= x["t"] <= last],
                           "table": got.get("table", []),
                           # W6: profiles (in the window) and a strategy's backtest
                           "profiles": [x for x in got.get("profiles", []) if inside(x["t0"]) and x["t1"] >= (first or 0)],
                           "strategy": _strategy_window(got.get("strategy"), first, last), "note": got.get("note")}
        return {"tf": tf, "series": series, "errors": errors}
    finally:
        db.close()



@router.get("/chart/{symbol:path}/mtf")
def chart_mtf(symbol: str):
    """Multi-timeframe matrix: trend, momentum, RSI, MACD, Bollinger %B, Supertrend, ADX, volume, breakout and levels
    for 1M … 5M, on completed candles, computed now from the stored candles (nothing stored)."""
    from app.technical.chart.sector import resolve
    from app.technical.chart.mtf_matrix import matrix
    db = get_db()
    try:
        stock = resolve(db, symbol)
        if stock is None:
            raise HTTPException(status_code=404, detail=f"{symbol} not found")
        return {"stock_id": stock.id, "live": _live_state(), **matrix(db, stock.id)}
    finally:
        db.close()


@router.get("/chart/sector/indices")
def chart_index_list():
    """Every NSE index with stored daily bars, usable as a chart symbol (IDX:<name>) or a comparison."""
    from app.technical.chart.sector import indices
    db = get_db()
    try:
        return {"indices": indices(db)}
    finally:
        db.close()


@router.get("/chart/{symbol:path}/compare")
def chart_compare(symbol: str, against: str = "Nifty 50", tf: str = "1D"):
    """Ratio line, RS-Ratio, RS-Momentum and relative returns against an NSE index or another stock (Market
    Structure's functions). `against`: an index name, IDX:<index>, or a stock symbol."""
    from app.technical.chart.sector import compare, resolve
    db = get_db()
    try:
        stock = resolve(db, symbol)
        if stock is None:
            raise HTTPException(status_code=404, detail=f"{symbol} not found")
        base = resolve(db, against) if against.upper().startswith("IDX:") else (resolve(db, "IDX:" + against) or resolve(db, against))
        if base is None:
            raise HTTPException(status_code=404, detail=f"{against} not found")
        out = compare(db, stock.id, base.id, tf)
        return {"stock_id": stock.id, **out, "against": base.symbol, "against_id": base.id, "against_is_index": base.is_index}
    finally:
        db.close()


@router.get("/chart/{symbol:path}/sector")
def chart_sector(symbol: str):
    """The stock's NSE sector and index, relative strength against it and the market, sector breadth, and
    like-for-like peers (basic industry, else industry) ranked by relative return. Computed now."""
    from app.technical.chart.sector import context, resolve
    db = get_db()
    try:
        stock = resolve(db, symbol)
        if stock is None:
            raise HTTPException(status_code=404, detail=f"{symbol} not found")
        return {"stock_id": stock.id, "is_index": stock.is_index, **context(db, stock.id)}
    finally:
        db.close()


@router.get("/chart/{symbol:path}/events")
def chart_events(symbol: str):
    """Results board meetings, dividends, splits and bonuses for the time-axis markers (stored NSE data)."""
    from app.technical.chart.context import events
    from app.technical.chart.sector import resolve
    db = get_db()
    try:
        stock = resolve(db, symbol)
        if stock is None:
            raise HTTPException(status_code=404, detail=f"{symbol} not found")
        return {"stock_id": stock.id, **events(db, stock.id)}
    finally:
        db.close()


@router.get("/chart/{symbol:path}/signals")
def chart_signals(symbol: str):
    """The screeners' stored readings for this stock: Stage, Trendline Pressure lines, Bollinger and MTF scans."""
    from app.technical.chart.context import signals
    from app.technical.chart.sector import resolve
    db = get_db()
    try:
        stock = resolve(db, symbol)
        if stock is None:
            raise HTTPException(status_code=404, detail=f"{symbol} not found")
        return {"stock_id": stock.id, **signals(db, stock.id)}
    finally:
        db.close()


@router.get("/chart/{symbol:path}/construct")
def chart_construct(symbol: str, type: str, tf: str = "1D", adj: bool = False, box: float | None = Query(None, gt=0),
                    reversal: float | None = Query(None, gt=0), lines: int = Query(3, ge=1, le=10), sessions: int = Query(20, ge=1, le=90)):
    """Price-built chart types (W2): Renko, line break, Kagi, point & figure, range bars, TPO and session volume
    profile, computed now from the chart's candles (app/technical/chart/constructions.py). Nothing is stored."""
    from app.technical.bollinger.sessions import IST
    from app.technical.chart import candles as ch
    from app.technical.chart import constructions as k
    from app.technical.chart.sector import resolve
    if type not in k.TYPES:
        raise HTTPException(status_code=400, detail=f"type must be one of {', '.join(k.TYPES)}")
    if not ch.valid_tf(tf):
        raise HTTPException(status_code=400, detail=f"unknown timeframe {tf}")
    db = get_db()
    try:
        stock = resolve(db, symbol)
        if stock is None:
            raise HTTPException(status_code=404, detail=f"{symbol} not found")
        return {"stock_id": stock.id, **k.build(db, stock.id, type, tf, datetime.now(IST), adj=adj, box=box, reversal=reversal,
                                                 lines=lines, sessions=sessions)}
    finally:
        db.close()


@router.get("/chart/patterns/catalog")
def chart_pattern_catalog():
    from app.technical.chart.patterns import NOTE
    from app.technical.chart.patterns.candles import catalog
    return {"candlestick": catalog(), "note": NOTE}


@router.get("/chart/{symbol:path}/patterns")
def chart_patterns(symbol: str, tf: str = "1D", limit: int = Query(1500, ge=1, le=5000), to: int | None = None,
                   since: int | None = None, kinds: str = "candles,charts", adj: bool = False):
    """`to` (replay): nothing at or after it is read, so a pattern's confirmation never uses later candles.
    Candlestick and chart patterns on the completed candles of the shown window (chart patterns are searched over
    the whole stored history, then kept if they reach into the window). Computed now; nothing is stored."""
    from app.technical.chart.sector import resolve
    from app.technical.bollinger.sessions import IST
    from app.technical.chart import candles as ch
    from app.technical.chart.patterns import NOTE
    from app.technical.chart.patterns import candles as cp
    from app.technical.chart.patterns import charts as chp

    if not ch.valid_tf(tf):
        raise HTTPException(status_code=400, detail=f"unknown timeframe {tf}: use 5M–375M in steps of 5, 1H–6H, ND, NW, 1M or NMO")
    want = set(kinds.split(","))
    db = get_db()
    try:
        stock = resolve(db, symbol)
        if stock is None:
            raise HTTPException(status_code=404, detail=f"{symbol} not found")
        full = ch.series(db, stock.id, tf, datetime.now(IST), adj=adj)
        if to is not None:            # replay: later candles are never read (Ichimoku's lagging line, confirmations)
            full = [c for c in full if ch.epoch(c.start) < to]
        shown, _ = ch.window(full, limit, to, since)
        done = [c for c in full if c.complete]
        if not shown or not done:
            return {"tf": tf, "candlestick": [], "chart": [], "note": NOTE}
        first_t, last_t = ch.epoch(shown[0].start), ch.epoch(shown[-1].start)
        ts = [ch.epoch(c.start) for c in done]
        arr = lambda f: np.array([getattr(c, f) for c in done], dtype=float)
        o, h, l, c = arr("open"), arr("high"), arr("low"), arr("close")
        v = np.array([math.nan if x.volume is None else x.volume for x in done], dtype=float)
        intraday = ch.is_intraday(tf)
        approx = np.array([intraday and (x.source != "NSE" or bool(x.partial)) for x in done])
        out = {"tf": tf, "candlestick": [], "chart": [], "note": NOTE}
        if "candles" in want:
            start = next((i for i, t in enumerate(ts) if t >= first_t), len(ts))
            for p in cp.detect(o, h, l, c, v, approx, start=start):
                if ts[p["first"]] >= first_t and ts[p["last"]] <= last_t:     # wholly inside the shown window
                    out["candlestick"].append({**p, "t": ts[p["last"]], "t0": ts[p["first"]]})
        if "charts" in want:
            cfgs = None
            if tf in ("1D", "1W"):
                from app.technical.trendlines import settings as tl_settings
                cfgs, _ = tl_settings.configs(tl_settings.load(db))
            dates = [c_.start.isoformat() for c_ in done]
            for p in chp.detect(dates, o, h, l, c, v, tf, cfgs):
                if p.get("id") == "error":
                    out.setdefault("errors", []).append(p["notes"][0])
                    continue
                pts = [[ts[int(i)], round(float(pr), 4)] for i, pr in p["points"]]
                lines = [[[ts[int(i)], round(float(pr), 4)] for i, pr in ln] for ln in p["lines"]]
                levels = [{**lv, "price": round(float(lv["price"]), 4), "from": ts[int(lv["from"])]} for lv in p["levels"]]
                reach = max([q[0] for q in pts] + [q[0] for ln in lines for q in ln] or [0])
                if reach < first_t:
                    continue
                lo_i = min([int(i) for i, _ in p["points"]] + [int(i) for ln in p["lines"] for i, _ in ln] or [len(done) - 1])
                if intraday and bool(approx[lo_i:].any()):
                    p = {**p, "confidence": "lower", "notes": p["notes"] + ["Some candles are approximate (Yahoo or partial minute readings): highs and lows can be off."]}
                out["chart"].append({**p, "points": pts, "lines": lines, "levels": levels,
                                     "status_at": ts[p["status_at"]] if p.get("status_at") is not None else None})
        return out
    finally:
        db.close()

# ── per-user content: indicator templates ──────────────────────────────────────────────────────────────────────────
from fastapi import Body, Depends  # noqa: E402

from app.auth import CurrentUser, current_user  # noqa: E402


@router.get("/chart/templates")
def list_chart_templates(user: CurrentUser = Depends(current_user)):
    from app.technical.chart import store
    db = get_db()
    try:
        return {"templates": store.list_templates(db, user.id)}
    finally:
        db.close()


@router.put("/chart/templates")
def save_chart_template(body: dict = Body(...), user: CurrentUser = Depends(current_user)):
    from app.technical.chart import store
    db = get_db()
    try:
        out = store.save_template(db, user.id, str(body.get("name", "")), body.get("specs"))
        db.commit()
        return out
    except ValueError as exc:
        db.rollback()
        raise HTTPException(status_code=400, detail=str(exc))
    finally:
        db.close()


@router.delete("/chart/templates/{name}")
def delete_chart_template(name: str, user: CurrentUser = Depends(current_user)):
    from app.technical.chart import store
    db = get_db()
    try:
        gone = store.delete_template(db, user.id, name)
        db.commit()
        return {"deleted": gone}
    finally:
        db.close()


# ── per-user content: settings (W1) ─────────────────────────────────────────────────────────────────────────────────
@router.get("/chart/settings")
def get_chart_settings(user: CurrentUser = Depends(current_user)):
    from app.technical.chart import store
    db = get_db()
    try:
        return store.get_settings(db, user.id)
    finally:
        db.close()


@router.put("/chart/settings")
def save_chart_settings(body: dict = Body(...), user: CurrentUser = Depends(current_user)):
    from app.technical.chart import store
    db = get_db()
    try:
        out = store.save_settings(db, user.id, body.get("settings"))
        db.commit()
        return out
    except ValueError as exc:
        db.rollback()
        raise HTTPException(status_code=400, detail=str(exc))
    finally:
        db.close()


# ── per-user content: layouts (Phase 10) ──────────────────────────────────────────────────────────────────────────
@router.get("/chart/layouts")
def list_chart_layouts(user: CurrentUser = Depends(current_user)):
    from app.technical.chart import store
    db = get_db()
    try:
        return {"layouts": store.list_layouts(db, user.id)}
    finally:
        db.close()


@router.put("/chart/layouts")
def save_chart_layout(body: dict = Body(...), user: CurrentUser = Depends(current_user)):
    from app.technical.chart import store
    db = get_db()
    try:
        out = store.save_layout(db, user.id, str(body.get("name", "")), body.get("layout"))
        db.commit()
        return out
    except ValueError as exc:
        db.rollback()
        raise HTTPException(status_code=400, detail=str(exc))
    finally:
        db.close()


@router.delete("/chart/layouts/{name}")
def delete_chart_layout(name: str, user: CurrentUser = Depends(current_user)):
    from app.technical.chart import store
    db = get_db()
    try:
        gone = store.delete_layout(db, user.id, name)
        db.commit()
        return {"deleted": gone}
    finally:
        db.close()


@router.put("/chart/drawing-prefs")
def save_drawing_prefs(body: dict = Body(...), user: CurrentUser = Depends(current_user)):
    """Drawing templates, each tool's last look and the favourite tools (kept beside the chart settings)."""
    from app.technical.chart import store
    db = get_db()
    try:
        out = store.save_drawing_prefs(db, user.id, body)
        db.commit()
        return out
    except ValueError as exc:
        db.rollback()
        raise HTTPException(status_code=400, detail=str(exc))
    finally:
        db.close()


# ── per-user content: drawings (Phase 6) ───────────────────────────────────────────────────────────────────────────
@router.get("/chart/drawings")
def list_chart_drawings(symbol: str, user: CurrentUser = Depends(current_user)):
    from app.technical.chart.sector import resolve
    from app.technical.chart import store
    db = get_db()
    try:
        stock = resolve(db, symbol)
        if stock is None:
            raise HTTPException(status_code=404, detail=f"{symbol} not found")
        return {"stock_id": stock.id, "drawings": store.list_drawings(db, user.id, stock.id)}
    finally:
        db.close()


@router.put("/chart/drawings")
def save_chart_drawing(body: dict = Body(...), user: CurrentUser = Depends(current_user)):
    from fastapi.responses import JSONResponse

    from app.technical.chart import store
    db = get_db()
    try:
        out = store.save_drawing(db, user.id, body)
        db.commit()
        return out
    except store.VersionConflict as exc:
        db.rollback()
        return JSONResponse(status_code=409, content={"detail": "changed elsewhere", "current": exc.args[0]})
    except ValueError as exc:
        db.rollback()
        raise HTTPException(status_code=400, detail=str(exc))
    finally:
        db.close()


@router.post("/chart/images")
def upload_chart_image(body: dict = Body(...), user: CurrentUser = Depends(current_user)):
    """W3 Image drawing: {content_type, data (base64)} → {name, url}. PNG, JPEG, WebP or GIF up to 2 MB."""
    import base64
    import binascii

    from app.technical.chart import store
    try:
        data = base64.b64decode(str(body.get("data") or ""), validate=True)
    except (binascii.Error, ValueError):
        raise HTTPException(status_code=400, detail="data must be base64")
    try:
        name = store.save_image(user.id, str(body.get("content_type") or ""), data)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc))
    return {"name": name, "url": f"/api/technical/chart/images/{name}"}


@router.get("/chart/images/{name}")
def get_chart_image(name: str, user: CurrentUser = Depends(current_user)):
    from fastapi.responses import Response

    from app.technical.chart import store
    got = store.read_image(user.id, name)
    if got is None:
        raise HTTPException(status_code=404, detail="no such image")
    return Response(content=got[0], media_type=got[1], headers={"Cache-Control": "private, max-age=86400"})


# ── my scripts (W6) ────────────────────────────────────────────────────────────────────────────────────────────────
@router.get("/chart/scripts")
def list_chart_scripts(user: CurrentUser = Depends(current_user)):
    from app.technical.chart import store
    db = get_db()
    try:
        return {"scripts": store.list_scripts(db, user.id)}
    finally:
        db.close()


@router.post("/chart/scripts/check")
def check_chart_script(body: dict = Body(...), user: CurrentUser = Depends(current_user)):
    from app.technical.chart import store
    try:
        return {"ok": True, "plots": store.check_script(str(body.get("code") or ""))}
    except ValueError as exc:
        return {"ok": False, "error": str(exc)}


@router.put("/chart/scripts")
def save_chart_script(body: dict = Body(...), user: CurrentUser = Depends(current_user)):
    from app.technical.chart import store
    db = get_db()
    try:
        out = store.save_script(db, user.id, str(body.get("name") or ""), str(body.get("code") or ""), str(body.get("pane") or "own"))
        db.commit()
        return out
    except ValueError as exc:
        db.rollback()
        raise HTTPException(status_code=400, detail=str(exc))
    finally:
        db.close()


@router.delete("/chart/scripts/{name}")
def delete_chart_script(name: str, user: CurrentUser = Depends(current_user)):
    from app.technical.chart import store
    db = get_db()
    try:
        gone = store.delete_script(db, user.id, name)
        db.commit()
        return {"deleted": gone}
    finally:
        db.close()


# ── alerts (W7) ────────────────────────────────────────────────────────────────────────────────────────────────────
def _alert_out(a) -> dict:
    return {"id": a.id, "stock_id": a.stock_id, "symbol": a.stock_id.removeprefix("NSE:").removeprefix("IDX:") if not a.stock_id.startswith("IDX:") else a.stock_id,
            "tf": a.tf, "condition": a.condition, "frequency": a.frequency, "expires_at": a.expires_at.isoformat() if a.expires_at else None,
            "message": a.message, "notify": a.notify, "status": a.status, "last_fired_bar": a.last_fired_bar,
            "last_checked_at": a.last_checked_at.isoformat() if a.last_checked_at else None, "created_at": a.created_at.isoformat()}


@router.get("/chart/alerts")
def list_chart_alerts(user: CurrentUser = Depends(current_user)):
    from sqlalchemy import select

    from app.infrastructure.database.models import ChartAlert
    db = get_db()
    try:
        rows = db.execute(select(ChartAlert).where(ChartAlert.user_id == user.id).order_by(ChartAlert.created_at.desc())).scalars()
        return {"alerts": [_alert_out(a) for a in rows], "email_ready": bool(__import__("app.config", fromlist=["config"]).config.smtp_user)}
    finally:
        db.close()


@router.post("/chart/alerts")
def create_chart_alert(body: dict = Body(...), user: CurrentUser = Depends(current_user)):
    from app.infrastructure.database.models import ChartAlert
    from app.technical.chart import alerts
    from app.technical.chart.sector import resolve
    db = get_db()
    try:
        stock = resolve(db, str(body.get("symbol") or ""))
        if stock is None:
            raise HTTPException(status_code=404, detail="symbol not found")
        try:
            v = alerts.check(body)
        except (ValueError, TypeError) as exc:
            raise HTTPException(status_code=400, detail=str(exc))
        now = alerts._now()
        a = ChartAlert(user_id=user.id, stock_id=stock.id, status="active", created_at=now, updated_at=now, **v)
        db.add(a)
        db.flush()
        try:                                   # say at once whether it holds now (it fires only per its frequency)
            alerts.evaluate(db, a, None)
        except ValueError as exc:
            db.rollback()
            raise HTTPException(status_code=400, detail=str(exc))
        db.commit()
        return _alert_out(a)
    finally:
        db.close()


@router.patch("/chart/alerts/{alert_id}")
def update_chart_alert(alert_id: int, body: dict = Body(...), user: CurrentUser = Depends(current_user)):
    from app.infrastructure.database.models import ChartAlert
    from app.technical.chart import alerts
    db = get_db()
    try:
        a = db.get(ChartAlert, alert_id)
        if a is None or a.user_id != user.id:
            raise HTTPException(status_code=404, detail="no such alert")
        if "status" in body and set(body) == {"status"}:
            if body["status"] not in ("active", "paused"):
                raise HTTPException(status_code=400, detail="status is active or paused")
            a.status = body["status"]
        else:
            try:
                v = alerts.check({"tf": a.tf, "condition": a.condition, "frequency": a.frequency, "notify": a.notify, **body})
            except (ValueError, TypeError) as exc:
                raise HTTPException(status_code=400, detail=str(exc))
            for k, val in v.items():
                setattr(a, k, val)
            a.status, a.last_fired_bar = "active", None
        a.updated_at = alerts._now()
        db.commit()
        return _alert_out(a)
    finally:
        db.close()


@router.delete("/chart/alerts/{alert_id}")
def delete_chart_alert(alert_id: int, user: CurrentUser = Depends(current_user)):
    from app.infrastructure.database.models import ChartAlert
    db = get_db()
    try:
        a = db.get(ChartAlert, alert_id)
        if a is None or a.user_id != user.id:
            return {"deleted": False}
        db.delete(a)
        db.commit()
        return {"deleted": True}
    finally:
        db.close()


@router.get("/chart/alert-events")
def chart_alert_events(since_id: int = 0, limit: int = Query(100, ge=1, le=500), user: CurrentUser = Depends(current_user)):
    from sqlalchemy import select

    from app.infrastructure.database.models import ChartAlertEvent
    db = get_db()
    try:
        rows = db.execute(select(ChartAlertEvent).where(ChartAlertEvent.user_id == user.id, ChartAlertEvent.id > since_id)
                          .order_by(ChartAlertEvent.id.desc()).limit(limit)).scalars().all()
        return {"events": [{"id": e.id, "alert_id": e.alert_id, "fired_at": e.fired_at.isoformat(), "bar_t": e.bar_t, "price": e.price, "text": e.text,
                            "delivery": e.delivery, "seen": e.seen} for e in rows]}
    finally:
        db.close()


@router.post("/chart/alert-events/seen")
def chart_alert_events_seen(user: CurrentUser = Depends(current_user)):
    from sqlalchemy import update

    from app.infrastructure.database.models import ChartAlertEvent
    db = get_db()
    try:
        db.execute(update(ChartAlertEvent).where(ChartAlertEvent.user_id == user.id, ChartAlertEvent.seen.is_(False)).values(seen=True))
        db.commit()
        return {"ok": True}
    finally:
        db.close()


@router.post("/chart/alerts/check")
def check_chart_alerts_now(user: CurrentUser = Depends(current_user)):
    """Check this user's active alerts now (the live feed does it every minute while NSE is open)."""
    from sqlalchemy import select

    from app.infrastructure.database.models import ChartAlert
    from app.technical.chart import alerts
    db = get_db()
    try:
        fired = [alerts.check_one(db, a) for a in db.execute(select(ChartAlert).where(ChartAlert.user_id == user.id, ChartAlert.status == "active")).scalars().all()]
        db.commit()
        return {"fired": sum(1 for f in fired if f is not None)}
    finally:
        db.close()


@router.post("/chart/alerts/parse")
def parse_chart_alert(body: dict = Body(...), user: CurrentUser = Depends(current_user)):
    """"Alert me when…": the free model proposes a structured alert for the user to confirm (never saved here)."""
    from app.technical.chart import alerts
    try:
        return alerts.parse_request(str(body.get("text") or ""))
    except Exception as exc:  # noqa: BLE001 — any model answer that cannot be used becomes a message, never a 500
        return {"error": str(exc)[:300]}


@router.post("/chart/alerts/test-email")
def chart_alert_test_email(user: CurrentUser = Depends(current_user)):
    from app.technical.chart import alerts
    return {"result": alerts.send_email("Chart alerts: test email", "This test email confirms the app can send your chart alerts.")}


# ── watchlists and panels (W9) ─────────────────────────────────────────────────────────────────────────────────────
@router.get("/chart/watchlists")
def list_chart_watchlists(user: CurrentUser = Depends(current_user)):
    from app.technical.chart import store
    db = get_db()
    try:
        return {"watchlists": store.list_watchlists(db, user.id)}
    finally:
        db.close()


@router.put("/chart/watchlists")
def save_chart_watchlist(body: dict = Body(...), user: CurrentUser = Depends(current_user)):
    from app.technical.chart import store
    db = get_db()
    try:
        out = store.save_watchlist(db, user.id, str(body.get("name") or ""), body.get("items") or [], body.get("id"))
        db.commit()
        return out
    except ValueError as exc:
        db.rollback()
        raise HTTPException(status_code=400, detail=str(exc))
    except Exception as exc:  # noqa: BLE001 — a duplicate name
        db.rollback()
        raise HTTPException(status_code=400, detail="a watchlist with that name exists" if "uq_chart_watchlists" in str(exc) else str(exc)[:200])
    finally:
        db.close()


@router.delete("/chart/watchlists/{wid}")
def delete_chart_watchlist(wid: int, user: CurrentUser = Depends(current_user)):
    from app.technical.chart import store
    db = get_db()
    try:
        gone = store.delete_watchlist(db, user.id, wid)
        db.commit()
        return {"deleted": gone}
    finally:
        db.close()


@router.get("/chart/quotes")
def chart_quotes(symbols: str):
    from app.technical.chart.panels import quotes
    db = get_db()
    try:   # up to 1,000: an index group (Nifty Total Market) has about 750 members; one query either way
        return {"quotes": quotes(db, [s.strip() for s in symbols.split(",") if s.strip()][:1000])}
    finally:
        db.close()


@router.get("/chart/ratios")
def chart_ratios(user: CurrentUser = Depends(current_user)):
    """R10: the user's own yearly ratios, the fields they can use and examples."""
    from app.fundamental.calculations import user_ratios
    from app.technical.chart import store
    db = get_db()
    try:
        return {"ratios": store.list_ratios(db, user.id),
                "fields": [{"name": k, "about": v[1]} for k, v in user_ratios.FIELDS.items()] + [{"name": k, "about": v} for k, v in user_ratios.DERIVED.items()],
                "examples": [{"name": n, "formula": f} for n, f in user_ratios.EXAMPLES], "max": user_ratios.MAX_RATIOS}
    finally:
        db.close()


@router.post("/chart/ratios/check")
def chart_ratio_check(body: dict = Body(...), user: CurrentUser = Depends(current_user)):
    from app.fundamental.calculations import user_ratios
    try:
        user_ratios.check(str(body.get("formula") or ""))
        return {"ok": True}
    except ValueError as exc:
        return {"ok": False, "error": str(exc)}


@router.put("/chart/ratios")
def chart_ratio_save(body: dict = Body(...), user: CurrentUser = Depends(current_user)):
    from app.technical.chart import store
    db = get_db()
    try:
        out = store.save_ratio(db, user.id, str(body.get("name") or ""), str(body.get("formula") or ""), body.get("old_name"))
        db.commit()
        return {"ratios": out}
    except ValueError as exc:
        db.rollback()
        raise HTTPException(status_code=400, detail=str(exc))
    finally:
        db.close()


@router.delete("/chart/ratios/{name}")
def chart_ratio_delete(name: str, user: CurrentUser = Depends(current_user)):
    from app.technical.chart import store
    db = get_db()
    try:
        out = store.delete_ratio(db, user.id, name)
        db.commit()
        return {"ratios": out}
    finally:
        db.close()


@router.get("/chart/ratios/values")
def chart_ratio_values(symbol: str, user: CurrentUser = Depends(current_user)):
    """Every saved ratio worked out on one stock's fiscal years."""
    from app.fundamental.calculations import user_ratios
    from app.glance import resolve as resolve_stock
    from app.technical.chart import store
    db = get_db()
    try:
        stock = resolve_stock(db, symbol)
        if stock is None or not stock.id.startswith("NSE:"):
            raise HTTPException(status_code=404, detail="ratios are for stocks")
        return user_ratios.for_stock(db, stock.id, store.list_ratios(db, user.id))
    finally:
        db.close()


@router.get("/chart/watchgroups")
def chart_watch_groups(user: CurrentUser = Depends(current_user)):
    """R8: the read-only groups the Watchlist panel can show besides the user's own lists."""
    from app.technical.chart.panels import watch_groups
    db = get_db()
    try:
        return watch_groups(db, user.id)
    finally:
        db.close()


@router.get("/chart/watchgroups/{kind}")
def chart_watch_group(kind: str, code: str | None = None, user: CurrentUser = Depends(current_user)):
    from app.technical.chart.panels import watch_group
    db = get_db()
    try:
        return watch_group(db, user.id, kind, code)
    finally:
        db.close()


@router.get("/chart/hotlists")
def chart_hotlists(limit: int = Query(20, ge=1, le=100)):
    from app.technical.chart.panels import hotlists
    db = get_db()
    try:
        return hotlists(db, limit)
    finally:
        db.close()


@router.get("/chart/calendar")
def chart_calendar(days: int = Query(14, ge=1, le=60), symbol: str | None = None):
    from app.technical.chart.panels import calendar
    db = get_db()
    try:
        return calendar(db, days, symbol)
    finally:
        db.close()


@router.get("/chart/news")
def chart_news(symbol: str | None = None, limit: int = Query(40, ge=1, le=200)):
    from app.technical.chart.panels import news
    db = get_db()
    try:
        return news(db, symbol, limit)
    finally:
        db.close()


# ── AI range (W10): facts computed by the app, words from a free model ──────────────────────────────────────────────
@router.get("/chart/range/facts")
def chart_range_facts(symbol: str, tf: str, t0: int, t1: int):
    from app.technical.chart.ai_range import facts
    from app.technical.chart.sector import resolve
    db = get_db()
    try:
        stock = resolve(db, symbol)
        if stock is None:
            raise HTTPException(status_code=404, detail="symbol not found")
        try:
            return {"facts": facts(db, stock, tf, t0, t1)}
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))
    finally:
        db.close()


@router.post("/chart/range/explain")
def chart_range_explain(body: dict = Body(...), user: CurrentUser = Depends(current_user)):
    from app.technical.chart.ai_range import explain
    from app.technical.chart.sector import resolve
    db = get_db()
    try:
        stock = resolve(db, str(body.get("symbol") or ""))
        if stock is None:
            raise HTTPException(status_code=404, detail="symbol not found")
        try:
            return explain(db, stock, str(body.get("tf") or "1D"), int(body["t0"]), int(body["t1"]), str(body.get("mode") or "explain"), str(body.get("question") or ""))
        except (ValueError, KeyError) as exc:
            raise HTTPException(status_code=400, detail=str(exc))
    finally:
        db.close()


# ── stock screens (W11) ────────────────────────────────────────────────────────────────────────────────────────────
@router.get("/chart/screen/{screen}")
def chart_screen(screen: str, symbol: str, expiry: str | None = None):
    from app.technical.chart import screens
    from app.technical.chart.panels import news
    from app.technical.chart.sector import resolve
    db = get_db()
    try:
        stock = resolve(db, symbol)
        if stock is None:
            raise HTTPException(status_code=404, detail="symbol not found")
        if screen == "technicals":
            return screens.technicals(db, stock)
        if screen == "seasonals":
            return screens.seasonals(db, stock)
        if screen == "filings":
            return screens.filings(db, stock)
        if screen == "news":
            return news(db, stock.id, 200)
        if screen == "options":
            return screens.options(stock, expiry)
        if screen == "volatility":
            return screens.volatility(db, stock, expiry)
        if screen == "etfs":
            return screens.etfs_for(db, stock)
        if screen == "bonds":
            return screens.bonds_for(db, stock)
        if screen == "industry":                       # R3: industry quartiles and rank (stocks only)
            from app.fundamental.framework import peer_stats
            from app.glance import resolve as resolve_stock
            st = resolve_stock(db, stock.id) if stock.id.startswith("NSE:") else None
            if st is None:
                raise HTTPException(status_code=404, detail="industry figures are kept for stocks, not indices")
            return peer_stats.industry_stats(db, st)
        if screen == "history":                        # R12: month-by-month score history, point in time (stocks only)
            from app.fundamental.framework import trajectory
            if not stock.id.startswith("NSE:"):
                raise HTTPException(status_code=404, detail="score history is kept for stocks, not indices")
            return trajectory.for_stock(db, stock.id, wait=True)   # about a second per stock; cached for the day
        if screen == "odds":                           # R13: results-day odds against the base rate, with the test table
            from app.fundamental.results import odds
            if not stock.id.startswith("NSE:"):
                raise HTTPException(status_code=404, detail="results odds are for stocks, not indices")
            return odds.for_stock(db, stock.id)        # {"status": "preparing"} while the daily model builds (~10 s)
        if screen == "factors":                        # R11: momentum factor percentiles (stocks only)
            from app.technical import factors
            if not stock.id.startswith("NSE:"):
                raise HTTPException(status_code=404, detail="factors are for stocks, not indices")
            return factors.for_stock(db, stock.id)
        if screen == "plan":                           # R9: facts for the Plan panel (stocks only)
            from app.technical.chart import research
            if not stock.id.startswith("NSE:"):
                raise HTTPException(status_code=404, detail="plans are for stocks, not indices")
            return research.plan_facts(db, stock)
        if screen == "results":                        # R7: moves on past results days (stocks only)
            from app.technical.chart import research
            if not stock.id.startswith("NSE:"):
                raise HTTPException(status_code=404, detail="results are kept for stocks, not indices")
            return research.results_moves(db, stock)
        if screen == "bands":                          # R6: own-history P/E and P/B bands (stocks only)
            from app.technical.chart import research
            if not stock.id.startswith("NSE:"):
                raise HTTPException(status_code=404, detail="these figures are kept for stocks, not indices")
            return research.bands(db, stock)
        if screen == "quality":                        # R5: moat evidence and capital quality (stocks only)
            from app.technical.chart import research
            if not stock.id.startswith("NSE:"):
                raise HTTPException(status_code=404, detail="these figures are kept for stocks, not indices")
            return research.quality(db, stock)
        if screen == "valuation":                      # R4: reverse DCF and normalized-profit bridge (stocks only)
            from app.technical.chart import research
            if not stock.id.startswith("NSE:"):
                raise HTTPException(status_code=404, detail="valuation is kept for stocks, not indices")
            return research.valuation(db, stock)
        if screen == "research":                       # R1: the Research panel's Snapshot
            from app.technical.chart import research
            return research.snapshot(db, stock)
        if screen in ("financials", "forecast", "details"):
            from app.technical.chart import fundamentals
            return getattr(fundamentals, screen)(db, stock)
        raise HTTPException(status_code=404, detail="no such screen")
    finally:
        db.close()


# ── community: private notes (W12) ─────────────────────────────────────────────────────────────────────────────────
@router.get("/chart/notes")
def list_chart_notes(symbol: str, user: CurrentUser = Depends(current_user)):
    from app.technical.chart import screens
    from app.technical.chart.sector import resolve
    db = get_db()
    try:
        stock = resolve(db, symbol)
        if stock is None:
            raise HTTPException(status_code=404, detail="symbol not found")
        return screens.notes(db, user.id, stock)
    finally:
        db.close()


@router.put("/chart/notes")
def save_chart_note(body: dict = Body(...), user: CurrentUser = Depends(current_user)):
    from datetime import timezone as _tz

    from app.infrastructure.database.models import ChartNote
    from app.technical.chart.sector import resolve
    title, text_ = str(body.get("title") or "").strip()[:120], str(body.get("body") or "").strip()[:5000]
    if not title and not text_:
        raise HTTPException(status_code=400, detail="a note needs a title or some text")
    db = get_db()
    try:
        stock = resolve(db, str(body.get("symbol") or ""))
        if stock is None:
            raise HTTPException(status_code=404, detail="symbol not found")
        now = datetime.now(_tz.utc)
        n = db.get(ChartNote, int(body["id"])) if body.get("id") else None
        if n is not None and n.user_id != user.id:
            raise HTTPException(status_code=404, detail="no such note")
        if n is None:
            n = ChartNote(user_id=user.id, stock_id=stock.id, created_at=now, title="", body="")
            db.add(n)
        n.title, n.body, n.kind, n.updated_at = title or text_[:60], text_, "idea" if body.get("kind") == "idea" else "note", now
        db.commit()
        return {"id": n.id}
    finally:
        db.close()


@router.delete("/chart/notes/{note_id}")
def delete_chart_note(note_id: int, user: CurrentUser = Depends(current_user)):
    from app.infrastructure.database.models import ChartNote
    db = get_db()
    try:
        n = db.get(ChartNote, note_id)
        if n is None or n.user_id != user.id:
            return {"deleted": False}
        db.delete(n)
        db.commit()
        return {"deleted": True}
    finally:
        db.close()


# ── F&O history from NSE's daily files, read on demand ─────────────────────────────────────────────────────────────
@router.get("/chart/fo/summary")
def chart_fo_summary(symbol: str, days: int = Query(60, ge=5, le=250)):
    from app.ingestion.nse_fo_files import FoUnavailable
    from app.technical.chart import fo_history
    from app.technical.chart.sector import resolve
    db = get_db()
    try:
        stock = resolve(db, symbol)
        if stock is None:
            raise HTTPException(status_code=404, detail="symbol not found")
        try:
            return fo_history.summary(db, stock, days)
        except (ValueError, FoUnavailable) as exc:
            return {"error": str(exc)}
    finally:
        db.close()


@router.get("/chart/fo/contract")
def chart_fo_contract(symbol: str, expiry: str, strike: float | None = None, type: str | None = None, days: int = Query(60, ge=5, le=250)):
    from datetime import date as _date

    from app.ingestion.nse_fo_files import FoUnavailable
    from app.technical.chart import fo_history
    from app.technical.chart.sector import resolve
    db = get_db()
    try:
        stock = resolve(db, symbol)
        if stock is None:
            raise HTTPException(status_code=404, detail="symbol not found")
        try:
            exp = datetime.strptime(expiry, "%d-%b-%Y").date() if "-" in expiry and not expiry[:4].isdigit() else _date.fromisoformat(expiry)
            return fo_history.contract(db, stock, exp, strike, type if type in ("CE", "PE") else None, days)
        except (ValueError, FoUnavailable) as exc:
            return {"error": str(exc)}
    finally:
        db.close()


@router.get("/chart/fo/participants")
def chart_fo_participants(days: int = Query(30, ge=5, le=250)):
    from app.ingestion.nse_fo_files import FoUnavailable
    from app.technical.chart import fo_history
    db = get_db()
    try:
        try:
            return fo_history.participants(db, days)
        except FoUnavailable as exc:
            return {"error": str(exc)}
    finally:
        db.close()


@router.delete("/chart/drawings/{drawing_id}")
def delete_chart_drawing(drawing_id: str, user: CurrentUser = Depends(current_user)):
    from app.technical.chart import store
    db = get_db()
    try:
        gone = store.delete_drawing(db, user.id, drawing_id)
        db.commit()
        return {"deleted": gone}
    finally:
        db.close()


# ── Daylight phase 13: the Filings view's "Check NSE again" (read now from NSE's results feed, never stored) ──────────
@router.get("/chart/filings/check")
def chart_filings_check(symbol: str):
    from app.ingestion.nse_filings import NseFilings, ist_date
    from app.technical.chart.sector import resolve
    db = get_db()
    try:
        stock = resolve(db, symbol)
        if stock is None or not stock.id.startswith("NSE:"):
            raise HTTPException(status_code=404, detail="filings are kept for stocks")
        try:
            found = NseFilings(pace=0.5).results(stock.id.split(":", 1)[1])[:8]
        except Exception as exc:  # noqa: BLE001 — NSE being unreachable is an answer, not a crash
            return {"items": [], "error": f"NSE did not answer ({type(exc).__name__}); try again in a minute."}
        return {"items": [{"period_end": f.period_end.isoformat(), "basis": f.basis, "audited": f.audited,
                           "date": (ist_date(f.published_at) or f.period_end).isoformat() if f.published_at else None,
                           "url": f.readable_url or f.pdf_url or f.xbrl_url} for f in found],
                "source": "NSE results feed, read now (not stored; the nightly filings job adds them to the app)."}
    finally:
        db.close()
