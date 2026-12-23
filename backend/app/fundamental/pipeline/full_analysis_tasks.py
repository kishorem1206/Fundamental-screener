"""The full analysis as a task list (Claude migration plan, Phase 4).

The tasks are the stages and ingest steps of the old single run_analysis_pipeline function, declared here in
exactly the order that function ran them, with the same cache keys and TTLs (their bodies are unchanged, in
app/fundamental/pipeline/orchestrator.py). What is new is the wiring:
- deps: what a task really needs first. Every dependency points backwards, so the declared order is always a
  valid run order; with one worker the DAG runner runs exactly this order.
- owns: the datasets a task writes. tasks.build() refuses a list where two tasks write the same dataset unless
  one waits for the other, so Phase 5 can run independent tasks side by side without two of them writing the
  same thing.
- lane: the outside service a task mainly waits on (Phase 5 limits each lane); deadline_s: the task's budget.
- group "sector_analysis": the ingest steps the old stage ran inside one try block. A failure skips the rest of
  the group, and sector_finish records the stage as FAILED, as that block's except did.
"""
from __future__ import annotations

from app.config import config
from app.logger import logger
from app.orchestration import runner
from app.orchestration.tasks import PipelineContext, TaskSpec, build
from app.fundamental.pipeline import orchestrator as o

S = "sector_analysis"

_SECTOR_INGEST = [
    # name, owns, lane, deadline_s, extra deps
    ("bank_screener_quarterly", ("ledger:screener_bank_quarterly", "cache:screener_ingest"), "screener", 300, ()),
    ("bank_filing", ("ledger:nse_bank_filing", "cache:banking_ingest"), "nse", 900, ()),
    ("banking_bridge", ("financial_data",), "local", 120, ("bank_screener_quarterly", "bank_filing")),
    ("annual_report", ("ledger:annual_report_areas", "cache:annual_report"), "nse", 1800, ()),
    ("company_summary", ("company_summary", "cache:company_summary"), "screener", 300, ()),
    ("company_brands", ("company_brands", "cache:company_brands"), "claude_fast", 300, ("company_summary",)),
    ("earnings_call", ("ledger:earnings_call_kpis", "earnings_call_documents", "cache:earnings_call_transcript"), "nse", 900, ()),
    ("yfinance_extended", ("yahoo_extended", "insider_activity", "analyst_consensus", "company_news", "cache:yfinance_extended"),
     "yahoo", 600, ()),
    ("news_search", ("company_news", "cache:news_search"), "web", 300, ("yfinance_extended",)),
    ("analyst_recs", ("analyst_consensus", "cache:analyst_recs_indianapi"), "web", 300, ("yfinance_extended",)),
    ("trendlyne_reports", ("research_reports", "cache:trendlyne_reports"), "web", 300, ()),
    ("concall", ("concall_transcripts", "concall_guidance", "concall_highlights", "cache:concall_check"), "nse", 1800,
     ("earnings_call",)),
    ("shareholding", ("shareholding_nse", "governance_events", "cache:shareholding"), "nse", 300, ()),
    ("shareholding_screener", ("shareholding_screener", "cache:shareholding_screener"), "screener", 300, ()),
    ("balance_sheet_history", ("ledger:screener_balance_sheet", "cache:balance_sheet_history"), "screener", 300, ()),
    ("cash_flow_history", ("ledger:screener_cash_flow", "cache:cash_flow_history"), "screener", 300, ()),
    ("cash_flow_schedules", ("ledger:screener_cash_flow_schedules", "cache:cash_flow_schedules"), "screener", 300, ()),
    ("bs_ratios", ("ledger:screener_ratios", "cache:bs_ratios"), "screener", 300, ()),
    ("pnl_history", ("ledger:screener_pnl", "cache:pnl_history"), "screener", 300, ()),
    ("quarterly_results", ("ledger:screener_quarterly", "cache:quarterly_results"), "screener", 300, ()),
    ("business_segments", ("business_segments", "cache:business_segments"), "web", 300, ("pnl_history",)),
    ("valuation_history", ("valuation_history", "cache:valuation_history"), "yahoo", 300, ()),
    # last (23 Dec 2026): the industry's own figures, which the framework scores next
    ("industry_figures", ("ledger:quarterly_sector_kpis", "ledger:industry_figures", "cache:quarterly_sector_kpis", "financial_data"), "nse", 1500,
     ("banking_bridge", "annual_report", "earnings_call", "quarterly_results")),
]

# After the sector stage the old pipeline ran each stage on the previous one's results: a chain.
_AFTER = [
    ("peer_comparison", ("peers",), "yahoo", 600),
    ("risk_analysis", ("risks",), "local", 120),
    ("scoring", ("scores", "metrics"), "local", 120),
    ("ai_analysis", ("ai_analysis",), "claude_reasoning", 1200),
    ("report_blueprint", (), "local", 60),
    ("pl_intelligence", ("pl_scores", "ledger:pl_intelligence"), "local", 300),
    ("balance_sheet_intelligence", ("ledger:balance_sheet_intelligence",), "local", 300),
    ("cash_flow_intelligence", ("ledger:cash_flow_intelligence",), "local", 300),
    ("quarterly_analysis", ("ledger:quarterly_intelligence",), "local", 300),
    ("quarterly_sector_kpis", ("ledger:quarterly_sector_kpis", "cache:quarterly_sector_kpis"), "nse", 1200),
    ("score_refinement", ("scores",), "local", 120),
    ("company_score_snapshot", ("company_scores",), "local", 120),
    ("framework_scores", ("framework_scores",), "local", 300),
    ("report_check", ("metrics",), "local", 300),
    ("validation", ("verification_results",), "local", 300),
    ("report_generation", ("report_file",), "playwright", 600),
    ("mark_complete", ("analysis_status",), "local", 60),
]


def _fn(name: str):
    return getattr(o, f"_task_{name}")


def specs() -> list[TaskSpec]:
    out = [
        TaskSpec("company_identification", _fn("company_identification"), owns=("company_info",), lane="yahoo", deadline_s=300),
        TaskSpec("financial_data_collection", _fn("financial_data_collection"), deps=("company_identification",),
                 owns=("financial_data", "company_info"), lane="yahoo", deadline_s=600),
        TaskSpec("statement_stages", _fn("statement_stages"), deps=("financial_data_collection",), deadline_s=60),
        TaskSpec("ratio_calculations", _fn("ratio_calculations"), deps=("statement_stages",), owns=("metrics",), deadline_s=120),
        TaskSpec("metric_validation", _fn("metric_validation"), deps=("ratio_calculations",), owns=("metric_validations",), deadline_s=60),
        TaskSpec("sector_start", _fn("sector_start"), deps=("metric_validation",), deadline_s=60),
        TaskSpec("sector_setup", _fn("sector_setup"), deps=("sector_start",), group=S, deadline_s=60),
    ]
    for name, owns, lane, deadline, extra in _SECTOR_INGEST:
        out.append(TaskSpec(name, _fn(name), deps=("sector_setup", *extra), owns=owns, lane=lane, deadline_s=deadline, group=S,
                            parallel_safe=True))
    out.append(TaskSpec("sector_finish", _fn("sector_finish"), deps=tuple(n for n, *_ in _SECTOR_INGEST),
                        owns=("metrics", "financial_data", "sector_analysis"), group=S, group_final=True, deadline_s=300))
    previous = "sector_finish"
    for name, owns, lane, deadline in _AFTER:
        out.append(TaskSpec(name, _fn(name), deps=(previous,), owns=owns, lane=lane, deadline_s=deadline))
        previous = name
    return build(out)


def run_tasks(ctx: PipelineContext) -> list[tuple]:
    """Run the full analysis on `ctx` with the configured runner. Returns (task, outcome, seconds) per task.
    With more than one worker (Phase 5) the sector ingest steps run side by side under lane leases, and the run's
    lease metrics are stored as one fa_agent_runs row (stage "orchestration")."""
    tasks = specs()
    workers = config.pipeline_max_workers if config.pipeline_runner == "dag" else 1
    metrics = None
    started = o._now()
    if config.pipeline_runner == "dag" and workers > 1:
        from app.infrastructure.database.client import get_db
        from app.orchestration.leases import LaneLimiter, LeaseMetrics

        metrics = LeaseMetrics()
        log = runner.run_dag(tasks, ctx, max_workers=workers, limiter=LaneLimiter(), metrics=metrics, session_factory=get_db)
    elif config.pipeline_runner == "dag":
        log = runner.run_dag(tasks, ctx)
    else:
        log = runner.run_sequential(tasks, ctx)
    logger.info("full analysis tasks", runner=config.pipeline_runner, workers=workers, analysis_id=ctx.analysis_id,
                tasks=len(log), slowest=sorted(log, key=lambda x: -x[2])[:5], timed_out=ctx.timed_out,
                leases=metrics.as_dict() if metrics else None)
    if metrics is not None:
        import json

        o._log_agent_run(ctx.db, ctx.analysis_id, "orchestration", "dag_runner", "COMPLETED", started,
                         duration_ms=int((o._now() - started).total_seconds() * 1000),
                         input_summary=json.dumps({"workers": workers, "timed_out": ctx.timed_out, "leases": metrics.as_dict(),
                                                   "tasks": log}, default=str)[:4000])
    return log
