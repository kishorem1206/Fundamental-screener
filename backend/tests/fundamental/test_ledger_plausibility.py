"""Impossible stored figures are withheld from the Sector tab, its flags and the bank prompt; nothing replaces them."""
from __future__ import annotations

import uuid
from datetime import datetime, timezone

import pytest

from app.fundamental.sectors.banking_data_bridge import build_banking_bridge
from app.fundamental.sectors.ledger_bridge import inject_ledger_bridge
from app.infrastructure.database import metric_store
from app.infrastructure.database.models import Stock

PERIOD = "2026-06-30"


@pytest.fixture
def company(db):
    sid, now = f"NSE:T{uuid.uuid4().hex[:8].upper()}", datetime.now(timezone.utc)
    db.add(Stock(id=sid, symbol=sid[4:], exchange="NSE", company_name="Test company", is_active=True, created_at=now, updated_at=now))
    db.flush()
    return sid


def put(db, cid, key, value, source="NSE_INVESTOR_PRESENTATION", unit="%", confidence="HIGH", tier=1):
    metric_store.insert_metric_value(db, company_id=cid, metric_key=key, period=PERIOD, value=value, unit=unit, source=source,
                                     source_tier=tier, reported_or_calculated="REPORTED", confidence=confidence,
                                     statement_type="STANDALONE")
    db.flush()


def ledger(db, cid, *ids):
    return inject_ledger_bridge({}, db, cid, list(ids))["_ledger_metrics"]


@pytest.mark.parametrize("value, kept", [(33.3, False), (47.9, False), (19.97, True), (3.35, True)])
def test_impossible_nim_is_withheld(db, company, value, kept):
    put(db, company, "nim", value)
    assert ("nim" in ledger(db, company, "nim")) is kept
    assert ("nim" in build_banking_bridge(db, company)) is kept


@pytest.mark.parametrize("value, kept", [(0.0003, False), (0.32, True), (4.5, True)])
def test_order_book_misread_in_gigawatts_is_withheld(db, company, value, kept):
    put(db, company, "qtr_capgoods_order_backlog_to_ttm_revenue", value, source="NSE_CONCALL", unit="x", confidence="MEDIUM")
    assert ("order_book_to_revenue" in ledger(db, company, "order_book_to_revenue")) is kept


@pytest.mark.parametrize("other, kept", [(1.30, False), (12.9, True), (None, True)])
def test_ocr_figure_needs_to_agree_with_another_source(db, company, other, kept):
    put(db, company, "gross_npa", 13.42, source="BSE_FILING_OCR", confidence="MEDIUM")
    if other is not None:
        put(db, company, "gross_npa", other, source="SCREENER", confidence="MEDIUM", tier=2)
    assert ("gross_npa" in ledger(db, company, "gross_npa")) is kept


def test_nse_filing_fills_only_what_the_ledger_lacks(db, company, monkeypatch):
    from app.fundamental.ratios import calculator
    monkeypatch.setattr(calculator, "filed_figures", lambda *_: {"gross_npa": 1.35, "solvency_ratio": 2.67, "claims_ratio": 71.1})
    put(db, company, "gross_npa", 1.30, source="SCREENER", confidence="MEDIUM", tier=2)
    got = ledger(db, company, "gross_npa", "solvency_ratio", "loss_ratio", "combined_ratio")
    assert got == {"gross_npa": 1.30, "solvency_ratio": 2.67, "loss_ratio": 71.1}
