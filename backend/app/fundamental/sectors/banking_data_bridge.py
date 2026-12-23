"""Bridges the DB-backed banking metric ledger (app/infrastructure/database/
metric_store.py) into the sector-framework `financial_data` dict, without
touching the SectorFramework base-class contract shared by all 34 sectors.
Only BankingSector reads the key this writes.
"""
from sqlalchemy.orm import Session

from app.fundamental.sectors.plausibility import problem
from app.infrastructure.database import metric_store

BRIDGE_KEY = "_banking_authoritative_metrics"

_METRIC_KEYS = [
    "capital_adequacy_ratio", "gross_npa", "net_npa", "provision_coverage_ratio",
    "casa_ratio", "credit_cost", "cost_to_income_ratio", "slippage_ratio", "nim", "roa",
]

# LOW-confidence rows (single-quarter DERIVED/ESTIMATED approximations from OCR'd
# figures) stay visible via the provenance history endpoint but are excluded from
# the deterministic score — banking.md's missing-data policy says N/A never
# becomes 0, and an unreliable estimate shouldn't silently outrank a real N/A.
_SCORABLE_CONFIDENCE = {"HIGH", "MEDIUM"}


def quarterly_owners_profit(db: Session, company_id: str, basis: str) -> list[tuple[str, float]]:
    """[(quarter end, net profit INR cr)] oldest first, on one basis, after the outside shareholders' part where Screener's
    breakdown gives it. The basis must be the one the equity is taken from (`screener_statements.load`): standalone profit
    over consolidated equity made Kotak's run-rate ROE 8.6% where either basis alone gives about 11.6% (23 Dec 2026)."""
    out: dict[str, float] = {}
    for key in ("qtr_net_profit", "qtr_sched_profit_for_eps"):
        seen: set[str] = set()
        for r in metric_store.get_metric_history(db, company_id, key, statement_type=basis):   # newest read first
            if r.value is not None and len(r.period) == 10 and r.period not in seen:
                seen.add(r.period)
                out[r.period] = float(r.value)
    return sorted(out.items())


def build_banking_bridge(db: Session, company_id: str) -> dict[str, float]:
    from app.fundamental.calculations import screener_statements

    values = {}
    # Profit and equity of one basis, for the run-rate ROE the ROE-simulator method is built on.
    stmts = screener_statements.load(db, company_id)
    if stmts:
        quarters = quarterly_owners_profit(db, company_id, stmts["basis"])
        equity = screener_statements.net_worth(stmts["rows"].get(stmts["balance_date"]) or {})
        if quarters and equity and equity > 0:
            values["bank_latest_qtr_pat_cr"], values["bank_equity_cr"] = quarters[-1][1], equity
    for metric_key in _METRIC_KEYS:
        row = metric_store.get_latest_period_value(db, company_id, metric_key)
        if row is not None and row.confidence in _SCORABLE_CONFIDENCE and problem(db, metric_key, row) is None:
            values[metric_key] = float(row.value)
    return values


def inject_banking_bridge(financial_data: dict, db: Session, company_id: str) -> dict:
    financial_data[BRIDGE_KEY] = build_banking_bridge(db, company_id)
    return financial_data
