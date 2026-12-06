"""Task graph and runners for the full analysis (Claude migration plan, Phase 4).

tasks.py   TaskSpec, the graph checks done when a task list is built (dependencies point backwards, no two
           tasks that could run at the same time write the same dataset), and PipelineContext.
runner.py  run_sequential (the declared order, one by one) and run_dag (a scheduler that always starts the
           first ready task in declared order; with max_workers=1 the order is the same as sequential).
lanes.py   which outside service a task mainly waits on (screener, nse, yahoo, claude_reasoning, ...); used by
           Phase 5's rate-limited lanes, recorded only for now.
"""
