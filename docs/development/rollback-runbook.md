# Rollback runbook (Claude migration)

Written for whoever has to undo part of the Claude migration, possibly in a hurry. Each switch below is
independent. Production runs today with `LLM_PRIMARY=claude` (since 2026-12-06) and `VALIDATION_MODE=record`; every
other switch is in its "old" position.

## Switches

| What | Setting (backend/.env) | Old behaviour | New behaviour |
|---|---|---|---|
| Model provider | `LLM_PRIMARY` | `groq` (until 2026-12-06) | `claude`: Haiku for extraction, Opus for reasoning, Groq as fallback |
| Deterministic validation | `VALIDATION_MODE` | `off` | `record` (production since 2026-12-05): results stored in `fa_verification_results`, nothing acts on them |
| Full-analysis runner | `PIPELINE_RUNNER` | `sequential` (default) | `dag`: the same tasks scheduled over their dependency graph; one worker (`PIPELINE_MAX_WORKERS=1`) runs the same order |
| Opus advisory verifier | `VALIDATION_ADVISOR` | `off` (default) | `on`: one Opus call per analysis with non-PASS findings; advice stored in `details["advisor"]`, statuses never changed |
| Parallel ingest | `PIPELINE_MAX_WORKERS` | `1` | `2` or `4` (with `PIPELINE_RUNNER=dag`): the sector ingest steps run side by side under Redis lane leases (`<prefix>lim:<lane>`); Redis down means one task per lane per process |
| Nightly/weekly chains | `NIGHTLY_RUNNER` (+ `NIGHTLY_MAX_WORKERS`) | `script`: `daily.sh`/`weekly.sh` run their lines | `chain`: the same steps via `app/jobs/nightly.py` under the price-jobs lock (`backend/.locks/price_jobs.lock`), which the backend's catch-up and recalculation also take; delete the line (or set `script`) to undo, no restart needed for the scripts (the backend needs one for its side) |

After changing `backend/.env`, restart the backend (`uv run uvicorn app.main:app --port 3002`).

### Back to Groq
1. Set `LLM_PRIMARY=groq` in `backend/.env` and restart.
2. Every migrated call site then takes its previous path (Groq GPT-OSS, local Llama for brands, Gemini for
   company KPIs). No data needs changing: rows written in Claude mode stay valid.
3. Keep the local Llama, Ollama and Gemini settings in place: they are part of this path.

### Validation off
Set `VALIDATION_MODE=off` and restart. To remove the table as well (bench first):
`cd backend && uv run alembic downgrade 0075`; re-apply with `uv run alembic upgrade head`.

## Drill log
The recorded runs these drills compared against (`backend/reports/baseline`, `backend/reports/benchmark`) were deleted on 27 Dec 2026 at the user's request. The switches
above still work; repeating a drill needs a new recording (`scripts/baseline_capture.py run --mode record`), whose model calls need the user's approval.

### 2026-12-05: LLM_PRIMARY=groq, bench, SOURCE_REPLAY (five stocks)
Command (bench environment):
```bash
cd backend && source scripts/bench_env.sh
caffeinate -i uv run python scripts/baseline_capture.py run --mode replay --out reports/baseline/2026-12-05 \
    --label rollback_drill --llm-primary groq
uv run python scripts/baseline_capture.py compare --out reports/baseline/2026-12-05 --against rollback_drill
```
Result, against the Phase 0 baseline (`reports/baseline/2026-12-05/comparison_rollback_drill.json`):
- **analysis.json and stages.json identical for all five stocks** (HDFCBANK, INFY, MARUTI, HINDUNILVR,
  PTCIL): scores, metrics, AI analysis and every stage unchanged.
- **No request to api.anthropic.com** in any trace: Groq mode makes no Claude call.
- Every remaining difference comes from a fix the user approved during the migration, which applies in both
  modes:
  - ledger rows: identical rows are refreshed instead of copied (fewer rows, UPDATE instead of INSERT);
    PTCIL's lakh amounts converted to crore (591.27 lakh stored as 5.91 crore); annual-report locator and
    prompt fixes (new calculated rows, different Groq prompt text);
  - Yahoo tables (analyst consensus, corporate actions, earnings calendar for HUL and INFY): stored now; the
    insider-activity fault used to stop the steps after it;
  - requests missing from the Phase 0 recording: only the NSE endpoints that replaced BSE (results data,
    announcements, transcripts) and Groq prompts whose text the locator and prompt fixes changed.

### 2026-12-05: full drill (Phase 7), bench
1. **Runner back to sequential**: the benchmark's five sequential runs (groq mode, recorded request times) are
   identical to the Phase 4 and Phase 5 replays (analysis, stages, tables; verification row ids masked), and
   identical in outputs to the same stocks under DAG with 4 workers.
2. **LLM_PRIMARY=groq**: those runs made 0 live requests and no Claude request.
3. **Migration 0076 down and up**: `alembic downgrade 0075` on `screener_bench` removed
   `fa_verification_results`; a PTCIL replay with `VALIDATION_MODE=off` completed with the trace identical to the
   pre-Phase-2 rollback drill. Its one table difference (valuation market cap 43,796.0 vs 43,859.4) comes from the
   day-cached market-cap list in `fundamental/framework/valuation.py` (single-stock vs five-stock process; FINDINGS.md), not
   the downgrade. `alembic upgrade head` restored the table; a PTCIL replay with validation on was identical to
   the downgraded run in analysis, stages, tables and trace, plus its 93 PASS rows.

### 2026-12-05: PIPELINE_RUNNER=sequential and =dag, bench, SOURCE_REPLAY (five stocks)
Both runners replayed the five stocks and were compared with the old single-function pipeline's replay
(`phase2_replay`): analysis, stages, tables and every trace event identical (only the validation column's new
name differs). Switching between the two runners is therefore a no-op with one worker; `sequential` is the
rollback position.

### 2026-12-05: PIPELINE_RUNNER=dag with PIPELINE_MAX_WORKERS=2 and =4, bench, SOURCE_REPLAY (five stocks)
Against the 1-worker DAG run: analysis, stage order and tables identical; every trace event present (as a
multiset, ids masked) plus one orchestration agent-run row; 429s unchanged. Back to `PIPELINE_MAX_WORKERS=1` (or
`PIPELINE_RUNNER=sequential`) to undo; leftover lease keys expire on their own within 90 s.
