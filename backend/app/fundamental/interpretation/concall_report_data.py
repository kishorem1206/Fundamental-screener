"""Shared query layer for rendering Concall Intelligence data into both PDF
report paths — Stage C5, extended by the Premium PDF System's Stages B2/B3/
B5 (2026-09-14: topic-sentiment grid, quarter-over-quarter change detection,
guidance consistency score). Mirrors app/fundamental/calculations/pnl_engine.py's role
for the P&L section: one function both renderers call, computed fresh at
render time — the B3 diff and B5 score are pure Python over already-stored
rows, no new LLM call here, same discipline as "render what's real, don't
fabricate a summary that doesn't exist".
"""
from __future__ import annotations

from types import SimpleNamespace

from sqlalchemy.orm import Session

from app.fundamental.interpretation.guidance_sense import (
    KINDS, excerpt, half_year_sales, kind_for, label_for, period_for, points_back, refers_to, same_part, scope_for, spoken_of, unit_for,
)
from app.fundamental.interpretation.said_amounts import VERSION, Amount, read_amount, shown, supported, whose, whose_said
from app.infrastructure.database.models import (
    BieFact, ConcallTopicSentiment, ConcallTranscript, ConcallUtterance, ManagementCredibility, ManagementGuidance, ManagementPromise, Stock,
)

_TOPIC_LABELS = {
    "demand": "Demand", "volume": "Volume", "pricing": "Pricing", "margins": "Margins",
    "costs": "Costs", "capacity_capex": "Capacity/Capex", "new_products": "New Products",
    "market_share": "Market Share", "competition": "Competition", "guidance": "Guidance",
}
_SENTIMENT_ARROW = {"POSITIVE": "↑", "NEGATIVE": "↓", "NEUTRAL": "→", "MIXED": "↕"}


_GUIDANCE_FIELDS = ("id", "metric", "category", "period", "guidance_type", "target_low", "target_high", "target_value", "unit", "tone", "confidence",
                    "certainty", "conditional", "status", "statement", "quarter", "speaker_role", "retrieved_at", "utterance_id")


def _company_figures(db: Session, company_id: str) -> dict[str, float | None]:
    """₹ Cr: the year's sales and the order book, to tell a figure for one product line from one for the company."""
    from app.fundamental.calculations.screener_statements import load
    from app.fundamental.sectors.ledger_bridge import filed_order_book

    stmts = load(db, company_id)
    book = filed_order_book(db, company_id)
    return {"revenue": stmts["rows"][stmts["years"][-1]].get("sales") if stmts and stmts["years"] else None, "order_book": book[1] if book else None}


def _group(db: Session, company_id: str) -> dict:
    """The company's name and the other companies of its group ({registered name: relation}), to tell whose figure a statement gives."""
    stock = db.get(Stock, company_id)
    rows = db.query(BieFact.dimension, BieFact.value_text).filter(BieFact.company_id == company_id, BieFact.fact_type == "group_entity", BieFact.dimension.isnot(None)).all()
    return {"company": stock.company_name if stock else "", "group": {n: (k or "").strip() for n, k in rows if (k or "").strip() in ("Associate", "Subsidiary", "Joint Venture")}}


_LOOK_BACK = 4      # utterances


def _heard(db: Session, transcript_id: str) -> dict[str, dict]:
    """{utterance id: {"speaker", "before": the utterances just before it, newest first}} of one call."""
    said = db.query(ConcallUtterance).filter_by(transcript_id=transcript_id).order_by(ConcallUtterance.sequence).all()
    return {u.id: {"speaker": u.speaker_name, "before": [p.text for p in reversed(said[max(0, i - _LOOK_BACK):i])]} for i, u in enumerate(said)}


def _as_said(rows: list[ManagementGuidance], company: dict[str, float | None] | None = None, heard: dict[str, dict] | None = None, names: dict | None = None) -> list[ManagementGuidance]:
    """Rows whose own words support them, under the label, the year, the unit and the company those words support (guidance_sense.py,
    said_amounts.py). Nothing is written back: the stored rows and quotations stay as they were read."""
    out = []
    for g in rows:
        figures = [float(x) for x in (g.target_low, g.target_high, g.target_value) if x is not None]
        label, unit = label_for(g.metric, g.statement or "", figures, g.unit), unit_for(g.statement or "", figures, g.unit)
        if label is None:
            continue
        amount = read_amount(g.statement or "", figures, unit)
        unit = amount.unit if amount else unit
        entity = whose(g.statement or "", figures, **(names or {}))
        period = period_for(g.statement or "", figures, g.period, g.quarter, label)
        scope = scope_for(label, g.statement or "", figures, unit, (company or {}).get(label))
        if label == "other" and half_year_sales(g.statement or "", figures, unit, period, (company or {}).get("revenue")):
            label, scope = "revenue", "one half-year, not the full year"
        at = (heard or {}).get(getattr(g, "utterance_id", None)) or {}
        meant = None
        if points_back(g.statement or "", figures):
            meant = refers_to(label, at.get("before") or [])
            scope = "said of what was named just before it, not of the company" if meant else "the words do not say of what"
        scope = whose_said(entity) or scope
        # a corrected copy for the page; the stored row stays as it was read
        out.append(SimpleNamespace(**{f: getattr(g, f, None) for f in _GUIDANCE_FIELDS} | {
            "metric": label, "unit": unit, "period": period, "scope": scope, "status": NOT_COMPARED, "comparison": None, "compared_with": None, "entity": entity, "amount": amount if supported(label, amount) else None,
            "stored_unit": g.unit, "kind": kind_for(label, g.statement or "", figures, g.conditional),
            "speaker": at.get("speaker"), "refers_to": meant, "times_said": 1}))
    return out


# ── beside the call before ────────────────────────────────────────────────────
# Every row without a match was "NEW", on a first call too (17 of the 52 reports of 26 Dec 2026). What can be said of a target depends on what
# is on file: a change needs the same company, measure, period and unit on both calls.
NOT_COMPARED = "NOT_COMPARED"
COMPARISONS = {
    "NO_PRIOR_CALL": "No prior call", "NO_MATCH": "Not matched in the call before", "NO_COMPARABLE": "No comparable figure", "UNCHANGED": "Unchanged", "RAISED": "Higher than before", "LOWERED": "Lower than before",
    "RESTATED": "Range changed", "NEW": "New on this call", "NOT_A_TARGET": "Not a target"}
_NO_TARGET = {"HISTORICAL_FACT", "ORDER_BOOK", "INQUIRY_PIPELINE", "CAPACITY_POTENTIAL"}
_STATUS_OF = {"UNCHANGED": "REITERATED", "RAISED": "UPGRADED", "LOWERED": "DOWNGRADED", "NEW": "NEW"}
_DOWN_IS_BETTER = {"debt", "net_debt", "attrition", "credit_cost", "gnpa", "nnpa", "cost_of_funds", "cost_to_income"}


def _same_measure(a: Amount, b: Amount) -> bool:
    if a.kind != b.kind or a.per != b.per or a.currency != b.currency:
        return False
    return a.unit == b.unit or bool(a.crore and b.crore)


def compare_with_before(g, before: list | None, before_words: str = "", one_of_several: bool = False) -> tuple[str, str | None]:
    """(key of COMPARISONS, the earlier figure as printed). `before`: the rows of the call before, None when no earlier call is on file.
    `before_words`: what management said on it, so that "new" is said only of a subject it did not speak of."""
    if before is None:
        return "NO_PRIOR_CALL", None
    if g.kind in _NO_TARGET:
        return "NOT_A_TARGET", None
    who = lambda r: (r.entity or {}).get("name")  # noqa: E731
    same = [p for p in before if g.metric != "other" and p.metric == g.metric and who(p) == who(g) and bool(p.scope) == bool(g.scope)]
    if not same:
        return ("NO_MATCH" if g.metric == "other" or not before_words or spoken_of(g.metric, before_words) else "NEW"), None
    same = [p for p in same if p.period == g.period]
    ready = [p for p in same if g.amount and p.amount and g.period and _same_measure(g.amount, p.amount)]
    # two different figures for one measure and year on a call are of two parts of it (₹80–100 Cr "apart from" ₹400 Cr more): neither is the figure
    if not ready or one_of_several or len({(p.amount.low, p.amount.high, p.amount.unit) for p in ready}) > 1:
        return "NO_COMPARABLE", None
    now = g.amount
    p = ready[0]
    a, b = (now.crore, p.amount.crore) if now.unit != p.amount.unit else ((now.low, now.high), (p.amount.low, p.amount.high))
    near = lambda x, y: abs(x - y) <= 1e-6 * max(1.0, abs(y))  # noqa: E731
    if near(a[0], b[0]) and near(a[1], b[1]):
        return "UNCHANGED", shown(p.amount)
    mid = sum(a) - sum(b)
    return ("RESTATED" if near(sum(a), sum(b)) or a[0] < b[0] and a[1] > b[1] or a[0] > b[0] and a[1] < b[1] else "RAISED" if mid > 0 else "LOWERED"), shown(p.amount)


def _set_beside(rows: list, before: list | None, before_words: str = "") -> list:
    key = lambda r: (r.metric, r.period, (r.entity or {}).get("name"), bool(r.scope))  # noqa: E731
    for g in rows:
        several = any(r is not g and key(r) == key(g) and r.amount and g.amount and _same_measure(r.amount, g.amount) for r in rows)
        g.comparison, g.compared_with = compare_with_before(g, before, before_words, several)
        better = _STATUS_OF.get(g.comparison, NOT_COMPARED)
        if g.metric in _DOWN_IS_BETTER and better in ("UPGRADED", "DOWNGRADED"):
            better = "DOWNGRADED" if better == "UPGRADED" else "UPGRADED"
        g.status = better
    return rows


# from the weakest claim to the strongest: one target said twice in different words is given the more careful reading
_CAREFUL = ("HISTORICAL_FACT", "INQUIRY_PIPELINE", "CAPACITY_POTENTIAL", "ORDER_BOOK", "NOT_CLASSIFIABLE", "CONDITIONAL_OUTLOOK", "INTERNAL_TARGET", "MANAGEMENT_EXPECTATION", "GENERAL_COMMENTARY", "FORMAL_GUIDANCE")


def _span(g) -> tuple[float, float] | None:
    values = [float(x) for x in (g.target_low, g.target_high, g.target_value) if x is not None]
    return (min(values), max(values)) if values else None


def _one_target(a, b) -> bool:
    """Is one row the same target as the other: the same measure, year, unit family and part, one figure inside the other."""
    x, y = _span(a), _span(b)
    if x is None or y is None or (a.metric, a.period, a.scope) != (b.metric, b.period, b.scope):
        return False
    if not (x[0] <= y[0] and y[1] <= x[1] or y[0] <= x[0] and x[1] <= y[1]):
        return False
    if ("cr" in (a.unit or "").lower()) != ("cr" in (b.unit or "").lower()) or (a.amount is None) != (b.amount is None) or a.amount and not _same_measure(a.amount, b.amount):
        return False
    if a.scope and "part" in a.scope:
        said = [excerpt(g.statement or "", [v for v in _span(g)], metric=g.metric) for g in (a, b)]
        return same_part(*said)
    return True


def _merge(rows: list) -> list:
    """One row a target. "19% to 21%" said in two answers, and the 20% inside it, stood as three rows of Lohia Corp's list under two
    different kinds. The widest range is kept, under the more careful kind, with how often it was said."""
    out: list = []
    for g in rows:
        twin = next((o for o in out if _one_target(o, g)), None)
        if twin is None:
            out.append(g)
            continue
        a, b = _span(twin), _span(g)
        # the wider range; of two equal ones, the answer whose own words give the kind that is printed
        kept, other = (g, twin) if (b[1] - b[0], -_CAREFUL.index(g.kind)) > (a[1] - a[0], -_CAREFUL.index(twin.kind)) else (twin, g)
        kept.kind = min((kept.kind, other.kind), key=_CAREFUL.index)
        kept.times_said = twin.times_said + g.times_said
        out[out.index(twin)] = kept
    return out


def _dedupe_guidance(rows: list[ManagementGuidance], company: dict[str, float | None] | None = None, heard: dict[str, dict] | None = None, names: dict | None = None) -> list[ManagementGuidance]:
    """Collapses exact-duplicate guidance rows — same metric, same target
    figures, same underlying quote — to one. Real gap found live on GNFC
    (2026-09-22, user's own report — "why so many Capex numbers... some
    duplicate TARGET / WHAT WAS SAID"): `ManagementGuidance` rows are never
    overwritten, only appended (same "never overwrite, only append" ledger
    discipline every other ingestion path in this codebase already uses),
    so a transcript whose guidance extraction ran more than once (e.g. an
    analysis re-run) accumulates the SAME quote as separate rows — GNFC had
    its "1,200-1,500 crores" capex guidance and its "Thank you to
    moderator..." opening remark each stored twice, byte-for-byte
    identical statement text and target figures both times. `unit` is
    deliberately excluded from the key (confirmed live: the same number
    landed once as unit="crores" and once as unit="INR crores" across the
    two runs — a formatting difference, not a different figure) and so is
    `category` (the same quote occasionally got a different category tag
    run to run — still the same guidance, not two). `metric` IS kept in
    the key: if the same quote was genuinely classified under two
    different metrics, that's a real classification disagreement worth
    keeping visible, not silently merged away. Keeps whichever duplicate
    was retrieved most recently (rows already arrive sorted newest-first)."""
    seen: set[tuple] = set()
    out = []
    for g in _as_said(rows, company, heard, names):
        figures = (g.metric, g.target_low, g.target_high, g.target_value)
        # the same target said twice in one call ("10% to 15%" for FY28, in two answers) is one target
        same = (*figures, g.period, g.scope) if g.period and any(x is not None for x in figures[1:]) else None
        key = (*figures, (g.statement or "").strip()[:120])
        if key in seen or same in seen:
            continue
        seen |= {key} | ({same} if same else set())
        out.append(g)
    return sorted(_merge(out), key=_weight)


# The lists were in the order of the measures' names and the report shows the first ones only, so "revenue growth" fell off the end.
_FIRST = ("revenue_growth", "revenue", "ebitda_margin", "pat_growth", "pat_margin", "order_book", "order_inflow", "volume_growth", "capex")


def _weight(g: ManagementGuidance) -> tuple:
    """The company's own targets first, then those of one part of it, then remarks without a figure; the main measures first in each."""
    figure = any(x is not None for x in (g.target_low, g.target_high, g.target_value))
    group = (1 if g.scope or getattr(g, "kind", None) in ("INQUIRY_PIPELINE", "CAPACITY_POTENTIAL", "HISTORICAL_FACT", "NOT_CLASSIFIABLE") else 0) if figure and g.metric != "other" else 2
    return (group, _FIRST.index(g.metric) if g.metric in _FIRST else len(_FIRST), g.metric or "", g.period or "~")


def _guidance_consistency_score(credibility_rows: list[ManagementCredibility]) -> dict | None:
    """Premium PDF System, Stage B5 — deliberately named "consistency", not
    "accuracy": this measures whether management's guidance holds up
    (REITERATED) or improves (UPGRADED) quarter to quarter, vs. gets walked
    back (DOWNGRADED) — NOT whether a guided number was later hit, which
    would need guidance-to-actual-outcome matching that doesn't exist yet
    (see credibility.py's own module docstring). Formula: 100 * (reiterated
    + upgraded) / comparable — a downgrade is the only thing that reduces
    this score; an upgrade counts the same as a reiteration (both mean
    management didn't walk back a prior commitment).

    Real bug found live: the denominator used to be `guidance_count`
    (every guidance item ever extracted, NEW included), but a NEW item —
    by definition, guidance with no prior quarter's figure on record to
    compare against (`_find_previous_guidance` in guidance_extraction.py,
    including every item in the "other" bucket, which that function never
    even attempts to match) — can structurally never become REITERATED or
    UPGRADED. With most real transcripts only 1-2 quarters deep and "other"
    routinely the single largest metric bucket, NEW dominates the
    denominator for nearly every company, so the score reads near 0 for
    everyone regardless of whether management has actually walked anything
    back — indistinguishable from "not enough repeat history to judge yet".
    Restricting the denominator to `comparable` (REITERATED+UPGRADED+
    DOWNGRADED — updates that had a real prior figure to be judged against)
    makes the score measure what its name says, and returns None (renders
    nothing) rather than a misleading 0 when there's no comparable history
    yet, same as every other "not enough data" case in this app."""
    comparable = sum(c.reiterated_count + c.upgraded_count + c.downgraded_count for c in credibility_rows)
    if comparable == 0:
        return None
    held_or_improved = sum(c.reiterated_count + c.upgraded_count for c in credibility_rows)
    metrics_with_comparison = sum(1 for c in credibility_rows if c.reiterated_count + c.upgraded_count + c.downgraded_count > 0)
    return {
        "score": round(held_or_improved / comparable * 100, 1),
        "metrics_tracked": metrics_with_comparison,
        "total_updates": comparable,
    }


def _management_words(db: Session, transcript_id: str) -> str:
    """What management said on a call that was read for guidance; "" when it was not, and then nothing can be called new."""
    t = db.get(ConcallTranscript, transcript_id)
    if t is None or t.extraction_status != "EXTRACTED":
        return ""
    return "\n".join(u.text or "" for u in db.query(ConcallUtterance).filter(ConcallUtterance.transcript_id == transcript_id, ConcallUtterance.speaker_role.notin_(("Analyst", "Moderator"))).all())


def _amount(a: Amount | None) -> dict | None:
    """The figure as data: ends, kind, currency, scale, and ₹ crore where that can be worked out."""
    if a is None:
        return None
    return {"low": a.low, "high": a.high, "kind": a.kind, "currency": a.currency, "scale": a.scale, "unit": a.unit, "per": a.per, "about": a.about, "crore": list(a.crore) if a.crore else None}


def _topic_sentiment_rows(db: Session, transcript_id: str) -> list[ConcallTopicSentiment]:
    return db.query(ConcallTopicSentiment).filter_by(transcript_id=transcript_id).all()


def _what_changed(
    latest_topics: list[ConcallTopicSentiment], previous_topics: list[ConcallTopicSentiment],
    latest_guidance: list[ManagementGuidance],
) -> list[str]:
    """Premium PDF System, Stage B3 — pure Python diff, no new LLM call:
    reuses Stage B2's topic-sentiment rows and the guidance status
    Stage C3's deterministic engine already computed. Never invents a
    change that isn't backed by two real stored rows."""
    changes: list[str] = []
    prev_by_topic = {t.topic: t.sentiment for t in previous_topics}
    for t in latest_topics:
        label = _TOPIC_LABELS.get(t.topic, t.topic)
        prev_sentiment = prev_by_topic.get(t.topic)
        if prev_sentiment is None:
            changes.append(f"{label}: newly discussed this quarter ({t.sentiment.title()})")
        elif prev_sentiment != t.sentiment:
            changes.append(f"{label}: {prev_sentiment.title()} → {t.sentiment.title()}")
    for g in latest_guidance:
        if g.comparison in ("RAISED", "LOWERED", "RESTATED"):
            name = g.metric.replace("_", " ").capitalize() + (f" of {g.entity['name']}" if g.entity else "") + (f" for {g.period}" if g.period else "")
            changes.append(f"{name}: {shown(g.amount)}, {g.compared_with} on the call before")
    return changes


def build_concall_report_data(db: Session, company_id: str, as_of: str | None = None) -> dict:
    """`as_of` (ISO date): the calls filed by then, for a report of that day.

    Empty/absent fields mean "no concall data ingested yet for this
    company" — callers check `latest_transcript` before rendering
    anything, same as `pnl_engine`'s `years_of_data` gate."""
    transcripts = (
        db.query(ConcallTranscript)
        .filter(ConcallTranscript.company_id == company_id, *([ConcallTranscript.filing_date <= as_of] if as_of else []))
        .order_by(ConcallTranscript.filing_date.desc())
        .limit(2)
        .all()
    )
    if not transcripts:
        return {"latest_transcript": None}
    latest_transcript = transcripts[0]
    previous_transcript = transcripts[1] if len(transcripts) > 1 else None

    guidance_rows = _dedupe_guidance(
        db.query(ManagementGuidance)
        .filter_by(company_id=company_id, transcript_id=latest_transcript.id)
        .order_by(ManagementGuidance.retrieved_at.desc())
        .all(),
        _company_figures(db, company_id), _heard(db, latest_transcript.id), names := _group(db, company_id),
    )
    before = _dedupe_guidance(db.query(ManagementGuidance).filter_by(company_id=company_id, transcript_id=previous_transcript.id).order_by(ManagementGuidance.retrieved_at.desc()).all(),
                              names=names) if previous_transcript else None
    _set_beside(guidance_rows, before, _management_words(db, previous_transcript.id) if previous_transcript else "")
    credibility_rows = (
        db.query(ManagementCredibility)
        .filter_by(company_id=company_id)
        .filter(ManagementCredibility.guidance_count > 1)  # only metrics with real cross-quarter history
        .order_by(ManagementCredibility.guidance_count.desc())
        .all()
    )
    promise_rows = (
        db.query(ManagementPromise)
        .filter_by(company_id=company_id, status="PENDING")
        .order_by(ManagementPromise.retrieved_at.desc())
        .limit(8)
        .all()
    )

    latest_topics = _topic_sentiment_rows(db, latest_transcript.id)
    previous_topics = _topic_sentiment_rows(db, previous_transcript.id) if previous_transcript else []
    what_changed = _what_changed(latest_topics, previous_topics, guidance_rows) if previous_transcript else []

    return {
        "topic_sentiment": [
            {"topic": _TOPIC_LABELS.get(t.topic, t.topic), "sentiment": t.sentiment,
             "arrow": _SENTIMENT_ARROW.get(t.sentiment, "→")}
            for t in latest_topics
        ],
        "what_changed": what_changed,
        "has_previous_call": previous_transcript is not None, "read_by": VERSION,
        "guidance_consistency": _guidance_consistency_score(credibility_rows),
        "latest_transcript": {
            "quarter": latest_transcript.quarter,
            "call_date": latest_transcript.call_date,
            "filing_date": latest_transcript.filing_date,
            "management_participants": latest_transcript.management_participants or [],
        },
        "guidance": [
            {
                "metric": g.metric, "category": g.category, "period": g.period, "scope": g.scope, "kind": g.kind, "kind_label": KINDS[g.kind],
                "guidance_type": g.guidance_type,
                "target_low": float(g.target_low) if g.target_low is not None else None,
                "target_high": float(g.target_high) if g.target_high is not None else None,
                "target_value": float(g.target_value) if g.target_value is not None else None,
                "unit": g.unit, "tone": g.tone, "confidence": g.confidence,
                "certainty": g.certainty, "conditional": g.conditional, "status": g.status,
                "comparison": g.comparison, "comparison_label": COMPARISONS[g.comparison], "compared_with": g.compared_with, "entity": g.entity,
                "target": shown(g.amount) if g.amount else None, "amount": _amount(g.amount), "unit_as_read": g.stored_unit,
                "figure_note": "the words do not say the unit" if g.amount is None and _span(g) else None,
                # The verbatim (lightly transcribed) management quote this
                # row was extracted from — added 2026-09-21 so a generic
                # "other"/qualitative row (no clean target figure) still
                # shows real context instead of just the word "qualitative"
                # with nothing to distinguish one row from another.
                "statement": g.statement, "speaker": g.speaker, "speaker_role": g.speaker_role, "refers_to": g.refers_to, "times_said": g.times_said,
                "excerpt": excerpt(g.statement or "", [float(x) for x in (g.target_low, g.target_high, g.target_value) if x is not None], metric=g.metric),
            }
            for g in guidance_rows
        ],
        "credibility": [
            {
                "metric": c.metric, "guidance_count": c.guidance_count,
                "upgraded_count": c.upgraded_count, "downgraded_count": c.downgraded_count,
                "reiterated_count": c.reiterated_count, "last_status": c.last_status,
            }
            for c in credibility_rows
        ],
        # Deduped by text, not just id: two different ManagementGuidance
        # rows (different metrics) can legitimately come from the same
        # utterance — found rendering real HDFC data, 2026-09-14 — and
        # since `promise` is the full source utterance, not the specific
        # sub-claim, that shows as an apparent duplicate to a reader.
        "promises": list({p.promise: {"promise": p.promise, "category": p.category} for p in promise_rows}.values()),
    }
