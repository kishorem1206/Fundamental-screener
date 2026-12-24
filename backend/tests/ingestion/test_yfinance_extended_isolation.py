"""yfinance_extended: Yahoo repeating an insider transaction (INFY, 2026-12-05) must not fail the step, and a
failing step must not take the other steps down with it."""
from __future__ import annotations

from datetime import datetime

import pandas as pd

from app.infrastructure.database.models import AnalystConsensus, InsiderActivity
from app.ingestion import yfinance_extended_client as yx


class FakeTicker:
    insider_transactions = pd.DataFrame([
        {"Start Date": datetime(2026, 9, 1), "Insider": "A PERSON", "Position": "Director", "Text": "Sale",
         "Shares": 1000, "Value": 50000, "Ownership": "D"},
        {"Start Date": datetime(2026, 9, 1), "Insider": "A PERSON", "Position": "Director", "Text": "Sale",
         "Shares": 1000, "Value": 50000, "Ownership": "D"},   # Yahoo's repeated row
        {"Start Date": datetime(2026, 9, 2), "Insider": None, "Position": None, "Text": "Purchase",
         "Shares": 200, "Value": None, "Ownership": "D"},     # no name: must not be re-inserted on every run
    ])


def test_repeated_insider_rows_are_stored_once_and_reruns_add_nothing(monkeypatch, db):
    monkeypatch.setattr(yx, "_ticker", lambda symbol, exchange="NSE": FakeTicker())
    assert yx.ingest_insider_activity(db, "NSE:INFY", "INFY") == 2
    assert yx.ingest_insider_activity(db, "NSE:INFY", "INFY") == 0
    assert db.query(InsiderActivity).filter_by(company_id="NSE:INFY").filter(
        InsiderActivity.transaction_date.in_(["2026-09-01", "2026-09-02"])).count() == 2


def test_a_failing_step_does_not_take_the_others_down(monkeypatch, db):
    calls = []

    def boom(db_, company_id, symbol, exchange):
        calls.append("insider")
        db_.add(InsiderActivity(id="dup", company_id=company_id, transaction_date="2026-01-01",
                                insider_name="X", shares=1.0, source="YAHOO_FINANCE", retrieved_at=datetime.now()))
        db_.add(InsiderActivity(id="dup2", company_id=company_id, transaction_date="2026-01-01",
                                insider_name="X", shares=1.0, source="YAHOO_FINANCE", retrieved_at=datetime.now()))
        db_.flush()   # unique-constraint clash, as Yahoo's repeated row caused

    def consensus(db_, company_id, symbol, exchange):
        calls.append("consensus")
        db_.query(AnalystConsensus).filter_by(company_id=company_id).count()   # the session must still work
        return {"ok": True}

    def later(db_, company_id, symbol, exchange, **kw):
        calls.append("later")
        db_.query(InsiderActivity).count()
        return 1

    monkeypatch.setattr(yx, "ingest_analyst_consensus_yahoo", consensus)
    monkeypatch.setattr(yx, "ingest_forward_estimates", later)
    monkeypatch.setattr(yx, "ingest_insider_activity", boom)
    for name in ("ingest_corporate_actions", "ingest_company_news", "ingest_earnings_calendar", "ingest_governance_risk"):
        monkeypatch.setattr(yx, name, later)
    results = yx.ingest_all(db, "NSE:INFY", "INFY")
    assert results["insider_activity"] is None
    assert results["analyst_consensus"] == {"ok": True}
    assert results["corporate_actions"] == 1 and results["governance_risk"] == 1
    assert calls == ["consensus", "later", "insider", "later", "later", "later", "later"]
    assert db.query(InsiderActivity).filter_by(id="dup").first() is None   # the failed step left nothing behind


def test_yahoos_word_none_is_no_rating():
    assert yx.rating_word("strong_buy") == "STRONG_BUY"
    for raw in ("none", "None", "", None):
        assert yx.rating_word(raw) is None
