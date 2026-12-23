"""app/orchestration/ and app/fundamental/pipeline/full_analysis_tasks.py (plan Phase 4). Offline: task bodies are fakes."""
from __future__ import annotations

import time

import pytest

from app.orchestration import runner
from app.orchestration.deadline import current_deadline
from app.orchestration.tasks import PipelineContext, PipelineStop, TaskSpec, build
from app.fundamental.pipeline import full_analysis_tasks


def _rec(name, order, effect=None):
    def run(ctx):
        order.append(name)
        if effect:
            effect(ctx)
    return run


# ── build checks ───────────────────────────────────────────────────────────────────────────────
def test_a_dependency_must_point_backwards():
    with pytest.raises(ValueError, match="declared after"):
        build([TaskSpec("a", print, deps=("b",)), TaskSpec("b", print)])
    with pytest.raises(ValueError, match="twice"):
        build([TaskSpec("a", print), TaskSpec("a", print)])


def test_two_tasks_that_could_run_together_may_not_write_the_same_dataset():
    with pytest.raises(ValueError, match="both write 'ledger:x'"):
        build([TaskSpec("root", print), TaskSpec("a", print, deps=("root",), owns=("ledger:x",)),
               TaskSpec("b", print, deps=("root",), owns=("ledger:x",))])
    build([TaskSpec("root", print), TaskSpec("a", print, deps=("root",), owns=("ledger:x",)),
           TaskSpec("mid", print, deps=("a",)), TaskSpec("b", print, deps=("mid",), owns=("ledger:x",))])   # ordered: fine


def test_unknown_lane_and_misplaced_group_final_are_refused():
    with pytest.raises(ValueError, match="unknown lane"):
        build([TaskSpec("a", print, lane="moon")])
    with pytest.raises(ValueError, match="group-final"):
        build([TaskSpec("a", print, group="g", group_final=True), TaskSpec("b", print, deps=("a",), group="g")])


# ── context ────────────────────────────────────────────────────────────────────────────────────
def test_a_name_no_task_set_raises_name_error_like_a_local_did():
    ctx = PipelineContext(db=None)
    with pytest.raises(NameError, match="name 'framework' is not defined"):
        ctx.framework  # noqa: B018
    assert "db" in ctx and "framework" not in ctx
    ctx.export({"framework": 1, "other": 2}, ("framework",))
    assert ctx.framework == 1 and "other" not in ctx


# ── runners ────────────────────────────────────────────────────────────────────────────────────
def _diamond(order):
    return build([TaskSpec("a", _rec("a", order)), TaskSpec("c", _rec("c", order), deps=("a",)),
                  TaskSpec("b", _rec("b", order), deps=("a",)), TaskSpec("d", _rec("d", order), deps=("b", "c"))])


def test_the_dag_runner_with_one_worker_keeps_the_declared_order():
    seq, dag = [], []
    runner.run_sequential(_diamond(seq), PipelineContext())
    runner.run_dag(_diamond(dag), PipelineContext())
    assert seq == dag == ["a", "c", "b", "d"]


def test_zero_workers_is_refused():
    with pytest.raises(ValueError):
        runner.run_dag(_diamond([]), PipelineContext(), max_workers=0)


@pytest.mark.parametrize("run", [runner.run_sequential, runner.run_dag])
def test_a_group_failure_skips_the_rest_of_the_group_then_its_final_task_records_it(run):
    order = []

    def boom(ctx):
        order.append("g2")
        raise RuntimeError("scrape broke")

    specs = build([TaskSpec("start", _rec("start", order)),
                   TaskSpec("g1", _rec("g1", order), deps=("start",), group="g"),
                   TaskSpec("g2", boom, deps=("g1",), group="g"),
                   TaskSpec("g3", _rec("g3", order), deps=("g1",), group="g"),
                   TaskSpec("gfinal", _rec("gfinal", order, lambda c: order.append(str(c.group_errors["g"]))), deps=("g2", "g3"),
                            group="g", group_final=True),
                   TaskSpec("after", _rec("after", order), deps=("gfinal",))])
    log = run(specs, PipelineContext())
    assert order == ["start", "g1", "g2", "gfinal", "scrape broke", "after"]
    assert ("g3", "skipped", 0.0) in log


@pytest.mark.parametrize("run", [runner.run_sequential, runner.run_dag])
def test_an_error_outside_a_group_ends_the_run_for_the_callers_handler(run):
    specs = build([TaskSpec("a", lambda c: 1 / 0), TaskSpec("b", print, deps=("a",))])
    with pytest.raises(ZeroDivisionError):
        run(specs, PipelineContext())


@pytest.mark.parametrize("run", [runner.run_sequential, runner.run_dag])
def test_pipeline_stop_ends_quietly(run):
    order = []
    specs = build([TaskSpec("a", lambda c: (_ for _ in ()).throw(PipelineStop())), TaskSpec("b", _rec("b", order), deps=("a",))])
    assert run(specs, PipelineContext())[-1][1] == "stopped" and order == []


def test_each_task_runs_under_its_own_deadline():
    seen = {}
    specs = build([TaskSpec("a", lambda c: seen.update(a=current_deadline.get()), deadline_s=30),
                   TaskSpec("b", lambda c: seen.update(b=current_deadline.get()), deps=("a",), deadline_s=900)])
    t = time.monotonic()
    runner.run_sequential(specs, PipelineContext())
    assert 29 < seen["a"] - t < 31 and 899 < seen["b"] - t < 901 and current_deadline.get() is None


def test_ask_never_waits_past_the_running_tasks_deadline(monkeypatch):
    from app.llm import client as llm

    seen = {}
    monkeypatch.setattr(llm.config, "llm_primary", "groq")
    monkeypatch.setattr(llm, "_ask_groq", lambda result, *a, deadline, **k: seen.update(deadline=deadline))
    token = current_deadline.set(llm._now() + 7)
    try:
        llm.ask("s", "u", tier="reasoning")
    finally:
        current_deadline.reset(token)
    assert seen["deadline"] - llm._now() < 8


# ── the real task list ─────────────────────────────────────────────────────────────────────────
OLD_ORDER = ["company_identification", "financial_data_collection", "statement_stages", "ratio_calculations", "metric_validation",
             "sector_start", "sector_setup", "bank_screener_quarterly", "bank_filing", "banking_bridge", "annual_report",
             "company_summary", "company_brands", "earnings_call", "yfinance_extended", "news_search", "analyst_recs",
             "trendlyne_reports", "concall", "shareholding", "shareholding_screener", "balance_sheet_history", "cash_flow_history",
             "cash_flow_schedules", "bs_ratios", "pnl_history", "quarterly_results", "business_segments", "valuation_history",
             "industry_figures", "sector_finish", "peer_comparison", "risk_analysis", "scoring", "ai_analysis", "report_blueprint", "pl_intelligence",
             "balance_sheet_intelligence", "cash_flow_intelligence", "quarterly_analysis", "quarterly_sector_kpis",
             "score_refinement", "company_score_snapshot", "framework_scores", "report_check", "validation", "report_generation",
             "mark_complete"]


def test_the_task_list_is_the_old_pipelines_order_and_passes_every_check():
    specs = full_analysis_tasks.specs()
    assert [s.name for s in specs] == OLD_ORDER


def test_both_runners_run_the_real_list_in_the_same_order():
    import dataclasses

    seq, dag = [], []
    for order, run in ((seq, runner.run_sequential), (dag, runner.run_dag)):
        fakes = [dataclasses.replace(s, run=_rec(s.name, order)) for s in full_analysis_tasks.specs()]
        run(fakes, PipelineContext())
    assert seq == dag == OLD_ORDER


def test_independent_ingest_steps_do_not_share_a_dataset():
    specs = {s.name: s for s in full_analysis_tasks.specs()}
    ingest = [n for n in OLD_ORDER[OLD_ORDER.index("bank_screener_quarterly"):OLD_ORDER.index("sector_finish")]]
    assert all(specs[n].group == "sector_analysis" for n in ingest) and specs["sector_finish"].group_final
    assert set(specs["sector_finish"].deps) == set(ingest)
