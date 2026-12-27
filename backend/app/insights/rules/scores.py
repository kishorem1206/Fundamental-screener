"""Rules for the app's own scores and lists of them. Class names are the app's labels and are always quoted, never advised. A neutral
score that stands for missing figures is said to be that."""
from __future__ import annotations

import re
from collections import Counter

from app.technical.setups.settings import TITLES

from .. import render as say
from ..contract import Finding, Gap, Reading, Row
from ..registry import RULES

NEUTRAL, PASS, MOST = 50, 70, "100"
DIMENSIONS = {"fundamental_quality": "Fundamental Quality", "technical_stage": "Technical Stage", "relative_strength": "Relative Strength", "valuation": "Valuation", "risk_reward": "Risk/Reward"}
WEIGHTS = {"fundamental_quality": "weight_quality", "technical_stage": "weight_technical", "relative_strength": "weight_rs", "valuation": "weight_valuation", "risk_reward": "weight_risk_reward"}


def _add(r: Reading, rule: str, cls: str, part: str, weight: str = "medium", values: dict | None = None, words: dict | None = None, rows: list[Row] | None = None, about: str = "", grade: str = "") -> None:
    r.findings.append(Finding(rule, cls, part, weight, grade or RULES[rule].grade, values or {}, words or {}, rows or [], about=about))


_upper = lambda t: t[:1].upper() + t[1:]  # noqa: E731


def one(v: float) -> str:
    return f"{v:.1f}"


def named(key: str) -> str:
    """"cash_flow" -> "cash flow"."""
    return key.replace("_", " ")


# ── Combined Score, one stock ─────────────────────────────────────────────────

def research_class(r: Reading, c: dict, settings_changed: bool) -> None:
    r.asked.append("research class")
    why = str(c.get("why") or "No reason is stored").rstrip(".")
    if c.get("classification") in (None, "Not Rated"):
        return _add(r, "CS_CLASS_001", "NOT_RATED", "class", "high", {"why": why})
    rows = [Row("In its favour", x["text"], x["area"]) for x in (c.get("qualifies") or [])[:4]] + [Row("What would end it", x["text"], x["area"]) for x in (c.get("invalidates") or [])[:4]]
    if settings_changed:
        rows.append(Row("Settings", "changed since this was worked out"))
    _add(r, "CS_CLASS_001", "RATED", "class", "high", {"name": c["classification"], "why": why}, {}, rows)
    if c.get("warnings"):
        _add(r, "CS_WARNINGS_001", "SOME", "class", "medium", {"names": "; ".join(_low(w) for w in c["warnings"])}, {}, [Row(f"Warning {i}", w) for i, w in enumerate(c["warnings"], 1)])


def _low(text: str) -> str:
    return text if text[1:2].isupper() or text.startswith("Stage") else text[:1].lower() + text[1:]


_GATES = {"Combined": "a combined number", "Quality": "Quality", "Reward/risk": "reward against risk", "Relative Strength": "relative strength", "Relative strength improving": "relative strength that improves", "Valuation Fair or Cheap": "a valuation of “Fair” or “Cheap”",
          "Quality not declining": "Quality that does not decline", "Confidence not Low": "confidence above “Low”", "No red flag": "no red flag", "Established Stage 2": "an established Stage 2"}


def _gate(name: str) -> str:
    m = re.match(r"^(.*?) ([\d.]+)\+$", name)
    return f"{_GATES.get(m[1], m[1])} of {m[2]} or more" if m else _GATES.get(name, name)


def gates(r: Reading, c: dict, fw: dict) -> None:
    every = c.get("high_gates") or []
    if not every or c.get("classification") in (None, "Not Rated"):
        return
    r.asked.append("gates")
    failed = [_gate(g["gate"]) for g in every if not g["passed"]]
    rows = [Row(_upper(_gate(g["gate"])), "passed" if g["passed"] else "not passed") for g in every]
    if not failed:
        return _add(r, "CS_GATES_001", "ALL", "class", "high", {"all": str(len(every))}, {}, rows, "gates")
    _add(r, "CS_GATES_001", "SOME", "class", "medium", {"passed": str(len(every) - len(failed)), "all": str(len(every)), "failed": say.listed(failed)}, {}, rows, "gates")
    none = [name for name, v in (("reward against risk", (c.get("rr") or {}).get("ratio")), ("relative strength", fw.get("relative_strength")), ("the direction of relative strength", fw.get("rs_improving")), ("valuation", fw.get("valuation_view"))) if v is None]
    if none:
        _add(r, "CS_GATES_001", "NO_FIGURES", "class", "medium", {}, {"names": say.listed(none)}, about="no figures")


def drivers(r: Reading, c: dict, live: dict[str, float]) -> None:
    r.asked.append("combined number")
    scores = c.get("scores") or {}
    have = {k: float(scores[k]) for k in DIMENSIONS if scores.get(k) is not None}
    gone = [DIMENSIONS[k] for k in DIMENSIONS if k not in have]
    rows = [Row(DIMENSIONS[k], one(v), f"weight {live[WEIGHTS[k]]:g}%") for k, v in have.items()]
    if c.get("combined") is not None and have:
        best, weak = max(have, key=lambda k: have[k] * live[WEIGHTS[k]]), min(have, key=have.get)
        _add(r, "CS_DRIVERS_001", "MADE_ONE" if best == weak else "MADE", "number", "high", {"total": one(c["combined"]), "weak_score": one(have[weak])}, {"best": DIMENSIONS[best]} | ({} if best == weak else {"weak": DIMENSIONS[weak]}), rows)
    if gone:
        _add(r, "CS_DRIVERS_001", "MISSING", "number", "medium", {}, {"names": say.listed(gone)}, about="missing")


def confidence(r: Reading, c: dict) -> None:
    if not c.get("confidence_label"):
        return
    notes = c.get("confidence_notes") or []
    if not notes:
        return _add(r, "CS_CONFIDENCE_001", "FULL", "class", "low")
    _add(r, "CS_CONFIDENCE_001", "LESS", "class", "high" if c["confidence_label"] == "Low" else "medium", {"notes": "; ".join(notes)}, {"label": c["confidence_label"]}, [Row(f"Note {i}", n) for i, n in enumerate(notes, 1)])


def levels(r: Reading, c: dict) -> None:
    rr = c.get("rr") or {}
    if rr.get("target") is None or rr.get("invalidation") is None or rr.get("upside_pct") is None:
        return
    r.asked.append("levels on the chart")
    close = rr["target"] / (1 + rr["upside_pct"] / 100)
    down = 100 * (1 - rr["invalidation"] / close)  # the ratio can count a nearer level as the least distance
    rows = [Row("Above", say.grouped(rr["target"], 2), rr["target_basis"]), Row("Below", say.grouped(rr["invalidation"], 2), rr["invalidation_basis"])]
    if rr["downside_pct"] - down > 0.1:
        rows.append(Row("In the app’s ratio", f"the lower one counts as {rr['downside_pct']:.1f}% away", "its least distance"))
    _add(r, "CS_REWARD_RISK_001", "LEVELS", "levels", "medium", {"up": say.pct(rr["upside_pct"] / 100), "down": say.pct(down / 100), "above": rr["target_basis"], "below": rr["invalidation_basis"]}, {}, rows)


def quality_parts(r: Reading, fw: dict) -> None:
    r.asked.append("quality")
    d = fw.get("detail") or {}
    if fw.get("quality") is None or fw.get("fundamental") is None:
        return r.gaps.append(Gap("CS_QUALITY_PARTS_001", "quality", "it could not be worked out for this company"))
    every = {named(k): (p.get("score"), p.get("weight")) for block in ("fundamental", "business_quality") for k, p in ((d.get(block) or {}).get("components") or {}).items()}
    have = {k: v for k, (v, _) in every.items() if v is not None}
    rows = [Row(k.capitalize(), f"{v:.0f}") for k, v in sorted(have.items(), key=lambda kv: -kv[1])]
    half = fw.get("business_quality") is None
    _add(r, "CS_QUALITY_PARTS_001", "ONE_HALF" if half else "MADE", "quality", "high", {"total": one(fw["quality"]), "most": MOST} | ({} if half else {"fundamental": one(fw["fundamental"]), "business": one(fw["business_quality"])}), {}, [Row("How", (d.get("quality") or {}).get("formula") or "the app’s weights")])
    if capped := (d.get("quality") or {}).get("capped"):
        _add(r, "CS_QUALITY_PARTS_001", "CAPPED", "quality", "high", {"why": _low(str(capped).rstrip("."))}, about="capped")
    if len(have) > 1:
        best, weak = max(have, key=have.get), min(have, key=have.get)
        _add(r, "CS_QUALITY_PARTS_001", "PARTS", "quality", "medium", {"best_score": f"{have[best]:.0f}", "weak_score": f"{have[weak]:.0f}"}, {"best": best, "weak": weak}, rows, "parts")
    if gone := [k for k, (v, _) in every.items() if v is None]:
        _add(r, "CS_QUALITY_PARTS_001", "MISSING", "quality", "low", {}, {"names": say.listed(gone)}, about="missing")


def quality_change(r: Reading, fw: dict) -> None:
    m = (fw.get("detail") or {}).get("momentum") or {}
    spans = [(label, m[k]) for k, label in (("12m", "12 months"), ("6m", "6 months")) if (m.get(k) or {}).get("change") is not None]
    if not spans or fw.get("quality_direction") not in ("IMPROVING", "DECLINING", "STABLE"):
        return
    moves = say.listed([f"{say.signed(x['change'], 1)} points over {label}" for label, x in spans])
    rebuilt = any(x.get("method") == "reconstructed" for _, x in spans)
    rows = [Row(label[:1].upper() + label[1:] + " ago", one(x["quality"]), "rebuilt from old statements" if x.get("method") == "reconstructed" else "stored that day") for label, x in spans]
    _add(r, "CS_QUALITY_CHANGE_001", fw["quality_direction"], "quality", "medium", {"moves": moves}, {}, rows, grade="C" if rebuilt else "")


_SCORES = {"quality": "Quality", "technical": "Technical", "relative_strength": "Relative Strength", "valuation": "Valuation"}


def _stage(row: dict) -> str:
    return row.get("sub_stage") or (f"Stage {row['stage']}" if row.get("stage") else "no stage")


def class_change(r: Reading, history: list[dict]) -> None:
    """`history`: one row a day, newest first. Only days with a class and one method are compared."""
    days = [h for h in history if h.get("classification")]
    if len(days) < 2:
        return
    r.asked.append("change of class")
    run = [d for d in days if d.get("method_version") == days[0].get("method_version")]
    for new, old in zip(days, days[1:]):
        if new.get("method_version") != old.get("method_version"):
            return _add(r, "CS_CHANGE_001", "METHOD", "change", "medium", {"date": say.day(new["on"])})
        if new["classification"] == old["classification"]:
            continue
        values = {"old": old["classification"], "new": new["classification"], "date": say.day(new["on"])}
        moved = {n: (old[k], new[k]) for k, n in _SCORES.items() if old.get(k) is not None and new.get(k) is not None and one(old[k]) != one(new[k])}
        rows = [Row(n, f"{one(a)} to {one(b)}") for n, (a, b) in moved.items()] + [Row("Stage", f"{_stage(old)} to {_stage(new)}")] * (_stage(old) != _stage(new))
        if old.get("risk_reward") is not None and new.get("risk_reward") is not None and one(old["risk_reward"]) != one(new["risk_reward"]):
            rows.append(Row("Reward against risk", f"{one(old['risk_reward'])} to {one(new['risk_reward'])}"))
        if _stage(old) != _stage(new):
            return _add(r, "CS_CHANGE_001", "CHANGED_STAGE", "change", "high", values | {"was": _stage(old), "now": _stage(new)}, {}, rows)
        if moved:
            name = max(moved, key=lambda n: abs(moved[n][1] - moved[n][0]))
            return _add(r, "CS_CHANGE_001", "CHANGED_SCORE", "change", "high", values | {"was": one(moved[name][0]), "now": one(moved[name][1])}, {"dimension": name}, rows)
        return _add(r, "CS_CHANGE_001", "CHANGED", "change", "high", values, {}, rows)
    _add(r, "CS_CHANGE_001", "SAME", "change", "low", {"date": say.day(run[-1]["on"])})


# ── Quick Screener ────────────────────────────────────────────────────────────

PARTS = ("growth", "profitability", "cash_flow", "balance_sheet", "efficiency", "valuation")


def _kind(flag: str) -> str:
    """"Weak Interest Coverage (1.0x)" -> "Weak Interest Coverage"."""
    return re.sub(r"\s*\(.*\)$", "", flag).strip()


def red_flags(r: Reading, rows: list[dict]) -> None:
    if not rows:
        return
    every = say.grouped(len(rows))
    kinds = Counter(k for x in rows for k in {_kind(f) for f in x.get("red_flags") or []})
    some = sum(bool(x.get("red_flags")) for x in rows)
    if not some:
        return _add(r, "QS_RED_FLAGS_001", "NONE", "warnings", "medium", {"all": every})
    name, most = kinds.most_common(1)[0]
    _add(r, "QS_RED_FLAGS_001", "SOME", "warnings", "high", {"count": say.grouped(some), "all": every, "name": name, "most": say.grouped(most)}, {}, [Row(k, say.grouped(n)) for k, n in kinds.most_common(8)])


def neutral(r: Reading, rows: list[dict]) -> None:
    parts = Counter(named(k) for x in rows for k in PARTS if x.get(k) == NEUTRAL)
    some = sum(any(x.get(k) == NEUTRAL for k in PARTS) for x in rows)
    if some:
        _add(r, "QS_NEUTRAL_FILL_001", "SOME", "warnings", "medium", {"count": say.grouped(some), "all": say.grouped(len(rows)), "neutral": str(NEUTRAL)}, {"name": parts.most_common(1)[0][0]}, [Row(k.capitalize(), say.grouped(n)) for k, n in parts.most_common()])


# ── CANSLIM ───────────────────────────────────────────────────────────────────

LETTERS = {"c": "quarterly profit (C)", "a": "yearly profit (A)", "n": "nearness to the high (N)", "s": "volume (S)", "l": "relative strength (L)", "i": "institutions (I)", "m": "the market (M)"}


def letters(r: Reading, scores: dict[str, float | None], detail: dict) -> None:
    r.asked.append("letters")
    have = {k: v for k, v in scores.items() if v is not None}
    rows = [Row(_upper(n), "—" if scores.get(k) is None else f"{scores[k]:.0f}", str((detail.get(k) or {}).get("text") or "")) for k, n in LETTERS.items()]
    held = str((detail.get("i") or {}).get("text") or "")
    rows += [Row("Note on I", "one of the two holdings may be missing and counts as zero")] * ("0.0%" in held)
    passed, failed = [LETTERS[k] for k in LETTERS if k in have and have[k] >= PASS], [LETTERS[k] for k in LETTERS if k in have and have[k] < PASS]
    if len(have) < 4:
        return _add(r, "CN_LETTERS_001", "TOO_FEW", "letters", "high", {"count": str(len(have))}, {}, rows)
    if passed and failed:
        _add(r, "CN_LETTERS_001", "SOME", "letters", "high", {"limit": str(PASS)}, {"passed": _upper(say.listed(passed)), "failed": _upper(say.listed(failed))}, rows)
    else:
        _add(r, "CN_LETTERS_001", "ALL" if passed else "NONE", "letters", "high", {"limit": str(PASS), "count": str(len(have))}, {}, rows)
    if gone := [LETTERS[k] for k in LETTERS if k not in have]:
        _add(r, "CN_LETTERS_001", "MISSING", "letters", "medium", {}, {"names": say.listed(gone)}, about="missing")


def letters_in_list(r: Reading, rows: list[dict], everyone: int, asked: str, cfg: dict[str, float]) -> None:
    """`asked`: the letters the page filters on. Every stock in the list passes those, so they say nothing."""
    r.asked.append("letters in the list")
    values = {"shown": say.grouped(len(rows)), "all": say.grouped(everyone)}
    if len(rows) < cfg["list_few_rows"]:
        return _add(r, "CN_LIST_001", "TOO_FEW" if rows else "EMPTY", "list", "high", values if rows else {})
    count = {k: sum((x.get(k) or 0) >= PASS for x in rows) for k in LETTERS if k != "m" and k not in asked}
    if len(count) < 2:
        return _add(r, "CN_LIST_001", "PASS", "list", "high", values)
    best, weak = max(count, key=count.get), min(count, key=count.get)
    _add(r, "CN_LIST_001", "SPREAD", "list", "high", values | {"limit": str(PASS), "best_count": say.grouped(count[best]), "weak_count": say.grouped(count[weak])}, {"best": LETTERS[best], "weak": LETTERS[weak]},
         [Row(_upper(LETTERS[k]), say.grouped(n), say.pct(n / len(rows), 0)) for k, n in sorted(count.items(), key=lambda kv: -kv[1])])


_VIEWS = {"uptrend": "ABOVE_BOTH", "uptrend under pressure": "ABOVE_LONG", "rally attempt below the 200-day average": "BELOW_LONG", "correction: below its 50- and 200-day averages": "BELOW_BOTH"}


def market_letter(r: Reading, m: dict | None) -> None:
    cls = _VIEWS.get((m or {}).get("view") or "")
    if cls is None:
        return
    found = re.match(r"Nifty 50 ([\d,.]+), 50-day ([\d,.]+), 200-day ([\d,.]+)", m.get("text") or "")
    rows = [Row(n, v) for n, v in zip(("Nifty 50", "50-day average", "200-day average"), found.groups())] if found else []
    values = {"index": "The Nifty 50"} | ({"both": "50 and 200 days"} if cls.endswith("BOTH") else {"short": "50-day", "long": "200-day"})
    _add(r, "CN_MARKET_001", cls, "market", "medium", values, {}, rows)


# ── one stock across the app ──────────────────────────────────────────────────

def _label(code: str) -> str:
    return _upper(code.replace("_", " ").lower())


FRAMES = {"1W": "weekly", "1D": "daily"}
SETUP_STATUS = {"READY": "ready", "BREAKOUT": "breaking out", "BUILDING": "building", "RISING": "rising", "EXTENDED": "well past the level", "FAILED": "failed"}
SECTIONS = {"combined": "the Combined Score", "quick": "the Quick Screener", "canslim": "CANSLIM", "stages": "the Stage Screener", "trendlines": "Trendline Pressure", "technical": "the daily chart", "market": "the sector rotation", "analysis": "a full analysis"}


def glance(r: Reading, g: dict, cfg: dict[str, float]) -> None:
    from datetime import date
    r.asked.append("the app’s pages")
    say_ = lambda cls, part, values, words=None, rows=None, weight="medium", about="": _add(r, "GL_SECTIONS_001", cls, part, weight, values, words, rows, about or cls)  # noqa: E731
    dated: dict[str, str] = {}
    on = lambda d: [Row("As of", say.day(d))] if d else []  # noqa: E731
    gone = [k for k in SECTIONS if not g.get(k)]
    if c := g.get("combined"):
        if c.get("research_class"):
            total = c.get("combined")
            say_("SCORE" if total is not None else "SCORE_ONLY", "scores", {"name": c["research_class"]} | ({"total": one(total)} if total is not None else {}), rows=on(c["as_of"]), weight="high")
            dated["the Combined Score"] = c["as_of"]
        else:
            gone.append("combined")
    if (q := g.get("quick")) and q.get("overall") is not None:
        say_("QUICK", "scores", {"total": one(q["overall"]), "most": MOST, "name": _label(q["rating"] or "not rated")}, rows=on(q["as_of"]) + ([Row("Warnings", str(q["red_flags"]))] if q.get("red_flags") else []))
        dated["the Quick Screener"] = q["as_of"]
    if n := g.get("canslim"):
        say_("CANSLIM", "scores", {"total": one(n["canslim"]), "most": MOST}, rows=on(n["as_of"]))
        dated["CANSLIM"] = n["as_of"]
    if (a := g.get("analysis")):
        if a["status"] == "COMPLETED" and a.get("score") is not None:
            say_("ANALYSIS", "scores", {"total": one(a["score"]), "most": MOST}, rows=on(a["on"]))
            dated["the full analysis"] = a["on"]
        else:
            gone.append("analysis")
    if s := g.get("stages"):
        if s.get("stage"):
            weeks = f", for {s['weeks_in_stage']} week{'' if s['weeks_in_stage'] == 1 else 's'}" if s.get("weeks_in_stage") else ""
            say_("STAGE", "chart", {"stage": (f"Stage {s['stage']}" + (f" ({s['sub_stage']})" if s.get("sub_stage") else "")) + weeks}, rows=on(s["as_of"]) + [Row("The week", "still open")] * bool(s.get("provisional")), weight="high")
            dated["the Stage Screener"] = s["as_of"]
        else:
            gone.append("stages")
    for t in g.get("trendlines") or []:
        if t.get("status") and t.get("distance_pct") is not None and t["timeframe"] in FRAMES:
            say_("LINE", "chart", {"name": _label(t["status"]), "distance": f"{abs(t['distance_pct']):.1f}%"}, {"frame": FRAMES[t["timeframe"]], "side": "below" if t["distance_pct"] > 0 else "above"}, on(t["as_of"]), about=f"line {t['timeframe']}")
            dated["Trendline Pressure"] = t["as_of"]
    for x in g.get("setups") or []:
        if x["status"] in SETUP_STATUS and x.get("eligible"):   # only a stock that is at some step of the setup; the others are not a gap
            say_("SETUP", "chart", {}, {"setup": TITLES.get(x["setup"], x["setup"]), "status": SETUP_STATUS[x["status"]]}, on(x["as_of"]), about=f"setup {x['setup']}")
            dated["the Setups page"] = x["as_of"]
    if t := g.get("technical"):
        rsi, macd = (t.get("rsi") or {}).get("value"), t.get("macd") or {}
        if rsi is not None:
            say_("RSI", "chart", {"value": one(rsi)}, rows=on(t["as_of"]))
        if macd.get("histogram"):
            say_("MACD_OVER" if macd["histogram"] > 0 else "MACD_UNDER", "chart", {}, rows=on(t["as_of"]) + [Row("Gap", say.signed(macd["histogram"], 2))])
        dated["the daily chart"] = str(t["as_of"])[:10]
    if (m := g.get("market")) and m.get("quadrant"):
        say_("SECTOR", "sector", {"index": m["index_name"], "name": _label(m["quadrant"])})
    if gone:
        say_("MISSING", "missing", {}, {"names": say.listed([SECTIONS[k] for k in SECTIONS if k in gone])}, weight="low")
    known = sorted((str(v)[:10], k) for k, v in dated.items() if v)
    if len(known) > 1 and (date.fromisoformat(known[-1][0]) - date.fromisoformat(known[0][0])).days >= cfg["gl_days"]:
        _add(r, "GL_DATES_001", "APART", "missing", "high", {"old": say.day(known[0][0]), "new": say.day(known[-1][0])}, {"old_name": known[0][1], "new_name": known[-1][1]}, [Row(_upper(k), say.day(d)) for d, k in known])


# ── the landing page ──────────────────────────────────────────────────────────

def _some(n: int, singular: str, plural: str) -> str:
    return f"{say.grouped(n)} {singular if n == 1 else plural}"


def universe(r: Reading, stocks: list[dict]) -> None:
    """`stocks`: name, value in crore or None, basic industry."""
    if not stocks:
        return _add(r, "EX_UNIVERSE_001", "EMPTY", "list", "high")
    valued = [s for s in stocks if s["market_cap_cr"]]
    industries = Counter()
    for s in valued:
        industries[s["basic_industry"]] += s["market_cap_cr"]
    total = sum(industries.values())
    if len(stocks) == 1:
        _add(r, "EX_UNIVERSE_001", "ONE", "list", "high", {"top": stocks[0]["company_name"]})
    elif valued:
        top = max(valued, key=lambda s: s["market_cap_cr"])
        _add(r, "EX_UNIVERSE_001", "SUMMARY", "list", "high", {"count": _some(len(stocks), "company", "companies"), "industries": _some(len({s["basic_industry"] for s in stocks}), "industry", "industries"), "top": top["company_name"], "share": say.pct(top["market_cap_cr"] / total)}, {},
             [Row("Market value together", f"₹{say.grouped(total)} Cr"), Row(top["company_name"], f"₹{say.grouped(top['market_cap_cr'])} Cr")])
    if len(stocks) > len(valued):
        _add(r, "EX_UNIVERSE_001", "NO_VALUE", "list", "medium", {"count": _some(len(stocks) - len(valued), "company has", "companies have")}, about="no value")
    if len(industries) > 1:
        largest = industries.most_common(3)
        _add(r, "EX_LARGEST_001", "LARGEST", "list", "medium", {"names": say.listed([k for k, _ in largest]), "share": say.pct(sum(v for _, v in largest) / total)}, {}, [Row(k, f"₹{say.grouped(v)} Cr", say.pct(v / total)) for k, v in industries.most_common(5)])


# ── Assumptions ───────────────────────────────────────────────────────────────

def _rupees(v: float) -> str:
    return (say.MINUS if v < 0 else "") + f"₹{say.grouped(abs(v))}"


def overrides(r: Reading, d: dict | None, case: str) -> None:
    """`d` is what the page's own route gives, None when the deep report is not built. The typed reasons are private and are left out."""
    if not d or d.get("skipped"):
        return _add(r, "AS_OVERRIDES_001", "NOT_BUILT", "changes", "high")
    r.asked += ["changed assumptions", "value a share"]
    n, every = d["analyst_overrides"], _some(d["system_assumptions"], "assumption", "assumptions")
    before, after = d["before"].get("average"), d["after"].get("average")
    rows = [Row(_upper(named(o["metric"])) + (f", {o['unit']}" if o.get("unit") not in (None, "Company") else "") + (f", FY{o['year']}" if o.get("year") else ""), _figure(o["metric"], o["value"]), f"the app’s own is {_figure(o['metric'], o['system'])}") for o in d["overrides"] if o.get("system") is not None]
    if not n:
        _add(r, "AS_OVERRIDES_001", "NONE", "changes", "high", {"all": every})
    elif before and after and before > 0:
        _add(r, "AS_OVERRIDES_001", "CHANGED", "changes", "high", {"count": str(n), "all": every, "before": _rupees(before), "after": _rupees(after), "move": say.signed_pct(after / before - 1)}, {}, rows)
    else:
        _add(r, "AS_OVERRIDES_001", "CHANGED_ONLY", "changes", "high", {"count": str(n), "all": every}, {}, rows)
    names = {"dcf": "Future cash flows, discounted", "sotp": "Sum of the parts", "peer_multiple": "Against similar companies"}
    have = {k: d["after"][k] for k in names if d["after"].get(k) is not None}
    if len(have) < 2:
        return
    low, high = min(have.values()), max(have.values())
    values = {"low": _rupees(low), "high": _rupees(high)}
    shown = [Row(names[k], _rupees(v)) for k, v in have.items()]
    if low <= 0:
        return _add(r, "AS_VALUES_001", "NEGATIVE", "values", "high", values, {"case": case}, shown)
    wide = high / low >= 1.5
    _add(r, "AS_VALUES_001", "WIDE" if wide else "CLOSE", "values", "high" if wide else "medium", values | {"count": str(len(have))} | ({"spread": f"{high / low:.1f}"} if wide else {}), {"case": case}, shown)


def _figure(metric: str, v: float) -> str:
    if metric == "acquisition_cash_paid":                              # an amount in rupees, not a share
        return f"{_rupees(round(v / 1e7))} crore"
    return f"{v:.2f} times" if metric in ("peer_price_to_earnings", "ev_ebit_multiple") else f"{v:.2f}" if metric == "beta" else f"{100 * v:.1f}%"
