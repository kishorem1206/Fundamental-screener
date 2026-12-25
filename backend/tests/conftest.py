"""Shared pytest fixtures for backend/tests.

This is the first pytest suite in this codebase (pytest has been a
configured-but-unused dev dependency until now). There is no separate test
database — `db` opens a connection against the real dev database, starts a
transaction, and rolls it back at teardown (the standard SQLAlchemy
"join an external transaction" pattern), so tests can freely call
`insert_metric_value`/etc. without leaving any residue, and can also read
real ingested data (P&L history for known companies) for realistic fixtures.
"""
from __future__ import annotations

import pytest
from sqlalchemy.orm import Session, sessionmaker
from starlette.testclient import TestClient

from app.config import config
from app.infrastructure.database.client import get_engine

# Every API test runs as the API-token admin, so the sign-in middleware stays on
# in tests instead of being bypassed. tests/platform/test_auth.py removes the header to test signing in.
config.api_token = config.api_token or "test-api-token"
_client_init = TestClient.__init__


def _signed_in(self, *args, **kwargs):
    _client_init(self, *args, **kwargs)
    self.headers.setdefault("Authorization", f"Bearer {config.api_token}")


TestClient.__init__ = _signed_in

# Tests are written against the groq-mode paths unless they switch to Claude themselves (monkeypatch). Production's
# backend/.env says LLM_PRIMARY=claude since 2026-12-06; without this the suite would follow it (and a test that
# reached a real client could bill the API).
config.llm_primary = "groq"

# Screener pages are kept for a quarter of an hour between the steps of one analysis (app/ingestion/screener_pages.py). In
# tests a page faked by one test must not be served to the next.
from app.ingestion import screener_pages  # noqa: E402

screener_pages.KEEP_SECONDS = 0


# The record of background jobs (app/jobs/ledger.py) is the user's own; tests write to one of their own.
@pytest.fixture(autouse=True)
def _own_jobs_record(tmp_path, monkeypatch):
    from app.jobs import ledger

    monkeypatch.setattr(ledger, "PATH", tmp_path / "jobs.sqlite")


@pytest.fixture()
def db() -> Session:
    engine = get_engine()
    connection = engine.connect()
    transaction = connection.begin()
    session_factory = sessionmaker(bind=connection, autocommit=False, autoflush=False)
    session = session_factory()
    try:
        yield session
    finally:
        session.close()
        transaction.rollback()
        connection.close()


def page_with(extracted: dict | None, text: str = "") -> str:
    """A fake page that actually contains the numbers a fake extraction returns: extracted numbers are
    only stored when they are printed in the source text (app/fundamental/validation/grounding.py)."""
    numbers = [str(v) for v in (extracted or {}).values() if isinstance(v, (int, float)) and not isinstance(v, bool)]
    return " ".join([text, *numbers]).strip()
