"""Phase 0 baseline: run today's full analysis on a few stocks in the bench environment, recording every
external source, then replay the run offline and check that it reproduces the same result.

    source scripts/bench_env.sh
    caffeinate -i uv run python scripts/baseline_capture.py run --mode record --out reports/baseline/2026-12-05
    caffeinate -i uv run python scripts/baseline_capture.py run --mode replay --out reports/baseline/2026-12-05
    uv run python scripts/baseline_capture.py compare --out reports/baseline/2026-12-05

(caffeinate keeps the Mac awake: macOS stops the monotonic clock in sleep, so a run that slept has
meaningless timings; summary.json flags it as slept_during_run.)

Each run first resets screener_bench from its frozen seed (scripts/bench_reset.sh) and clears the bench
Redis prefixes, so record and replay start from identical state. Refuses to run outside the bench
environment (app.bench.assert_bench).

Per stock, under <out>/<mode>/<SYMBOL>/:
  analysis.json     the fa_analyses row (financial data, metrics, scores, AI analysis, ...)
  stages.json       stage rows; agent_runs.json
  tables.json       rows for this stock in every table the run wrote to (plus row counts elsewhere)
  trace.jsonl       stage order, Redis ops, DB writes, LLM calls, external requests (app/bench/trace.py)
  cassette/         recorded sources (record) / replay misses (replay)
  summary.json      timings, LLM calls/tokens/fallbacks, requests by host
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import time
from collections import Counter
from pathlib import Path
from urllib.parse import urlsplit

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))

DEFAULT_STOCKS = ["NSE:HDFCBANK", "NSE:INFY", "NSE:MARUTI", "NSE:HINDUNILVR", "NSE:PTCIL"]
STOCK_COLUMNS = ("stock_id", "company_id")


def _json_rows(db, sql: str, **params) -> list[dict]:
    from sqlalchemy import text

    return [json.loads(r[0]) for r in db.execute(text(f"select row_to_json(t)::text from ({sql}) t"), params)]


def _stock_tables(db) -> dict[str, str]:
    from sqlalchemy import text

    rows = db.execute(text(
        "select table_name, column_name from information_schema.columns "
        "where table_schema = 'public' and column_name in ('stock_id', 'company_id')"))
    out: dict[str, str] = {}
    for table, column in rows:
        out.setdefault(table, column)
    return out


def _clear_bench_redis() -> int:
    import redis

    from app.config import config

    client = redis.from_url(config.redis_url)
    removed = 0
    for prefix in (config.redis_key_prefix, config.technical_redis_key_prefix):
        assert "bench" in prefix, prefix
        for key in client.scan_iter(match=f"{prefix}*", count=1000):
            client.delete(key)
            removed += 1
    return removed


def _clear_bench_files() -> None:
    """Empties reports/bench/{output,cache}: the reports a run renders (it skips building one that exists)
    and the PDF download cache (read before fetching), so record and replay start alike."""
    import shutil

    from app.bench import bench_files_root
    from app.config import config

    root = bench_files_root(config)
    assert root.name == "bench" and root.parent.name == "reports", root
    for sub in ("output", "cache"):
        shutil.rmtree(root / sub, ignore_errors=True)
        (root / sub).mkdir(parents=True)


def _export(db, out: Path, stock_id: str, analysis_id: str, events: list[dict]) -> dict:
    from sqlalchemy import text

    analysis = _json_rows(db, "select * from fa_analyses where id = :id", id=analysis_id)
    stages = _json_rows(db, "select * from fa_analysis_stages where analysis_id = :id order by stage_name", id=analysis_id)
    runs = _json_rows(db, "select * from fa_agent_runs where analysis_id = :id order by stage_name, agent_name", id=analysis_id)
    written = sorted({e["table"] for e in events if e["kind"] in ("sql", "orm")})
    stock_tables = _stock_tables(db)
    tables: dict = {}
    for table in written:
        column = stock_tables.get(table)
        if column:
            rows = _json_rows(db, f'select * from "{table}" where {column} = :sid', sid=stock_id)
            rows.sort(key=lambda r: json.dumps(r, sort_keys=True, default=str))
            tables[table] = {"column": column, "rows": rows}
        else:
            tables[table] = {"count": db.execute(text(f'select count(*) from "{table}"')).scalar()}
    (out / "analysis.json").write_text(json.dumps(analysis[0] if analysis else None, indent=1, default=str))
    (out / "stages.json").write_text(json.dumps(stages, indent=1, default=str))
    (out / "agent_runs.json").write_text(json.dumps(runs, indent=1, default=str))
    (out / "tables.json").write_text(json.dumps(tables, indent=1, default=str))
    return analysis[0] if analysis else {}


def _summary(events: list[dict], analysis: dict, elapsed: float) -> dict:
    llm = [e for e in events if e["kind"] == "llm"]
    http = [e for e in events if e["kind"] == "http"]
    hosts = Counter(urlsplit(e["info"].get("url", "")).netloc or e["info"].get("url", "")[:40] for e in http)
    return {
        "status": analysis.get("status"),
        "error": analysis.get("error_message"),
        "elapsed_s": round(elapsed, 1),
        "stages": [e["stage"] for e in events if e["kind"] == "stage" and e["status"] == "COMPLETED"],
        "failed_stages": [e["stage"] for e in events if e["kind"] == "stage" and e["status"] == "FAILED"],
        "llm_calls": len(llm),
        "llm_failed": sum(1 for e in llm if not e["ok"]),
        "llm_fallbacks": sum(1 for e in llm if e.get("used_fallback")),
        "llm_tokens": sum((e["info"].get("tokens") or 0) for e in llm),
        "llm_models": dict(Counter(e["info"].get("model") for e in llm)),
        "llm_elapsed_s": round(sum(e["info"].get("elapsed_s") or 0 for e in llm), 1),
        "requests": len(http),
        "requests_by_host": dict(hosts.most_common()),
        "replay_misses": sum(1 for e in http if e.get("status") == "MISS"),
        "redis_ops": dict(Counter(e["op"] for e in events if e["kind"] == "redis")),
        "db_writes": dict(Counter(f'{e["op"]} {e["table"]}' for e in events if e["kind"] in ("sql",))),
        "storage_writes_skipped": sum(1 for e in events if e["kind"] == "storage_write_skipped"),
    }


def run(mode: str, out_root: Path, stocks: list[str], reset: bool, label: str | None = None,
        live_hosts: set[str] | None = None, llm_primary: str | None = None) -> None:
    from app.bench import assert_bench

    assert_bench()
    if live_hosts and mode != "replay":
        raise SystemExit("--live-host only applies to replay runs")
    if llm_primary:
        from app.config import config as _config

        _config.llm_primary = llm_primary  # this process only
    if reset:
        subprocess.run([str(BACKEND / "scripts" / "bench_reset.sh"), "reset"], check=True)
    print("cleared bench redis keys:", _clear_bench_redis())
    _clear_bench_files()

    import app.fundamental.bie.jobs as bie_jobs
    from app.bench.replay import NON_REPLAYABLE, Cassette
    from app.bench.trace import TraceRecorder
    from app.infrastructure.database.client import get_db, get_engine
    from app.fundamental.pipeline.orchestrator import run_analysis_pipeline
    from app.routes.analysis.fundamental import create_analysis

    # The deep report builds on its own thread and writes at unpredictable times; not part of the baseline.
    bie_jobs.start_in_background = lambda symbol, **kw: "skipped in bench"

    run_dir = out_root / (label or mode)
    run_dir.mkdir(parents=True, exist_ok=True)
    overview = {"mode": mode, "label": label or mode, "live_hosts": sorted(live_hosts or ()),
                "llm_primary": llm_primary, "started": time.strftime("%Y-%m-%d %H:%M:%S"), "stocks": {},
                "non_replayable": NON_REPLAYABLE}
    for stock_id in stocks:
        symbol = stock_id.split(":", 1)[1]
        out = run_dir / symbol
        out.mkdir(parents=True, exist_ok=True)
        rec = TraceRecorder()
        shared = sorted((out_root / "record").glob("*/cassette"))
        cassette = Cassette(out_root / "record" / symbol / "cassette", mode, recorder=rec, live_hosts=live_hosts,
                            shared_dirs=shared)
        db = get_db()
        print(f"[{mode}] {stock_id} ...", flush=True)
        started, wall_started = time.monotonic(), time.time()
        rec.install(engine=get_engine())
        cassette.install()
        try:
            analysis_id = create_analysis(db, stock_id, started_by="bench")
            run_analysis_pipeline(analysis_id, stock_id)
        finally:
            cassette.uninstall()
            rec.uninstall()
        elapsed, wall = time.monotonic() - started, time.time() - wall_started
        if mode == "replay":
            (out / "replay_misses.json").write_text(json.dumps(cassette.misses, indent=1))
            (out / "replay_shared.json").write_text(json.dumps(cassette.shared_used, indent=1))
        rec.dump(out / "trace.jsonl")
        db.expire_all()
        analysis = _export(db, out, stock_id, analysis_id, rec.events)
        db.close()
        summary = _summary(rec.events, analysis, elapsed) | {"analysis_id": analysis_id, "wall_s": round(wall, 1)}
        # macOS stops the monotonic clock while the machine sleeps: a gap means the timings include a sleep
        summary["slept_during_run"] = wall - elapsed > max(5.0, 0.05 * wall)
        (out / "summary.json").write_text(json.dumps(summary, indent=1))
        overview["stocks"][stock_id] = summary
        print(f"[{mode}] {stock_id}: {summary['status']} in {summary['elapsed_s']}s, "
              f"{summary['llm_calls']} LLM calls ({summary['llm_tokens']} tokens, {summary['llm_fallbacks']} fallbacks), "
              f"{summary['requests']} requests, {summary['replay_misses']} misses", flush=True)
    overview["finished"] = time.strftime("%Y-%m-%d %H:%M:%S")
    (run_dir / "overview.json").write_text(json.dumps(overview, indent=1))


# ── comparison ────────────────────────────────────────────────────────────
_UUID = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}")
_TIMESTAMP = re.compile(r"\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}:\d{2}(\.\d+)?([+-]\d{2}:?\d{2}|Z)?")
_ANALYSIS_ID = re.compile(r"FA-\d{4}-\d{6}")  # depends on run order: a subset replay gets different ids
_VOLATILE_KEY = re.compile(r"(_at|_on_utc|duration_ms|elapsed.*|fetched_at|computed_at|timestamp|generated)$")


def _normalise(value):
    if isinstance(value, dict):
        return {k: ("<volatile>" if _VOLATILE_KEY.search(k) else _normalise(v)) for k, v in value.items()}
    if isinstance(value, list):
        return [_normalise(v) for v in value]
    if isinstance(value, str):
        return _ANALYSIS_ID.sub("<analysis-id>", _TIMESTAMP.sub("<ts>", _UUID.sub("<uuid>", value)))
    return value


def _diff(a, b, path: str = "", out: list | None = None, limit: int = 30) -> list[str]:
    out = [] if out is None else out
    if len(out) >= limit:
        return out
    if isinstance(a, dict) and isinstance(b, dict):
        for k in sorted(set(a) | set(b)):
            if k not in a or k not in b:
                out.append(f"{path}.{k}: only in {'replay' if k in b else 'record'}")
            else:
                _diff(a[k], b[k], f"{path}.{k}", out, limit)
    elif isinstance(a, list) and isinstance(b, list):
        if len(a) != len(b):
            out.append(f"{path}: {len(a)} items vs {len(b)}")
        for i, (x, y) in enumerate(zip(a, b)):
            _diff(x, y, f"{path}[{i}]", out, limit)
    elif a != b:
        out.append(f"{path}: {json.dumps(a, default=str)[:120]} != {json.dumps(b, default=str)[:120]}")
    return out


def compare(out_root: Path, against: str = "replay") -> int:
    from app.bench.trace import TraceRecorder, diff as trace_diff

    report = {}
    failures = 0
    for record_dir in sorted((out_root / "record").iterdir()):
        if not record_dir.is_dir():
            continue
        replay_dir = out_root / against / record_dir.name
        if not replay_dir.exists():
            continue
        result = {}
        for name in ("analysis.json", "stages.json", "tables.json"):
            a = _normalise(json.loads((record_dir / name).read_text()))
            b = _normalise(json.loads((replay_dir / name).read_text()))
            if name == "tables.json":  # row order comes from generated ids; compare rows as a sorted set
                for t in (a, b):
                    for entry in t.values():
                        if "rows" in entry:
                            entry["rows"].sort(key=lambda r: json.dumps(r, sort_keys=True, default=str))
                # whole-table counts (tables with no stock column) include other stocks' rows, so they only
                # match when the same set of stocks ran in the same order: reported, not a difference
                result["table_counts"] = {t: [a[t]["count"], b[t].get("count")] for t in a
                                          if "count" in a[t] and t in b and a[t]["count"] != b[t].get("count")}
                for t in list(result["table_counts"]):
                    a[t].pop("count"), b[t].pop("count")
            result[name] = _diff(a, b)
        ta, tb = TraceRecorder.load(record_dir / "trace.jsonl"), TraceRecorder.load(replay_dir / "trace.jsonl")
        # The replay reads sources from the cassette, so its http events say so; compare the app's own events.
        own = lambda evs: [e for e in evs if e["kind"] != "http"]  # noqa: E731
        result["trace"] = trace_diff(own(ta), own(tb))
        result["requests"] = {"record": sum(e["kind"] == "http" for e in ta),
                              "replay": sum(e["kind"] == "http" for e in tb),
                              "misses": sum(e.get("status") == "MISS" for e in tb)}
        identical = not any(result[k] for k in ("analysis.json", "stages.json", "tables.json", "trace"))
        result["identical"] = identical and result["requests"]["misses"] == 0
        failures += not result["identical"]
        report[record_dir.name] = result
        print(f"{record_dir.name}: {'IDENTICAL' if result['identical'] else 'DIFFERENT'}"
              f"  (requests {result['requests']})")
        for k in ("analysis.json", "stages.json", "tables.json", "trace"):
            for line in result[k][:8]:
                print(f"   {k}: {line}")
    (out_root / f"comparison_{against}.json").write_text(json.dumps(report, indent=1))
    return failures


def main() -> None:
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="cmd", required=True)
    p_run = sub.add_parser("run")
    p_run.add_argument("--mode", choices=["record", "replay"], required=True)
    p_run.add_argument("--out", type=Path, required=True)
    p_run.add_argument("--stocks", default=",".join(DEFAULT_STOCKS))
    p_run.add_argument("--no-reset", action="store_true")
    p_run.add_argument("--label", help="output folder name (default: the mode)")
    p_run.add_argument("--live-host", action="append", default=[], help="replay: host that goes live")
    p_run.add_argument("--llm-primary", choices=["groq", "claude"], help="override config.llm_primary in this run")
    p_cmp = sub.add_parser("compare")
    p_cmp.add_argument("--out", type=Path, required=True)
    p_cmp.add_argument("--against", default="replay", help="run folder to compare with record")
    args = parser.parse_args()
    if args.cmd == "run":
        run(args.mode, args.out, [s.strip() for s in args.stocks.split(",") if s.strip()], not args.no_reset,
            label=args.label, live_hosts=set(args.live_host), llm_primary=args.llm_primary)
    else:
        sys.exit(1 if compare(args.out, args.against) else 0)


if __name__ == "__main__":
    main()
