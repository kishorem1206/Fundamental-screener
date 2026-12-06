"""Scan every stock's stored prices for falling resistance lines (nothing fetched).

    cd backend && .venv/bin/python -m app.technical.trendlines.runner
"""
from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

import numpy as np
from sqlalchemy import text
from sqlalchemy.dialects.postgresql import insert

from app.fundamental.framework import price_stats
from app.infrastructure.database.client import get_db
from app.infrastructure.database.models import StageScore, Stock, TrendlineLine, TrendlineScore
from app.technical.stages.indicators import _rsi
from app.technical.stages.runner import _daily
from app.technical.data.stored_bars import to_bars
from app.technical.trendlines import engine, settings

_CHUNK = 1000
_STALE_DAYS = 10
_NAMES = {"PRE_BREAKOUT": "Pre-Breakout", "DEVELOPING": "Developing", "EARLY": "Early Formation", "BREAKING_OUT": "Breaking Out", "CONFIRMED": "Breakout Confirmed",
          "FAILED": "Failed Breakout", "EXTENDED": "Extended", "INVALIDATED": "Invalidated"}


def _num(x, places: int = 2):
    return None if x is None or x != x else round(float(x), places)


def _plain(v):
    """NumPy values as plain Python, all the way down, for the database."""
    if isinstance(v, dict):
        return {k: _plain(x) for k, x in v.items()}
    if isinstance(v, list):
        return [_plain(x) for x in v]
    return v.item() if isinstance(v, np.generic) else v


def _price(v: float) -> str:
    return f"{v:,.0f}" if v >= 1000 else f"{v:,.2f}"


def _history(r: dict, dates: list[str]) -> list[str]:
    """How the stock arrived at this line: the last line before it, and what ended that."""
    before = [x for x in r["lines"] if x["lead"] and x["number"] < r["number"]]
    if not before:
        return []
    x = before[-1]
    end = f" on {dates[x['to']]}" if x["to"] is not None else ""
    return [f"Trendline {x['number']}, from {_price(x['line']['pa'])}, ended{end}: {x['reason'].lower()}. It stays on the chart as history."]


def why(r: dict, dates: list[str]) -> list[str]:
    """The reading in plain sentences, from the numbers stored with it."""
    line = r["line"]
    state = "has broken" if line["break"] is not None else "is the active line" if r["number"] == r["active_number"] else "is not confirmed yet"
    out = _history(r, dates) + [f"Trendline {r['number']} {state}. It starts at the high of {_price(line['pa'])} on {dates[line['a']]} and touches {len(line['touches'])} highs, the last on {dates[line['touches'][-1][0]]}. No candle's high sits above it between them."]
    if r["distance"] >= 0:
        out.append(f"Resistance is at {_price(r['resistance'])} now, {r['distance']:.1f}% above the close of {_price(r['close'])}.")
    else:
        out.append(f"The close of {_price(r['close'])} is {-r['distance']:.1f}% above the line at {_price(r['resistance'])}.")
    if r["advance"] is not None:
        out.append(f"The stock rose {r['advance']:.0f}% into the first high." + ("" if r["advance"] >= 20 else " That is under the 20% this pattern starts from."))
    v, a, c = r["volume"], r["accumulation"], r["contraction"]
    if v["score"] is not None:
        out.append(f"Recent volume is {v['recent_share']:.2f}x the 50-bar average" + (", and selling days have got quieter: volume has dried up." if v["dried"] else ", so it has not clearly dried up."))
    if a["score"] is not None:
        out.append(("Accumulation looks positive" if a["positive"] else "Accumulation is not clear") + f": score {a['score']:.0f} from OBV, the A/D line and up against down volume.")
    if c["score"] is not None:
        out.append(("Price is tightening" if c["tightening"] else "Price is not yet tightening") + f": contraction score {c['score']:.0f}.")
    if r["vcp"]["found"]:
        out.append("Pullbacks are shrinking, a VCP-like pattern: " + ", then ".join(f"{d:.0f}%" for d in r["vcp"]["depths"]) + ".")
    if r["candidates"]:
        c = r["candidates"][0]
        out.append(f"Next is Trendline {c['number']}, a {'confirmed' if c['confirmed'] else 'not yet confirmed'} candidate at {_price(c['resistance'])}, {c['distance']:.1f}% from the close.")
    return out


def line_rows(sid: str, tf: str, r: dict, b: engine.Bars, now: datetime) -> list[dict]:
    """Every line in the stock's sequence, for the chart and the lifecycle panel."""
    e, on = len(b) - 1, lambda i: date.fromisoformat(b.dates[i]) if i is not None else None
    rows = []
    for seq, x in enumerate(r["lines"] + r["candidates"]):
        line, alive = x["line"], x["to"] is None
        value = engine.line_value(line, e if alive else x["to"])
        rows.append({"stock_id": sid, "timeframe": tf, "seq": seq, "number": x["number"], "lead": x["lead"], "state": x["state"], "kind": x["kind"], "reason": x["reason"], "start_date": on(line["a"]), "start_price": _num(line["pa"]),
                     "second_date": on(line["b"]), "second_price": _num(line["pb"]), "slope": line["slope"], "touches": [{"date": b.dates[i], "price": _num(h)} for i, h in line["touches"]], "created_on": on(line["born"]),
                     "activated_on": on(x["from"]) if x["state"] != "CANDIDATE" else None, "ended_on": on(x["to"]), "next_number": x["next"], "resistance": _num(value), "distance_pct": _num((value - b.close[e]) / b.close[e] * 100) if alive else None,
                     "quality": line["quality"]["score"], "confirmed": bool(x.get("confirmed", True)), "pokes": line["pokes"], "computed_at": now})
    return rows


def row_for(sid: str, tf: str, r: dict, bars: engine.Bars, stage: StageScore | None, in_500: bool, now: datetime, cfg_weights: dict, rsi: float | None) -> dict:
    line, rs = r["line"], float(stage.rs) if stage and stage.rs is not None else None
    score, parts = engine.pressure(r, rs, cfg_weights)
    return {"stock_id": sid, "timeframe": tf, "as_of": date.fromisoformat(r["as_of"]), "status": r["status"], "pressure": score, "quality": line["quality"]["score"], "touches": len(line["touches"]),
            "close": _num(r["close"]), "resistance": _num(r["resistance"]), "distance_pct": _num(r["distance"]), "proximity": r["proximity"], "support": _num(r["support"]),
            "prior_advance_pct": _num(r["advance"], 1), "volume_ratio": r["volume"].get("ratio"), "dry_up": r["volume"]["score"], "dried_up": r["volume"]["dried"], "accumulation": r["accumulation"]["score"],
            "accumulating": r["accumulation"]["positive"], "improving": r["improving"], "contraction": r["contraction"]["score"], "tightening": r["contraction"]["tightening"], "rsi": _num(rsi), "rs": _num(rs),
            "stage": stage.stage if stage else None, "sub_stage": stage.sub_stage if stage else None, "newly_near": r["newly_near"], "nifty_500": in_500, "vcp": r["vcp"]["found"],
            "detail": {"line": {"number": r["number"], "start": bars.dates[line["a"]], "start_price": _num(line["pa"]), "slope": line["slope"], "break": bars.dates[line["break"]] if line["break"] is not None else None},
                       "touches": [{"date": bars.dates[i], "price": _num(h)} for i, h in line["touches"]], "quality": line["quality"], "evidence": {k: _num(v, 3) for k, v in line["evidence"].items()},
                       "active_number": r["active_number"], "pressure_parts": parts, "volume": r["volume"], "accumulation": r["accumulation"], "contraction": r["contraction"], "vcp": r["vcp"], "why": why(r, bars.dates)},
            "computed_at": now}


def run(db, log=print) -> dict:
    cfgs, weights = settings.configs(settings.load(db))
    end = price_stats.as_of(db)
    ids = [r[0] for r in db.execute(text("select id from stocks where is_active"))]
    daily = _daily(db, ids)
    stages = {c.stock_id: c for c in db.query(StageScore)}
    in_500 = {r[0] for r in db.execute(text("select stock_id from index_constituents where index_id = 'nifty-500' and effective_to is null"))}
    now = datetime.now(timezone.utc)
    rows, lines, counts = [], [], {}
    for n, (sid, bars) in enumerate(daily.items(), 1):
        if not bars or (end - bars[-1][0]).days > _STALE_DAYS:
            continue
        for tf, cfg in cfgs.items():
            b = engine.from_ohlcv(to_bars(bars, tf), tf)
            r = engine.read(b, cfg)
            if r is None:
                continue
            rows.append(_plain(row_for(sid, tf, r, b, stages.get(sid), sid in in_500, now, weights, float(_rsi(b.close, 14)[-1]))))
            lines += [_plain(x) for x in line_rows(sid, tf, r, b, now)]
            counts[(tf, r["status"])] = counts.get((tf, r["status"]), 0) + 1
        if n % 500 == 0:
            log(f"  ...{n}/{len(daily)}")
    db.execute(text("delete from trendline_scores"))
    db.execute(text("delete from trendline_lines"))
    for table, batch in ((TrendlineScore, rows), (TrendlineLine, lines)):
        for start in range(0, len(batch), _CHUNK):
            db.execute(insert(table).values(batch[start:start + _CHUNK]))
    db.commit()
    return {"stocks": len(daily), "as_of": end.isoformat(), "lines": len(rows), **{f"{tf} {_NAMES[s]}": v for (tf, s), v in sorted(counts.items())}}


def main() -> None:
    db = get_db()
    try:
        print("TRENDLINES:", run(db, log=lambda m: print(m, flush=True)), flush=True)
    finally:
        db.close()


if __name__ == "__main__":
    main()
