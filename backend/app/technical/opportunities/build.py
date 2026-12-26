"""Builds the dashboard from the stored scans: load every stock's readings once, run the five categories, rank each list
by its own score, and attach the scan times, data freshness and market context. Cached in Redis per scan stamp and
settings, so a page load reads the stored result; a new scan (daily, or the live incremental one) changes the stamp.

Snapshot (once per market day, from scripts/scheduled/daily.sh after the scans):
    cd backend && .venv/bin/python -m app.technical.opportunities.build --snapshot
"""
from __future__ import annotations

import hashlib
import json
import sys
from datetime import date, datetime, timedelta, timezone

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.logger import logger
from app.technical.opportunities import categories as cat
from app.technical.opportunities import screens as scr
from app.technical.opportunities import screens_elliott as sew
from app.technical.elliott_profile import CURRENT, VERSION
from app.technical.opportunities import screens_more as sm
from app.technical.opportunities import screens_setups as named
from app.technical.opportunities import top as top_list
from app.technical.opportunities.rules import DEFAULT, Settings

IST = timezone(timedelta(hours=5, minutes=30))
CATEGORIES = {
    "upper": ("Fresh upper band touch", cat.upper_touch),
    "monthly_lower": ("Monthly lower band", cat.monthly_lower),
    "div_macd": ("RSI divergence + MACD cross below zero", cat.div_macd),
    "confluence": ("Multi-timeframe bullish alignment", cat.confluence),
    "refined": ("Refined entry candidates", cat.refined),
    "trendline": ("Trendline breakout watch", scr.trendline_watch),
    "volume": ("Volume buildup before a breakout", scr.volume_buildup),
    "squeeze": ("Bollinger Band squeeze", scr.squeeze),
    "retest": ("Breakout retest", scr.breakout_retest),
    "resistance": ("Horizontal resistance breakout watch", sm.resistance_watch),
    "consolidation": ("Tight consolidation / ATR compression", sm.consolidation),
    "breakouts": ("Fresh breakouts", sm.fresh_breakouts),
    "high52": ("52-week high leadership", sm.high_52w),
    "expansion": ("Bollinger Band expansion", sm.band_expansion),
    "pullback": ("Healthy pullback in an uptrend", sm.healthy_pullback),
    "reclaim": ("EMA reclaim / trend recovery", sm.ema_reclaim),
    "middle": ("Middle Bollinger Band recovery", sm.middle_recovery),
    "stage2": ("Stage 2 uptrend", sm.stage2),
    "golden": ("Golden cross / trend transition", sm.golden_cross),
    "trend": ("Strong trend candidates", sm.strong_trend),
    "rsi_div": ("RSI bullish divergence", sm.rsi_divergence),
    "macd_rev": ("MACD momentum reversal", sm.macd_reversal),
    "oversold": ("Oversold recovery", sm.oversold_recovery),
    "rs": ("Relative strength leaders", None),          # built after the others: "strength with a fresh setup" reads them
    "rr": ("Favourable reward:risk", None),             # built after the others: a ratio needs a setup behind it
    "entry_trigger": ("Entry trigger developing", None),  # views of the refined list
    "ltf": ("Lower timeframe confirmation", None),
    **sew.LISTS,                                          # E5: the Elliott Wave lists, from the stored Elliott scan
    **named.LISTS,                                        # the Setups page's stored scan; not in CONSTRUCTIVE_LISTS or top.FAMILY
}
# the dashboard's groups, in order; a category appears in one group
GROUPS = [
    ("pre_breakout", "Pre-breakout", ["trendline", "resistance", "volume", "squeeze", "consolidation"]),
    ("momentum", "Momentum & strength", ["breakouts", "rs", "high52", "upper", "expansion"]),
    ("pullback", "Pullback & continuation", ["pullback", "retest", "reclaim", "middle"]),
    ("trend", "Trend & structure", ["stage2", "golden", "confluence", "trend"]),
    ("reversal", "Reversal & recovery", ["rsi_div", "macd_rev", "div_macd", "monthly_lower", "oversold"]),
    ("entry", "Entry opportunities", ["refined", "ltf", "rr", "entry_trigger"]),
    ("elliott", "Elliott & Fibonacci", list(sew.LISTS)),
    ("setups", "Named setups", list(named.LISTS)),
]
CONSTRUCTIVE_LISTS = ("upper", "trendline", "squeeze", "retest", "volume", "resistance", "consolidation", "breakouts", "high52", "expansion", "pullback",
                      "reclaim", "middle", "stage2", "golden", "trend", "rsi_div", "macd_rev", "oversold", "div_macd", "refined", "confluence",
                      *sew.LISTS)
INDICES = ("nifty-50", "nifty-100", "nifty-200", "nifty-500", "nifty-total-market")


def stamps(db: Session) -> dict:
    row = db.execute(text("select (select max(computed_at) from bb_scan), (select max(computed_at) from mtf_scan), "
                          "(select max(as_of) from opportunity_snapshot), (select max(computed_at) from daily_structure), "
                          "(select max(computed_at) from trendline_scores), (select max(computed_at) from stage_scores)")).one()
    out = {"bollinger": row[0], "mtf": row[1], "snapshot": row[2], "structure": row[3], "trendlines": row[4], "stages": row[5], "elliott": None, "setups": None}
    if _has_elliott(db):                  # (a new Elliott scan refreshes the cached dashboard too)
        out["elliott"] = db.execute(text("select max(computed_at) from elliott_scan")).scalar()
    if _has_setups(db):
        out["setups"] = db.execute(text("select max(computed_at) from setup_scan")).scalar()
    return out


def _has_setups(db: Session) -> bool:
    return db.execute(text("select to_regclass('setup_scan') is not null")).scalar()


def _has_elliott(db: Session) -> bool:
    return db.execute(text("select to_regclass('elliott_scan') is not null")).scalar()


# the stored Elliott columns the lists read (the full reading stays in the table)
EW_COLS = ("timeframe", "status", "setup", "pattern", "direction", "state", "implication", "zone_low", "zone_high", "zone_n", "zone_pct",
           "invalidation", "invalidation_side", "inval_pct", "inval_atr", "total", "parts", "close_call", "alt_setup", "alt_direction")


def load(db: Session, stock_id: str | None = None) -> dict[str, dict]:
    """Every scanned stock's stored readings (or one stock's, with `stock_id`)."""
    one = " and stock_id = :s" if stock_id else ""
    p = {"s": stock_id}
    stocks: dict[str, dict] = {}
    members: dict[str, list[str]] = {}
    for sid, idx in db.execute(text("select stock_id, index_id from index_constituents where effective_to is null and index_id = any(:i)" + one), {"i": list(INDICES), **p}).all():
        members.setdefault(sid, []).append(idx)
    for r in db.execute(text("select id, symbol, company_name, sector, market_cap_category from stocks where is_active and id in (select distinct stock_id from bb_scan)"
                              + (" and id = :s" if stock_id else "")), p).all():
        stocks[r.id] = {"id": r.id, "sym": r.symbol, "name": r.company_name, "sector": r.sector, "mcap_cat": r.market_cap_category,
                        "idx": members.get(r.id, []), "bb": {}, "rsi": {}, "macd": {}, "conf": None, "rsi_conf": None, "macd_conf": None}
    for sid, tf, sig, d, det, m in db.execute(text("select stock_id, timeframe, signal, direction, detail, metrics from bb_scan where true" + one), p).all():
        if sid in stocks:
            stocks[sid]["bb"][tf] = {"signal": sig, "direction": d, "detail": det, "metrics": m or {}}
    for sid, sc, status, stage, intraday, det in db.execute(text("select stock_id, score, status, stage, intraday, detail from bb_confluence where true" + one), p).all():
        if sid in stocks:
            det = det or {}
            stocks[sid]["conf"] = {"score": float(sc), "status": status, "status_label": det.get("status_label"), "stage": stage, "intraday": intraday,
                                   "limited": bool(det.get("limited_history")), "reasons": det.get("reasons") or []}
    for ind, sid, tf, sig, d, det, m in db.execute(text("select indicator, stock_id, timeframe, signal, direction, detail, metrics from mtf_scan where true" + one), p).all():
        if sid in stocks:
            stocks[sid]["rsi" if ind == "RSI" else "macd"][tf] = {"signal": sig, "direction": d, "detail": det, "metrics": m or {}}
    for ind, sid, sc, status in db.execute(text("select indicator, stock_id, score, status from mtf_confluence where true" + one), p).all():
        if sid in stocks:
            stocks[sid]["rsi_conf" if ind == "RSI" else "macd_conf"] = {"score": float(sc), "status": status}
    for sid, m in db.execute(text("select stock_id, metrics from daily_structure where true" + one), p).all():
        if sid in stocks:
            stocks[sid]["ds"] = m or {}
    latest = db.execute(text("select max(as_of) from trendline_scores")).scalar()
    for r in db.execute(text("select * from trendline_scores where as_of = :d" + one), {**p, "d": latest}).mappings().all():
        if r["stock_id"] in stocks:
            stocks[r["stock_id"]].setdefault("tl", {})[r["timeframe"]] = dict(r)
    for r in db.execute(text("select stock_id, stage, sub_stage, confidence, rs, high_52w, high_distance_pct, weeks_in_stage, stage_since, next_stage, prev_stage from stage_scores where true" + one), p).mappings().all():
        if r["stock_id"] in stocks:
            stocks[r["stock_id"]]["stage"] = dict(r)
    if _has_elliott(db):
        for r in db.execute(text(f"select stock_id, {', '.join(EW_COLS)} from elliott_scan where {CURRENT} and status = 'OK' and timeframe in ('1D', '1W')" + one), p).mappings().all():
            if r["stock_id"] in stocks:
                stocks[r["stock_id"]].setdefault("ew", {})[r["timeframe"]] = dict(r)
    if _has_setups(db):
        for sid, setup, m in db.execute(text("select stock_id, setup, metrics from setup_scan where eligible" + one), p).all():
            if sid in stocks:
                stocks[sid].setdefault("setups", {})[setup] = m
    return stocks


def previous_refined(db: Session, as_of: date | None) -> tuple[date | None, dict[str, dict]]:
    """The last snapshot's refined list before `as_of` (yesterday's list, for "setup invalidated")."""
    if as_of is None:
        return None, {}
    day = db.execute(text("select max(as_of) from opportunity_snapshot where as_of < :d"), {"d": as_of}).scalar()
    if day is None:
        return None, {}
    rows = db.execute(text("select stock_id, label, data from opportunity_snapshot where as_of = :d and category = 'refined' and rank is not null"), {"d": day}).all()
    return day, {sid: {"as_of": day.isoformat(), "label": label, "data": data or {}} for sid, label, data in rows}


def _as_of(stocks: dict[str, dict]) -> date | None:
    days = [st["bb"]["1D"]["metrics"].get("last_completed") for st in stocks.values() if st["bb"].get("1D")]
    days = sorted(d for d in days if d)
    return date.fromisoformat(days[-1][:10]) if days else None


def _freshness(db: Session, as_of: date | None) -> dict:
    last5 = db.execute(text("select max(last_completed) from bb_scan where timeframe = '5M'")).scalar()
    now = datetime.now(IST)
    market_open = now.weekday() < 5 and (now.hour, now.minute) >= (9, 15) and (now.hour, now.minute) <= (15, 30)
    lag = None
    if last5:
        try:
            lag = round((now - datetime.fromisoformat(last5)).total_seconds() / 60)
        except ValueError:
            lag = None
    status = "current"
    notes = []
    if market_open and (lag is None or lag > 20):
        status = "delayed"
        notes.append(f"the last completed 5-minute candle is {lag} minutes old" if lag is not None else "no intraday candles recorded today")
    expected = now.date() if now.hour >= 18 and now.weekday() < 5 else None
    if expected and as_of and as_of < expected:
        status = "delayed"
        notes.append(f"daily candles end on {as_of.isoformat()}; today's close is added by the nightly job")
    return {"status": status, "daily_as_of": as_of.isoformat() if as_of else None, "intraday_last": last5, "intraday_lag_minutes": lag,
            "market_open": market_open, "notes": notes}


def _context(db: Session) -> dict | None:
    try:
        from app.markets.structure.view import overview
        o = overview(db, "Nifty 50")
        b = o.get("breadth") or {}
        return {"as_of": o.get("as_of"), "condition": o.get("condition"), "condition_since": o.get("condition_since"), "reasons": (o.get("reasons") or [])[:3],
                "breadth": {k: b.get(k) for k in ("date", "stocks", "advances", "declines", "above_50", "above_200", "new_highs", "new_lows") if b.get(k) is not None}}
    except Exception as exc:  # noqa: BLE001 — context is optional
        logger.warning("opportunities: market context unavailable", error=str(exc))
        return None


def build(db: Session, cfg: Settings = DEFAULT, with_context: bool = True) -> dict:
    stocks = load(db)
    as_of = _as_of(stocks)
    prev_day, prev = previous_refined(db, as_of)
    lists: dict[str, list[dict]] = {k: [] for k in CATEGORIES}
    failed = 0
    for st in stocks.values():
        for key, (_, fn) in CATEGORIES.items():
            if fn is None:
                continue
            try:
                item = fn(st, cfg)
            except Exception as exc:  # noqa: BLE001 — one stock never stops the dashboard
                failed += 1
                logger.warning("opportunities: stock failed", stock_id=st["id"], category=key, error=str(exc))
                continue
            if item is not None:
                lists[key].append(item)
        if st["id"] in prev and not any(x["id"] == st["id"] for x in lists["refined"][-1:]):
            try:
                gone = cat.invalidated(st, prev[st["id"]])
            except Exception:  # noqa: BLE001
                gone = None
            if gone:
                lists["refined"].append(gone)
    # relative strength last: "strength with a fresh setup" needs the setups found above
    fresh = {x["id"] for k in ("upper", "trendline", "squeeze", "retest", "volume") for x in lists[k]
             if not (k == "upper" and x["label"] == "Extended / chase risk") and not (k == "squeeze" and x["label"] == "Bearish squeeze")
             and not (k == "retest" and x["label"] == "Failed breakout")}
    for st in stocks.values():
        try:
            item = scr.rs_leaders(st, cfg, fresh)
        except Exception as exc:  # noqa: BLE001
            failed += 1
            logger.warning("opportunities: stock failed", stock_id=st["id"], category="rs", error=str(exc))
            continue
        if item is not None:
            lists["rs"].append(item)
    # favourable reward:risk needs a setup behind the ratio: a ranked-kind entry on another constructive list
    setups = {x["id"] for k in CONSTRUCTIVE_LISTS for x in lists[k] if x.get("rankable", True) and not (k == "squeeze" and x["label"] == "Bearish squeeze")
              and not (k == "retest" and x["label"] == "Failed breakout") and not (k == "refined" and x.get("timing_rank", 0) < 1)}
    for st in stocks.values():
        try:
            item = sm.favorable_rr(st, cfg, setups)
        except Exception as exc:  # noqa: BLE001
            failed += 1
            logger.warning("opportunities: stock failed", stock_id=st["id"], category="rr", error=str(exc))
            continue
        if item is not None:
            lists["rr"].append(item)
    # two views of the refined list (copies, so each keeps its own rank)
    lists["entry_trigger"] = [{**x, "label": x["label"]} for x in lists["refined"] if x.get("timing") == "ENTRY_TRIGGER_DEVELOPING"]
    lists["ltf"] = [{**x} for x in lists["refined"] if (x.get("timing_rank") or 0) >= 2 and (x.get("cols") or {}).get("ltf") and (x.get("cols") or {}).get("structure")]
    out = {}
    for key, (title, _) in CATEGORIES.items():
        items = sorted(lists[key], key=lambda x: (-x["score"], x["sym"]))
        if key == "div_macd":
            ranked = [x for x in items if x["group"] == "both"]
        elif key == "refined":
            ranked = [x for x in items if x["timing_rank"] >= 1 and x["rr_ok"]]
        elif key == "retest":
            ranked = [x for x in items if x["label"] != "Failed breakout"]
        elif key in ("entry_trigger", "ltf"):
            items = sorted(items, key=lambda x: (-(x.get("quality") or 0), x["sym"]))
            ranked = [x for x in items if x["rr_ok"]]
        else:
            ranked = [x for x in items if x.get("rankable", True)]
        for i, x in enumerate(ranked, 1):
            x["rank"] = i
        ids = {id(x) for x in ranked}
        items = ranked + [x for x in items if id(x) not in ids]     # the ranked list first, then the listed-but-unranked
        out[key] = {"title": title, "qualifying": len(ranked), "items": items, "top": cfg.top,
                    "groups": _groups(key, items)}
    st = stamps(db)
    return {"as_of": as_of.isoformat() if as_of else None, "computed_at": datetime.now(IST).isoformat(timespec="seconds"),
            "scanned": {"stocks": len(stocks), "intraday": sum(1 for s in stocks.values() if (s.get("conf") or {}).get("intraday")),
                        "bollinger_at": st["bollinger"].isoformat() if st["bollinger"] else None, "mtf_at": st["mtf"].isoformat() if st["mtf"] else None,
                        "failed": failed},
            "previous_snapshot": prev_day.isoformat() if prev_day else None,
            "freshness": _freshness(db, as_of), "context": _context(db) if with_context else None,
            "settings": cfg.as_dict(), "categories": out, "groups": [{"id": g, "title": t, "categories": ks} for g, t, ks in GROUPS],
            "top": top_list.build(out, stocks, cfg.top_families)[:200]}


def _groups(key: str, items: list[dict]) -> dict[str, int]:
    field = {"div_macd": "group", "refined": "timing", "entry_trigger": "timing", "ltf": "timing"}.get(key, "label")
    counts: dict[str, int] = {}
    for x in items:
        counts[x[field]] = counts.get(x[field], 0) + 1
    if key == "monthly_lower":
        for x in items:
            counts[x["reversal"]] = counts.get(x["reversal"], 0) + 1
    return counts


def cached(db: Session, cfg: Settings = DEFAULT) -> dict:
    from app.infrastructure.redis.client import cache_get_json, cache_set_json

    s = stamps(db)
    key = "opportunities:v4:" + VERSION + ":" + hashlib.sha1(json.dumps([str(v) for v in s.values()] + [cfg.as_dict()], sort_keys=True, default=str).encode()).hexdigest()
    try:
        hit = cache_get_json(key)
        if hit:
            return hit
    except Exception:  # noqa: BLE001
        pass
    out = build(db, cfg)
    try:
        cache_set_json(key, out, ttl_seconds=6 * 3600)
    except Exception:  # noqa: BLE001
        pass
    return out


def snapshot(db: Session) -> dict:
    """Store today's lists (default settings) under their daily candle date, replacing any earlier run for that date."""
    out = build(db, DEFAULT, with_context=False)
    if not out["as_of"]:
        return {"rows": 0}
    day = date.fromisoformat(out["as_of"])
    rows = []
    for key, c in out["categories"].items():
        for x in c["items"]:
            rows.append({"d": day, "c": key, "s": x["id"], "r": x.get("rank"), "l": x["label"][:40], "sc": x["score"] if key != "refined" else x.get("quality"),
                         "data": json.dumps({"setup_type": x.get("setup_type"), "timing": x.get("timing"), "group": x.get("group"), "cols": x.get("cols")}, default=str)})
    db.execute(text("delete from opportunity_snapshot where as_of = :d"), {"d": day})
    if rows:
        db.execute(text("insert into opportunity_snapshot (as_of, category, stock_id, rank, label, score, data) values (:d, :c, :s, :r, :l, :sc, cast(:data as json))"), rows)
    db.commit()
    return {"as_of": out["as_of"], "rows": len(rows), **{k: c["qualifying"] for k, c in out["categories"].items()}}


def main() -> None:
    from app.infrastructure.database.client import get_db

    db = get_db()
    try:
        if "--snapshot" in sys.argv[1:]:
            print(f"opportunities snapshot: {snapshot(db)}", flush=True)
        else:
            out = build(db)
            print(json.dumps({k: {"qualifying": c["qualifying"], "listed": len(c["items"]), "groups": c["groups"]} for k, c in out["categories"].items()}, indent=1))
    finally:
        db.close()


if __name__ == "__main__":
    main()
