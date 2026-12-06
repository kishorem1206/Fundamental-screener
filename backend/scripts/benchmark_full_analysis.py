"""Phase 7 benchmark: the full analysis under each runner configuration, on the bench, with identical sources.

    source scripts/bench_env.sh
    caffeinate -i uv run python scripts/benchmark_full_analysis.py run --out reports/benchmark/<date>/<label> \
        [--configs sequential:1,dag:2,dag:4] [--repeats 2] [--stocks NSE:INFY,...] \
        [--llm-primary claude --live-host api.anthropic.com] [--advise]
    uv run python scripts/benchmark_full_analysis.py report --out reports/benchmark/<date>/<label>

Every run starts from the same state: screener_bench reset from its seed, bench Redis prefixes and bench report
files cleared. Sources replay from the Phase 0 cassette (SOURCE_REPLAY) **with each request's recorded time put
back** (`latency_from_traces`), so a runner that overlaps requests gains what it would gain on the network, and
every configuration reads exactly the same answers. Hosts given with --live-host (api.anthropic.com) go to the
network: in groq mode nothing does, so a groq-mode benchmark makes no billed call.

Runs alternate: for each repeat and stock the configurations are rotated, so none always runs first.

Per run (<out>/runs/<repeat>_<SYMBOL>_<config>/): summary.json (wall time, tasks with start/end/thread,
critical path, parallelism, verification time, LLM calls/cost/retries/fallbacks/refusals, 429s, lease
metrics, verification statuses, advisor summary) plus analysis.json, stages.json, tables.json, trace.jsonl.
`report` writes report.json and report.md: medians per configuration, speed-up against sequential, rates,
cost per analysis, and whether every configuration produced the same outputs.
"""
from __future__ import annotations

import argparse
import json
import statistics
import subprocess
import sys
import time
from collections import Counter
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))
sys.path.insert(0, str(BACKEND / "scripts"))

import baseline_capture as bc  # noqa: E402

BASELINE = BACKEND / "reports" / "baseline" / "2026-12-05"
# Fields a model writes in its own words: they differ between two Claude runs by nature, so the output comparison
# leaves them out in Claude mode (they are still exported).
MODEL_TEXT = ("ai_analysis",)


def _configs(text: str) -> list[tuple[str, int]]:
    out = []
    for part in text.split(","):
        runner, _, workers = part.strip().partition(":")
        if runner not in ("sequential", "dag"):
            raise SystemExit(f"unknown runner {runner}")
        out.append((runner, int(workers or 1)))
    return out


def _name(config: tuple[str, int]) -> str:
    return f"{config[0]}{config[1]}"


def critical_path(tasks: list[dict], deps: dict[str, tuple]) -> tuple[float, list[str]]:
    """Longest chain of dependent tasks by measured time: the wall time no number of workers can beat."""
    took = {t["task"]: t["seconds"] for t in tasks}
    best: dict[str, tuple[float, list[str]]] = {}
    for name, before in deps.items():               # declared order is topological
        prev = max((best[d] for d in before if d in best), default=(0.0, []), key=lambda x: x[0])
        best[name] = (prev[0] + took.get(name, 0.0), [*prev[1], name])
    if not best:
        return 0.0, []
    total, chain = max(best.values(), key=lambda x: x[0])
    return round(total, 1), [n for n in chain if took.get(n, 0.0) >= 1.0]


def _verification(db, analysis_id: str) -> dict:
    from sqlalchemy import text

    rows = db.execute(text("select check_name, statement_type, period, status, details from fa_verification_results "
                           "where analysis_id = :a"), {"a": analysis_id}).all()
    advised = [r for r in rows if isinstance(r.details, dict) and "advisor" in r.details]
    return {"statuses": dict(Counter(r.status for r in rows)),
            "by_check": {f"{r.check_name}|{r.statement_type}|{r.period}": r.status for r in rows},
            "advised": len(advised),
            "advised_on_pass": sum(1 for r in advised if r.status == "PASS")}


def run_one(out: Path, stock_id: str, config: tuple[str, int], *, live_hosts: set[str], latency: bool,
            llm_primary: str | None, advise: bool) -> dict:
    from app.bench.replay import Cassette, latency_from_traces
    from app.bench.trace import TraceRecorder
    from app.config import config as cfg
    from app.infrastructure.database.client import get_db, get_engine
    from app.orchestration import runner
    from app.fundamental.pipeline import full_analysis_tasks
    from app.fundamental.pipeline.orchestrator import run_analysis_pipeline
    from app.routes.analysis.fundamental import create_analysis
    from app.fundamental.validation import advisor

    subprocess.run([str(BACKEND / "scripts" / "bench_reset.sh"), "reset"], check=True, capture_output=True)
    # the seed predates migration 0076 (verification results): bring the bench copy to head, never another database
    assert cfg.database_url.rstrip("/").rsplit("/", 1)[-1] == "screener_bench", cfg.database_url
    subprocess.run(["uv", "run", "alembic", "upgrade", "head"], cwd=BACKEND, check=True, capture_output=True)
    bc._clear_bench_redis()
    bc._clear_bench_files()
    cfg.pipeline_runner, cfg.pipeline_max_workers = config
    cfg.validation_advisor = "on" if advise else "off"
    if llm_primary:
        cfg.llm_primary = llm_primary

    symbol = stock_id.split(":", 1)[1]
    out.mkdir(parents=True, exist_ok=True)
    record = BASELINE / "record"
    rec = TraceRecorder()
    cassette = Cassette(record / symbol / "cassette", "replay", recorder=rec, live_hosts=live_hosts,
                        shared_dirs=sorted(record.glob("*/cassette")),
                        latency=latency_from_traces([record / symbol / "trace.jsonl"]) if latency else None)

    t0 = time.monotonic()
    tasks: list[dict] = []
    seen: dict = {"leases": None, "advisor": None}
    run_one_task, run_dag, advise_fn = runner._run_one, runner.run_dag, advisor.advise

    def timed(spec, ctx, log, deadline=None):
        import threading

        started = time.monotonic()
        before = len(log)
        try:
            return run_one_task(spec, ctx, log, deadline)
        finally:
            outcome = log[before][1] if len(log) > before else "?"
            tasks.append({"task": spec.name, "lane": spec.lane, "thread": threading.current_thread().name,
                          "start": round(started - t0, 2), "end": round(time.monotonic() - t0, 2),
                          "seconds": round(time.monotonic() - started, 2), "outcome": outcome})

    def dag(*args, **kwargs):
        try:
            return run_dag(*args, **kwargs)
        finally:
            if kwargs.get("metrics") is not None:
                seen["leases"] = kwargs["metrics"].as_dict()

    def advise_seen(*args, **kwargs):
        seen["advisor"] = advise_fn(*args, **kwargs)
        return seen["advisor"]

    runner._run_one, runner.run_dag, advisor.advise = timed, dag, advise_seen
    db = get_db()
    rec.install(engine=get_engine())
    cassette.install()
    started, wall_started = time.monotonic(), time.time()
    try:
        analysis_id = create_analysis(db, stock_id, started_by="bench")
        run_analysis_pipeline(analysis_id, stock_id)
    finally:
        elapsed, wall = time.monotonic() - started, time.time() - wall_started
        cassette.uninstall()
        rec.uninstall()
        runner._run_one, runner.run_dag, advisor.advise = run_one_task, run_dag, advise_fn

    rec.dump(out / "trace.jsonl")
    db.expire_all()
    analysis = bc._export(db, out, stock_id, analysis_id, rec.events)
    verification = _verification(db, analysis_id)
    db.close()

    deps = {s.name: s.deps for s in full_analysis_tasks.specs()}
    events = rec.events
    asks = [e for e in events if e["kind"] == "llm" and e.get("api") == "ask"]
    live = [e for e in events if e["kind"] == "http" and e.get("live")]
    task_s = sum(t["seconds"] for t in tasks)
    span = (max(t["end"] for t in tasks) - min(t["start"] for t in tasks)) if tasks else 0.0
    path_s, path = critical_path(tasks, deps)
    summary = bc._summary(events, analysis, elapsed) | {
        "config": _name(config), "llm_primary": cfg.llm_primary, "analysis_id": analysis_id, "wall_s": round(wall, 1),
        "slept_during_run": wall - elapsed > max(5.0, 0.05 * wall),
        "replay_wait_s": round(cassette.waited_s, 1), "replay_misses_list": cassette.misses[:50],
        "tasks": tasks, "task_seconds_total": round(task_s, 1), "parallelism": round(task_s / span, 2) if span else None,
        "critical_path_s": path_s, "critical_path": path,
        "verification_s": round(sum(t["seconds"] for t in tasks if t["task"] == "validation"), 2),
        "timed_out": [t["task"] for t in tasks if t["outcome"] in ("timed_out", "queue_timeout")],
        "llm_cost_usd": round(sum(e["info"].get("cost_usd") or 0 for e in asks), 4),
        "llm_cost_by_model": dict(Counter({m: round(sum(e["info"].get("cost_usd") or 0 for e in asks if e["info"].get("model") == m), 4)
                                           for m in {e["info"].get("model") for e in asks}})),
        "llm_retries": sum(max(0, (e["info"].get("attempts") or 1) - 1) for e in asks),
        "llm_refusals": sum(1 for e in asks if e.get("failure") == "refusal"),
        "llm_deadline": sum(1 for e in asks if e.get("failure") == "deadline"),
        "live_requests": len(live), "live_429": sum(1 for e in live if e.get("status") == 429),
        "live_529": sum(1 for e in live if e.get("status") == 529),
        "leases": seen["leases"], "verification": verification, "advisor": seen["advisor"],
    }
    (out / "summary.json").write_text(json.dumps(summary, indent=1, default=str))
    return summary


def run(out_root: Path, stocks: list[str], configs: list[tuple[str, int]], repeats: int, *, live_hosts: set[str],
        latency: bool, llm_primary: str | None, advise: bool) -> None:
    from app.bench import assert_bench

    assert_bench()
    import app.fundamental.bie.jobs as bie_jobs

    bie_jobs.start_in_background = lambda symbol, **kw: "skipped in bench"   # as in the baseline runs
    out_root.mkdir(parents=True, exist_ok=True)
    plan = {"stocks": stocks, "configs": [_name(c) for c in configs], "repeats": repeats, "live_hosts": sorted(live_hosts),
            "latency": latency, "llm_primary": llm_primary, "advise": advise, "started": time.strftime("%Y-%m-%d %H:%M:%S")}
    (out_root / "plan.json").write_text(json.dumps(plan, indent=1))
    for r in range(repeats):
        for i, stock_id in enumerate(stocks):
            k = (r + i) % len(configs)
            for config in configs[k:] + configs[:k]:
                symbol = stock_id.split(":", 1)[1]
                label = f"{r}_{symbol}_{_name(config)}"
                print(f"[bench] {label} ...", flush=True)
                s = run_one(out_root / "runs" / label, stock_id, config, live_hosts=live_hosts, latency=latency,
                            llm_primary=llm_primary, advise=advise)
                print(f"[bench] {label}: {s['status']} {s['elapsed_s']}s (critical path {s['critical_path_s']}s, "
                      f"parallelism {s['parallelism']}), LLM ${s['llm_cost_usd']}, misses {s['replay_misses']}", flush=True)
    plan["finished"] = time.strftime("%Y-%m-%d %H:%M:%S")
    (out_root / "plan.json").write_text(json.dumps(plan, indent=1))


# ── report ────────────────────────────────────────────────────────────────────────────────────────────────
def _outputs(run_dir: Path, model_text: bool) -> dict:
    out = {}
    for name in ("analysis.json", "tables.json"):
        data = bc._normalise(json.loads((run_dir / name).read_text()))
        if name == "analysis.json" and isinstance(data, dict):
            data.pop("id", None)
            if not model_text:
                for key in MODEL_TEXT:
                    data.pop(key, None)
        if name == "tables.json":
            for t, entry in list(data.items()):
                if "rows" in entry:
                    entry["rows"].sort(key=lambda r: json.dumps(r, sort_keys=True, default=str))
                else:
                    data.pop(t)                       # whole-table counts depend on earlier runs' rows
        out[name] = data
    return out


def report(out_root: Path) -> dict:
    plan = json.loads((out_root / "plan.json").read_text())
    runs = {}
    for d in sorted((out_root / "runs").iterdir()):
        if (d / "summary.json").exists():
            runs[d.name] = (d, json.loads((d / "summary.json").read_text()))
    configs = plan["configs"]
    claude = plan.get("llm_primary") == "claude"

    def med(values):
        values = [v for v in values if v is not None]
        return round(statistics.median(values), 1) if values else None

    per_config, per_stock = {}, {}
    for c in configs:
        rs = [s for _, s in runs.values() if s["config"] == c]
        leases = [s["leases"] or {} for s in rs]
        per_config[c] = {
            "runs": len(rs), "completed": sum(s["status"] == "COMPLETED" for s in rs),
            "median_wall_s": med([s["elapsed_s"] for s in rs]), "median_critical_path_s": med([s["critical_path_s"] for s in rs]),
            "median_parallelism": med([s["parallelism"] for s in rs]), "median_verification_s": med([s["verification_s"] for s in rs]),
            "slept": sum(bool(s["slept_during_run"]) for s in rs),
            "llm_calls": sum(s["llm_calls"] for s in rs), "llm_failed": sum(s["llm_failed"] for s in rs),
            "llm_fallbacks": sum(s["llm_fallbacks"] for s in rs), "llm_retries": sum(s["llm_retries"] for s in rs),
            "llm_refusals": sum(s["llm_refusals"] for s in rs), "llm_deadline": sum(s["llm_deadline"] for s in rs),
            "timed_out_tasks": sum(len(s["timed_out"]) for s in rs),
            "live_429": sum(s["live_429"] for s in rs), "live_529": sum(s["live_529"] for s in rs),
            "lease_limited": sum(x.get("limited", 0) for x in leases), "lease_wait_s_max": max((x.get("wait_s_max", 0) for x in leases), default=0),
            "lease_queue_timeouts": sum(x.get("queue_timeouts", 0) for x in leases), "lease_reaped": sum(x.get("reaped", 0) for x in leases),
            "rejects": sum(s["verification"]["statuses"].get("REJECT", 0) for s in rs),
            "advised_on_pass": sum(s["verification"]["advised_on_pass"] for s in rs),
            "advisor_failures": Counter((s["advisor"] or {}).get("failure_kind") for s in rs if (s["advisor"] or {}).get("ran")),
            "cost_per_analysis_usd": round(statistics.mean([s["llm_cost_usd"] for s in rs]), 4) if rs else None,
            "replay_misses": sum(s["replay_misses"] for s in rs),
        }
        per_config[c]["advisor_failures"] = {str(k): v for k, v in per_config[c]["advisor_failures"].items()}
    stocks = sorted({name.split("_")[1] for name in runs})
    for st in stocks:
        per_stock[st] = {c: med([s["elapsed_s"] for n, (_, s) in runs.items() if n.split("_")[1] == st and s["config"] == c])
                         for c in configs}
    base = per_config.get(configs[0], {}).get("median_wall_s")
    for c in configs:
        w = per_config[c]["median_wall_s"]
        per_config[c]["wall_vs_first"] = round(1 - w / base, 3) if base and w else None

    # outputs: every run of a stock against that stock's first run (model text left out in Claude mode)
    same, verification_same = {}, {}
    for st in stocks:
        names = sorted(n for n in runs if n.split("_")[1] == st)
        ref_dir, ref = runs[names[0]]
        ref_out = _outputs(ref_dir, not claude)
        for n in names[1:]:
            d, s = runs[n]
            o = _outputs(d, not claude)
            diffs = bc._diff(ref_out["analysis.json"], o["analysis.json"]) + bc._diff(ref_out["tables.json"], o["tables.json"])
            same[n] = diffs[:10]
            verification_same[n] = s["verification"]["by_check"] == ref["verification"]["by_check"]
    result = {"plan": plan, "per_config": per_config, "per_stock_median_wall_s": per_stock,
              "outputs_differ": {k: v for k, v in same.items() if v}, "outputs_identical": sum(not v for v in same.values()),
              "outputs_compared": len(same), "verification_statuses_identical": all(verification_same.values()) if verification_same else None}
    (out_root / "report.json").write_text(json.dumps(result, indent=1, default=str))

    lines = [f"# Benchmark {out_root.name}", "", f"Plan: {json.dumps(plan)}", "",
             "| config | runs | completed | median wall s | vs first | critical path s | parallelism | verification s | cost/analysis | fallbacks | retries | 429 | timeouts | REJECT |",
             "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for c, v in per_config.items():
        lines.append(f"| {c} | {v['runs']} | {v['completed']} | {v['median_wall_s']} | {v['wall_vs_first']} | {v['median_critical_path_s']} | "
                     f"{v['median_parallelism']} | {v['median_verification_s']} | ${v['cost_per_analysis_usd']} | {v['llm_fallbacks']} | "
                     f"{v['llm_retries']} | {v['live_429'] + v['lease_limited']} | {v['timed_out_tasks']} | {v['rejects']} |")
    lines += ["", "| stock | " + " | ".join(configs) + " |", "|---|" + "---|" * len(configs)]
    for st, v in per_stock.items():
        lines.append(f"| {st} | " + " | ".join(str(v[c]) for c in configs) + " |")
    lines += ["", f"Outputs identical to the stock's first run: {result['outputs_identical']} of {result['outputs_compared']}"
              f"{' (model text excluded)' if claude else ''}; verification statuses identical: {result['verification_statuses_identical']}"]
    for n, diffs in result["outputs_differ"].items():
        lines.append(f"- {n}: " + "; ".join(diffs[:3]))
    (out_root / "report.md").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))
    return result


def main() -> None:
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("run")
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--stocks", default=",".join(bc.DEFAULT_STOCKS))
    p.add_argument("--configs", default="sequential:1,dag:2,dag:4")
    p.add_argument("--repeats", type=int, default=2)
    p.add_argument("--live-host", action="append", default=[])
    p.add_argument("--no-latency", action="store_true", help="answers instantly (as the earlier replays did)")
    p.add_argument("--llm-primary", choices=["groq", "claude"])
    p.add_argument("--advise", action="store_true", help="VALIDATION_ADVISOR on (an Opus call per analysis with findings)")
    r = sub.add_parser("report")
    r.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if args.cmd == "run":
        if args.llm_primary == "claude" and "api.anthropic.com" not in args.live_host:
            raise SystemExit("claude mode needs --live-host api.anthropic.com (the cassette has no Claude answers)")
        if args.advise and args.llm_primary != "claude":
            raise SystemExit("--advise is for claude mode")
        run(args.out, [s.strip() for s in args.stocks.split(",") if s.strip()], _configs(args.configs), args.repeats,
            live_hosts=set(args.live_host), latency=not args.no_latency, llm_primary=args.llm_primary, advise=args.advise)
        report(args.out)
    else:
        report(args.out)


if __name__ == "__main__":
    main()
