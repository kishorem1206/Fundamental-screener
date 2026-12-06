"""Phase 4 of the Daily Market Intelligence page: each research engine's stored reading per stock, for
the research shortlist to check daily discoveries against. Read only; nothing is combined here, and no
engine's method is changed. The page asks its own questions of each reading (quality ≥ 70, sector
leading or improving, ...) and shows which ones a stock meets.

  framework_scores   quality, classification, action, relative strength (Combined Score page)
  convergence_scores combined number and research class
  fa_quick_scores    Quick Screener overall
  canslim_scores     CANSLIM score
  stage_scores       stage, sub-stage, weeks in stage, near breakout (Stage Screener)
  trendline_scores   daily and weekly status, distance to the line, pressure (Trendline Pressure)
  market brief       the sector index's rotation quadrant and rank (Market Structure)

These tables are refreshed by their own jobs (nightly, and the price-based ones during market hours),
so a reading can be newer than the page's completed session; each carries its date.
"""
from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.infrastructure.redis.client import cache_get_json, cache_set_json

_KEY = "daily:research:v1"
_TTL = 600


def _f(v, d=1):
    return None if v is None else round(float(v), d)


def readings(db: Session) -> dict:
    hit = cache_get_json(_KEY)
    if hit:
        return hit
    from app.fundamental.framework import store
    from app.markets.structure import brief

    out: dict[str, dict] = {}

    def row(sid: str) -> dict:
        return out.setdefault(sid, {})

    for s in store.latest_for_all(db):
        row(s.stock_id).update(quality=_f(s.quality), fw_class=s.classification, fw_action=s.action, fw_rs=_f(s.relative_strength),
                               fw_as_of=s.as_of.isoformat() if s.as_of else None)
    for sid, combined, cls in db.execute(text("select stock_id, combined, classification from convergence_scores")):
        row(sid).update(combined=_f(combined), conv_class=cls)
    for sid, overall in db.execute(text("select distinct on (stock_id) stock_id, overall from fa_quick_scores order by stock_id, scored_at desc")):
        row(sid).update(quick=_f(overall))
    for sid, score in db.execute(text("select stock_id, canslim from canslim_scores")):
        row(sid).update(canslim=_f(score))
    for sid, stage, sub, weeks, near, as_of in db.execute(text(
            "select stock_id, stage, sub_stage, weeks_in_stage, near_breakout, as_of from stage_scores")):
        row(sid).update(stage=stage, sub_stage=sub, stage_weeks=weeks, stage_near_breakout=near, stage_as_of=as_of.isoformat() if as_of else None)
    for sid, tf, status, dist, pressure, as_of in db.execute(text(
            "select stock_id, timeframe, status, distance_pct, pressure, as_of from trendline_scores")):
        k = "tl_d" if tf == "1D" else "tl_w"
        row(sid).update({f"{k}_status": status, f"{k}_distance": _f(dist, 2), f"{k}_pressure": _f(pressure), f"{k}_as_of": as_of.isoformat() if as_of else None})
    for sid, s in brief.for_all(db).items():
        row(sid).update(sector_index=s["index"], sector_quadrant=s["quadrant"], sector_rank=s["rank"])
    result = {"stocks": out, "computed_at": datetime.now(timezone.utc).isoformat(timespec="seconds")}
    cache_set_json(_KEY, result, _TTL)
    return result
