"""metric_store.insert_metric_value refreshes an identical row instead of copying it (2026-12-05)."""
from __future__ import annotations

from app.infrastructure.database import metric_store
from app.infrastructure.database.models import MetricDataPoint

ARGS = dict(company_id="NSE:INFY", metric_key="test_dedupe_metric", period="2026-03-31", unit="cr",
            source="SCREENER", source_tier=2, reported_or_calculated="REPORTED", confidence="MEDIUM",
            statement_type="CONSOLIDATED")


def rows(db):
    return db.query(MetricDataPoint).filter_by(company_id="NSE:INFY", metric_key="test_dedupe_metric").all()


def test_identical_value_refreshes_the_existing_row(db):
    first = metric_store.insert_metric_value(db, value=9493.0, source_url="u1", raw_reported_value="9,493", **ARGS)
    when = first.retrieved_at
    second = metric_store.insert_metric_value(db, value=9493.0, source_url="u2", raw_reported_value="9493", **ARGS)
    assert second.id == first.id and len(rows(db)) == 1
    assert second.retrieved_at > when and second.source_url == "u2" and second.raw_reported_value == "9493"
    assert isinstance(second.value, float) and second.value + 1.0 == 9494.0   # usable exactly like a new row


def test_a_different_value_or_provenance_class_is_a_new_row(db):
    metric_store.insert_metric_value(db, value=9493.0, **ARGS)
    metric_store.insert_metric_value(db, value=9494.0, **ARGS)                              # restated value
    metric_store.insert_metric_value(db, value=9493.0, **(ARGS | {"confidence": "HIGH"}))   # different confidence
    metric_store.insert_metric_value(db, value=9493.0, **(ARGS | {"statement_type": "STANDALONE"}))
    assert len(rows(db)) == 4


def test_resolution_is_unchanged_by_a_refresh(db):
    """Equal tier and confidence: the most recent retrieval wins. A refreshed row must win just as a new copy would."""
    a = metric_store.insert_metric_value(db, value=10.0, **ARGS)
    metric_store.insert_metric_value(db, value=11.0, **(ARGS | {"source": "CALCULATED"}))  # newer, other source, same tier
    winner, _ = metric_store.get_authoritative_value(db, "NSE:INFY", "test_dedupe_metric", "2026-03-31", "CONSOLIDATED")
    assert float(winner.value) == 11.0
    again = metric_store.insert_metric_value(db, value=10.0, **ARGS)   # A retrieved again, now the latest
    winner, _ = metric_store.get_authoritative_value(db, "NSE:INFY", "test_dedupe_metric", "2026-03-31", "CONSOLIDATED")
    assert again.id == a.id and float(winner.value) == 10.0
