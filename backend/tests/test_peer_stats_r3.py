"""R3: industry quartiles and rank (app/fundamental/framework/peer_stats.py). Checked against NumPy and hand-worked
cases: the quartile method, percentile direction, consolidated-first basis, same-period ratios, staleness, loss-makers'
P/E, and the lender test."""
from datetime import date
from types import SimpleNamespace

import numpy as np

from app.fundamental.framework import peer_stats as ps

TODAY = date(2026, 12, 7)


def test_quartiles_match_numpy_linear():
    vals = [13.3, 19.7, 29.6, 63.0, 5.0, 8.4, 44.1, 17.2, 22.9, 11.0]
    p25, p50, p75 = ps.quartiles(vals)
    want = np.percentile(vals, [25, 50, 75])            # numpy's default is linear interpolation (= "inclusive")
    assert np.allclose([p25, p50, p75], want)
    assert ps.quartiles([1.0]) is None


def test_percentile_direction():
    vals = [1.0, 2.0, 3.0, 4.0]
    assert ps.percentile(4.0, vals, True) == 100 and ps.percentile(1.0, vals, True) == 25
    assert ps.percentile(1.0, vals, False) == 100        # lower ranks higher (debt / equity, debtor days, P/E)
    assert ps.percentile(None, vals, True) is None


def test_consolidated_first_per_company():
    rows = [("A", "sr_roe_percent", "2026-11-15", "STANDALONE", 20.0), ("A", "sr_roe_percent", "2026-11-15", "CONSOLIDATED", 18.0),
            ("B", "sr_roe_percent", "2026-11-15", "STANDALONE", 12.0)]
    ch = ps._choose(rows)
    assert ps.ratios_for(ch["A"], TODAY)["roe"] == 18.0 and ps.ratios_for(ch["B"], TODAY)["roe"] == 12.0


def test_same_period_ratios_staleness_and_loss_makers():
    s = {
        "cf_free_cash_flow": [("2026-03-31", 90.0), ("2025-03-31", 50.0)],
        "pnl_net_profit": [("TTM", 120.0), ("2025-03-31", 100.0)],        # no FY26 profit: FCF/PAT uses FY25 (50 / 100)
        "borrowings": [("2026-09-30", 10.0)], "equity_capital": [("2026-09-30", 2.0)], "reserves": [("2026-09-30", 98.0)],
        "sr_pe_ratio": [("2026-11-15", -12.0)],
        "sr_roce_percent": [("2023-11-15", 30.0)],                        # older than two years: left out
        "pnl_opm": [("TTM", 27.0), ("2026-03-31", 26.0)],                 # TTM first
    }
    r = ps.ratios_for(s, TODAY)
    assert r["fcf_to_pat"] == 0.5
    assert r["debt_to_equity"] == 0.1
    assert r["pe"] is None and r["roce"] is None and r["opm"] == 27.0


def test_fcf_to_pat_only_for_profit_making():
    s = {"cf_free_cash_flow": [("2026-03-31", 10.0)], "pnl_net_profit": [("2026-03-31", -5.0)]}
    assert ps.ratios_for(s, TODAY)["fcf_to_pat"] is None


def test_lender_by_industry_name_when_no_analysis(monkeypatch):
    import app.reporting.research_more as more
    monkeypatch.setattr(more, "_framework_sector", lambda db, sid: None)
    bank = SimpleNamespace(id="NSE:X", basic_industry="Private Sector Bank", industry="Banks")
    soft = SimpleNamespace(id="NSE:Y", basic_industry="Computers - Software & Consulting", industry="IT - Software")
    assert ps.is_lender(None, bank) and not ps.is_lender(None, soft)
    monkeypatch.setattr(more, "_framework_sector", lambda db, sid: "Information Technology")
    assert not ps.is_lender(None, bank)                   # a completed analysis's framework sector decides


def test_one_value_per_period_the_latest_retrieved():
    rows = [("A", "pnl_opm", "TTM", "CONSOLIDATED", 26.0, "2026-10-31"), ("A", "pnl_opm", "TTM", "CONSOLIDATED", 27.0, "2026-11-15"),
            ("A", "pnl_opm", "TTM", "CONSOLIDATED", 25.0, "2026-10-05")]
    for order in (rows, rows[::-1]):
        assert ps.ratios_for(ps._choose(order)["A"], TODAY)["opm"] == 27.0
