"""Every module reads a company's statement figures through app/fundamental/consolidated.py (user's rule: consolidated unless
standalone is explicitly asked for). A module that reads the figures table or names STANDALONE without it fails here, unless it is
listed below with the reason it may. Adding a line is a decision to show to the user, not a way to pass."""
from __future__ import annotations

import ast
import re
from pathlib import Path

APP = Path(__file__).resolve().parents[2] / "app"
READERS = {"MetricDataPoint", "get_metric_history", "get_authoritative_value", "get_latest_period_value", "get_both_statement_types"}

GIVEN = "reads the side its caller passes"
STORES = "stores each figure under the side it was published for"
TOGGLE = "the person's own Consolidated / Standalone switch"
BOTH = "looks at both sides on purpose, and shows neither as the company's figure"
HEADLINE = "Screener's headline strip, read from the consolidated page"
KPI = "a business measure (units, NPA, order book) and not a statement line: consolidated first"

ALLOWED = {
    "agents/technical/fundamental_agent.py": HEADLINE,
    "fundamental/bie/audit.py": BOTH,
    "fundamental/bie/facts.py": GIVEN,
    "fundamental/bie/results_extract.py": STORES,
    "fundamental/calculations/balance_sheet_intelligence/persistence.py": STORES,
    "fundamental/calculations/balance_sheet_intelligence/snapshot.py": GIVEN,
    "fundamental/calculations/cash_flow_intelligence/persistence.py": STORES,
    "fundamental/calculations/cash_flow_intelligence/snapshot.py": GIVEN,
    "fundamental/calculations/pl_intelligence/cascade.py": GIVEN,
    "fundamental/calculations/pl_intelligence/peer_engine.py": "margins on the side given; growth in payments volume is stored under STANDALONE, being one figure for the company",
    "fundamental/calculations/pl_intelligence/persistence.py": STORES,
    "fundamental/calculations/pl_intelligence/standalone_consolidated.py": "the section that compares the two sides",
    "fundamental/calculations/quarterly_intelligence/series.py": GIVEN,
    "fundamental/calculations/screener_metrics_override.py": "Screener's headline strip and printed growth rates, consolidated only; the rest on the side of screener_statements",
    "fundamental/calculations/screener_pe.py": HEADLINE,
    "fundamental/explain.py": TOGGLE,
    "fundamental/pipeline/company_scores.py": "the date of the newest quarter, not a figure",
    "fundamental/pipeline/orchestrator.py": "asks only whether a breakdown is stored",
    "fundamental/quick_analysis/screener_annual.py": "the time of the last read, not a figure",
    "fundamental/ratios/calculator.py": "loads both sides, ratios/context.py chooses; a lender's or insurer's regulatory ratios are filed standalone",
    "fundamental/results/broadcasts.py": STORES,
    "fundamental/results/calendar.py": "the date of the newest quarter, not a figure",
    "fundamental/screening/engine.py": "consolidated first (metric_store.get_latest_period_value)",
    "fundamental/sectors/banking_data_bridge.py": KPI,
    "fundamental/sectors/ledger_bridge.py": KPI,
    "fundamental/sectors/plausibility.py": "compares a figure with others of its own side",
    "fundamental/validation/checks/common.py": BOTH,
    "infrastructure/database/metric_store.py": "the store itself",
    "infrastructure/database/models.py": "the table itself",
    "ingestion/annual_report_ingestion.py": STORES,
    "ingestion/annual_report_locator.py": "finds each statement in an annual report",
    "ingestion/banking_ingestion.py": STORES,
    "ingestion/nse_filings.py": STORES,
    "ingestion/nse_toll_disclosure_client.py": STORES,
    "ingestion/pnl_history_client.py": STORES,
    "ingestion/quarterly_operating_metrics_ingestion.py": STORES,
    "ingestion/quarterly_results_client.py": STORES,
    "ingestion/screener_client.py": STORES,
    "ingestion/tradingview_segments_client.py": "the date of the last fiscal year, not a figure",
    "insights/registry_fa.py": "the words shown for a company without group accounts",
    "insights/rules/fundamental.py": "says that a company files no group accounts",
    "insights/rules/industry.py": "a lender's or insurer's regulatory ratios are filed standalone",
    "mcp/server.py": "bank ratios, consolidated first; statement figures through consolidated.read",
    "prices/basis.py": "Screener's share price",
    "reporting/html_export_service.py": TOGGLE,
    "reporting/source_ledger.py": "counts rows per source",
    "routes/analysis/balance_sheet_intelligence.py": TOGGLE,
    "routes/analysis/bank_roe.py": KPI,
    "routes/analysis/banking_data.py": "lists every stored row with its side",
    "routes/analysis/cash_flow_intelligence.py": TOGGLE,
    "routes/analysis/pl_intelligence.py": TOGGLE,
    "routes/analysis/quarterly_intelligence.py": TOGGLE,
    "sources/registry.py": "describes the sources",
    "technical/chart/research.py": "consolidated first",
}


def _touches(source: str) -> bool:
    """Whether the code (docstrings and comments aside) reads the figures table or names the standalone side."""
    tree = ast.parse(source)
    docs = {id(n.body[0].value) for n in ast.walk(tree) if isinstance(n, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef))
            and n.body and isinstance(n.body[0], ast.Expr)}
    texts = [n.value for n in ast.walk(tree) if isinstance(n, ast.Constant) and isinstance(n.value, str) and id(n) not in docs]
    names = {n.attr if isinstance(n, ast.Attribute) else n.id for n in ast.walk(tree) if isinstance(n, (ast.Attribute, ast.Name))}
    return bool(names & READERS) or any("fa_metric_data_points" in t or re.search(r"\bSTANDALONE\b", t) for t in texts)


def _uses_the_reader(source: str) -> bool:
    return "from app.fundamental.consolidated import" in source


def _modules() -> dict[str, str]:
    return {str(p.relative_to(APP)): p.read_text() for p in sorted(APP.rglob("*.py"))}


def test_every_reader_goes_through_the_one_module():
    loose = [name for name, source in _modules().items()
             if name != "fundamental/consolidated.py" and _touches(source) and not _uses_the_reader(source) and name not in ALLOWED]
    assert loose == [], "read statement figures with app.fundamental.consolidated.read / read_many"


def test_the_list_holds_no_stale_names():
    modules = _modules()
    assert [n for n in ALLOWED if n not in modules or not _touches(modules[n])] == []


def test_the_guard_sees_a_module_that_chooses_for_itself():
    assert _touches('q = "select value from fa_metric_data_points where company_id = :c"') and _touches('side = "STANDALONE"')
    assert not _touches('"""Speaks of STANDALONE only here."""\nx = 1')


def test_a_history_is_never_read_without_naming_the_side():
    import inspect

    from app.infrastructure.database.metric_store import get_metric_history
    assert inspect.signature(get_metric_history).parameters["statement_type"].default is inspect.Parameter.empty
