"""R4: the reverse DCF reproduces the deep report's DCF from what it stored, and solves the growth a price implies;
the normalized-profit bridge against hand-worked values."""
from app.fundamental.calculations import normalized_profit as npf
from app.fundamental.calculations.reverse_dcf import reverse_dcf

W, GT, ROC, SHARES, MIN, ADDED = 0.10, 0.04, 0.20, 100.0, 0.02, 500.0


def _report(g_model: float, f1: float = 100.0, n1: float = 120.0):
    """A synthetic Base scenario built the way the deep report builds its DCF: whole-year discounting, terminal on
    NOPAT₅ × (1 + g_T)(1 − g_T/ROC) ÷ (W − g_T), equity = EV × (1 − minority) + added."""
    rows = [{"fcff": f1 * (1 + g_model) ** k, "nopat": n1 * (1 + g_model) ** k} for k in range(5)]
    pv = [r["fcff"] / (1 + W) ** (k + 1) for k, r in enumerate(rows)]
    tv = rows[-1]["nopat"] * (1 + GT) * (1 - GT / ROC) / (W - GT) / (1 + W) ** 5
    ev = sum(pv) + tv
    base = {"rows": rows, "dcf_pv": pv, "dcf_ev": ev, "dcf": (ev * (1 - MIN) + ADDED) / SHARES}
    val = {"cost_of_capital": {"wacc": W, "terminal_growth": GT}, "roc": ROC, "shares": SHARES, "equity_bridge": {"minority": MIN, "added": ADDED}}
    return base, val


def test_reconstruction_equals_the_reports_dcf():
    base, val = _report(0.08)
    out = reverse_dcf(base, val, price=base["dcf"])
    assert abs(out["check_per_share"] - base["dcf"]) < 1e-9
    assert abs(out["model_growth"] - 0.08) < 1e-12
    assert abs(out["implied_growth"] - 0.08) < 1e-9          # a geometric path: the price at the DCF gives back its growth


def test_round_trip_any_price():
    base, val = _report(0.05)
    for g in (-0.10, 0.0, 0.12, 0.30):
        priced, _ = _report(g)                                # the same company priced as if it grew at g
        out = reverse_dcf(base, val, price=priced["dcf"])
        assert abs(out["implied_growth"] - g) < 1e-8, (g, out["implied_growth"])


def test_out_of_range_prices_say_so():
    base, val = _report(0.05)
    assert reverse_dcf(base, val, price=0.01)["implied_growth"] is None
    assert "needs more than" in reverse_dcf(base, val, price=1e9)["note"]


def test_no_dcf_rows_no_answer():
    base, val = _report(0.05)
    assert reverse_dcf({**base, "rows": []}, val, 100) is None
    assert reverse_dcf(base, {**val, "cost_of_capital": {}}, 100) is None


def test_bridge_hand_worked():
    s = {"pnl_other_income": [("TTM", 900.0), ("2026-03-31", 400.0), ("2025-03-31", 300.0), ("2024-03-31", 350.0), ("2023-03-31", 200.0), ("2022-03-31", 250.0), ("2021-03-31", 9000.0)],
         "pnl_net_profit": [("TTM", 5000.0)], "pnl_tax_pct": [("2026-03-31", 25.0)], "sr_pe_ratio": [("2026-11-15", 20.0)], "sr_market_cap": [("2026-11-15", 100000.0)]}
    b = npf.bridge(s)
    # median of the last five fiscal years (400, 300, 350, 200, 250) = 300; threshold 450; 900 − 450 = 450 above it
    assert b["other_income_median_5y"] == 300 and b["threshold"] == 450 and b["one_off"] == 450
    assert b["one_off_after_tax"] == 337.5 and b["normalized_profit"] == 4662.5
    assert abs(b["normalized_pe"] - 20 * 5000 / 4662.5) < 1e-9 and b["tax_rate_pct"] == 25.0


def test_bridge_nothing_taken_out_keeps_the_reported_pe():
    s = {"pnl_other_income": [("TTM", 300.0), ("2026-03-31", 400.0), ("2025-03-31", 300.0), ("2024-03-31", 350.0)],
         "pnl_net_profit": [("TTM", 5000.0)], "pnl_tax_pct": [("TTM", 24.0)], "sr_pe_ratio": [("x", 18.3)]}
    b = npf.bridge(s)
    assert b["one_off"] == 0 and b["normalized_profit"] == 5000 and b["normalized_pe"] == 18.3


def test_bridge_needs_three_years():
    assert npf.bridge({"pnl_other_income": [("TTM", 1.0), ("2026-03-31", 1.0)], "pnl_net_profit": [("TTM", 5.0)]}) is None
