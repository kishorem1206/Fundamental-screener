"""app/fundamental/validation/ (plan Phase 2): every band boundary on synthetic figures, the price checks, the gate's
mapping of the older checks, and Screener's real Maruti FY2026 lines read from the database (read-only)."""
from __future__ import annotations

from datetime import date, timedelta

import pytest

from app.fundamental.validation import gate
from app.fundamental.validation.checks import common, prices, statements
from app.fundamental.validation.result import PASS, REJECT, REQUIRES_RETRIEVAL, WARNING, CheckResult

C = "NSE:TEST"
# Screener, Maruti consolidated FY2026 (crore)
MARUTI = {"equity_capital": 157, "reserves": 106999, "borrowings": 102, "other_liabilities": 41622, "total_assets": 148880,
          "fixed_assets": 34523, "capital_work_in_progress": 9838, "investments": 76838, "other_assets": 27680,
          "cf_operating_cash_flow": 19100, "cf_investing_cash_flow": -14734, "cf_financing_cash_flow": -4484, "cf_net_cash_flow": -118,
          "pnl_sales": 183316, "pnl_expenses": 161786, "pnl_operating_profit": 21530}


def _lines(values: dict, unit: str = "cr") -> dict:
    return {k: (float(v), unit) for k, v in values.items()}


def _groups(values: dict, period: str = "2026-03-31", stype: str = "CONSOLIDATED", unit: str = "cr") -> dict:
    return {(stype, period): _lines(values, unit)}


def _one(results, check):
    found = [r for r in results if r.check == check]
    assert len(found) == 1, found
    return found[0]


# ── units, rounding, bands ─────────────────────────────────────────────────────────────────────
def test_units_convert_to_crore_and_non_amounts_do_not():
    assert common.to_crore(5, "cr") == 5 and common.to_crore(50, "mn") == 5 and common.to_crore(500, "lakh") == 5
    assert common.to_crore(5e7, "INR") == pytest.approx(5) and common.to_crore(5, "%") is None and common.to_crore(5, "weird") is None


def test_rounding_allowance_is_half_a_crore_per_figure_at_least_one():
    assert common.rounding_allowance(1) == 1.0 and common.rounding_allowance(3) == 1.5 and common.rounding_allowance(5) == 2.5


def test_band_edges():
    assert common.classify(5.0, 1000, 1.0, 0.005, 0.05)[0] == PASS          # exactly 0.5 %
    assert common.classify(5.01, 1000, 1.0, 0.005, 0.05)[0] == WARNING
    assert common.classify(50.0, 1000, 1.0, 0.005, 0.05)[0] == WARNING      # exactly 5 %
    assert common.classify(50.1, 1000, 1.0, 0.005, 0.05)[0] == REJECT
    assert common.classify(1.4, 100, 1.5, 0.005, 0.05)[0] == PASS           # rounding beats 0.5 % of a small total
    assert common.classify(900, 1000, 1.0, 0.02, None)[0] == WARNING        # quarters: never REJECT
    assert common.classify(0.5, 0, 1.0, 0.005, 0.05)[0] == PASS and common.classify(3, 0, 1.0, 0.005, 0.05)[0] == WARNING


# ── statements ─────────────────────────────────────────────────────────────────────────────────
def test_maruti_balances_on_both_sides_and_its_cash_flow_and_pnl_add_up():
    g = _groups(MARUTI)
    bs = statements.balance_sheet(C, g)
    assert _one(bs, "bs_identity").status == PASS and _one(bs, "bs_identity").difference == 0
    assert _one(bs, "bs_assets_total").status == PASS and _one(bs, "bs_assets_total").difference == 1   # Screener rounding
    assert statements.cash_flow(C, g)[0].status == PASS and statements.pnl(C, g)[0].status == PASS


def test_a_balance_sheet_off_by_one_percent_warns_and_by_six_rejects():
    assert _one(statements.balance_sheet(C, _groups({**MARUTI, "reserves": 106999 - 1489})), "bs_identity").status == WARNING
    assert _one(statements.balance_sheet(C, _groups({**MARUTI, "reserves": 106999 - 8933})), "bs_identity").status == REJECT


def test_a_missing_line_is_not_checkable_never_a_reject():
    r = _one(statements.balance_sheet(C, _groups({k: v for k, v in MARUTI.items() if k != "reserves"})), "bs_identity")
    assert r.status == WARNING and r.reason == "not_checkable" and r.details["missing"] == ["reserves"]


def test_a_unit_that_is_not_an_amount_rejects_before_any_arithmetic():
    g = _groups(MARUTI)
    g[("CONSOLIDATED", "2026-03-31")]["reserves"] = (106999.0, "%")
    r = _one(statements.balance_sheet(C, g), "bs_identity")
    assert r.status == REJECT and r.reason == "unit_mismatch" and r.difference is None


def test_units_are_converted_before_adding():
    g = _groups(MARUTI)
    g[("CONSOLIDATED", "2026-03-31")]["reserves"] = (1069990.0, "mn")
    assert _one(statements.balance_sheet(C, g), "bs_identity").status == PASS


def test_a_bank_balances_with_deposits():
    bank = {"equity_capital": 1536, "reserves": 500000, "deposits": 2700000, "borrowing": 550000, "other_liabilities": 148464,
            "total_assets": 3900000, "fixed_assets": 15000, "capital_work_in_progress": 0, "investments": 1100000, "other_assets": 2785000}
    assert _one(statements.balance_sheet(C, _groups(bank)), "bs_identity_bank").status == PASS


def test_statement_types_and_periods_are_checked_apart():
    g = {**_groups(MARUTI), **_groups({**MARUTI, "reserves": 1}, stype="STANDALONE")}
    by = {r.statement_type: r.status for r in statements.balance_sheet(C, g) if r.check == "bs_identity"}
    assert by == {"CONSOLIDATED": PASS, "STANDALONE": REJECT}


def test_a_lender_pnl_in_financing_format_passes():
    lender = {"pnl_sales": 1000, "pnl_interest": 600, "pnl_expenses": 150, "pnl_operating_profit": 250}
    r = statements.pnl(C, _groups(lender))[0]
    assert r.status == PASS and r.details["form"] == "financing"


def test_cash_flow_denominator_is_the_largest_line():
    r = statements.cash_flow(C, _groups({**MARUTI, "cf_net_cash_flow": -118 + 300}))[0]
    assert r.denominator == 19100 and r.status == WARNING


def test_quarter_ends_step_back_three_months():
    assert statements._quarter_ends("2026-03-31") == ["2026-03-31", "2025-12-31", "2025-09-30", "2025-06-30"]
    assert statements._quarter_ends("2025-12-31") == ["2025-12-31", "2025-09-30", "2025-06-30", "2025-03-31"]


def _with_quarters(year_sales: float, quarters: list[float]) -> dict:
    g = _groups({"pnl_sales": year_sales})
    for end, q in zip(statements._quarter_ends("2026-03-31"), quarters):
        g.setdefault(("CONSOLIDATED", end), {})["qtr_sales"] = (float(q), "cr")
    return g


def test_four_quarters_add_up_to_the_year_and_a_gap_only_warns():
    assert _one(statements.quarters_vs_year(C, _with_quarters(400, [100, 100, 100, 100])), "quarters_vs_year:sales").status == PASS
    far = _one(statements.quarters_vs_year(C, _with_quarters(400, [100, 100, 100, 300])), "quarters_vs_year:sales")
    assert far.status == WARNING and far.ratio == 0.5


def test_three_quarters_on_file_are_not_compared():
    g = _with_quarters(400, [100, 100, 100, 100])
    del g[("CONSOLIDATED", "2025-06-30")]
    assert statements.quarters_vs_year(C, g) == []


# ── prices ─────────────────────────────────────────────────────────────────────────────────────
def _bars(n=5, last=None):
    last = last or date.today()
    return [(last - timedelta(days=i), 100.0, 105.0, 95.0, 102.0, 1000.0) for i in range(n)]


def test_clean_fresh_bars_pass():
    out = prices.check_bars(C, _bars())
    assert [r.status for r in out] == [PASS, PASS]


def test_bad_bars_reject_and_say_which():
    bars = _bars()
    bars[1] = (bars[1][0], 100.0, 99.0, 95.0, 102.0, 1000.0)          # close above high
    bars[2] = (bars[2][0], 100.0, 105.0, 95.0, 102.0, -5.0)           # negative volume
    bars[3] = (bars[3][0], 0.0, 105.0, 0.0, 102.0, 1000.0)            # zero price
    r = prices.check_bars(C, bars)[0]
    assert r.status == REJECT and r.details["bad_count"] == 3


def test_duplicate_dates_reject():
    bars = _bars()
    assert prices.check_bars(C, bars + [bars[0]])[0].status == REJECT


def test_stale_or_missing_prices_need_retrieval():
    assert prices.check_bars(C, _bars(last=date.today() - timedelta(days=10)))[1].status == REQUIRES_RETRIEVAL
    assert prices.check_bars(C, [])[0].status == REQUIRES_RETRIEVAL


# ── gate ───────────────────────────────────────────────────────────────────────────────────────
def test_older_checks_are_recorded_with_matching_statuses():
    m = gate.from_metric_validations(C, {"roe": {"status": "VALID", "value": 20}, "roce": {"status": "WARNING", "value": 400},
                                          "pe": {"status": "NOT_APPLICABLE", "value": None}})
    assert [(r.check, r.status) for r in m] == [("metric_range:roe", PASS), ("metric_range:roce", WARNING)]
    rc = gate.from_report_check(C, {"checks": [{"figure": "ROE", "status": "OK"}, {"figure": "PAT", "status": "MISMATCH", "values": {}},
                                               {"figure": "X", "status": "SKIPPED"}]})
    assert [r.status for r in rc] == [PASS, REJECT, WARNING]


def test_the_gate_is_off_by_default_never_raises_and_records_when_asked(monkeypatch):
    from app.config import Settings

    assert Settings.model_fields["validation_mode"].default == "off"      # until migration 0076 is approved for production
    monkeypatch.setattr(gate.config, "validation_mode", "off")
    assert gate.run(C) == {"mode": "off"}
    monkeypatch.setattr(gate.config, "validation_mode", "record")
    monkeypatch.setattr(gate, "get_db", lambda: (_ for _ in ()).throw(RuntimeError("db down")))
    assert gate.run(C)["error"] == "db down"


def test_one_failing_check_does_not_stop_the_others(monkeypatch):
    class Db:
        def rollback(self):
            pass
    monkeypatch.setattr(gate.registry, "CHECKS", (("boom", lambda db, c: 1 / 0), ("ok", lambda db, c: [CheckResult("x", PASS, c)])))
    assert [r.check for r in gate.check_company(Db(), C)] == ["x"]


def test_an_unknown_status_is_refused():
    with pytest.raises(ValueError):
        CheckResult("x", "MAYBE", C)


# ── real ledger rows (read only) ───────────────────────────────────────────────────────────────
def test_real_screener_lines_for_maruti_fy2026_pass():
    from sqlalchemy import text

    from app.infrastructure.database.client import get_db
    try:
        db = get_db()
        db.execute(text("select 1"))
    except Exception:  # noqa: BLE001
        pytest.skip("database not reachable")
    try:
        groups = common.load_statements(db, "NSE:MARUTI", statements.KEYS)
        if ("CONSOLIDATED", "2026-03-31") not in groups:
            pytest.skip("no Maruti FY2026 lines in this database")
        year = {k: v for k, v in groups.items() if k == ("CONSOLIDATED", "2026-03-31")}
        out = statements.balance_sheet("NSE:MARUTI", year) + statements.cash_flow("NSE:MARUTI", year) + statements.pnl("NSE:MARUTI", year)
        assert {r.check: r.status for r in out} == {"bs_identity": PASS, "bs_assets_total": PASS, "cash_flow": PASS, "pnl": PASS}
    finally:
        db.rollback()
        db.close()
