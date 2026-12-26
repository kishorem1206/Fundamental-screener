"""Deterministic "Results & Concall Highlights" fallback — used only when
`arthneeti_client.ingest_concall_highlights` finds no matching page for a
company+quarter (2026-09-15). Pure Python over rows our own extraction
pipeline already produced and validated (`ConcallTopicSentiment`,
`ManagementGuidance`) — no new LLM call, same "never fabricate, only
restate what's already grounded" discipline as `concall_report_data.py`'s
`_what_changed`.
"""
from __future__ import annotations

from sqlalchemy.orm import Session

from app.fundamental.interpretation.guidance_sense import KINDS
from app.fundamental.interpretation.said_amounts import shown
from app.infrastructure.database.models import ConcallTopicSentiment, ManagementGuidance
from app.fundamental.interpretation.concall_report_data import _TOPIC_LABELS, _company_figures, _dedupe_guidance, _group

_SENTIMENT_LABEL = {"POSITIVE": "Positive", "NEGATIVE": "Negative", "NEUTRAL": "Neutral", "MIXED": "Mixed"}


_SHORT = {"roa", "roe", "roce", "nim", "gnpa", "nnpa", "ebitda", "ebit", "pat", "eps", "fcf", "casa"}


def _name(metric: str) -> str:
    words = metric.split("_")
    return " ".join(w.upper() if w in _SHORT else w.capitalize() if i == 0 else w for i, w in enumerate(words))


def sections_of(db: Session, row) -> list[dict]:
    """A stored highlight's sections. Our own are worked out again from the call's rows, so an old copy keeps no old mistake."""
    return generate_highlights_fallback(db, row.transcript_id) if row.source == "GENERATED" else row.sections


def generate_highlights_fallback(db: Session, transcript_id: str) -> list[dict]:
    """[{"heading": str, "bullets": [str, ...]}, ...] built from whatever
    topic-sentiment/guidance rows already exist for this transcript. Never
    raises; returns [] if neither extraction pass has produced anything yet
    (caller should skip storing an empty ConcallHighlight rather than
    persist a section-less row)."""
    topics = db.query(ConcallTopicSentiment).filter_by(transcript_id=transcript_id).all()
    rows = db.query(ManagementGuidance).filter_by(transcript_id=transcript_id).order_by(ManagementGuidance.retrieved_at.desc()).all()
    guidance_rows = _dedupe_guidance(rows, _company_figures(db, rows[0].company_id), None, _group(db, rows[0].company_id)) if rows else []

    sections = []

    if topics:
        bullets = [
            f"{_TOPIC_LABELS.get(t.topic, t.topic.replace('_', ' ').title())}: "
            f"{_SENTIMENT_LABEL.get(t.sentiment, t.sentiment.title())} management tone."
            for t in topics
        ]
        sections.append({"heading": "Management Commentary by Topic", "bullets": bullets})

    if guidance_rows:
        # Only rows that state a figure and what it is of. The rest used to read "Other guidance reiterated for the guided period",
        # which nobody had said; the guidance table beside this list quotes them in the company's own words.
        bullets = []
        for g in guidance_rows:
            if g.amount and g.metric != "other":
                bullets.append(f"{_name(g.metric)}{f' of {g.entity['name']}' if g.entity else ''}: {shown(g.amount)}{f' ({g.period})' if g.period else ', no period given'}; {KINDS[g.kind][:1].lower() + KINDS[g.kind][1:]}{f'; {g.scope}' if g.scope else ''}.")
        if bullets:
            sections.append({"heading": "What management said, with a figure", "bullets": list(dict.fromkeys(bullets))})

    return sections
