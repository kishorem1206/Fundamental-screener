"""A corrected revision of a report that was already made (user, 26 Dec 2026): the report's own saved evidence, read by today's rules.

Nothing is fetched and nothing in the database is changed. What the report holds stays what it was on its day; each step below puts one
known fault right with the same function the live report uses, and writes down what it changed. Scores are not worked out again: none of
these faults went into a score. `scripts/report_ui/revise_reports.py` runs it for many reports and keeps the results apart from the originals.
"""
from __future__ import annotations

import copy
import math
import re
from datetime import datetime, timezone

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.fundamental.calculations.display import half_up
from app.reporting import against_close

VERSION = "2026-12-27.3"


def part(bundle: dict, name: str) -> dict | None:
    """One endpoint's saved answer, or None when this report has none."""
    return next((v for k, v in bundle.items() if (f"/{name}/" in f"/{k.strip('/')}/") and "?" not in k and isinstance(v, dict)), None)


def _when(at: str | None) -> datetime | None:
    if not at:
        return None
    d = datetime.fromisoformat(at)
    return d if d.tzinfo else d.replace(tzinfo=timezone.utc)


# ── the price ────────────────────────────────────────────────────────────────
def price(db: Session, full: dict, bundle: dict, log: list[dict]) -> tuple[dict, dict]:
    from app.prices import official_close

    info = (full.get("company_info") or {}).get("current_price") or {}
    close = official_close.for_report(db, full["stock_id"], _when(full.get("started_at") or full.get("created_at")), info)
    market = db.execute(text("select financial_data->'market' from fa_analyses where id = :i"), {"i": full["id"]}).scalar() or {}
    before, full = full, against_close.put_in(full, close, market)
    now = full["company_info"]
    if now is not before["company_info"]:
        old = before["company_info"]
        log.append({"what": "price", "from": {"price": info.get("price"), "change_pct": info.get("change_pct"), "market_cap": old.get("market_cap"), "source": info.get("source"), "as_of": info.get("as_of")},
                    "to": {"price": close["price"], "change_pct": close.get("change_pct"), "market_cap": now.get("market_cap"), "source": close.get("source"), "session": close.get("session"), "kind": close.get("price_kind")}})
    ctx = part(bundle, "research-context")
    if ctx and (fair := ctx.get("fair_values")) and close and (ctx.get("relative") or {}).get("as_of") == close.get("session"):
        fair["methods"], fair["price"] = against_close.methods(fair["methods"], close["price"]), close["price"]
    if ctx and (deep := (ctx.get("deep") or {}).get("valuation")) and deep.get("price_date"):
        was = {"price": deep.get("price"), "on": str(deep["price_date"])}
        if against_close.deep_methods(deep, close):
            log.append({"what": "price of the deep report's methods", "why": "it was of a later day than the report", "from": was, "to": {"price": deep["price"], "on": deep["price_date"]}})
        found = official_close.from_file(db, full["stock_id"], datetime.fromisoformat(str(deep["price_date"])).date())
        if found and abs(found["price"] - (deep.get("price") or 0)) > 0.004:
            log.append({"what": "price of the deep report's methods", "from": was, "to": {"price": found["price"], "on": str(found["session"])}})
            deep["price"] = found["price"]
        if found and str(found["session"]) != str(deep["price_date"])[:10]:
            deep["price_date"] = str(found["session"])      # built on a day without trading
        _gap(deep)
    if (said := part(bundle, "analyst-consensus")) and close:
        said["by_source"] = {k: against_close.consensus(v, close) if isinstance(v, dict) else v for k, v in (said.get("by_source") or {}).items()}
    chart = (part(bundle, "premium") or {}).get("price_chart")
    if isinstance(chart, dict):
        for span, points in chart.items():
            kept = [p for p in points or [] if isinstance(p.get("close"), (int, float)) and math.isfinite(p["close"])]
            if points and len(kept) < len(points):
                log.append({"what": f"price chart {span}", "from": f"{len(points) - len(kept)} days without a close", "to": "left out"})
            chart[span] = kept
    return full, bundle


def _gap(deep: dict) -> None:
    base = deep.get("base") or {}
    if base.get("average") and deep.get("price"):
        base["gap"] = base["average"] / deep["price"] - 1


# ── the peers' P/E ───────────────────────────────────────────────────────────
def peers(db: Session, full: dict, bundle: dict, log: list[dict]) -> tuple[dict, dict]:
    from app.fundamental.calculations import peer_rank, screener_pe

    was = {**((full.get("peers") or {}).get("sector_medians") or {}), "pe aggregate": ((full.get("peers") or {}).get("pe_benchmark") or {}).get("aggregate")}
    full = {**full, **dict(zip(("sector_analysis", "peers"), peer_rank.fill(full.get("sector_analysis"), full.get("peers"))))}
    now = {**((full.get("peers") or {}).get("sector_medians") or {}), "pe aggregate": ((full.get("peers") or {}).get("pe_benchmark") or {}).get("aggregate")}
    finer = {k: {"from": was[k], "to": v} for k, v in now.items() if v is not None and was.get(k) is not None and half_up(v, 1) != half_up(was[k], 1)}
    if finer:
        log.append({"what": "peers' middle figures", "why": "kept to two decimals and then rounded again", "from": {k: v["from"] for k, v in finer.items()}, "to": {k: v["to"] for k, v in finer.items()}})
    table = full.get("peers") or {}
    rows, m = table.get("peers") or [], full.get("metrics") or {}
    own = (m.get("_metric_sources") or {}).get("pe_ratio")
    read = {}
    if rows:
        read = screener_pe.first_read(db, [p.get("stock_id") for p in rows if p.get("stock_id")])
    done = _when(full.get("completed_at") or full.get("created_at"))
    for p in rows:
        if p.get("pe_ratio") is None or p.get("pe_source"):
            continue
        # a run used one rule for the company and its peers: NSE's P/E for all, or Screener's where its page had been read by then and NSE's otherwise
        had = read.get(p.get("stock_id"))
        p["pe_source"] = "NSE" if own == "NSE" else "SCREENER" if own == "SCREENER" and had and done and had <= done else "NSE" if own == "SCREENER" and m.get("pe_as_of") else None
    ctx = part(bundle, "research-context")
    deep = ((ctx or {}).get("deep") or {}).get("valuation")
    if deep and deep.get("peer_multiple"):
        _peer_multiple(db, full, deep, log)
        _methods_apart(ctx["deep"], log)
    return full, bundle


def _peer_multiple(db: Session, full: dict, deep: dict, log: list[dict]) -> None:
    """The deep report's peer P/E on one basis, the last four quarters, from this report's own peer table; the 60x limit and the weights stay."""
    from statistics import median

    pm, base, weights = deep["peer_multiple"], deep.get("base") or {}, deep.get("weights") or {}
    table = {p["symbol"]: p for p in (full.get("peers") or {}).get("peers") or []}
    named = [*pm["used"], *pm["left_out"]]
    if pm.get("period") or any(p["symbol"] not in table for p in named) or any(p.get("segment") for p in pm["used"]) or not pm.get("multiple"):
        return
    used, left = [], []
    for p in named:
        pe = table[p["symbol"]].get("pe_ratio")
        if pe and pe <= 60:
            used.append({"symbol": p["symbol"], "name": p["name"], "pe": pe, "segment": None, "source": {"SCREENER": "Screener", "NSE": "NSE"}.get(table[p["symbol"]].get("pe_source"))})
        else:
            left.append({"symbol": p["symbol"], "name": p["name"], "why": f"{pe:.1f}×, above the 60× limit" if pe else "loss over the last four quarters" if (table[p["symbol"]].get("pat_margin") or 0) < 0 else "no P/E on file"})
    same = {p["symbol"]: p["pe"] for p in pm["used"]} == {p["symbol"]: round(p["pe"], 1) for p in used}
    multiple = median(p["pe"] for p in used) if len(used) >= 2 else None
    old, before = pm["multiple"], {"multiple": pm["multiple"], "used": {p["symbol"]: p["pe"] for p in pm["used"]}, "peer value": base.get("relative"), "blend": base.get("average"), "range": deep.get("range")}
    pm.update(used=used, left_out=left, period="last four quarters")
    if same:
        return
    facts = {(r.key, r.dimension): float(r.value_num) for r in db.execute(text(
        "select key, dimension, value_num from bie_facts where company_id = :c and fact_type = 'valuation' and value_num is not null and key in ('peer_value_per_share', 'peer_price_to_earnings_median') order by created_at"), {"c": full["stock_id"]})}
    pm["multiple"] = multiple
    w = weights.get("relative")
    if multiple is None or w is None or base.get("relative") is None:
        return
    eps = base["relative"] / old
    on_file = facts.get(("peer_price_to_earnings_median", "")) or facts.get(("peer_price_to_earnings_median", None))
    year1 = {s: facts[("peer_value_per_share", s)] / on_file for s in ("Bear", "Base", "Bull") if on_file and ("peer_value_per_share", s) in facts}
    base["average"] += (multiple - old) * eps * w
    base["relative"] = multiple * eps
    known = year1.get("Base") and abs(year1["Base"] / eps - 1) < 1e-4      # the forecast on file is the one this report was drawn from
    deep["range"] = {s: (v + (multiple - old) * year1[s] * w if known else base["average"] if s == "Base" else None) if v is not None else None for s, v in (deep.get("range") or {}).items()}
    _gap(deep)
    log.append({"what": "peer P/E of the deep report", "why": "a full year's earnings stood beside the last four quarters'", "from": before,
                "to": {"multiple": multiple, "used": {p["symbol"]: p["pe"] for p in used}, "peer value": base["relative"], "blend": base["average"], "range": deep["range"]}})


def _methods_apart(deep: dict, log: list[dict]) -> None:
    """The risk line that names the lowest and the highest method, from the values as they now stand."""
    from app.fundamental.bie.editorial import methods_apart

    base, risks = deep["valuation"].get("base") or {}, deep.get("risks") or []
    at = next((i for i, r in enumerate(risks) if r.get("kind") == "Valuation uncertainty"), None)
    if at is None:
        return
    now = methods_apart([base[k] for k in ("dcf", "sotp", "relative") if base.get(k) is not None])
    if now and now[1] == risks[at]["text"]:
        return
    log.append({"what": "risk line on the valuation methods", "why": "it named the values from before", "from": risks[at]["text"], "to": now[1] if now else "left out: the methods no longer lie far apart"})
    deep["risks"] = [*risks[:at], *([{**risks[at], "severity": now[0], "text": now[1]}] if now else []), *risks[at + 1:]]


# ── the earnings call ────────────────────────────────────────────────────────
def call(db: Session, full: dict, bundle: dict, log: list[dict]) -> tuple[dict, dict]:
    """The statements of the same call read again: unit, company and comparison from the words. The stored rows and quotations are not changed."""
    from app.fundamental.interpretation import said_amounts
    from app.fundamental.interpretation.concall_highlights_fallback import sections_of
    from app.fundamental.interpretation.concall_report_data import build_concall_report_data
    from app.infrastructure.database.models import ConcallHighlight, ConcallTranscript

    old = part(bundle, "concall")
    filed = ((old or {}).get("latest_transcript") or {}).get("filing_date")
    if not filed:
        return full, bundle
    new = build_concall_report_data(db, full["stock_id"], as_of=filed)
    if (new.get("latest_transcript") or {}).get("filing_date") != filed:
        log.append({"what": "earnings call", "from": filed, "to": "not read again: the call is no longer on file"})
        return full, bundle
    highlights = old.get("highlights")
    if highlights and highlights.get("source") == "GENERATED":
        row = db.query(ConcallHighlight).join(ConcallTranscript, ConcallTranscript.id == ConcallHighlight.transcript_id).filter(ConcallTranscript.company_id == full["stock_id"], ConcallTranscript.filing_date == filed).first()
        highlights = {**highlights, "sections": sections_of(db, row)} if row else highlights
    was, now = _said(old), _said(new)
    changed = [{"statement": k, "from": was.get(k), "to": now.get(k)} for k in dict.fromkeys([*was, *now]) if was.get(k) != now.get(k)]
    for key in [k for k in old if k != "highlights"]:
        old[key] = new.get(key)
    old.update({k: v for k, v in new.items() if k not in old}, highlights=highlights)
    if changed:
        log.append({"what": "earnings call statements", "reader": said_amounts.VERSION, "from": f"{len(was)} rows", "to": f"{len(now)} rows", "rows": changed})
    return full, bundle


def _said(c: dict) -> dict[str, dict]:
    """What the page prints of each statement, to show the difference; the key is the row's stored figures and the start of its quotation."""
    out = {}
    for g in c.get("guidance") or []:
        figures = [x for x in (g["target_low"], g["target_high"], g["target_value"]) if x is not None]
        key = f"{'/'.join(f'{x:g}' for x in figures) or 'no figure'} · {' '.join((g.get('statement') or '').split())[:70]}"
        while key in out:
            key += " ·"
        out[key] = {"measure": g["metric"], "period": g.get("period"), "figure": g["target"] if "target" in g else " ".join(filter(None, ("–".join(f"{x:g}" for x in dict.fromkeys(figures)), g.get("unit") if figures else None))) or None,
                    "of": (g.get("entity") or {}).get("name"), "scope": g.get("scope"), "beside the call before": g.get("comparison_label") or g["status"]}
    return out


# ── wording ──────────────────────────────────────────────────────────────────
_SHORT_RECORD = re.compile(r"\. A short record, not a gap, so these cannot be there yet: ")


def words(db: Session, full: dict, bundle: dict, log: list[dict]) -> tuple[dict, dict]:
    """Texts cut short or written for programmers, put right from what is on file. No figure is touched."""
    from app.fundamental.calculations.plain_text import plain
    from app.reporting.research_context import deal_text

    ctx, sheet = part(bundle, "research-context") or {}, part(bundle, "balance-sheet-intelligence") or {}
    cut = [d for d in ctx.get("deals") or [] if str(d.get("text") or "").endswith(" …")]
    if cut:
        filed: dict[str, list[str]] = {}
        for day, said in db.execute(text("select period_end::text, value_text from bie_facts where company_id = :c and fact_type = 'corporate_event' and value_text is not null and period_end::text = any(:d)"),
                                    {"c": full["stock_id"], "d": [d["date"] for d in cut]}).all():
            filed.setdefault(day, []).append(deal_text(said))
        for d in cut:
            whole = next((t for t in filed.get(d["date"], []) if t.startswith(d["text"][:-2])), None)
            if whole:
                log.append({"what": f"filing of {d['date']}", "why": "cut at 240 letters", "from": d["text"][-60:], "to": whole[len(d["text"]) - 60:]})
                d["text"] = whole
    about = (part(bundle, "company-summary") or {}).get("summary")
    for key in ("about", "key_points") if isinstance(about, dict) else ():
        if (now := plain(about.get(key))) != about.get(key):
            log.append({"what": f"company profile, {key.replace('_', ' ')}", "why": "an editor's note in Screener's text", "from": f"{len(about[key])} letters", "to": f"{len(now)} letters"})
            about[key] = now
    kind = sheet.get("archetype")
    if isinstance(kind, dict) and isinstance(kind.get("evidence"), list):
        kind["evidence"] = [e.replace("see financial_institution_summary", "its own measures are shown instead") if isinstance(e, str) else e for e in kind["evidence"]]
    quality = full.get("data_quality")
    if isinstance(quality, dict):
        first = min((str(k) for k, v in ((full.get("metrics") or {}).get("revenue_series") or {}).items() if v is not None), default=None)
        quality = {**quality, "parts": [{**p, "said": _SHORT_RECORD.sub(f". The yearly accounts used begin with {first}, so these need more years than there are: ", p["said"])} if first and p.get("said") else p for p in quality.get("parts") or []]}
        full = {**full, "data_quality": quality}
    return full, bundle


# ── the commentary ──────────────────────────────────────────────────────────
def commentary(db: Session, full: dict, bundle: dict, log: list[dict], choose=None) -> tuple[dict, dict]:
    """The saved commentary held to the report's own facts: a sentence no fact supports makes room for one written from them. Who said what,
    the reasons and the fact ids go to the log, not to the page. With `choose(company, facts, scores)` a new commentary takes its place."""
    from app.llm import narrative
    from app.reporting import facts

    known, was = facts.of_report(db, full, bundle), full.get("ai_analysis")
    held = narrative.hold(was if isinstance(was, dict) else {"unavailable": "No AI commentary was saved with this report."}, known, full.get("scores"), narrative.company_of(full.get("company_info")))
    audit = held.get("_audit") or []
    log.append({"what": "commentary", "rules": narrative.VERSION, "facts": len(known), "kept": sum(a["result"] == "ACCEPTED" and a.get("by") == "MODEL" for a in audit),
                "taken out": sum(a["result"] == "REJECTED" for a in audit), "written from the facts": sum(a["result"] == "ACCEPTED" and a.get("by") == "RULE" for a in audit), "audit": audit})
    if choose and known:
        held = choose(narrative.company_of(full.get("company_info")), known, full.get("scores"))
        audit = held.get("_audit") or []
        held = {**held, "model": held.get("_model")}
        log.append({"what": "commentary chosen again", "model": held["model"], "code": (held.get("status") or {}).get("code"), "tries": (held.get("status") or {}).get("tries"), "tokens": held.get("_token_count"),
                    "evidence": held.get("evidence"), "audit": audit})
        held = {k: v for k, v in held.items() if k not in ("_model", "_token_count")}
    return {**full, "ai_analysis": narrative.for_reader(held)}, bundle


STEPS = [price, peers, call, words, commentary]


def revise(db: Session, payload: dict, choose=None) -> tuple[dict, list[dict]]:
    """(the corrected payload, what was changed). The payload given is not touched. `choose` asks a model for the commentary; without it
    the saved one is held to the facts and nothing is asked."""
    from app.reporting import consistency

    full, bundle = copy.deepcopy(payload["analysis"]), copy.deepcopy(payload["bundle"])
    log: list[dict] = []
    for step in STEPS:
        full, bundle = step(db, full, bundle, log, **({"choose": choose} if step is commentary else {}))
    return {"analysis": consistency.put_in(full, bundle), "bundle": bundle}, log
