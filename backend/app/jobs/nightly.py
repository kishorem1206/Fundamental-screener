"""The nightly and weekly job chains on the task runner, under the price-jobs lock (plan Phase 8).

    cd backend && .venv/bin/python -m app.jobs.nightly daily      # what daily.sh runs when NIGHTLY_RUNNER=chain
    cd backend && .venv/bin/python -m app.jobs.nightly weekly
    cd backend && .venv/bin/python -m app.jobs.nightly daily --dry-run   # the order it would run, nothing run

`NIGHTLY_RUNNER=script` (default) leaves `scripts/scheduled/daily.sh` and `weekly.sh` exactly as before.
`NIGHTLY_RUNNER=chain`:
- the chain takes the cross-process price-jobs lock (app/jobs/lock.py) before its first step, waiting up to
  `LOCK_WAIT_S` for a catch-up or recalculation the backend is running; the backend's catch-up and
  recalculation then skip while the chain holds it, and try again on their next check;
- each step is the same `python -m <module>` as in the shell script, its output going to the same log, and a
  failed step is logged and the chain goes on, as the script does;
- steps run through app/orchestration/runner.run_dag. With `NIGHTLY_MAX_WORKERS=1` (default) that is exactly the
  script's order. With more, the steps declared independent below run beside the price chain; each step is then
  also stopped at its `deadline_s` (the script has no time limit, so neither does one worker).

Dependencies: the price chain keeps today's order step by step (each reads what the ones before wrote, and
which of them it needs has not been audited one by one). Only three steps are declared independent: the broker
imports (portfolio), macro/FPI/news and company KPIs read and write none of the price tables or the pages built
from them. The full-analysis step comes last and waits for everything.
"""
from __future__ import annotations

import argparse
import subprocess
import sys
import time
from datetime import datetime
from functools import partial
from pathlib import Path

from app.config import config
from app.jobs.lock import held
from app.logger import logger
from app.orchestration import runner
from app.orchestration.tasks import PipelineContext, TaskSpec
from app.jobs import free_models  # every step on the free models only (user, 2026-12-06)

BACKEND = Path(__file__).resolve().parents[2]
LOCK_WAIT_S = 3 * 3600          # a catch-up runs the price steps with up to an hour each
HOUR = 3600

# (module and arguments as in the shell script, depends on, time limit with more than one worker)
_PRICE_CHAIN = ["app.prices.runner", "app.fundamental.results.runner", "app.fundamental.results.estimates", "scripts.refresh_price_scores",
                "app.canslim.runner", "app.technical.stages.runner", "app.technical.trendlines.runner", "app.technical.bollinger.gapfill", "app.technical.bollinger.yahoo_bars", "app.technical.bollinger.scan", "app.technical.mtf.scan",
                "app.technical.elliott.scan", "app.technical.setups.scan",
                "app.markets.structure.runner", "app.technical.opportunities.structure_job", "app.technical.opportunities.build --snapshot",
                "app.markets.daily.runner", "app.convergence.runner"]
_INDEPENDENT = {"app.portfolio.nightly": 2 * HOUR, "app.markets.macro.runner": HOUR, "app.fundamental.company_kpis.runner": 4 * HOUR}


def _daily() -> list[tuple[str, tuple[str, ...], float]]:
    order = ["app.portfolio.nightly", *_PRICE_CHAIN, "app.markets.macro.runner", "app.fundamental.company_kpis.runner",
             "app.fundamental.results.full_analysis"]
    out = []
    for name in order:
        if name in _INDEPENDENT:
            out.append((name, (), _INDEPENDENT[name]))
        elif name in _PRICE_CHAIN:
            i = _PRICE_CHAIN.index(name)
            out.append((name, (_PRICE_CHAIN[i - 1],) if i else (), 2 * HOUR))
        else:                                                   # the full analyses: after everything
            out.append((name, tuple(n for n, _, _ in out), 8 * HOUR))
    return out


DAILY = _daily()
# weekly.sh, one after another as written (Sunday 09:00)
_WEEKLY = ["app.fundamental.risk.runner --sebi --read-orders --credit --months 2 --refresh-decisions",
           "app.ingestion.estimate_revisions_client", "app.ingestion.nse_mcp.runner --actions", "app.prices.runner --shares",
           "scripts.update_ipo_universe", "scripts.refresh_nifty_lists", "app.technical.trendlines.backtest", "app.technical.elliott.backtest", "app.technical.setups.history --save",
           "app.technical.bollinger.maintain"]
WEEKLY = [(name, (_WEEKLY[i - 1],) if i else (), 4 * HOUR) for i, name in enumerate(_WEEKLY)]
CHAINS = {"daily": DAILY, "weekly": WEEKLY}


def _now() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def _step(module: str, timeout: float | None, results: list, ctx: PipelineContext) -> None:
    """One step as its own process, output to this process's stdout/stderr (the launchd log). Never raises: a
    failed step is recorded and the chain goes on, as the shell script did."""
    print(f"--- {_now()} {module}", flush=True)
    started = time.monotonic()
    try:
        code = subprocess.run([sys.executable, "-m", *module.split()], cwd=BACKEND, env=free_models.env(), timeout=timeout).returncode
        outcome = "ok" if code == 0 else f"exit {code}"
    except subprocess.TimeoutExpired as e:
        outcome = f"stopped at its {float(e.timeout or 0):.0f} s limit"
    except Exception as e:  # noqa: BLE001
        outcome = f"could not start: {e}"
    elapsed = round(time.monotonic() - started, 1)
    results.append({"step": module, "outcome": outcome, "seconds": elapsed})
    if outcome != "ok":
        logger.warning("nightly chain: step failed", step=module, outcome=outcome)


def specs(chain: list, results: list, workers: int) -> list[TaskSpec]:
    return [TaskSpec(name, partial(_step, name, deadline if workers > 1 else None, results), deps=deps,
                     deadline_s=deadline if workers > 1 else 24 * HOUR, parallel_safe=True)
            for name, deps, deadline in chain]


def run(which: str = "daily", workers: int | None = None, lock_wait_s: float = LOCK_WAIT_S, lock_dir=None) -> dict:
    chain = CHAINS[which]
    workers = max(1, workers or config.nightly_max_workers)
    results: list[dict] = []

    def waiting(holder):
        print(f"=== {_now()} waiting for the price-jobs lock (held by {holder or 'unknown'})", flush=True)

    started = time.monotonic()
    with held(f"{which} chain", wait_s=lock_wait_s, directory=lock_dir, on_wait=waiting) as got:
        if not got:   # something has held it for hours: run anyway, as the script always did, and say so
            print(f"=== {_now()} price-jobs lock still held after {lock_wait_s / 3600:.1f} h; running without it", flush=True)
            logger.warning("nightly chain: ran without the price-jobs lock", chain=which, waited_s=lock_wait_s)
        runner.run_dag(specs(chain, results, workers), PipelineContext(), max_workers=workers)
    failed = [r for r in results if r["outcome"] != "ok"]
    summary = {"chain": which, "workers": workers, "locked": got, "steps": len(results), "failed": failed,
               "seconds": round(time.monotonic() - started, 1)}
    print(f"=== {_now()} {which} chain: {len(results)} steps, {len(failed)} failed"
          + "".join(f"\n    {r['step']}: {r['outcome']}" for r in failed), flush=True)
    logger.info("nightly chain finished", **{k: v for k, v in summary.items() if k != "failed"}, failed=[r["step"] for r in failed])
    return summary


def main() -> None:
    ap = argparse.ArgumentParser(description="Run the nightly or weekly job chain under the price-jobs lock.")
    ap.add_argument("chain", choices=sorted(CHAINS))
    ap.add_argument("--workers", type=int, help="default NIGHTLY_MAX_WORKERS (1: the shell script's order)")
    ap.add_argument("--dry-run", action="store_true", help="print the order and dependencies; run nothing")
    args = ap.parse_args()
    if args.dry_run:
        for name, deps, deadline in CHAINS[args.chain]:
            print(f"{name:55s} after: {', '.join(deps) or '-'}")
        return
    run(args.chain, args.workers)


if __name__ == "__main__":
    main()
