"""One stock's stage, from the stored reading behind the Stage Screener's page."""
from __future__ import annotations

from .. import render as say
from ..contract import Finding, Row

KEYS = {1: "ONE", 2: "TWO", 3: "THREE", 4: "FOUR"}


def weeks(n: int) -> str:
    return "1 week" if n == 1 else f"{n} weeks"


def stage(s: dict) -> Finding:
    rows = []
    if s["sma_distance_pct"] is not None:
        rows.append(Row("Close from its 30-week average", say.signed_pct(s["sma_distance_pct"] / 100)))
    if s["sma_slope_pct"] is not None:
        rows.append(Row("Slope of that average", say.signed_pct(s["sma_slope_pct"] / 100), "over four weeks"))
    if not s["stage"]:
        reason = (s["reason"] or "Not enough evidence for any stage").rstrip(".")
        return Finding("ST_STAGE_001", "NOT_CLASSED", "state", "high", "B", {"reason": reason}, {}, rows)
    if s["confidence"] is not None:
        rows.insert(0, Row("The app’s confidence", f"{s['confidence']:.0f} of 100", "conditions met, by weight"))
    if s["spells"] and s["spells"][-1]["stage"] == s["stage"] and s["spells"][-1]["first"]:
        last = s["spells"][-1]
        rows.append(Row("Price since the first week of the stage", say.signed_pct(last["last"] / last["first"] - 1)))
    if s["prev_stage"]:
        rows.append(Row("Stage before", f"Stage {s['prev_stage']}"))
    return Finding("ST_STAGE_001", f"STAGE_{KEYS[s['stage']]}", "state", "high", "B", {"stage": s["sub_stage"] or f"Stage {s['stage']}", "weeks": weeks(s["weeks_in_stage"]), "since": say.day(s["stage_since"])}, {}, rows)


def _small(label: str) -> str:
    """"Selling pressure easing: no new low lately" inside a sentence."""
    head, _, rest = label.partition(": ")
    return (head if head[:1].isdigit() else head[0].lower() + head[1:]) + (f" ({rest})" if rest else "")


def conditions(s: dict) -> Finding | None:
    met, unmet = s["supporting"], sorted(s["contradicting"], key=lambda c: -c["weight"])
    if not met and not unmet:
        return None
    rows = [Row(c["label"], word, " · ".join(x for x in (c["value"], f"weight {c['weight']}") if x)) for word, some in (("met", met), ("not met", unmet), ("not read", s["not_read"])) for c in some]
    values = {"read": str(len(met) + len(unmet))}
    if not unmet:
        return Finding("ST_CONDITIONS_001", "ALL_MET", "conditions", "medium", "A", values, {}, rows)
    return Finding("ST_CONDITIONS_001", "SOME" if len(unmet) <= 2 else "MANY_UNMET", "conditions", "medium", "A", {**values, "met": str(len(met)), "unmet": say.listed([_small(c["label"]) for c in unmet[:2]])}, {}, rows)


def following(s: dict, cfg: dict[str, float]) -> list[Finding]:
    out, signal, waits = [], s["detail"].get("signal"), s["detail"].get("pending")
    if waits:
        out.append(Finding("ST_NEXT_001", "PENDING", "next", "high", "C", {"next": f"Stage {waits}", "confirm": f"{cfg['confirm_weeks']:g}"}, about="waits"))
    if signal:
        rows = [Row(c["label"], "not read" if c["met"] is None else "met" if c["met"] else "not met") for c in signal["checks"]]
        values = {"met": str(signal["met"]), "checks": str(signal["of"]), "next": f"Stage {signal['to']}"}
        if not signal["watch"]:
            values["need"] = f"{cfg['signal_min_checks']:g}"
        out.append(Finding("ST_NEXT_001", "SHOWING" if signal["watch"] else "NOT_SHOWING", "next", "medium", "C", values, {}, rows))
    return out


def strength(s: dict) -> Finding | None:
    if s["rs"] is None or s["rs_change"] is None:
        return None
    cls = ("ABOVE" if s["rs"] > 0 else "BELOW") + ("_RISING" if s["rs_change"] > 0 else "_FALLING" if s["rs_change"] < 0 else "_FLAT")
    rows = [Row("Relative strength", say.signed(s["rs"], 1), "0 is the average of the past year"), Row("Change", say.signed(s["rs_change"], 1), "over four weeks")]
    return Finding("ST_RS_001", cls, "strength", "medium", "A", {"index": "Nifty 500"}, {}, rows)
