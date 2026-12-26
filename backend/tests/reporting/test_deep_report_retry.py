"""The deep report's part of the research data: tried twice, and a failure is said to be one (26 Dec 2026: three PDFs said
"No deep report has been built" of reports on file)."""
from types import SimpleNamespace

import pytest

from app.reporting import research_context as rc

STOCK = SimpleNamespace(id=1, symbol="ABC", sector="X")


@pytest.fixture
def db(monkeypatch):
    monkeypatch.setattr(rc.time, "sleep", lambda _s: None)
    return SimpleNamespace(rollback=lambda: None)


def test_second_try_gives_the_report(db, monkeypatch):
    monkeypatch.setattr(rc, "_valuation_and_segments", lambda *_a: {"deep_report": True})
    assert rc._deep_again(db, STOCK, False) == {"deep_report": True}


def test_two_failures_are_not_called_no_report(db, monkeypatch):
    def fails(*_a):
        raise RuntimeError("busy")

    monkeypatch.setattr(rc, "_valuation_and_segments", fails)
    assert rc._deep_again(db, STOCK, False) == {"deep_report": False, "deep_report_status": "failed"}
