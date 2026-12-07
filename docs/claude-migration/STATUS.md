# Status (2026-12-06)

## Working rules (from the user)
- **Ask before every live Claude API call**, with the calls, models, expected tokens and cost (2026-12-05).
- Phase by phase; each phase or batch needs the user's explicit approval before it starts.
- No live Claude calls, production data changes or git tags without approval. Nothing is committed yet.
- **`LLM_PRIMARY=groq` in production since 2026-12-07** (user: "remove claude from llm primary"; backup backend/.env.bak-20261207-094531-before-groq). Before that, **`LLM_PRIMARY=claude` in production from 2026-12-06** (user's instruction; line appended to backend/.env, backup of the
  previous file in the session scratchpad). Rollback: set `groq` and restart. Tests pin `groq` in `tests/conftest.py`.
- The backend's `ANTHROPIC_API_KEY` lives in `backend/.env` and is passed to the SDK explicitly. Never export
  it in a shell: Claude Code (the CLI, on the user's claude.ai subscription) would then bill the API.
- NSE first for anything NSE publishes; Screener for statements (ROCE from Screener only).
- Gold values: Screener first where Screener carries the field; otherwise the company's own documents
  with the page. Exact factual values are required.

## Phases
| Step | State | Notes |
|---|---|---|
| 0 Baseline + bench | Done | 5 stocks (HDFCBANK, INFY, MARUTI, HINDUNILVR, PTCIL) replay IDENTICAL; production untouched |
| 1a Adapter | Done | `ask()`, `extract_json()`, failure policy, hard deadlines, pricing, 39 tests |
| Live smoke | Done | 4 calls, $0.0026 |
| 1b Haiku pilot: brand extraction | Done | |
| 1c Opus pilot: AI analysis | Done | User accepted output; effort set to **medium** |
| 1d Review | Done | |
| 1e-1 Earnings-call KPIs + bank OCR | Done | Sources switched BSE -> NSE (user asked) |
| 1e-2 Annual-report areas + quarterly KPIs | Done, **gate passed** | 18/18 on value + basis, twice |
| 1e-3 Guidance/topics, BIE entities/segments/measures, screen filters | Done | |
| 1e-4 Opus: bie/editorial, framework/explain, chat_agent `_llm_respond` | Done | all Opus outputs passed existing checks; ~$0.10; see METRICS.md |
| 1f Assistant tool loop | Done | Opus / low, strict tools, `ask_turn()`; 8/8 pilot messages right; $0.22 |
| 1g Company-KPI PDFs (Gemini -> Opus) | Done | Opus kept (user); 14/15 in-scope gold entries, 0 wrong; 9 entries out of scope (user); plans quote rule added (Claude only), HUL not re-run (user) |
| 1h Cleanup | Labels + usage doc done; **removals deferred** | Llama interpreter, `local_llm_client`, Ollama fallback and Gemini are today's "groq"-mode paths (brand extraction, guidance, client fallback, company KPIs): removing them would break rollback, so they wait for the switch to "claude" + rollback drill |
| Rollback drill (LLM_PRIMARY=groq on bench) | Done, **passed** | replay of 5 stocks: analysis + stages identical to Phase 0, no Claude request; other differences = approved fixes (`docs/development/rollback-runbook.md`) |
| Phase 2 Deterministic validation (shadow) | Done; **on in production** (2026-12-05, user approved) | migration 0076 applied to `screener`; `VALIDATION_MODE=record` in backend/.env; first run: 5 stocks, 0 REJECT |
| Phase 3 Claude Code foundation | Built; hooks proven live | `.claude/{settings.json,agents,hooks,skills}`, CLAUDE.md, `docs/architecture/agent-orchestration.md`; 25 hook tests; CLI check (user approved): Haiku 5.5 OK (48.5K cache-write + 4 output tokens, Pro plan); Opus 5.5 needs Claude Code >= 2.1.280: **updated to 2.1.337** (user approved, 2026-12-05) |
| Phase 4 DAG runner (sequential semantics) | Done, **equivalence passed** | 47 tasks (`app/fundamental/pipeline/full_analysis_tasks.py`, bodies in orchestrator.py), `app/orchestration/`; `PIPELINE_RUNNER` default sequential; both runners identical to the old function on 5 stocks |
| Phase 5 Parallel retrieval (lanes + Redis leases) | Built; bench replay passed at 2 and 4 workers | `app/orchestration/{leases,runner}.py`; production still `PIPELINE_RUNNER=sequential`, 1 worker; **each ramp step needs approval** |
| Phase 6 Opus advisory verifier + assistant conditions | Built; 1,498 tests pass; **pilot passed** (user approved; $0.26): advisor 3 stocks, assistant 4 messages; advisor stays `off` in production | `app/fundamental/validation/advisor.py` behind `VALIDATION_ADVISOR` (default `off`); `app/agents/assistant/{arg_guard,freshness}.py`; limits 3 tools per reply, 8 per message; figure check; 24-hour reuse; descriptions rewritten |
| Phase 7 Benchmark + drill + rollout | Groq-mode benchmark **passed** (median 138 s → 85 s, −39%, outputs identical); full rollback drill **passed** (bench); Claude-mode benchmark awaits spend approval; rollout steps each need approval | `scripts/benchmark_full_analysis.py` (bench, recorded request times, `--llm-primary claude --live-host api.anthropic.com [--advise]`); Claude Code updated to 2.1.337 (Opus 5.5 in the CLI) |
| Production switch back: LLM_PRIMARY=groq | **Done 2026-12-07** (user) | nothing calls Claude by default any more; Claude only if the line is set back to claude |
| Production switch: LLM_PRIMARY=claude | **Done 2026-12-06** (user), reverted 2026-12-07 | every migrated site now calls Haiku/Opus first, Groq as fallback; takes effect at the next backend start; nightly company-KPI reads and full analyses are billed |
| Company KPIs back on Gemini | **Done 2026-12-06** (user) | the first nightly run in Claude mode spent the $20 API balance (70 Opus calls, 28 filings read, 1,780 due) before the balance ran out; `COMPANY_KPI_READER` (default `gemini`) now keeps this step on the free Gemini reader whatever `LLM_PRIMARY` says; Opus only with `COMPANY_KPI_READER=claude` and `LLM_PRIMARY=claude`, by user approval |
| Scheduled jobs on free models | **Done 2026-12-06** (user) | every step of the launchd daily/weekly jobs, the nightly chain and the backend's catch-up/recalculation runs with `LLM_PRIMARY=groq COMPANY_KPI_READER=gemini` (`app/jobs/free_models.py`, `scripts/scheduled/_common.sh`); `LLM_PRIMARY=claude` in `.env` now applies only to what the user starts in the app; tests `tests/platform/test_scheduled_free_models.py` |
| Phase 8 Nightly chain | Built; 13 tests; full suite 1,540 pass; **not switched on** (`NIGHTLY_RUNNER=script`, production unchanged) | `app/jobs/lock.py` (fcntl price-jobs lock, freed by the kernel if the holder dies), `app/jobs/nightly.py` (daily + weekly chains on `run_dag`, same `python -m` steps, failed step logged and chain goes on); `daily.sh`/`weekly.sh` switch to it only when `.env` has `NIGHTLY_RUNNER=chain`; backend catch-up and recalculation take the lock in chain mode (skip and retry while a chain holds it); `NIGHTLY_MAX_WORKERS` 1 = today's order; >1 runs portfolio, macro and company KPIs beside the price chain (each step then time-limited) |

## Migrated call sites (all keep today's path when llm_primary="groq")
| Site | Tier / effort | Schema |
|---|---|---|
| `fundamental/interpretation/brand_extraction.py` | Haiku / low | `schemas/brands.py` (+ verbatim-name check) |
| `fundamental/pipeline/orchestrator.py::_run_ai_analysis` | Opus / medium, streamed | `schemas/ai_analysis.py` |
| `ingestion/earnings_call_client.py` (IT, fintech, FMCG) | Haiku / low | `schemas/earnings_call.py` |
| `ingestion/banking_ingestion.py` (results PDF) | Haiku / low | `schemas/bank_filing.py` |
| `ingestion/annual_report_ingestion.py` (13 areas) | Haiku / low, 40K chars | built from each prompt (`schemas/prompt_fields.py`) |
| `ingestion/quarterly_operating_metrics_ingestion.py` (19 areas) | Haiku / low | built from each prompt |
| `fundamental/interpretation/guidance_extraction.py` (guidance, topics) | Haiku / medium | `schemas/batch3.py` (enums) |
| `fundamental/bie/entities_llm.py`, `fundamental/bie/llm_assist.py` (segments, measures) | Haiku / low | `schemas/batch3.py` |
| `agents/chat_agent.py::_llm_extract_filters` | Haiku / low | `schemas/batch3.py::ScreenFilters` |
| `fundamental/bie/editorial.py::write_narrative` | Opus / high | `schemas/batch3.py::EditorialNarrative`; evidence-number check kept; cache key `claude-...`; fallback prose rejected |
| `fundamental/framework/explain.py::explain` | Opus / medium | `DecisionExplanation`; classification-consistency check kept; key names the model |
| `agents/chat_agent.py::_llm_respond` | Opus / low | plain text, with conversation history (`ask(history=...)`) |
| `fundamental/company_kpis/extract.py::read_pdf` | Opus / medium (`CLAUDE_TIER`) | `schemas/company_kpis.py::DeckReading`; PDF document block, cached across the 2 passes; first 60 pages, split under 20 MB; clean() page checks kept; runner skips the 18 MB Gemini limit in Claude mode and records pages_read |
| `agents/assistant/chat.py::reply` (tool loop) | Opus / low | `tools.ANTHROPIC_TOOLS` (strict, from `SCHEMAS`); `client.ask_turn()`; Groq loop only if no tool ran |

## Phase 2: deterministic validation (app/fundamental/validation/)
- Checks (Screener lines, per statement type and period, last 5 years): balance sheet both sides (banks with
  deposits), cash flow, P&L (operating or financing form), 4 quarters vs year (never REJECT); prices (OHLC
  order, positive, volume, duplicates, staleness); plus the older `_validate_metrics` and `report_check`.
- Bands, rounding (0.5 crore per figure, min 1) and statuses as in the plan; unknown unit -> REJECT
  unit_mismatch; a missing line -> WARNING not_checkable.
- Runs after the report check in its own session; changes no stage or output (verified by replay).
- `uv run python -m app.fundamental.validation.gate --symbols X[,Y] [--dry-run]`; results in `fa_verification_results`.

## Phase 6: advisor and assistant conditions
- **Advisor** (`app/fundamental/validation/advisor.py`): one Opus call (medium effort, schema `Advice`, no tools) per analysis with
  non-PASS findings (at most 30, REJECTs first). Answers per finding: `likely_cause` and `suggested_action` from fixed
  lists, confidence, explanation. Stored in that finding's `details["advisor"]` in `fa_verification_results`; the
  schema has no status or value field (extra fields refused) and the code checks every status is unchanged. An
  explanation quoting a number it was not sent is dropped. `refetch_source` on a statement check plans one re-fetch
  (`REFETCH` map), recorded only: in `record` mode nothing runs it. Groq may answer (marked `used_fallback`).
  Switch: `VALIDATION_ADVISOR=on` (default off); CLI: `uv run python -m app.fundamental.validation.gate --symbols X --dry-run --advise`.
- **Assistant** (`app/agents/assistant/`): `arg_guard.py` checks every tool call's arguments against the tool's schema
  (both loops); at most 3 tool calls run from one model reply and 8 per message; a reply whose figures no tool or
  earlier message gave is sent back once with an `[app check]` note, then shown with "(Not from the app's data: ...)";
  `freshness.py` ends the reply with "(data as of ...)" written by the code (prices 4 days, scores 4, full analysis
  30); `run_full_analysis` reuses a finished analysis under 24 hours old unless `again=true`; descriptions say when
  to use, when not, what returns, side effects.

## How to run things
```bash
cd backend
source scripts/bench_env.sh            # bench DB screener_bench, fa_bench: prefix, read-only MinIO, reports/bench/
scripts/bench_reset.sh reset           # restore screener_bench from screener_bench_seed (~11 s)
caffeinate -i uv run python scripts/baseline_capture.py run --mode record|replay --out reports/baseline/<date> [--stocks ..] [--label X --live-host api.anthropic.com --llm-primary claude]
uv run python scripts/baseline_capture.py compare --out reports/baseline/<date> --against replay
uv run python scripts/idempotency_audit.py --out reports/baseline/<date>/idempotency
uv run python scripts/dedupe_metric_ledger.py [--apply [--confirm-database screener]]
uv run pytest tests -q                  # run WITHOUT bench_env in the shell
```
Batch-2 gate: `uv run python scripts/gates/annual_report_gate.py --pdfs reports/baseline/2026-12-05/gold_docs`
(on the bench; runs the real `ingest_annual_report` in Claude mode for the five archived reports and scores the
stored rows against `tests/gold/extracted_fields/`). Source PDFs and FY2026 results XBRL used for the gold
sets are kept in `reports/baseline/2026-12-05/gold_docs/` (gitignored).

## Open items
- Rate limit: Groq's daily token budget was exhausted on 2026-12-05 (retry-after ~891 s); the GPT-OSS path
  stalls or falls back to local Llama on most calls.
- Still open from the user: two wrong "Ujala" brand rows in production (ENGINERSIN, GPTHEALTH); whether group
  companies count as brands.
- Technical chat (`chat_agent._llm_respond`): Opus reply said "Arguably the healthier setup"; user decided
  (2026-12-05) to leave the prompt as it is.
- HUL deck: the FMCG locator finds no page (locator gap, both models).
- Test `tests/technical/tradingview_screener/test_screeners.py::test_bond_returns_data` fails before and after
  (TradingView returns 10 rows, test expects 5): unrelated.
