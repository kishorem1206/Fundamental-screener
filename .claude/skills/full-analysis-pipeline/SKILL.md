---
name: full-analysis-pipeline
description: How the app's full analysis of a stock runs (backend/app/fundamental/pipeline/orchestrator.py), its stages, where each figure comes from, how to run one safely on the bench, and the switches (LLM_PRIMARY, VALIDATION_MODE). Use when changing, debugging, benchmarking or explaining a full analysis.
---

# Full analysis pipeline

`backend/app/fundamental/pipeline/orchestrator.py` runs one stock's analysis sequentially (Phase 4 of the Claude migration
plan will move it to a DAG runner with the same order first).

## Stages, in order
Data collection (Screener statements, NSE quote and filings, Yahoo extras) -> ingestion of filings (annual
report areas, quarterly KPIs, earnings calls, bank results) -> metric calculation -> scores -> sector and peers ->
risks and catalysts -> AI analysis (Opus in Claude mode, Groq otherwise) -> framework scores -> report check ->
deterministic validation (shadow, `backend/app/fundamental/validation/`) -> report generation.

## Sources (user rules)
NSE first for anything NSE publishes; Screener for statements; ROCE only from Screener; credit ratings shown
in the editorial report only, never in a score. Every extracted number must be printed in its source
(`backend/app/fundamental/validation/grounding.py`).

## Switches (backend/.env)
- `LLM_PRIMARY`: `groq` (production today) or `claude`. Rollback steps: `docs/development/rollback-runbook.md`.
- `VALIDATION_MODE`: `record` (production since 2026-12-05) or `off`.

## Running one safely
Never on production for experiments. Use the bench:
```bash
cd backend && source scripts/bench_env.sh       # bench DB, bench Redis prefixes, read-only MinIO
scripts/bench_reset.sh reset
caffeinate -i uv run python scripts/baseline_capture.py run --mode replay --out reports/baseline/<date> --stocks MARUTI --label <name>
```
Replay serves every source answer from the recorded cassette, so a difference can only come from code.
Any run that would call Claude needs the user's approval first, with the expected tokens and cost.
