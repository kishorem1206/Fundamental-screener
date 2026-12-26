"""One basis for a peer multiple: the last four quarters, never a full year's earnings beside them; the cash ratio named by its own denominator
(user, 26 Dec 2026: Garden Reach 33.0x and Bharat Dynamics 97.7x were on FY26 earnings beside trailing peers)."""
from __future__ import annotations

from types import SimpleNamespace as N

import pytest

from app.fundamental.bie import valuation as v
from app.fundamental.calculations import screener_statements


def _with(monkeypatch, pe=None, as_of=None, ttm=None):
    monkeypatch.setattr(v.screener_pe, "for_stock", lambda *_: {"pe": pe, "as_of": as_of})
    monkeypatch.setattr(screener_statements, "load", lambda *_: {"ttm": {"net_profit": ttm}, "years": ["2026-03-31"], "rows": {"2026-03-31": {"net_profit": 500.0}}})


def test_screeners_printed_pe_comes_first(monkeypatch):
    _with(monkeypatch, pe=30.16, as_of="2026-12-24", ttm=700.0)
    got = v.peer_pe_on_four_quarters(None, "X", 25000e7, N(value_num=31.0))
    assert (got["pe"], got["source"], got["period"]) == (30.16, "Screener", "last four quarters")


def test_nses_printed_pe_is_second_and_says_so(monkeypatch):
    _with(monkeypatch, ttm=700.0)
    got = v.peer_pe_on_four_quarters(None, "X", 25000e7, N(value_num=31.0))
    assert (got["pe"], got["source"]) == (31.0, "NSE")


def test_a_worked_out_multiple_names_its_formula(monkeypatch):
    _with(monkeypatch, ttm=700.0)
    got = v.peer_pe_on_four_quarters(None, "X", 21000e7)
    assert got["pe"] == pytest.approx(30.0) and "worked out" in got["source"] and "Screener" not in got["source"]


@pytest.mark.parametrize("cap, ttm, why", [(21000e7, None, "a full year's is not comparable"), (21000e7, -5.0, "loss over the last four quarters"), (None, 700.0, "no market value on file")])
def test_without_four_quarters_the_peer_is_left_out_with_the_reason(monkeypatch, cap, ttm, why):
    """A year's profit of ₹500 Cr is on file and must not be used."""
    _with(monkeypatch, ttm=ttm)
    got = v.peer_pe_on_four_quarters(None, "X", cap)
    assert got["pe"] is None and why in got["reason"]


def test_a_saved_reports_peer_multiple_is_put_on_one_basis():
    from app.reporting.revise import _peer_multiple
    peers = [{"symbol": "BEL", "pe_ratio": 46.83, "pe_source": "SCREENER"}, {"symbol": "GRSE", "pe_ratio": 30.16, "pe_source": "SCREENER"}, {"symbol": "BDL", "pe_ratio": 84.05, "pe_source": "SCREENER"}, {"symbol": "LOSS", "pe_ratio": None, "pat_margin": -4.0}]
    deep = {"price": 1000.0, "weights": {"relative": 0.25}, "base": {"relative": 39.9 * 28.65, "average": 500.0}, "range": {"Bear": 400.0, "Base": 500.0, "Bull": 600.0},
            "peer_multiple": {"multiple": 39.9, "used": [{"symbol": "BEL", "name": "BEL", "pe": 46.8}, {"symbol": "GRSE", "name": "GRSE", "pe": 33.0}], "left_out": [{"symbol": "BDL", "name": "BDL", "why": "x"}, {"symbol": "LOSS", "name": "LOSS", "why": "x"}]}}
    log = []
    _peer_multiple(N(execute=lambda *a, **k: []), {"stock_id": "NSE:X", "peers": {"peers": peers}}, deep, log)
    pm = deep["peer_multiple"]
    assert pm["multiple"] == pytest.approx((46.83 + 30.16) / 2) and pm["period"] == "last four quarters"
    assert {p["symbol"]: p["why"] for p in pm["left_out"]} == {"BDL": "84.0×, above the 60× limit", "LOSS": "loss over the last four quarters"} or "84.1×" in pm["left_out"][0]["why"]
    assert deep["base"]["relative"] == pytest.approx(pm["multiple"] * 28.65) and deep["base"]["average"] == pytest.approx(500 + (pm["multiple"] - 39.9) * 28.65 * 0.25)
    assert deep["range"]["Bear"] is None and log                                    # no forecast on file to redo the other cases with: left empty, not guessed


def test_the_cash_ratio_is_named_by_its_own_denominator():
    from app.fundamental.metrics import registry
    from app.fundamental.pipeline import ai_context
    import inspect
    text = inspect.getsource(registry) + inspect.getsource(ai_context.cash_flow_block)
    assert "profit before working-capital changes" in text and "cfo_to_operating_profit" not in inspect.getsource(ai_context.cash_flow_block)
