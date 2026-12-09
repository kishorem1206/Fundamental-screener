"""Structured results for the assistant's answers (Daylight phase 12, 8 Dec 2026).

The model writes the prose; everything a card, table or chip shows comes from here, built from the same app data the
tools read, never from the model's own text. Each block is a plain dict the page renders:

    {"type": "stock_card", ...}   one stock: price, day change, Combined score, the Nifty 50 comparison
    {"type": "readings", ...}     every reading used for that stock, each with its own date
    {"type": "table", ...}        a scan or list (top 10), with the page that shows all of it
    {"type": "sources", ...}      (built at the end) one chip per page the answer drew on, with its date

Steps are the tools that ran, in order, with how long each took; the page shows them as "Read N readings · 1.4 s".
"""
from __future__ import annotations

import time
from typing import Any

from sqlalchemy.orm import Session

from app.logger import logger

# what each tool is called in the steps list
STEP_LABEL = {
    "find_stock": "Found the stock", "stock_summary": "Read the stock's readings", "list_stocks": "Read a stored screen",
    "run_full_analysis": "Started a full analysis", "analysis_status": "Checked the full analysis", "open_page": "Opened a page",
    "open_analysis": "Opened the full analysis", "macd_scan": "Ran the MACD scanner", "rsi_divergence_scan": "Ran the RSI divergence scanner",
    "technical_scan": "Ran the technical screen", "live_quote": "Read the live quote", "market_condition": "Read the market condition",
    "portfolio_insights": "Read your trades",
}
_PAGE = {"combined": "Combined score", "quick": "Quick screener", "canslim": "CANSLIM", "stages": "Stage screener",
         "trendlines": "Trendline pressure", "technical": "Technical", "market": "Market structure"}


def _num(v: Any) -> float | None:
    try:
        return None if v is None else float(v)
    except (TypeError, ValueError):
        return None


def _day(v: Any) -> str | None:
    return str(v)[:10] if v else None


def _title(s: str | None) -> str | None:
    return s.replace("_", " ").capitalize() if s else s


def step(turn: dict, name: str, started: float, ok: bool) -> dict:
    """Record one finished tool run; returns the step (the streaming route sends it on)."""
    s = {"tool": name, "label": STEP_LABEL.get(name, name.replace("_", " ")), "ms": round((time.monotonic() - started) * 1000), "ok": ok}
    turn.setdefault("steps", []).append(s)
    return s


def _source(turn: dict, section: str, as_of: str | None, symbol: str | None = None) -> None:
    src = turn.setdefault("sources", {})
    key = (section, symbol)
    old = src.get(key)
    if old is None or (as_of and (old["as_of"] or "") < as_of):
        src[key] = {"section": section, "page": _PAGE.get(section, section), "as_of": as_of, "symbol": symbol}


def stock(db: Session, turn: dict, found) -> None:
    """The stock card and the dated readings for one stock (from the same stores as the chart page's cards)."""
    from app import glance
    from app.technical.chart import panels, research

    try:
        g = glance.glance(db, found)
    except Exception as e:                                  # a card is extra: the answer stands without it
        logger.warning("assistant: glance failed", stock=found.symbol, error=str(e))
        return
    try:
        snap = research.snapshot(db, found)
    except Exception:
        snap = {}
    try:
        q = panels.quotes(db, [found.symbol]).get(found.symbol) or {}
    except Exception:
        q = {}
    c, quick, can, st, tech = (g.get(k) or {} for k in ("combined", "quick", "canslim", "stages", "technical"))
    cap = next((t for t in snap.get("tiles", []) if t.get("key") == "market_cap"), None)
    turn.setdefault("cards", []).append({
        "type": "stock_card", "stock_id": found.id, "symbol": found.symbol, "company": found.company_name, "sector": found.sector,
        "price": _num(q.get("last") or snap.get("last")), "chg": _num(q.get("chg")), "chg_pct": _num(q.get("chg_pct")), "price_date": _day(q.get("date") or snap.get("last_date")),
        "combined": _num(c.get("combined")), "research_class": c.get("research_class"), "action": c.get("action"), "combined_as_of": _day(c.get("as_of")),
        "market_cap_cr": _num(cap.get("value")) if cap else None,
        "vs_nifty": [{"period": r["period"], "pts": _num(r.get("relative_pts"))} for r in snap.get("vs_nifty", []) if r.get("relative_pts") is not None],
    })
    rows: list[dict] = []

    def add(label: str, value: str | None, note: str | None, as_of: Any, section: str) -> None:
        if value is None:
            return
        rows.append({"label": label, "value": value, "note": note, "as_of": _day(as_of), "section": section})
        _source(turn, section, _day(as_of), found.symbol)

    if c.get("combined") is not None:
        add("Combined score", f"{c['combined']:.1f}", c.get("research_class"), c.get("as_of"), "combined")
    if c.get("quality") is not None:
        add("Quality", f"{c['quality']:.1f}", c.get("classification"), c.get("as_of"), "combined")
    if quick.get("overall") is not None:
        add("Quick screener", f"{quick['overall']:.1f}", _title(quick.get("rating")), quick.get("as_of"), "quick")
    if can.get("canslim") is not None:
        add("CANSLIM", f"{can['canslim']:.1f}", None, can.get("as_of"), "canslim")
    if st.get("stage") is not None:
        add("Stage", f"Stage {st['stage']}", st.get("sub_stage") or {1: "basing", 2: "advancing", 3: "topping", 4: "declining"}.get(st["stage"]), st.get("as_of"), "stages")
    for tl in g.get("trendlines") or []:
        if tl.get("status"):
            add(f"Trendline · {'weekly' if tl.get('timeframe') == '1W' else 'daily'}", _title(tl["status"]) or "", f"pressure {tl['pressure']:.0f}" if tl.get("pressure") is not None else None,
                tl.get("as_of"), "trendlines")
    rsi, macd, bb = (tech.get(k) or {} for k in ("rsi", "macd", "bollinger"))
    if rsi.get("value") is not None:
        add("RSI 14 · 1D", f"{rsi['value']:.1f}", _title(rsi.get("signal")), tech.get("as_of"), "technical")
    if macd.get("signal"):
        add("MACD · 1D", _title(macd["signal"]) or "", None, tech.get("as_of"), "technical")
    if bb.get("signal"):
        add("Bollinger · 1D", _title(bb["signal"]) or "", None, tech.get("as_of"), "technical")
    if rows:
        turn["cards"].append({"type": "readings", "symbol": found.symbol, "rows": rows})


def table(turn: dict, title: str, columns: list[str], rows: list[dict], total: int, link: dict) -> None:
    """A scan or list, top 10. Each row: {"symbol", "company", "cells": [...]}; `link` opens the page that shows all of it."""
    turn.setdefault("cards", []).append({"type": "table", "title": title, "columns": columns, "rows": rows[:10], "total": total, "link": link})
    _source(turn, link.get("section", ""), None)


def finish(turn: dict) -> list[dict]:
    """Every block of the answer, the source chips last."""
    out = list(turn.get("cards", []))
    src = list(turn.get("sources", {}).values())
    if src:
        out.append({"type": "sources", "items": src})
    return out
