# Fundamental screener

Personal equity-research app for Indian listed companies: FastAPI backend (`backend/`, port 3002,
`uv run uvicorn app.main:app --port 3002`), React/Vite frontend (`frontend/`, port 5174), Postgres in Docker
(`screener-postgres`, host port 5434), Redis (6380, key prefix `fa:`), MinIO (9092). See `HOW_TO_RUN.md`.

The app has three sides, picked at the top middle: Investing, Trading and F&O (`frontend/src/daylight/WorkspaceSwitch.tsx`).
F&O is the user's options app, copied in on 23 Dec 2026: `backend/app/fno/` (at `/api/fno`, owner only), `frontend/src/pages/fno/`, data in
`backend/data/fno/` (not in git). Change it here only; the old folder is a backup. Its bot (`app/fno/paper`) is never started.
A job of its own saves NSE's NIFTY and BANKNIFTY option prices every minute into `backend/data/fno/minutes.sqlite` (`app/fno/marketdata/record.py`,
user 24 Dec 2026); it is separate from the nightly job.
Background jobs start their steps through `app/jobs/steps.py` (low priority, free models, kept in `cache/jobs.sqlite`) and are shown on the Jobs page;
describe a new step in `app/jobs/catalogue.py`.

## Claude migration (in progress)
The app's model calls are moving from Groq GPT-OSS to Claude (Haiku for extraction, Opus for reasoning),
phase by phase with the user's approval. **Read `docs/claude-migration/` first**:
- `STATUS.md`: where each phase stands, user decisions, how to run the bench and gates, what is next
- `FINDINGS.md`: bugs found and fixed, production issues, design decisions
- `METRICS.md`: pilot and gate results, accuracy against the gold sets, cost
Rollback steps: `docs/development/rollback-runbook.md`.

## Standing rules
- One phase or batch at a time, each with the user's explicit approval; no production data changes, commits
  or git tags without it.
- **Before every live Claude API call** (pilot, gate, smoke test, benchmark), ask the user, giving the calls,
  models, expected input/output tokens and expected cost. A phase approval does not cover the spend in it.
- `LLM_PRIMARY=groq` in production since 2026-12-07 (user: "remove claude from llm primary"); it was `claude` from
  2026-12-06. Every migrated site keeps both paths, so switching back is the one `.env` line (local Llama, Ollama and
  Gemini stay). Tests pin groq (`tests/conftest.py`).
- Never export the backend's `ANTHROPIC_API_KEY` in a shell: Claude Code runs on the user's claude.ai login
  and would switch to API billing.
- NSE first for anything NSE publishes, except P/E and promoter holding: those, ROCE and ROE are the figures Screener
  prints (user, 23 Dec 2026). Screener for statements; credit ratings never affect scores.
- **Kite** (Zerodha's API) is read by three modules only, all held to `app/portfolio/kite_rules.py`: Zerodha's limits on requests, the shared queue for
  a key, days per request, when a login has ended. Never call Kite from anywhere else, and add no path that writes. `tests/platform/test_kite_rules.py` guards it.
- **Consolidated only** (user, 23 Sep and 26 Dec 2026): every statement figure is the consolidated one from Screener. Standalone only when
  the user asks for it, or when the company has no current group accounts, and then said so. MUST be read with
  `app/fundamental/consolidated.py` (`read`, `read_many`, `basis_of`, `choose`), in code and when answering a question:
  `cd backend && uv run python -m app.fundamental.consolidated LCL pnl_sales bs_ratio_roce_percent`. Never choose a side in another module,
  never fall back to standalone because the history is short. `tests/platform/test_consolidated_only.py` guards it; a new exception needs the user's yes.
- Exact factual values: gold sets in `backend/tests/gold/` (verified against page text, NSE XBRL, Screener).
- Never recommend individual stocks. Never place, change or cancel orders; brokers and portfolios are read only.

## Switches (backend/.env)
- `LLM_PRIMARY`: `groq` | `claude`. Applies only to what the user starts in the app: scheduled jobs, the nightly
  chain and the backend's catch-up/recalculation always run `groq` (free models; `app/jobs/free_models.py`, user 2026-12-06).
- `COMPANY_KPI_READER`: `gemini` (default) | `claude` (Opus, billed; needs the user's approval).
- `VALIDATION_MODE`: `record` (production) | `off`. Results in `fa_verification_results`
  (`uv run python -m app.fundamental.validation.gate --symbols X --dry-run`).
- `VALIDATION_ADVISOR`: `off` (default) | `on`: Opus advice on non-PASS findings, one billed call per analysis.
- `NIGHTLY_RUNNER`: `script` (default) | `chain`: nightly/weekly steps via `app/jobs/nightly.py` under a cross-process
  lock shared with the backend's catch-up (`--dry-run` prints the order). `NIGHTLY_MAX_WORKERS` 1 = today's order.

## Commands
```bash
cd backend && uv run pytest tests -q                       # run WITHOUT bench_env in the shell
cd backend && uv run pytest ../.claude/hooks/tests -q      # the Claude Code hooks
cd backend && source scripts/bench_env.sh                   # bench DB, bench Redis prefixes, read-only MinIO
cd backend && scripts/bench_reset.sh reset                  # bench DB back to its seed
cd backend && uv run alembic upgrade head                   # check the target DB name first
cd frontend && npx tsc --noEmit -p .
```

## Research sessions in Claude Code
`claude --agent research-orchestrator` coordinates `data-retriever` (Haiku, NSE MCP read-only) and
`retrieval-verifier` (Opus). One level of delegation; NSE MCP calls are paced by a hook; write-type broker and
chart tools are denied. Details: `docs/architecture/agent-orchestration.md`; skills `mcp-retrieval` and
`full-analysis-pipeline`.

## Context
- `/compact` at a phase boundary or once a long tool output has been summarised; `/clear` between unrelated
  tasks. Durable facts belong in `docs/claude-migration/` or memory, not in the conversation.
- A research session's `.claude/runs/handoff.json` is re-injected at the next start only if the branch and
  commit still match and it is under 24 hours old.
