# Project structure: current state (audit of 6 Dec 2026)

Read-only audit of the repository at `main` plus the uncommitted working tree. Nothing in the application was moved,
renamed, edited, rebuilt or installed. Every relationship below was taken from import statements, router registration,
`python -m` strings, file paths in code, and the frontend's import graph. Where a claim could not be verified it says so.

Companion documents: `PROJECT_STRUCTURE_PROPOSED.md` (target layout) and `PROJECT_STRUCTURE_REORGANIZATION_PLAN.md`
(how to get there safely).

## Contents
1. Scope and counts
2. Architecture summary
3. Directory tree
4. Backend breakdown (by category)
5. Frontend breakdown (by category) and page-to-file map
6. Execution flows (with diagrams)
7. Dependencies and coupling
8. Organisational problems
9. Areas of uncertainty
10. File-by-file inventory (all 1,424 files)

---

## 1. Scope and counts

| What | Count |
|---|---|
| Files inventoried one by one | **1,424** in **162** directories |
| Generated output folders, summarised at folder level only (not hand-written) | `backend/reports/` 2,245 files (baseline 1,781, benchmark 80, bench 5, `.narratives` 17, `.pending-model-steps` 14, plus 188 PDF, 155 HTML and 5 xlsx at its top level); `backend/cache/` 1,481 files (screener_profile 1,404, annual_reports 64) |
| Excluded entirely | `.git`, `node_modules`, `.venv`, `__pycache__`, `dist`, `dist-export`, `.pytest_cache`, `.ruff_cache`, `*.egg-info`, `.DS_Store` |
| Directories including generated ones | about 373 |
| Files tracked by git | 1,039 (`docs/` and `.claude/` are currently untracked; side projects and outputs are gitignored) |

| Area | Files | Lines (approx.) |
|---|---|---|
| `backend/app` | 576 `.py` (463 with a module docstring) + 23 data/template files | 97,800 |
| `backend/tests` | 167 (144 at top level, `technical/` 9, `gold/` 14) | 21,000 |
| `backend/alembic` | 78 (76 migrations 0001–0076) | 3,700 |
| `backend/scripts` | 32 | 10,600 (8,000 are seed JSON) |
| `frontend/src` | 137 | 27,800 |
| `Important md files` | 164 (109 under `Technical screener/`) | 96,000 |
| `Replit Equity-PDF-Renderer` (gitignored side project) | 149 | 14,900 |
| `Screener website/openscreener` (gitignored; **live dependency**) | 34 | 3,700 |
| `pdf-renderer` (gitignored) | 13 | 3,900 |
| `.claude`, `docs`, `containers`, root | 12 / 7 / 1 / 18 | |

## 2. Architecture summary

A single-user equity-research application for Indian listed companies.

- **Backend**: one FastAPI process (`backend/app/main.py`, port 3002). It serves 44 route modules under `/api/*`, one
  aggregated technical router under `/api/technical` (18 route modules), and an MCP server mounted at `/mcp`. Long work
  runs in daemon threads inside the API process (full analysis, deep report, live prices, catch-up) or as
  `python -m app.<module>` jobs launched by launchd (`backend/scripts/scheduled/daily.sh`, `weekly.sh`).
- **Storage**: Postgres 16 with pgvector (109 ORM tables in one `models.py`, 76 Alembic migrations), Redis (two key
  spaces: `fa:` for the app, `screener:` for the technical screener), MinIO for documents.
- **LLM**: `app/llm/client.py` is the main client (Groq GPT-OSS and local Ollama through the `openai` SDK, Claude
  through `ask`/`ask_turn`, chosen by `LLM_PRIMARY`). The assistant also builds its own OpenAI-compatible Groq client. The technical screener keeps its own provider wrapper (`app/technical/llm`), which today
  always builds the GPT-OSS provider. Gemini is used directly by `company_kpis`.
- **Agents**: inside the backend there is one agent system, an in-process message bus from the former standalone
  technical screener (`app/technical/agents`). The AI Assistant (`app/assistant`) is a fixed tool list that calls
  routes and services directly and uses `LLMChatAgent` for parsing. The Claude Code agents in `.claude/agents` are
  development and research tools, not backend code.
- **Frontend**: React 18 + Vite + Tailwind + Recharts (port 5174, `/api` proxied to 3002). There is no router:
  `App.tsx` keeps a `section` state and renders one of 14 pages. A second Vite build (`vite.export.config.ts`) bundles
  the dashboard and Editorial Report into one HTML file that the backend uses for the HTML export and the editorial PDF.
- **Domain shape**: about 45 top-level backend packages. Most are a feature (one page or one job) and follow the same
  internal pattern (`runner.py` job, `settings.py`, engine, `view.py` read model, route module in `app/routes`). The
  fundamental side (pipeline, calculations, sectors, framework, BIE deep report, reporting) is the largest and most
  interconnected part.

## 3. Directory tree

Directories that hold files, with direct file counts and line counts (`Replit Equity-PDF-Renderer`, `Screener website`
and `Important md files/Technical screener` subfolders collapsed).

```
./                                                              18 files    4,586 lines
.claude/                                                         2 files       83 lines
.claude/agents/                                                  3 files       93 lines
.claude/hooks/                                                   2 files      206 lines
.claude/hooks/tests/                                             1 files      151 lines
.claude/runs/.pace/                                              2 files        0 lines
.claude/skills/full-analysis-pipeline/                           1 files       35 lines
.claude/skills/mcp-retrieval/                                    1 files       39 lines
Important md files/                                             33 files   35,192 lines
Important md files/Sector analysis framework/                   22 files   39,649 lines
Important md files/Technical screener/                          12 files    7,696 lines
Replit Equity-PDF-Renderer/                                     13 files    5,787 lines
backend/                                                         6 files    1,855 lines
backend/alembic/                                                 1 files       48 lines
backend/alembic/versions/                                       76 files    3,629 lines
backend/app/                                                     5 files      441 lines
backend/app/assistant/                                           5 files      734 lines
backend/app/auth/                                                8 files      701 lines
backend/app/bench/                                               3 files      882 lines
backend/app/bie/                                                26 files    5,615 lines
backend/app/bie/report/                                          6 files    1,175 lines
backend/app/bollinger/                                          12 files    1,661 lines
backend/app/calculations/                                       13 files    4,604 lines
backend/app/calculations/balance_sheet_intelligence/            15 files    2,202 lines
backend/app/calculations/cash_flow_intelligence/                15 files    1,570 lines
backend/app/calculations/pl_intelligence/                       15 files    1,922 lines
backend/app/calculations/quarterly_intelligence/                 6 files      402 lines
backend/app/canslim/                                             3 files      261 lines
backend/app/company_kpis/                                        4 files      472 lines
backend/app/convergence/                                         5 files      471 lines
backend/app/daily/                                               6 files      847 lines
backend/app/data/                                                2 files      494 lines
backend/app/framework/                                          19 files    2,607 lines
backend/app/infrastructure/                                      1 files        1 lines
backend/app/infrastructure/database/                             4 files    3,153 lines
backend/app/infrastructure/redis/                                2 files       76 lines
backend/app/infrastructure/storage/                              2 files       94 lines
backend/app/ingestion/                                          35 files   10,509 lines
backend/app/interpretation/                                     14 files    2,395 lines
backend/app/interpretation/prompts/                              2 files      512 lines
backend/app/jobs/                                                3 files      229 lines
backend/app/llm/                                                 4 files    1,122 lines
backend/app/llm/schemas/                                         8 files      314 lines
backend/app/macro/                                               7 files      728 lines
backend/app/market/                                              9 files      719 lines
backend/app/mcp/                                                 2 files      725 lines
backend/app/metrics/                                             2 files    1,462 lines
backend/app/mtf/                                                 5 files      704 lines
backend/app/nse_mcp/                                             5 files      426 lines
backend/app/opportunities/                                       9 files    2,275 lines
backend/app/orchestration/                                       6 files      630 lines
backend/app/pipeline/                                            7 files    3,176 lines
backend/app/portfolio/                                          18 files    4,626 lines
backend/app/prices/                                             10 files    1,540 lines
backend/app/quick_analysis/                                     11 files    1,221 lines
backend/app/reporting/                                          15 files    4,604 lines
backend/app/reporting/fonts/                                     1 files        0 lines
backend/app/reporting/integrated/                                3 files      221 lines
backend/app/reporting/templates/                                 2 files      842 lines
backend/app/results/                                             5 files      423 lines
backend/app/risk/                                                7 files      968 lines
backend/app/routes/                                             45 files    5,896 lines
backend/app/screening/                                           4 files      409 lines
backend/app/sectors/                                            38 files    7,555 lines
backend/app/services/                                            5 files    1,912 lines
backend/app/sources/                                             2 files      178 lines
backend/app/stages/                                              5 files      670 lines
backend/app/technical/                                           2 files       41 lines
backend/app/technical/agents/                                   15 files    2,064 lines
backend/app/technical/data/                                      3 files      197 lines
backend/app/technical/data/tv_fields/                           10 files       10 lines
backend/app/technical/divergence/                                2 files      427 lines
backend/app/technical/indicators/                                4 files      146 lines
backend/app/technical/indicators/plugins/                        6 files      460 lines
backend/app/technical/infrastructure/                            1 files        1 lines
backend/app/technical/infrastructure/redis/                      2 files       59 lines
backend/app/technical/llm/                                       3 files       50 lines
backend/app/technical/llm/providers/                             3 files      143 lines
backend/app/technical/macd/                                      2 files      294 lines
backend/app/technical/mcp/                                       3 files       58 lines
backend/app/technical/mcp/adapters/                              4 files       56 lines
backend/app/technical/middleware/                                2 files       16 lines
backend/app/technical/routes/                                   19 files    1,170 lines
backend/app/technical/scoring/                                   2 files       90 lines
backend/app/technical/screening/                                 4 files      203 lines
backend/app/technical/services/                                 12 files    2,656 lines
backend/app/technical/shared/                                    5 files      245 lines
backend/app/technical/tradingview_screener/                      9 files    1,767 lines
backend/app/trendlines/                                          6 files      881 lines
backend/app/validation/                                          7 files      506 lines
backend/app/validation/checks/                                   4 files      269 lines
backend/scripts/                                                18 files    1,803 lines
backend/scripts/gates/                                           2 files      222 lines
backend/scripts/scheduled/                                       5 files       73 lines
backend/scripts/technical/                                       5 files      491 lines
backend/scripts/technical/seeds/                                 2 files    8,014 lines
backend/sector_frameworks/                                       1 files    1,639 lines
backend/tests/                                                 144 files   18,419 lines
backend/tests/gold/                                              1 files       52 lines
backend/tests/gold/company_kpis/                                 3 files      229 lines
backend/tests/gold/extracted_fields/                             5 files      427 lines
backend/tests/gold/financials/                                   5 files    1,378 lines
backend/tests/technical/                                         4 files      267 lines
backend/tests/technical/tradingview_screener/                    5 files      561 lines
containers/                                                      1 files       58 lines
docs/architecture/                                               1 files       45 lines
docs/claude-migration/                                           4 files      481 lines
docs/development/                                                2 files      100 lines
frontend/                                                       10 files    3,323 lines
frontend/src/                                                   14 files    2,624 lines
frontend/src/components/                                        40 files    9,832 lines
frontend/src/components/charts/                                 13 files      997 lines
frontend/src/components/daily/                                   5 files      839 lines
frontend/src/components/research/                                1 files      516 lines
frontend/src/components/sections/                               18 files    4,902 lines
frontend/src/portfolio/                                          4 files      775 lines
frontend/src/portfolio/pages/                                   25 files    3,989 lines
frontend/src/technical/                                          8 files      892 lines
frontend/src/technical/components/                               9 files    2,442 lines
pdf-renderer/                                                    6 files      862 lines
pdf-renderer/examples/                                           2 files      168 lines
pdf-renderer/src/                                                5 files    2,842 lines
Replit Equity-PDF-Renderer/** (collapsed)                      136 files    9,127 lines
Screener website/** (collapsed)                                 34 files    3,739 lines
Important md files/Technical screener/** (collapsed)            97 files   13,668 lines
```

## 4. Backend breakdown

Each category lists the files, what they do, how they relate, verified overlaps, and files with no clear home. A
category with nothing in it says so instead of inventing one.

### 4.1 Application entry points
| File | Role |
|---|---|
| `app/main.py` | FastAPI app. Lifespan: `register_technical_agents()`, `routes.fundamental.fail_interrupted()` (marks analyses left running by a restart as failed), starts `prices.live.feed` if `config.live_prices`, runs the MCP session manager; on shutdown stops the feed and closes DB and both Redis clients. Middleware order: `AuthMiddleware`, CORS, `CorrelationMiddleware`. Two exception handlers (`AppError` from the technical screener, generic 500). |
| `app/mcp/server.py` | MCP server (`mcp_server`, `mcp_asgi_app`) mounted at `/mcp`; exposes stored data to external AI clients. |
| `app/technical/router.py` | Builds `/api/technical` by including 18 route modules; `register_agents()` fills the agent registry. |
| `alembic/env.py` | Migration entry (imports `models.Base`). |
| 100+ `python -m app.…` modules | CLI/job entry points (column "Entry point" in the inventory). Scheduled ones are listed in §6.6. |
| `scripts/*.py` | Manual and scheduled scripts (`scripts.refresh_price_scores`, `update_ipo_universe`, `refresh_nifty_lists`, bench and gate scripts). |

### 4.2 API routes and routers
`app/routes/` has 44 route modules, each with one `APIRouter` and prefix `/api/<name>`, all included explicitly in
`main.py`. `app/technical/routes/` has 18 more under `/api/technical`.

| Use | Route modules (prefix, endpoint count) |
|---|---|
| Full analysis and its tabs | `fundamental` (/api/fundamental, 7), `pl_intelligence` (4), `balance_sheet_intelligence` (4), `cash_flow_intelligence` (5), `quarterly_intelligence` (1), `bank_roe` (1), `valuation` (3), `governance` (5), `company_summary` (1), `segments` (1), `brands` (1), `concall` (1), `broker_reports` (1), `analyst_consensus` (2), `history_charts` (1), `premium` (1), `yfinance_extended` (/api/yfinance, 5), `company_kpis` (2), `bie` (13), `banking_data` (/api/banking, 4), `documents` (2) |
| Screens and scores | `framework` (8), `company_scores` (1), `quick_scores` (2), `screening` (5), `sectors` (2), `canslim` (1), `stages` (8), `trendlines` (10) |
| Markets | `market` (11), `macro` (4), `daily` (3), `prices` (6), `nse` (3), `market_movers` (1), `ipo_issues` (1) |
| Portfolio | `portfolio` (40), `portfolio_analytics` (/api/portfolio/analytics, 17) |
| Platform | `health` (/health), `auth` (9), `admin` (17), `stocks` (5), `sources` (2), `voice` (1) |
| Technical (`/api/technical`) | `stocks`, `universes`, `quotes`, `indicators`, `fundamentals`, `screens`, `explain`, `rsi_momentum`, `rsi_divergence`, `macd`, `mtf`, `bollinger`, `opportunities`, `tv_screener` (/tv), `chat` (/chat), `admin` (/admin), `nifty_index` (/nifty), `health` |

Relationships and overlaps (verified):
- Routes are not thin. Several hold the read logic that other modules reuse: `html_export_service.build_export_bundle`
  calls about 15 route handler functions directly; `assistant/tools.py` imports `routes.framework` and
  `routes.fundamental`; `results/full_analysis.py`, `reporting/report_check.py`, `reporting/research_context.py` and
  `services/equity_pdf_service.py` import route modules. `routes/market.py` imports `routes/framework.py`;
  `routes/quick_scores.py` imports `routes/company_scores.py`.
- The Bollinger, RSI/MACD (mtf) and Opportunity pages are served from `app/technical/routes/` while their engines live
  in the top-level packages `app/bollinger`, `app/mtf`, `app/opportunities`. Stages and trendlines (also price-based)
  are served from `app/routes/`.
- The frontend never calls `/api/banking`, `/api/documents`, `/api/ipo-issues` or `/api/sources`. They are reachable
  by curl, MCP or admin use, so they are **not** proven dead.

### 4.3 Agents
| Location | What it is |
|---|---|
| `app/technical/agents/` (15 files) | In-process agents from the former standalone technical screener: `registry.py` (`AgentRegistry`), `message_bus.py` (`AgentMessageBus.dispatch(AgentTask)`), and agents `chat`, `classification`, `explanation`, `filter`, `fundamental`, `indicator`, `market_data`, `nifty_index`, `research` (stub), `scoring`, `universe`. Registered once at startup. |
| `app/assistant/` (5 files) | The AI Assistant: `chat.reply` runs a tool-calling loop over a fixed tool list (`tools.py`): Claude through `llm.client.ask_turn` when `LLM_PRIMARY=claude`, otherwise Groq through the OpenAI-compatible SDK. Computed results replace the model's words. Its `screen` and `quote` tools call `technical/agents/chat_agent.LLMChatAgent`. |
| `.claude/agents/` | Claude Code subagents (`research-orchestrator`, `data-retriever`, `retrieval-verifier`) used in research sessions; not imported by the backend. |

Overlap: two "agent" notions live in different places (`technical/agents` and `assistant`), and the assistant reaches
into routes. No clear home: `technical/agents/types.py` (no importer), `research_agent.py` (stub).

### 4.4 LLM orchestration and prompt management
| File | Role |
|---|---|
| `app/llm/client.py` | `LLMClient` (`chat`, `chat_json`), singletons `llm_client`, `local_llm_client`; `ask`/`ask_turn` route to Claude or Groq by `LLM_PRIMARY`; deadlines and leases from `app/orchestration`. |
| `app/llm/schemas/` (8) | Pydantic schemas for structured model output (AI analysis, concall, guidance, KPIs…). |
| `app/llm/ai_schema.py`, `pricing.py`, other `llm/*` | Output checks (`check_directions`, `check_conviction`), token pricing. |
| `app/interpretation/prompts/` | Prompt sections of the Llama blueprint path (see 8.2: no live importer). |
| `app/technical/llm/` | Provider abstraction of the technical screener (`factory.py` always returns `GPTOSSProvider`; `ClaudeProvider` wraps `app.llm.client.ask`). |
| Inline prompts | Most prompts are string constants inside the calling module (`pipeline/orchestrator.py`, `bie/llm_assist.py`, `bie/editorial.py`, `company_kpis/extract.py`, `interpretation/*`). There is no prompt directory in use. |

Overlap (verified): three places build model clients: `app/llm/client.py`, `app/technical/llm` (a provider interface
whose factory ignores the configured provider) and `assistant/chat._client()` (its own Groq client); plus Gemini over
raw HTTP in `company_kpis/extract.py`.

### 4.5 LLM providers
Groq (GPT-OSS) and Ollama through the `openai` SDK (OpenAI-compatible endpoints) inside `app/llm/client.py` and
`assistant/chat.py`; Claude through the `anthropic` SDK in `app/llm/client.py` (client built on first use); Gemini
through a plain `httpx` REST call in `company_kpis/extract.py`; `app/technical/llm/providers/{gpt_oss,claude}.py`. No separate provider package beyond these.

### 4.6 Analysis services (full analysis)
| Package | Role |
|---|---|
| `app/pipeline/` (7) | `orchestrator.py` (2,655 lines: every stage of a full analysis), `full_analysis_tasks.py` (task list for the runner), peer finding, AI analysis. |
| `app/orchestration/` (6) | `runner.run_sequential` / `run_dag`, `tasks.PipelineContext/TaskSpec`, `deadline`, `leases`; used by the pipeline, the LLM client and `jobs/nightly.py`. |
| `app/services/` (5) | `company_scores.py` and `full_analysis_service.py` (live helpers), plus `report_service.py` and `equity_pdf_service.py` (see 8.2). |
| `app/validation/` + `checks/` | Deterministic checks recorded after analyses (`VALIDATION_MODE`), Opus advisor, gate CLI. |
| `app/bie/` (26) + `bie/report/` (6) | Business Intelligence Engine: the Deep Report (facts, peers, sector drivers, valuation, editorial, acquisitions, entities, NSE filings, PDF/workbook render). |
| `app/reporting/` (15) + `integrated/` + `templates/` + `fonts/` | Report building: `editorial_pdf_service` (live PDF), `html_export_service` (export bundle), `research_context`, `research_more`, `report_check`, integrated report; plus unreferenced legacy builders (8.2). |

### 4.7 Fundamental analysis
`app/calculations/` (13 + four "intelligence" subpackages of 15/15/15/6 files: P&L, balance sheet, cash flow,
quarterly), `app/sectors/` (38: one module per sector framework, registry, classification map, framework loader reading
`backend/sector_frameworks/`), `app/metrics/registry.py` (1,461 lines of metric definitions), `app/screening/` (rules
engine + `rules.yaml`), `app/framework/` (19: Stock Quality framework scores, decisions, explain), `app/quick_analysis/`
(11: Yahoo-first quick scores), `app/company_kpis/` (4), `app/interpretation/` (14), `app/risk/` (7: SEBI orders, credit
ratings), `app/results/` (5: results calendar, re-scoring), `app/canslim/` (3), `app/convergence/` (5: Combined Score).

Overlaps (verified): `calculations/scoring.py` (component scores) vs `framework/*` (framework scores) vs
`quick_analysis` scoring: three scoring families for different pages, not duplicates of one another. `framework` and
`risk` import each other.

### 4.8 Technical analysis
`app/technical/` (indicators + plugins, divergence, macd, scoring, screening DSL, services, vendored
`tradingview_screener`), plus five top-level price-based packages: `app/bollinger` (12), `app/mtf` (5: RSI and MACD
multi-timeframe), `app/stages` (5), `app/trendlines` (6), `app/opportunities` (9). `app/market` (Market Structure) also
works on prices. Indicator plugins are reused by `framework/technical.py` and `mtf/rsi.py`.

No clear home: technical engines are split between `app/technical/*` and five siblings at the top level.

### 4.9 Data retrieval and ingestion
`app/ingestion/` (35 files, 10,500 lines): Screener pages (via the `openscreener` editable install), NSE (annual
reports, XBRL, concalls), BSE, Yahoo, annual-report locator and ingestion, quarterly operating metrics (1,991 lines),
valuation history, live price. Also: `app/data/yfinance_client.py` (the only file of `app/data`), `app/nse_mcp/` (NSE's
MCP servers), `app/prices/` (price store: NSE bhavcopy, Yahoo, live feed), `app/daily/bhavcopy.py`,
`app/bie/nse_filings.py` (a general NSE filings client used by about 10 modules outside `bie`), `app/macro/sources.py`,
`app/risk/*` (SEBI, rating agencies), `app/portfolio/*` (broker imports).

Overlaps (verified): NSE access is spread over `ingestion/nse_client.py`, `bie/nse_filings.py`, `nse_mcp/`,
`daily/bhavcopy.py`, `prices/*`. Yahoo access over `data/yfinance_client.py`, `ingestion/yfinance_extended_client.py`,
`prices/yahoo.py`, `quick_analysis/*`. They fetch different endpoints, so they are related, not duplicate.

### 4.10 External integrations
NSE website and NSE MCP, BSE, Screener.in (openscreener), Yahoo Finance, TradingView (vendored screener client),
NSDL (FPI), AMFI, SEBI, rating agencies, Groq, Ollama, Anthropic, Gemini, MinIO, brokers (Zerodha Kite, Dhan, Upstox,
Groww, INDmoney; read only, in `app/portfolio`), Playwright/Chromium (PDF). `app/technical/mcp/adapters/*` are stubs
reported by the technical health route only.

### 4.11 Database access and repositories
`app/infrastructure/database/client.py` (engine, `get_db`, session factory), `metric_store.py` (the metric ledger
read/write API). There is no repository layer: modules query models through SQLAlchemy sessions directly.

### 4.12 ORM models
`app/infrastructure/database/models.py`: 109 tables in one 2,762-line file. Alembic migrations in `alembic/versions/`.

### 4.13 Pydantic schemas
`app/llm/schemas/` (LLM output), `app/technical/shared/schemas.py` (agent bus, DSL), request/response models declared
inline in route modules, `config.Settings`. No shared API-schema package.

### 4.14 Background jobs and schedulers
- launchd, three jobs installed in `~/Library/LaunchAgents`:
  - **daily (20:30)** and **weekly (Sunday 09:00)**: `scripts/scheduled/com.fundamentalscreener.{daily,weekly}.plist`
    (the repository copies match the installed ones). They start `~/Applications/Screener Daily.app` and
    `Screener Weekly.app`, AppleScript apps that run `daily.sh` / `weekly.sh` by absolute path. Each script is a list
    of `python -m` steps, and output is appended to `backend/cache/scheduled_daily.log` / `scheduled_weekly.log`.
  - **ipo-update (Monday 08:00)**: `python -m scripts.update_ipo_universe`, logging to `backend/cache/ipo_update.log`.
    Its plist is installed but not kept in the repository. With `NIGHTLY_RUNNER=chain` they hand over to `app/jobs/nightly.py`, which runs the same steps
  through `orchestration.runner` under `jobs/lock.py`.
- In-process threads: full analysis (`routes/fundamental._run_detached`), deep report (`bie/jobs.start_in_background`),
  live prices (`prices/live.LiveFeed` with `catch_up` and `recalculate`, each running `python -m` steps in subprocesses
  under the same price-jobs lock).
- Per-feature `runner.py` modules are the job bodies: `canslim`, `stages`, `trendlines`, `market`, `macro`, `daily`,
  `convergence`, `company_kpis`, `results`, `risk`, `prices`, `portfolio.nightly`, `bollinger.scan`, `mtf.scan`,
  `opportunities.build`, `nse_mcp.runner`.

### 4.15 Caching and Redis
`app/infrastructure/redis/client.py` (prefix `fa:`) and `app/technical/infrastructure/redis/client.py` (prefix
`screener:`). Not duplicates: different prefixes and helper sets; a merge must keep both key spaces. File caches:
`backend/cache/` (Screener profiles, annual reports, scan caches written by `mtf/scan.py` and `bollinger/scan.py`).

### 4.16 Embeddings and retrieval
Small and contained in `app/interpretation/`:
- `embeddings.py`: `embed_text` through local Ollama's `/api/embeddings` (`config.embedding_model`, default
  `qwen3-embedding`, 4,096 dims).
- `concall_retrieval.py`: `embed_transcript` writes one vector per concall utterance into table `concall_chunks`
  (`Vector(4096)`, pgvector). Called from `pipeline/orchestrator.py` when a transcript is parsed.
  `search_similar_chunks` (similarity search) is called only from `master_object.py`, itself a dead-code candidate
  (§8.2), so vectors are written but not read by the live app.
No separate category is needed; these stay with concall interpretation.

### 4.17 Utilities and helpers
`app/technical/shared/utils.py`; otherwise helpers live next to their callers (`_num`, date helpers repeated in several
modules). No general `utils` package. `app/glance.py` (one stock's reading from every page) is a cross-feature read
model at the top level.

### 4.18 Configuration
`app/config.py` (`Settings` from `backend/.env`), `.env.example`, `alembic.ini`, `pyproject.toml`, `uv.lock`,
per-feature `settings.py` (stored in DB tables: stages, convergence, trendlines…), `screening/rules.yaml`,
`sector_frameworks/banking.md`, `containers/docker-compose.yml`.

### 4.19 Logging and monitoring
`app/logger.py` (structlog). `CorrelationMiddleware` sets a correlation id. Health routes `/health` and
`/api/technical/health`. `app/sources/registry.py` reports data-source status. No metrics or tracing system.

### 4.20 Tests
`backend/tests/` (167 files, pytest; `conftest.py` pins `LLM_PRIMARY=groq`), `tests/gold/` (verified value sets),
`tests/technical/` (includes vendored-library tests, some calling TradingView live), `.claude/hooks/tests/`. Tests sit
flat at the top level (144 files) rather than mirroring packages. Frontend has no test files; `tsc --noEmit` is the check.

## 5. Frontend breakdown

### 5.1 Categories
| Category | Files |
|---|---|
| Entry and shell | `main.tsx` (3 modes: app, export build, `?view=editorial-print`), `App.tsx`, `index.html`, `export.html`, `auth.tsx` + `components/SignIn.tsx`, `components/TopBar.tsx`, `theme.ts`, `usage.ts`, `index.css` |
| Routing | None (no router library). `App.tsx` `section` state; `TopBar` buttons and Markets menu set it. |
| Pages (top-level screens) | 14 sections, listed in 5.2 |
| Page-specific components | `components/sections/*` (18 dashboard tabs), `components/research/ResearchCards.tsx`, `components/daily/*`, the guides, detail and chart files per page, `technical/components/*`, `portfolio/pages/*` |
| Shared components | Across pages: `StockGlance` (11 importers), `SettingsPanel` (Stage, Trendline, Market Structure), `GuideBook` (4 guides), `ScoreScreener` (Explore, Quick), `CompanyKpis` (Combined Score, dashboard), `DeepReportButton` (dashboard, deep-report tab, Assumptions), `marketStatus`, `trendlineStatus`, `useLive`, `portfolio/shared.tsx` (27 importers, including `daily/MoverTable`). Within the full analysis only: `StatementTypeToggle`, `TrendChart`, `peBenchmark`, `ResearchCards` |
| Layout | `TopBar`, `AuthGate` in `auth.tsx`; no layout folder |
| Forms | Inline in pages (settings panels, portfolio import pages); no form library |
| Charts | `components/charts/*` (13, `ChartCard` has 22 importers), `TrendChart`, page charts (`StageChart`, `TrendlineChart`, `RotationChart`, `technical/components/*Chart`) |
| Tables | Inline per page; `ScoreScreener` is the one reusable table |
| Hooks | `useLive.ts` (10 importers), `useVoiceInput.ts` |
| State management | React state only; no store library. `auth.tsx` context. |
| API clients | `api.ts` (`req<T>` + about 150 calls, 44 importers), `technical/api.ts`, `technical/bollingerApi.ts`, `technical/mtfApi.ts`, `technical/opportunitiesApi.ts`, a fetch helper inside `portfolio/shared.tsx` |
| Types | `types.ts` (1,335 lines, 37 importers), `technical/types.ts`, `portfolio/types.ts`; `CombinedScore.tsx` also exports types used by `api.ts` and `EditorialReport` |
| Utilities | `stockSearch.ts`, `sectorTaxonomy.ts`, `peBenchmark.ts`, `components/marketStatus.ts`, `components/trendlineStatus.ts` |
| Constants | Inline; `technical/mtfConfigs.ts` |
| Styles | `index.css` (tokens for dark and light), `portfolio/pf.css`, `technical/technical.css`, Tailwind |
| Assets | None in `src` (fonts and icons come from packages) |
| Tests | None |

### 5.2 Page-to-file map
Shared files are marked **(shared)**.

| Page (section) | Main file | Supporting files |
|---|---|---|
| Combined Score (`combined`) | `components/CombinedScore.tsx` | `ConvergencePanel`, `CompanyKpis` (shared), `StockGlance` (shared), `marketStatus` (shared), `trendlineStatus` (shared), `useLive` (shared), `api.ts` (shared) |
| Full Analysis: list (`explore`) | `components/ExploreView.tsx` | `ScoreScreener` (shared with Quick Screener), `SectorCounts` (uses `sectorTaxonomy`), `charts/IndustryTreemap`, `charts/ChartCard` (shared), `charts/KpiCard` |
| Full Analysis: running and dashboard | `components/AnalysisDashboard.tsx` (20 tabs) | `AnalysisProgress`, `RunningAnalyses`, `sections/*` (one per tab), `EditorialReport` (2,338 lines; also the PDF), `research/ResearchCards`, `DeepReportButton` (shared), `StatementTypeToggle`, `TrendChart`, `charts/*` (shared), `peBenchmark`, `types.ts` (shared) |
| Quick Screener (`quick`) | `components/QuickScreener.tsx` | `ScoreScreener` (shared) |
| CANSLIM (`canslim`) | `components/CanslimPage.tsx` | `CanslimGuide`, `GuideBook` (shared), `StockGlance` (shared), `useLive` (shared) |
| Stage Screener (`stages`) | `components/StageScreener.tsx` | `StageDetail` (which uses `StageChart` and `StockGlance` (shared)), `StageGuide` → `GuideBook` (shared), `SettingsPanel` (shared), `trendlineStatus` (shared), `marketStatus` (shared), `useLive` (shared) |
| Trendline Pressure (`trendlines`) | `components/TrendlinePage.tsx` | `TrendlineChart`, `TrendlineEvidence`, `TrendlineGuide` → `GuideBook` (shared), `SettingsPanel` (shared), `StockGlance` (shared), `trendlineStatus` (shared), `marketStatus` (shared), `useLive` (shared) |
| Technical Screener (`technical`) | `technical/TechnicalScreener.tsx` | `technical/components/*` (Opportunity Dashboard/Detail, Bollinger Page/Detail/Chart, Mtf Page/Detail/Chart, TVScreenerPage), `bollingerApi`, `mtfApi`, `opportunitiesApi`, `mtfConfigs`, `technical/api.ts` (shared with the Assistant), `technical.css` |
| AI Assistant (`assistant`) | `components/AssistantPage.tsx` | `useVoiceInput`, `technical/api.ts` (shared), `technical/types.ts`, the `Section` type from `TopBar` |
| Portfolio (`portfolio`) | `portfolio/PortfolioApp.tsx` | 24 files in `portfolio/pages/`, `portfolio/shared.tsx`, `portfolio/types.ts`, `pf.css` |
| Market & Macro (`macro`) | `components/MacroPage.tsx` | `ResultsCalendar` |
| Market Structure (`market`) | `components/MarketStructurePage.tsx` | `MarketIndexDetail`, `RotationChart`, `MarketGuide` → `GuideBook` (shared), `SettingsPanel` (shared), `marketStatus` (shared), `useLive` (shared) |
| Daily Market Intelligence (`daily`) | `components/daily/DailyPage.tsx` | `daily/MoverTable`, `columns`, `sections`, `types`, `StockGlance` (shared), `portfolio/shared.tsx` (`downloadCsv`, via `MoverTable`) |
| Assumptions (`assumptions`) | `components/AssumptionCenter.tsx` | `DeepReportButton` (shared), `api.ts` |
| Admin (`admin`) | `components/AdminPage.tsx` | `auth.tsx` (its own calls) |
| Sign-in (before the app) | `components/SignIn.tsx` | `auth.tsx` |
| Shell (every page) | `App.tsx`, `TopBar.tsx` | `RunningAnalyses`, `usage.ts`, `theme.ts`, `stockSearch.ts` (TopBar search), `StockGlance` drawer |

Only module with no importer in `src`: `components/sections/DeepResearchSection.tsx`.

## 6. Execution flows

### 6.1 Backend startup, router registration, DB and LLM initialisation
```mermaid
flowchart TD
  U[uvicorn app.main:app :3002] --> I[import app.main]
  I --> C[app.config: Settings from backend/.env]
  I --> R[import 44 app.routes modules]
  R -.module-level imports.-> M[models.py, metric_store, llm.client singletons, ...]
  I --> T[app.technical.router: include 18 route modules]
  I --> MW[add AuthMiddleware, CORS, CorrelationMiddleware]
  I --> MCP[mount /mcp = mcp_asgi_app]
  U --> L[lifespan]
  L --> A[register_technical_agents: AgentRegistry]
  L --> F[routes.fundamental.fail_interrupted]
  L --> P{config.live_prices?}
  P -->|yes| LF[prices.live.feed.start: thread]
  L --> S[mcp_server.session_manager.run]
```
- DB: `infrastructure/database/client.py` creates the SQLAlchemy engine lazily on first use. No `create_all`; the
  schema comes only from Alembic.
- Redis clients connect lazily on first call.
- LLM: `app/llm/client.py` builds `llm_client` and `local_llm_client` (OpenAI-compatible clients) at import time; the
  Anthropic client is created on the first Claude call (`_claude()`). The technical provider is built by `technical/llm/factory.py` when its agents need it.

### 6.2 Full analysis
```mermaid
sequenceDiagram
  participant FE as Frontend (ExploreView/App)
  participant R as routes/fundamental.py
  participant T as daemon thread
  participant O as pipeline/orchestrator.py
  participant RUN as orchestration/runner
  FE->>R: POST /api/fundamental/analyses
  R->>T: threading.Thread(_run_detached)
  R-->>FE: analysis id
  T->>O: run_analysis_pipeline(analysis_id, stock_id)
  O->>RUN: full_analysis_tasks.run_tasks(PipelineContext)
  RUN->>RUN: run_sequential or run_dag (config.pipeline_runner)
  RUN->>O: stages (simplified): ingestion → calculations → sectors → peers → AI (llm.client.ask) → scores → validation → bie.jobs
  FE->>R: GET /api/fundamental/analyses/{id} (polling, AnalysisProgress)
```

### 6.3 Editorial PDF and HTML export
```mermaid
flowchart LR
  FE[Download button] --> GR[routes/fundamental generate_report / download_report]
  GR --> EP[reporting/editorial_pdf_service.generate_editorial_pdf]
  EP --> HX[reporting/html_export_service.generate_html_export]
  HX --> BB[build_export_bundle: ~15 route handlers + routes.bie research_context]
  BB --> TPL[templates/export_dashboard_template.html: built by npm run build:export]
  TPL --> HTML[reports/ID.html]
  HTML --> PW[Playwright Chromium: ?view=editorial-print]
  PW --> PDF[reports/ID.pdf]
```

### 6.4 Deep report and integrated report
```mermaid
flowchart LR
  B1[Build button / end of full analysis] --> RB[routes/bie] --> J[bie/jobs.start_in_background thread] --> BP[bie/pipeline.build_company]
  BP --> F[(bie facts/documents tables)]
  RB --> RP[GET report.pdf] --> RR[bie/report/render: Jinja → Chromium] 
  RR --> WB[bie/report/workbook.py: xlsx in backend/reports]
  FW[routes/framework integrated-report.pdf] --> IB[reporting/integrated/build.py] --> RR
```

### 6.5 AI Assistant and agents
```mermaid
sequenceDiagram
  participant FE as AssistantPage
  participant CR as technical/routes/chat.py
  participant AC as assistant/chat.reply
  participant TL as assistant/tools.py
  participant LA as technical/agents/chat_agent.LLMChatAgent
  participant BUS as AgentMessageBus
  FE->>CR: POST /api/technical/chat/sessions/{id}/messages
  CR->>AC: reply(session, text)
  AC->>TL: pick tool (fixed list)
  AC->>AC: model turn: llm.client.ask_turn (Claude) or OpenAI-compatible Groq, with tool schemas
  AC->>TL: run the tool the model chose
  TL->>LA: screen / quote tools
  LA->>BUS: dispatch(AgentTask) → filter / indicator / scoring agents
  TL->>TL: other tools call routes.framework / routes.fundamental / market.view / mtf services directly
  AC-->>FE: reply (computed blocks shown as computed), stored by ChatService
```

### 6.6 Scheduled jobs
```mermaid
flowchart TD
  LD[launchd plist] --> D[daily.sh]
  LD --> W[weekly.sh]
  D --> SW{NIGHTLY_RUNNER}
  SW -->|script| SEQ[python -m steps in order]
  SW -->|chain| NJ[app/jobs/nightly.py + jobs/lock.py → orchestration.runner]
  LIVE[prices.live.LiveFeed in the API] --> CU[catch_up: daily.runner, prices.runner, RECALCULATE steps]
  CU -.same price-jobs lock.- NJ
```
`daily.sh` order: `portfolio.nightly`, `prices.runner`, `results.runner`, `results.estimates`,
`scripts.refresh_price_scores`, `canslim.runner`, `stages.runner`, `trendlines.runner`, `bollinger.scan`, `mtf.scan`,
`market.runner`, `opportunities.structure_job`, `opportunities.build --snapshot`, `daily.runner`, `convergence.runner`,
`macro.runner`, `company_kpis.runner`, `results.full_analysis`.
`weekly.sh` order: `risk.runner`, `ingestion.estimate_revisions_client`, `nse_mcp.runner --actions`,
`prices.runner --shares`, `scripts.update_ipo_universe`, `scripts.refresh_nifty_lists`, `trendlines.backtest`,
`bollinger.maintain`.

### 6.7 Frontend startup and requests
```mermaid
flowchart LR
  IH[index.html] --> MT[main.tsx]
  MT -->|export build| AD[AnalysisDashboard from window.__EXPORT_ANALYSIS__]
  MT -->|?view=editorial-print| ER[EditorialReport only]
  MT -->|normal| AG[AuthGate] --> APP[App.tsx section state] --> PG[page component]
  PG --> API[api.ts req / technical api files / portfolio fetch] --> VP[Vite proxy /api] --> BE[FastAPI :3002]
```

## 7. Dependencies and coupling

### 7.1 External dependencies
- Backend (`pyproject.toml`): fastapi, uvicorn, sqlalchemy, psycopg2-binary, alembic, pydantic, pydantic-settings,
  redis, structlog, httpx, requests, argon2-cffi, cryptography, python-dotenv, yfinance, openpyxl, xlrd, pandas, numpy,
  openai, anthropic, reportlab, pdfplumber, pypdf, pytesseract, jinja2, playwright, mcp, pyyaml, minio; dev: pytest,
  pytest-asyncio.
  **Undeclared**: `openscreener`, an editable install whose `.pth` points to `Screener website/openscreener/src`
  (imported by `ingestion/screener_pages.py` and `quarterly_results_client.py`).
- Frontend (`package.json`): react, react-dom, recharts, lucide-react; dev: vite, @vitejs/plugin-react,
  vite-plugin-singlefile, typescript, tailwindcss, postcss, autoprefixer, @types/react(-dom).
- Infrastructure: `containers/docker-compose.yml` (pgvector pg16, redis:7-alpine, minio).

### 7.2 Two-way package dependencies (verified from import lines)
quick_analysis ↔ ingestion; pipeline ↔ calculations (module level); pipeline ↔ bie; reporting ↔ routes;
reporting ↔ services; prices ↔ daily; prices ↔ nse_mcp; ingestion ↔ risk; ingestion ↔ bie; llm ↔ interpretation;
framework ↔ risk; results ↔ routes; routes ↔ services; technical.services ↔ technical.screening.

### 7.3 Location-sensitive code (breaks if files move)
| File | Depends on |
|---|---|
| `prices/live.py`, `jobs/nightly.py` | `Path(__file__).parents[2]` = backend dir; `python -m` module strings (`CATCH_UP`, `RECALCULATE`, `_PRICE_CHAIN`) |
| `jobs/lock.py` | `parents[2]/.locks` |
| `mtf/scan.py`, `bollinger/scan.py` | `parents[2]/cache` |
| `bie/report/workbook.py` | `parents[3]/reports` |
| `bie/report/render.py` | `../../reporting/fonts` |
| `reporting/integrated/build.py` | `../../bie/report/template.html.jinja` |
| `sectors/framework_loader.py` | `../../../sector_frameworks` |
| `technical/services/tv_screener_service.py` | `../data/tv_fields` |
| `reporting/html_export_service.py` | `templates/` beside it |
| `screening/engine.py` | `rules.yaml` beside it |
| `services/equity_pdf_service.py` | `../../../../pdf-renderer` |
| `frontend/package.json` `build:export` | copies into `backend/app/reporting/templates/` |
| `scripts/scheduled/*.sh`, plists | `python -m app.…` strings, absolute backend path |
| `bench/replay.py` | `FUNCTION_SOURCES` module-path strings it patches by `importlib` (e.g. `app.ingestion.screener_client`) |
| `reporting/html_report_service.py` | `templates/` beside it |
| `services/report_service.py` | `../reporting/fonts/Fraunces-Variable.ttf` |
| Tests reading files by `parents[1]` (backend) | `test_sector_kpi_surfaces` (`app/reporting/html_export_service.py`, `app/services/equity_pdf_service.py`), `test_stage_label` (export template), `test_nightly_chain` (`scripts/scheduled`), `test_redis_lease`, `test_bench_env`, `test_benchmark_script` (`scripts/`) |
| Tests reading files by `parents[2]` (repository root) | `test_convergence` (`frontend/src/components/ConvergencePanel.tsx`), `test_sector_kpi_surfaces` (`frontend/src/components/sections/QuarterlySection.tsx`), `test_theme_tokens` (`frontend/src/index.css`, `portfolio/pf.css`), `test_export_template_freshness` (`frontend/src`) |
| `tests/test_macro.py` | working-directory paths `app/framework/*.py`; after a move its glob finds nothing and the assertion passes without checking |
| `~/Applications/Screener Daily.app`, `Screener Weekly.app` (outside the repo) | absolute paths to `backend/scripts/scheduled/{daily,weekly}.sh` and `backend/cache/*.log` |
| `~/Library/LaunchAgents/com.fundamentalscreener.ipo-update.plist` (outside the repo) | absolute backend path, `python -m scripts.update_ipo_universe`, `backend/cache/ipo_update.log` |

Import-time side effects (checked by an AST scan of module-level calls):
- `app/`: constructs clients (OpenAI SDK objects, `httpx.Client`, the `LiveFeed` object) but opens no connection; the
  feed's thread starts in the lifespan.
- `scripts/reclassify_market_cap.py`: no `__main__` guard. **Importing it runs `UPDATE stocks …` and commits.**

String references to module paths: 102 inside `backend/app`, 41 in tests (mostly `monkeypatch` targets), 25 in
scripts, 53 in `HOW_TO_RUN.md`, 7 in `README.md`, 3 in `CLAUDE.md`, plus `.claude/skills`. "Important md files" is
cited from 25 files; `sector_frameworks` 8 times in app code.

## 8. Organisational problems
Each item gives the evidence and why fixing it helps. "Candidate" means unreferenced by imports, not proven unused.

### 8.1 Structure
1. **Flat top level of `backend/app`** (45 packages + 4 modules). Evidence: §3. Feature packages for the same domain
   sit side by side with platform packages. Benefit of grouping: one place per domain, easier navigation.
2. **Technical analysis split in two places**: `app/technical/*` and `app/bollinger`, `mtf`, `stages`, `trendlines`,
   `opportunities`. Routes for three of these live in `technical/routes`, for two in `app/routes`. Benefit: one
   technical area.
3. **Agents and LLM in two places**: `technical/agents` + `assistant`; `app/llm` + `technical/llm`. Benefit: one agent
   package and one LLM package; the provider factory's ignored setting becomes visible.
4. **Platform code inside `technical/`**: a second Redis client, the correlation middleware and `shared/errors.py` used
   by `main.py`. Benefit: infrastructure in one place.
5. **Business logic in route modules** and non-route code importing routes (6 modules). Evidence: §4.2. Benefit of
   moving read functions into services: reports and the assistant stop depending on HTTP handlers. This is a code
   change, not a move, so it is listed but kept out of the file reorganisation.
6. **General clients inside a feature package**: `bie/nse_filings.py` used by about 10 modules elsewhere;
   `app/data/` holds one file. Benefit: ingestion in one place.
7. **Very large files**: `models.py` 2,762, `orchestrator.py` 2,655, `equity_report_mapper.py` 2,081,
   `quarterly_operating_metrics_ingestion.py` 1,991, `report_service.py` 1,656, `metrics/registry.py` 1,460,
   `EditorialReport.tsx` 2,337, `types.ts` 1,335. Benefit of splitting: smaller diffs, fewer merge conflicts. Splits are
   optional and late in the plan.
8. **Flat tests** (144 files in one folder). Benefit of mirroring the package layout: tests found next to their area.
9. **Frontend**: 40 files directly in `components/` mixing pages, page parts and shared pieces; one `api.ts` and one
   `types.ts` for every page; `CombinedScore.tsx` acting as a type module; `daily` importing from `portfolio/shared`.
   Benefit: a page folder per page, shared pieces in one place.
10. **Root clutter**: 5 sample PDFs, 3 HTML files, an xlsx and a docx (gitignored), 3 review/roadmap docs, and
    `Important md files/` (a folder name with spaces, cited by 25 files). Benefit: `samples/` and `docs/`.
11. **Undeclared dependency**: `openscreener` lives in a gitignored folder and is not in `pyproject.toml`. A fresh
    environment or a move of `Screener website/` breaks Screener ingestion.
12. **Stale path in a docstring**: `scripts/technical/generate_tv_fields.py` says `app/data/tv_fields`; code writes
    `app/technical/data/tv_fields`.

### 8.2 Dead-code candidates (no import found in `app/`, `scripts/` or `main.py`)
| Candidate | Evidence |
|---|---|
| `services/report_service.py` (ReportLab, 1,657 lines) | no importer; `editorial_pdf_service` docstring says it replaced it |
| `services/equity_pdf_service.py` + `reporting/equity_report_mapper.py` (2,082) + `pdf-renderer/` | the service has no importer; the mapper is imported only by it and by `tests/test_sector_kpi_surfaces.py` |
| `reporting/html_report_service.py`, `pdf_report_service.py`, `data_builder.py`, `charts.py`, `templates/banking_report.html.jinja` | reachable only through `html_report_service`, which has no importer |
| `interpretation/master_object.py`, `llama_interpreter.py`, `blueprint_validator.py`, `prompts/sections.py`, `context_builder.py` | the chain has no importer outside itself; `context_builder` is imported only by tests |
| `calculations/pl_intelligence/confidence.py` | no importer |
| `technical/agents/types.py`, `technical/shared/types.py`, `technical/tradingview_screener/util.py` | no importer |
| `prices/yahoo.py` | tests only; its docstring says it is kept on purpose |
| `frontend/src/components/sections/DeepResearchSection.tsx` | no importer in `src` |

Revision 2 adds a file-path check: `tests/test_sector_kpi_surfaces.py:66` reads `services/equity_pdf_service.py` as text.

Not candidates, despite looking unused:
- `premium_report_data` (used by `routes/premium`);
- the four API prefixes the frontend does not call (§4.2);
- `technical/agents/research_agent.py`: a stub, but imported and registered on the bus at startup by
  `technical/router.register_agents` (revision 1 listed it as a candidate);
- `technical/mcp/`: stubs, but imported by `technical/routes/health.py` (revision 1 listed it as a candidate).

## 9. Areas of uncertainty
- Dynamic use: modules could be loaded by string (`importlib`, `python -m` from outside the repo, launchd plists on
  this machine, MCP tools). Static import scans cannot see such use. Checked: the `python -m` lists in scripts,
  `prices/live.py` and `jobs/nightly.py`, and the `importlib` use in `bench/replay.py` (patches ingestion functions
  by name). Also checked in revision 2:
  - the three installed launchd plists: daily, weekly, and `ipo-update` (`python -m scripts.update_ipo_universe`);
  - the two AppleScript apps they start;
  - tests that read source files by path.
  None of these names a dead-code candidate, but the list stays "candidates".
- Whether anything outside this repo calls `/api/banking`, `/api/documents`, `/api/ipo-issues`, `/api/sources`.
- Whether the Replit renderer and `pdf-renderer` are still wanted for reference.
- Line counts and docstring summaries are taken from the files as they are today (uncommitted changes included);
  responsibility text for files without a docstring was written from their definitions, routes and imports.
- `Important md files/Technical screener/explained/*` (86 explainers from the former standalone screener): their
  accuracy against today's code was not checked.

## 10. File-by-file inventory

Rows: 1424 files in 162 directories. Columns: File (name; its full path is the directory heading + name) · Type · Responsibility · Use case · Key internal dependencies (imports, `app.` dropped) · Entry point · Suggested category (target location from PROJECT_STRUCTURE_PROPOSED.md).


#### `backend/app/`

| File | Type | Responsibility | Use case | Key internal deps | Entry point | Suggested category |
|---|---|---|---|---|---|---|
| __init__.py | Python | Package marker (empty). | ″ | — | Supporting module | app/ (stays) |
| config.py | Python | Pydantic `Settings` read from backend/.env: database/Redis/MinIO URLs, LLM switches (LLM_PRIMARY, keys, models), validation/nightly switches, ports, Redis key prefixes. | ″ | — | Supporting module | backend/app/config.py (stays) |
| glance.py | Python | One stock across every page: what each screen already stored for it, side by side, so a stock opened on one page shows the others' readings without going there. | ″ | framework, infrastructure.database.models, logger, market, technical.data.stored_bars, technical.indicators.engine +1 | Supporting module | backend/app/glance.py (stays: cross-page read) |
| logger.py | Python | structlog configuration; exports the shared `logger` used across the backend. | ″ | config | Supporting module | backend/app/logger.py (stays) |
| main.py | Python | FastAPI application: lifespan (technical agent registration, interrupted-analysis cleanup, live-price feed, MCP session manager), middleware (auth, CORS, correlation), 42 routers + /api/technical, /mcp mount. | ″ | auth.middleware, config, infrastructure.database.client, infrastructure.redis.client, logger, mcp.server +7 | Backend entry point (uvicorn app.main:app) | backend/app/main.py (stays) |

#### `backend/app/assistant/`

| File | Type | Responsibility | Use case | Key internal deps | Entry point | Suggested category |
|---|---|---|---|---|---|---|
| __init__.py | Python | Package marker (empty). | ″ | — | Supporting module | agents/assistant/ |
| arg_guard.py | Python | Checks a tool call's arguments against the tool's own schema before anything runs (plan Phase 6). | ″ | — | Supporting module | agents/assistant/ |
| chat.py | Python | The app's assistant: a short loop of the model choosing tools from `tools.py` until it can answer. | ″ | assistant, config, llm.client, logger | Supporting module | agents/assistant/ |
| freshness.py | Python | How old the data behind an assistant answer is (plan Phase 6). | ″ | logger | Supporting module | agents/assistant/ |
| tools.py | Python | What the assistant may do. This fixed list is all of it: the language model picks a tool and fills in its arguments, and only this code touches the database. | ″ | assistant, infrastructure.database.models, market, portfolio, routes, routes.fundamental +3 | Supporting module | agents/assistant/ |

#### `backend/app/auth/`

| File | Type | Responsibility | Use case | Key internal deps | Entry point | Suggested category |
|---|---|---|---|---|---|---|
| __init__.py | Python | Accounts and access control. The middleware (app/auth/middleware.py) signs every request in; routes that need to know who is asking take `user: CurrentUser = Depends(current_user)`. | ″ | auth.core | Supporting module | auth/ (stays) |
| cli.py | Python | Admin accounts from the terminal: the first admin, or a way back in if every admin is locked out. cd backend uv run python -m app.auth.cli create-admin you@example.com "Your name" uv run python -m app.auth.cli reset-password you@example.com… | ″ | auth, infrastructure.database.client, infrastructure.database.models | CLI: `python -m app.auth.cli` | auth/ (stays) |
| core.py | Python | Accounts: passwords, sessions, the app-wide switches and the audit log. | ″ | config, infrastructure.database.models | Supporting module | auth/ (stays) |
| google.py | Python | Sign in with Google (OAuth 2.0 authorization code flow, server side). | ″ | config | Supporting module | auth/ (stays) |
| middleware.py | Python | Signs every request in and applies app/auth/policy.py before any route runs. | ″ | auth, auth.core, config, infrastructure.database.client, infrastructure.database.models, logger | Supporting module | auth/ (stays) |
| policy.py | Python | Who may call what, in one place. | ″ | — | Supporting module | auth/ (stays) |
| usage.py | Python | How much each person actually uses the app. | ″ | infrastructure.database.models | Supporting module | auth/ (stays) |
| vault.py | Python | Encryption for what people store with us: broker API keys, secrets and day sessions. | ″ | config | Supporting module | auth/ (stays) |

#### `backend/app/bench/`

| File | Type | Responsibility | Use case | Key internal deps | Entry point | Suggested category |
|---|---|---|---|---|---|---|
| __init__.py | Python | Benchmark tooling for the Claude migration (plan Phase 0): an isolated environment, a trace of what a run did, and record/replay of every external source. | ″ | config | Supporting module | bench/ (stays) |
| replay.py | Python | SOURCE_REPLAY: record every external source a run reads, then replay it with no network access. | ″ | — | Supporting module | bench/ (stays) |
| trace.py | Python | Trace of what one run did, in order: pipeline stages, Redis cache operations, database writes, LLM calls, skipped document writes and external requests (added by app/bench/replay.py). | ″ | config, infrastructure.redis, infrastructure.storage, llm, llm.client, pipeline +1 | Supporting module | bench/ (stays) |

#### `backend/app/bie/`

| File | Type | Responsibility | Use case | Key internal deps | Entry point | Suggested category |
|---|---|---|---|---|---|---|
| __init__.py | Python | Business Intelligence Engine — a deep company-understanding layer beside the quantitative screener (spec: `Important md files/Deep business analysis.md`; target output: the ITC initiation report in the repo root). | ″ | — | Supporting module | fundamental/bie/ |
| acquisitions.py | Python | Acquisition disclosures filed since the last balance sheet: what was bought, what it cost, whether it was paid in cash, and whether it has closed. | ″ | bie.annual_report_extract, bie.documents, bie.evidence, infrastructure.database.models | Supporting module | fundamental/bie/ |
| annual_report_extract.py | Python | Facts from an annual report PDF that no data file carries reliably: where the list of group entities sits (and the names and holdings, when the table can be read), an explicit "no subsidiaries" statement, and the company's own market-share claims. | ″ | bie.evidence, infrastructure.database.models, ingestion.pdfium_lock, logger | Supporting module | fundamental/bie/ |
| audit.py | Python | Checks run over everything on file: that every fact still verifies against its archived source, that the same figure is not held at two different values, and that headline figures agree with an independent source. python -m app.bie.audit # … | ″ | bie, bie.annual_report_extract, bie.documents, bie.evidence, bie.facts, bie.jobs +3 | CLI: `python -m app.bie.audit` | fundamental/bie/ |
| brsr_extract.py | Python | Facts from a Business Responsibility and Sustainability Report data file (mandatory for the 1,000 largest listed companies): what the company does and in what proportions, where it sells, who it sells to, the group entities it lists, and ho… | ″ | bie, bie.evidence, infrastructure.database.models | Supporting module | fundamental/bie/ |
| commentary.py | Python | Phase 2 — management commentary as sourced facts. | ″ | bie.annual_report_extract, bie.documents, bie.evidence, infrastructure.database.models | Supporting module | fundamental/bie/ |
| derive.py | Python | Calculated facts. Each is plain arithmetic on reported facts and names them as inputs, so a reader can walk from any derived figure back to the filings it rests on. | ″ | bie.evidence, bie.facts, infrastructure.database.models | Supporting module | fundamental/bie/ |
| documents.py | Python | Archiving of source documents for the Business Intelligence Engine: every file a fact is read from is stored in MinIO with a checksum and a `documents` row carrying what a citation needs (title, date, direct URL). | ″ | infrastructure.database.models, infrastructure.storage.minio_client, logger | Supporting module | fundamental/bie/ |
| editorial.py | Python | Phase 5 — the assessment: a risk register and monitoring triggers derived by rule from the facts in the report, and a short narrative. | ″ | config, llm.client, llm.schemas.batch3, logger | Supporting module | fundamental/bie/ |
| entities_llm.py | Python | Phase 2 — group entities read by the LLM from the located annual-report pages, for layouts the table reader cannot segment. | ″ | bie.annual_report_extract, bie.documents, bie.evidence, config, infrastructure.database.models, llm.client +2 | Supporting module | fundamental/bie/ |
| evidence.py | Python | The write gate for `bie_facts`, and verification of what was written. | ″ | infrastructure.database.models | Supporting module | fundamental/bie/ |
| facts.py | Python | Read side of `bie_facts`: one in-memory index per company, so the calculations and the report ask for a figure by name and period and get the fact (with its source) back. | ″ | infrastructure.database.models | Supporting module | fundamental/bie/ |
| jobs.py | Python | Deep-report build jobs of this server process, shared by the API (the build button) and the full-analysis pipeline (which starts a build for every stock it analyses). | ″ | bie, bie.audit, bie.kpis, bie.nse_filings, bie.pipeline, config +3 | Supporting module | fundamental/bie/ |
| kpis.py | Python | Sector measures and management outlook, read from what the company itself files with the exchange: investor presentations, results press releases and earnings-call transcripts. | ″ | bie, bie.annual_report_extract, bie.documents, bie.evidence, bie.llm_assist, bie.nse_filings +1 | Supporting module | fundamental/bie/ |
| llm_assist.py | Python | The steps that let the engine handle a company nobody has tuned it for. | ″ | bie.evidence, bie.facts, config, infrastructure.database.models, llm.client, llm.schemas.batch3 +1 | Supporting module | fundamental/bie/ |
| macro.py | Python | Economy-level facts shown ahead of the sector and company sections: government bond yields (CCIL's daily tenor-wise table) and the IMF's growth and inflation projections for India. | ″ | bie.documents, bie.evidence, infrastructure.database.models, logger | Supporting module | fundamental/bie/ |
| nse_filings.py | Python | NSE corporate-filing feeds used by the Business Intelligence Engine. | ″ | ingestion, logger | Supporting module | ingestion/nse_filings.py |
| official_data.py | Python | Official production data for the report's sector part: the Index of Industrial Production by industry group (MoSPI) and the Index of Eight Core Industries (Office of the Economic Adviser). | ″ | bie.documents, bie.evidence, bie.macro, infrastructure.database.models | Supporting module | fundamental/bie/ |
| overrides.py | Python | Phase 4.5 — the analyst's control over the model's assumptions. | ″ | bie.valuation, infrastructure.database.models | Supporting module | fundamental/bie/ |
| peers.py | Python | Peer selection for the report's sector section. | ″ | bie.facts, bie.llm_assist, infrastructure.database.models, pipeline.peer_selection | Supporting module | fundamental/bie/ |
| pipeline.py | Python | Phase 1 build for one company: fetch its filings from NSE, archive them, extract facts, derive the calculated ones, verify everything against the archived copies, and check that each cited link still resolves. python -m app.bie.pipeline ITC… | ″ | bie, bie.acquisitions, bie.commentary, bie.derive, bie.documents, bie.entities_llm +15 | CLI: `python -m app.bie.pipeline` | fundamental/bie/ |
| results_extract.py | Python | Facts from an NSE financial-results data file (Ind-AS, banking, NBFC and insurance layouts all share the conventions used here). | ″ | bie, bie.evidence, infrastructure.database.models | Supporting module | fundamental/bie/ |
| sector.py | Python | Phase 3 — sector intelligence: industry benchmarks (Damodaran's India datasets, refreshed each January), the revenue-driver framework for each sector, and which sector-specific measures the filings carry. | ″ | bie.documents, bie.evidence, bie.macro, infrastructure.database.models | Supporting module | fundamental/bie/ |
| valuation.py | Python | Phase 4 — forecast and valuation. | ″ | bie.acquisitions, bie.evidence, bie.facts, bie.peers, bie.sector, infrastructure.database.models | Supporting module | fundamental/bie/ |
| volumes.py | Python | Unit volumes from sector bodies, for the report's sector part: vehicle retail sales (FADA, from the government's VAHAN registrations), mobile subscribers and operator shares (TRAI), airport traffic (AAI), mutual-fund assets and flows (AMFI)… | ″ | bie.annual_report_extract, bie.documents, bie.evidence, bie.macro, infrastructure.database.models, ingestion.trai_client | Supporting module | fundamental/bie/ |
| xbrl.py | Python | Minimal XBRL instance reader for SEBI/NSE filings (financial results in the Ind-AS, banking, NBFC and insurance layouts; BRSR). | ″ | — | Supporting module | fundamental/bie/ |

#### `backend/app/bie/report/`

| File | Type | Responsibility | Use case | Key internal deps | Entry point | Suggested category |
|---|---|---|---|---|---|---|
| __init__.py | Python | Package marker (empty). | ″ | — | Supporting module | fundamental/bie/ |
| builder.py | Python | Assembles the report's content from `bie_facts`. | ″ | bie.editorial, bie.facts, bie.kpis, bie.official_data, bie.overrides, bie.peers +5 | Supporting module | fundamental/bie/ |
| exhibits.py | Python | The report's exhibits: one data set per chart, drawn as SVG for the PDF and as a native chart in the Excel export. | ″ | — | Supporting module | fundamental/bie/ |
| render.py | Python | Renders the company intelligence report: Jinja → HTML → PDF through headless Chromium (the same engine the existing editorial PDF uses, with its own template and no dependency on the dashboard bundle). | ″ | bie.report.builder, config | Supporting module | fundamental/bie/ |
| template.html.jinja | Jinja HTML | Jinja template of the Deep Report (BIE) PDF. | ″ | — | — | fundamental/bie/ |
| workbook.py | Python | The report's model as an Excel workbook: history, assumptions, the forecast statements, the valuation and the exhibits as native charts. | ″ | bie.report.builder | Supporting module | fundamental/bie/ |

#### `backend/app/bollinger/`

| File | Type | Responsibility | Use case | Key internal deps | Entry point | Suggested category |
|---|---|---|---|---|---|---|
| __init__.py | Python | Multi-timeframe Bollinger Bands screener (brief: Important md files/Bollinger band.md; decisions in memory, 19 Nov 2026). sessions.py NSE's 09:15–15:30 IST session: which candle a moment belongs to, when a candle is complete. candles.py the… | ″ | — | Supporting module | technical/bollinger/ |
| backfill.py | Python | Past intraday candles from Yahoo, once, for the intraday universe (source YAHOO). | ″ | bollinger.sessions, bollinger.universe, infrastructure.database.client, logger | CLI: `python -m app.bollinger.backfill` | technical/bollinger/ |
| candles.py | Python | The ten timeframes of one stock, oldest first, each candle marked complete or in progress. 1M / 1W / 1D stored NSE daily prices (price_bars_daily: split- and bonus-adjusted). | ″ | bollinger.sessions | Supporting module | technical/bollinger/ |
| classify.py | Python | Bollinger signal class for one stock on one timeframe (brief §5 and §12), from engine.metrics output. | ″ | — | Supporting module | technical/bollinger/ |
| confluence.py | Python | Multi-timeframe confluence score (0–100) and entry readiness (brief §7, §8, §12), from one stock's ten classified timeframes (scan.py). | ″ | — | Supporting module | technical/bollinger/ |
| engine.py | Python | Bollinger Bands and the brief's §4 metrics for one series of candles. | ″ | bollinger.candles | Supporting module | technical/bollinger/ |
| maintain.py | Python | Weekly upkeep of the intraday candles (phase 6). | ″ | bollinger.sessions, bollinger.universe, infrastructure.database.client | CLI: `python -m app.bollinger.maintain`, weekly.sh | technical/bollinger/ |
| recorder.py | Python | 5-minute candles recorded from NSE's minute feed (source NSE), for the intraday universe. | ″ | bollinger.sessions, bollinger.universe, logger | Supporting module | technical/bollinger/ |
| refine.py | Python | Entry refinement for one stock (brief §10C, §10D, §11 view 10): what the timeframes say together, written from the measured values only. | ″ | bollinger.candles, bollinger.confluence | Supporting module | technical/bollinger/ |
| scan.py | Python | The Bollinger scan: every stock on 1M/1W/1D, the intraday universe on the seven intraday timeframes, each stock/timeframe classified (classify.py) and stored in bb_scan (one row each, replaced every scan). | ″ | bollinger, bollinger.backfill, bollinger.classify, bollinger.confluence, bollinger.engine, bollinger.sessions +3 | CLI: `python -m app.bollinger.scan`, daily.sh | technical/bollinger/ |
| sessions.py | Python | NSE's trading session in IST, and how intraday candles sit inside it. | ″ | — | Supporting module | technical/bollinger/ |
| universe.py | Python | Which stocks get intraday candles (user decision, 19 Nov 2026): Nifty 500, plus stocks the daily Bollinger scan flags and stocks the user opens (bb_intraday_watch). | ″ | — | Supporting module | technical/bollinger/ |

#### `backend/app/calculations/`

| File | Type | Responsibility | Use case | Key internal deps | Entry point | Suggested category |
|---|---|---|---|---|---|---|
| __init__.py | Python | Package marker (empty). | ″ | — | Supporting module | fundamental/calculations/ |
| bank_roe_engine.py | Python | ROE -> book value -> P/B engine for lenders (banks, NBFCs, HFCs, MFIs). | ″ | — | Supporting module | fundamental/calculations/ |
| engine.py | Python | Deterministic financial calculation engine. | ″ | — | Supporting module | fundamental/calculations/ |
| governance_scoring.py | Python | Promoter-governance signal folded into score refinement (2026-09-28, explicit user request — the app ingested promoter holding %, pledge %, and even ran a deterministic event detector for it (`PROMOTER_HOLDING_DECLINE`, `PLEDGE_PRESENT`, `P… | ″ | infrastructure.database.models | Supporting module | fundamental/calculations/ |
| historical_valuation.py | Python | Historical valuation position — Architecture v2 Stage 4. Answers "is the current P/E expensive relative to THIS COMPANY's own history," not just an absolute cutoff — the gap Architecture v2 chatgpt.md's source doc emphasizes most heavily (section 13). | ″ | infrastructure.database.models | Supporting module | fundamental/calculations/ |
| pnl_engine.py | Python | Deterministic P&L calculation engine — P&L Analysis System, Stage P1. Reads the 12-year `pnl_*` and balance-sheet ledger rows (`app/ingestion/ pnl_history_client.py`, `screener_client.py::ingest_balance_sheet`, Stage P0) plus `ValuationHist… | ″ | calculations.engine, infrastructure.database, infrastructure.database.models | Supporting module | fundamental/calculations/ |
| quarterly_growth.py | Python | Quarterly Growth Score — recent quarterly performance given priority over the annual (FY) growth CAGRs `scoring.py::_growth_score()` alone would use. | ″ | calculations.quarterly_intelligence.series, calculations.scoring | Supporting module | fundamental/calculations/ |
| quarterly_sector_kpis.py | Python | Compute-on-read surface for the Quarterly Sector KPI Extraction Engine (`app/ingestion/quarterly_operating_metrics_ingestion.py`) — a SEPARATE concern from `app/calculations/quarterly_intelligence/` (which is generic, Screener-sourced, ever… | ″ | calculations.quarterly_intelligence.series, infrastructure.database | Supporting module | fundamental/calculations/ |
| score_refinement.py | Python | Score Refinement — the explicit "fold the new engines' metrics into the overall score" deliverable. | ″ | calculations.scoring | Supporting module | fundamental/calculations/ |
| scoring.py | Python | Scoring engine — translates calculated metrics into 0-100 component scores. | ″ | — | Supporting module | fundamental/calculations/ |
| screener_metrics_override.py | Python | Screener.in as Primary Source of Truth for `analysis.metrics` — a post-processing layer over `engine.py::MetricsCalculator.compute_all()`'s already-computed output. | ″ | calculations, calculations.balance_sheet_intelligence, calculations.engine, calculations.pl_intelligence.cascade, calculations.pnl_engine, infrastructure.database +1 | Supporting module | fundamental/calculations/ |
| screener_roce.py | Python | Screener.in's own ROCE — the single source for every ROCE the app shows (2026-10-06, user's instruction: "ROCE from Screener alone for all pages"). | ″ | calculations.engine, infrastructure.database.models | Supporting module | fundamental/calculations/ |
| statement_type_resolution.py | Python | Shared helper for the CONSOLIDATED/STANDALONE auto-detect path used by `pl_intelligence`, `balance_sheet_intelligence` and `cash_flow_intelligence`'s `compute_*` orchestrators. | ″ | — | Supporting module | fundamental/calculations/ |

#### `backend/app/calculations/balance_sheet_intelligence/`

| File | Type | Responsibility | Use case | Key internal deps | Entry point | Suggested category |
|---|---|---|---|---|---|---|
| __init__.py | Python | Balance Sheet Analysis Engine — implements `Important md files/ balance_sheet_analysis_engine_consolidated.md`'s 77-section spec, scoped to what this app's two real data sources actually support (see `canonical_fields.py` for the full accou… | ″ | calculations, calculations.balance_sheet_intelligence, calculations.balance_sheet_intelligence.integrity, calculations.pl_intelligence.cascade, calculations.statement_type_resolution, infrastructure.database +1 | Supporting module | fundamental/calculations/ |
| archetype.py | Python | Balance Sheet Archetype classifier (spec §40-45): STRONG / WEAK / MIDDLE / TRANSFORMING. | ″ | — | Supporting module | fundamental/calculations/ |
| canonical_fields.py | Python | Canonical Balance Sheet field set (spec §6-8 master data model). | ″ | — | Supporting module | fundamental/calculations/ |
| common_size.py | Python | Common-size balance sheet (spec §10): every line item as a % of total assets (both sides use the same denominator here, since Screener's `total_liabilities` already equals `total_assets` by construction). | ″ | calculations.balance_sheet_intelligence.snapshot | Supporting module | fundamental/calculations/ |
| coverage.py | Python | Data Availability / Coverage Audit (spec §54-56) — explicitly mandatory. | ″ | calculations.balance_sheet_intelligence.canonical_fields | Supporting module | fundamental/calculations/ |
| historical_trends.py | Python | Historical trends (spec §58-59): absolute/pct change, CAGR, average, median, peak, trough over 1/3/5/7/10Y windows, for every major balance sheet line. | ″ | calculations.balance_sheet_intelligence.snapshot, calculations.engine | Supporting module | fundamental/calculations/ |
| integrity.py | Python | The golden rule (spec §4): never analyze a balance sheet before validating `Total Assets == Total Liabilities + Equity`. | ″ | — | Supporting module | fundamental/calculations/ |
| leverage.py | Python | Leverage ratios (spec §28, §35). | ″ | — | Supporting module | fundamental/calculations/ |
| persistence.py | Python | Dual-writes the screenable Balance Sheet Intelligence metrics into the existing `fa_metric_data_points` ledger — gets full screener-filter support for free through the existing declarative `rules.yaml`/ `app/screening/engine.py` mechanism, … | ″ | infrastructure.database | Supporting module | fundamental/calculations/ |
| red_flags.py | Python | Red Flag engine (spec §46-53, 12 rules). | ″ | calculations.balance_sheet_intelligence.canonical_fields | Supporting module | fundamental/calculations/ |
| roce.py | Python | ROCE + DuPont decomposition (spec §37-39). | ″ | — | Supporting module | fundamental/calculations/ |
| sector_routing.py | Python | Sector routing (spec §61-62): Banks/NBFCs/Insurance skip inventory/DIO/DPO/CCC entirely — the spec's explicit instruction, since those concepts don't apply to a financial institution's balance sheet. | ″ | calculations.balance_sheet_intelligence.canonical_fields | Supporting module | fundamental/calculations/ |
| snapshot.py | Python | Single DB-reading entry point for this package (mirrors `pl_intelligence/cascade.py`'s role) — every other module here is a pure function operating on the dicts this module returns, no DB access of its own, matching how `pl_intelligence/cos… | ″ | calculations.balance_sheet_intelligence.canonical_fields, infrastructure.database | Supporting module | fundamental/calculations/ |
| sources_applications.py | Python | The "Balance Sheet House" (spec §9) — Sources of Funds vs. | ″ | calculations.balance_sheet_intelligence.canonical_fields | Supporting module | fundamental/calculations/ |
| working_capital.py | Python | Working capital / liquidity ratios (spec §32-34). **Source priority (rewritten 2026-09-23, explicit user directive — "Screener's consolidated values should be the first preference and yfinance should be the fallback"): Screener's `.ratios()… | ″ | — | Supporting module | fundamental/calculations/ |

#### `backend/app/calculations/cash_flow_intelligence/`

| File | Type | Responsibility | Use case | Key internal deps | Entry point | Suggested category |
|---|---|---|---|---|---|---|
| __init__.py | Python | Cash Flow Analysis Engine — implements `Important md files/ cash_flow_analysis_engine_standalone.md`'s 68-section spec, primary-sourced from Screener.in's undocumented "schedules" API (see `app/ingestion/screener_client.py::ingest_cash_flow… | ″ | calculations.balance_sheet_intelligence.historical_trends, calculations.balance_sheet_intelligence.snapshot, calculations.cash_flow_intelligence, calculations.pl_intelligence.cascade, calculations.statement_type_resolution | Supporting module | fundamental/calculations/ |
| archetype.py | Python | Cash Flow Archetypes (spec §61) — 6 descriptive patterns, explicitly "analytical archetypes," not investment ratings (spec's own instruction). | ″ | — | Supporting module | fundamental/calculations/ |
| canonical_fields.py | Python | Canonical Cash Flow field set (spec §4-5, §17, §24). | ″ | — | Supporting module | fundamental/calculations/ |
| conversion.py | Python | CFO / Operating Profit conversion (spec §7-9) — the spec's mandatory headline metric, genuinely new (not computed anywhere in this app before this engine). | ″ | — | Supporting module | fundamental/calculations/ |
| coverage.py | Python | Data Availability / Coverage Audit (spec §43-45) — explicitly mandatory. | ″ | calculations.cash_flow_intelligence.canonical_fields | Supporting module | fundamental/calculations/ |
| fcf.py | Python | Free Cash Flow (spec §19-20) — Screener's own reported `free_cash_flow` is the primary figure (top-level `.cash_flow()` ingestion), cross-checked against `CFO − /Capex/` computed here from the real schedule data; FCF quality classification … | ″ | — | Supporting module | fundamental/calculations/ |
| financing.py | Python | Financing Cash Flow — CFF breakdown (spec §24), debt financing classification (spec §25, using GROSS raised/repaid — this engine's whole reason for choosing Screener's schedules over yfinance), dividend/buyback cash outflow (spec §27-28). | ″ | — | Supporting module | fundamental/calculations/ |
| forensic_patterns.py | Python | Forensic Cash Flow Patterns (spec §38) — combinations of signals, not single ratios. | ″ | — | Supporting module | fundamental/calculations/ |
| investing.py | Python | Investing Cash Flow — CFI breakdown (spec §17), asset-sale dependency (spec §22), and unallocated-capital-drag detection (spec §23). | ″ | — | Supporting module | fundamental/calculations/ |
| persistence.py | Python | Dual-writes the screenable Cash Flow Intelligence metrics into the existing `fa_metric_data_points` ledger — full screener-filter support for free through the existing declarative `rules.yaml`/`app/screening/engine.py` mechanism, mirroring … | ″ | infrastructure.database | Supporting module | fundamental/calculations/ |
| reconciliation.py | Python | CFO reconciliation bridge (spec §6) and cash bridge (spec §30-31) — the central "how did profit become cash" story this engine exists to tell. | ″ | — | Supporting module | fundamental/calculations/ |
| red_flags.py | Python | Red Flag engine — the 2 source-mandated flags (spec §39) plus a small set of additional application-level diagnostics (spec §40) that aren't already covered by `forensic_patterns.py`'s 7 combination patterns. | ″ | — | Supporting module | fundamental/calculations/ |
| snapshot.py | Python | Single DB-reading entry point for this package (mirrors `balance_sheet_intelligence/snapshot.py`'s role) — every other module here is a pure function operating on the dicts this module returns, no DB access of its own. | ″ | calculations.balance_sheet_intelligence.snapshot, calculations.cash_flow_intelligence.canonical_fields, infrastructure.database | Supporting module | fundamental/calculations/ |
| volatility.py | Python | CFO Volatility (spec §11) — never classified from one period. | ″ | — | Supporting module | fundamental/calculations/ |
| working_capital_impact.py | Python | Working Capital Cash Impact (spec §12-15) — where operating cash went, broken into receivables/inventory/payables/other, plus the receivables/inventory cash-drag cross-checks against revenue growth (spec §13-14). | ″ | — | Supporting module | fundamental/calculations/ |

#### `backend/app/calculations/pl_intelligence/`

| File | Type | Responsibility | Use case | Key internal deps | Entry point | Suggested category |
|---|---|---|---|---|---|---|
| __init__.py | Python | Fundamental P&L Analysis Engine — "P&L Intelligence" (new, additive layer). | ″ | calculations.pl_intelligence.cascade, calculations.pl_intelligence.cost_structure, calculations.pl_intelligence.diagnostics, calculations.pl_intelligence.doubling_velocity, calculations.pl_intelligence.earnings_quality, calculations.pl_intelligence.margin_headroom +7 | Supporting module | fundamental/calculations/ |
| canonical_fields.py | Python | Canonical P&L field set (spec Stage 1 — normalization layer). | ″ | — | Supporting module | fundamental/calculations/ |
| cascade.py | Python | Income cascade builder (spec Stage 2): Revenue -> COGS -> Gross Profit -> OPEX -> EBITDA -> Depreciation -> EBIT -> Finance Cost/Other Income/ Exceptional -> PBT -> Tax -> PAT, per fiscal period, for ONE explicit statement type. | ″ | calculations.engine, calculations.pl_intelligence.canonical_fields, infrastructure.database | Supporting module | fundamental/calculations/ |
| confidence.py | Python | Shared confidence-tagging helper (spec Stage 22). | ″ | — | Supporting module | fundamental/calculations/ |
| cost_structure.py | Python | Cost structure analysis (spec Stage 3) — explains WHY margins move, not just that they moved. | ″ | calculations.engine, calculations.pl_intelligence.canonical_fields | Supporting module | fundamental/calculations/ |
| diagnostics.py | Python | Earnings bridge (Stage 12), operating leverage detector (Stage 13), interest & overhead trap detector (Stage 14), margin stability score (Stage 15). | ″ | calculations.engine | Supporting module | fundamental/calculations/ |
| doubling_velocity.py | Python | Revenue & profit doubling velocity engine (spec Stage 7). | ″ | — | Supporting module | fundamental/calculations/ |
| earnings_quality.py | Python | Quality of Earnings engine (spec Stage 10-11). | ″ | calculations.engine | Supporting module | fundamental/calculations/ |
| margin_headroom.py | Python | Margin ceiling / headroom engine (spec Stage 6). | ″ | — | Supporting module | fundamental/calculations/ |
| margin_trends.py | Python | Margin trend engine (spec Stage 4) — classifies a margin series into Expansion/Stable/Compression/Volatile, a stricter 4-state read than `pnl_engine.py::_margin_stats`'s vs-average comparison (which only answers "above/below own history", n… | ″ | — | Supporting module | fundamental/calculations/ |
| peer_engine.py | Python | Intra-sector peer engine (spec Stage 5, Stage 23). | ″ | calculations.pl_intelligence.cascade, infrastructure.database, infrastructure.database.models, pipeline.peer_selection | Supporting module | fundamental/calculations/ |
| persistence.py | Python | Persists one company's P&L Intelligence computation to the 5 tables `alembic/versions/0027_pl_intelligence.py` created. | ″ | infrastructure.database, infrastructure.database.models | Supporting module | fundamental/calculations/ |
| rules.py | Python | Rule-based P&L diagnostics (spec Stage 19) — the 8 named flags, each a pure function over already-computed values (never raw series, never an LLM). | ″ | — | Supporting module | fundamental/calculations/ |
| scoring.py | Python | M1-M5 weighted P&L Master Score (spec Stage 16-17). | ″ | calculations.pl_intelligence.earnings_quality | Supporting module | fundamental/calculations/ |
| standalone_consolidated.py | Python | Standalone vs Consolidated engine (spec Stage 8) + subsidiary contribution (Stage 9). | ″ | infrastructure.database, infrastructure.database.models | Supporting module | fundamental/calculations/ |

#### `backend/app/calculations/quarterly_intelligence/`

| File | Type | Responsibility | Use case | Key internal deps | Entry point | Suggested category |
|---|---|---|---|---|---|---|
| __init__.py | Python | Quarterly Report Extraction Engine — compute layer (Tier 1). | ″ | calculations.quarterly_intelligence.flags, calculations.quarterly_intelligence.growth, calculations.quarterly_intelligence.margin_trend, calculations.quarterly_intelligence.series | Supporting module | fundamental/calculations/ |
| flags.py | Python | Deterministic "what changed" flags over a quarterly series — a small, cheap rule set, same spirit as `pl_intelligence/rules.py`'s flag pattern but on a quarterly cadence. | ″ | — | Supporting module | fundamental/calculations/ |
| growth.py | Python | QoQ (sequential) and YoY growth over a quarterly `{period: value}` series (periods are ISO quarter-end dates, e.g. | ″ | — | Supporting module | fundamental/calculations/ |
| margin_trend.py | Python | Quarterly margin trend classification — reuses `pl_intelligence/margin_trends.py::classify_margin_direction()` outright rather than reimplementing the EXPANSION/STABLE/COMPRESSION/VOLATILE/ INSUFFICIENT_DATA logic for a second cadence. | ″ | calculations.engine, calculations.pl_intelligence.margin_trends | Supporting module | fundamental/calculations/ |
| persistence.py | Python | Dual-writes a small screenable subset of the Quarterly Intelligence result back into the `fa_metric_data_points` ledger — same convention as `pl_intelligence/persistence.py::sync_to_metric_ledger()`. | ″ | infrastructure.database | Supporting module | fundamental/calculations/ |
| series.py | Python | Reads `qtr_*` ledger rows into {period: value} series — same pattern as `pl_intelligence/cascade.py::_series()`, pointed at the quarterly namespace. | ″ | infrastructure.database | Supporting module | fundamental/calculations/ |

#### `backend/app/canslim/`

| File | Type | Responsibility | Use case | Key internal deps | Entry point | Suggested category |
|---|---|---|---|---|---|---|
| __init__.py | Python | CANSLIM: William O'Neil's growth screen, on its own page for every stock. | ″ | — | Supporting module | canslim/ (stays: cross-domain screen) |
| runner.py | Python | Compute CANSLIM for every active stock from stored data (a few minutes, nothing fetched). cd backend && .venv/bin/python -m app.canslim.runner | ″ | canslim, framework, framework.screener_series, infrastructure.database.client, infrastructure.database.models, prices.benchmarks | CLI: `python -m app.canslim.runner`, daily.sh | canslim/ (stays: cross-domain screen) |
| score.py | Python | The seven CANSLIM letters, each scored 0-100 from stored data. | ″ | — | Supporting module | canslim/ (stays: cross-domain screen) |

#### `backend/app/company_kpis/`

| File | Type | Responsibility | Use case | Key internal deps | Entry point | Suggested category |
|---|---|---|---|---|---|---|
| __init__.py | Python | Company KPIs: the operating numbers, segment figures and stated plans each company publishes in its quarterly investor presentation, or its results press release when it has no deck. | ″ | — | Supporting module | fundamental/company_kpis/ |
| extract.py | Python | Have the model read the filing, then keep only what can be found on the page it cites. | ″ | company_kpis.pages, config, llm.client, llm.schemas.company_kpis | Supporting module | fundamental/company_kpis/ |
| pages.py | Python | The filing's printed text, one page at a time: what every extracted value is checked against. | ″ | ingestion.pdfium_lock | Supporting module | fundamental/company_kpis/ |
| runner.py | Python | Read each company's filing once a quarter, after its result date on the calendar. cd backend && .venv/bin/python -m app.company_kpis.runner # what is due, for an hour at most cd backend && .venv/bin/python -m app.company_kpis.runner --symbo… | ″ | company_kpis, config, infrastructure.database.client, infrastructure.database.models, ingestion, ingestion.nse_investor_presentation_client +3 | CLI: `python -m app.company_kpis.runner`, daily.sh | fundamental/company_kpis/ |

#### `backend/app/convergence/`

| File | Type | Responsibility | Use case | Key internal deps | Entry point | Suggested category |
|---|---|---|---|---|---|---|
| __init__.py | Python | Investment convergence: brings the framework's scores, the Stage Screener and a new reward/risk reading together on the Combined Score page. | ″ | — | Supporting module | convergence/ (stays: cross-domain) |
| risk_reward.py | Python | Reward/risk from stored prices. A rule of thumb from chart levels, not a forecast. invalidation the nearest structural level at least `min_stop_pct` under the price: the last daily swing low, `sma_cushion_pct` under the 30-week average, or the 20-week low. | ″ | calculations.scoring | Supporting module | convergence/ (stays: cross-domain) |
| runner.py | Python | Build every stock's convergence read from stored scores (seconds, nothing fetched). | ″ | convergence, framework, framework.decisions, infrastructure.database.client, infrastructure.database.models, prices.benchmarks | CLI: `python -m app.convergence.runner`, daily.sh | convergence/ (stays: cross-domain) |
| score.py | Python | The five dimensions, the combined score, the gates and the written assessment. | ″ | stages | Supporting module | convergence/ (stays: cross-domain) |
| settings.py | Python | The method's weights and gates. Defaults live here; the page can override any of them (table `convergence_settings`). | ″ | infrastructure.database.models | Supporting module | convergence/ (stays: cross-domain) |

#### `backend/app/daily/`

| File | Type | Responsibility | Use case | Key internal deps | Entry point | Suggested category |
|---|---|---|---|---|---|---|
| __init__.py | Python | Daily Market Intelligence: a daily discovery layer over the stored prices and NSE's bhavcopy. | ″ | — | Supporting module | markets/daily/ |
| accumulation.py | Python | Accumulation signs for the Daily Market Intelligence page (phase 3): OBV, the accumulation / distribution line, up- and down-day volume, delivery participation, support, volume dry-up and range contraction, and an early-accumulation score t… | ″ | — | Supporting module | markets/daily/ |
| bhavcopy.py | Python | NSE's full daily bhavcopy, from NSE's own archive: one CSV per session with, for every symbol, the official open/high/low/close, NSE's previous close, traded quantity, turnover, number of trades, and delivery quantity and percentage. https:… | ″ | infrastructure.database.models, logger, prices.nse_indices | Supporting module | markets/daily/ |
| research.py | Python | Phase 4 of the Daily Market Intelligence page: each research engine's stored reading per stock, for the research shortlist to check daily discoveries against. | ″ | framework, infrastructure.redis.client, market | Supporting module | markets/daily/ |
| runner.py | Python | Nightly step for the Daily Market Intelligence page: fetch NSE's bhavcopy for every session not stored yet (the first run fills about a year), then drop the cached session tables. cd backend && uv run python -m app.daily.runner # new sessio… | ″ | daily, infrastructure.database.client, prices | CLI: `python -m app.daily.runner`, daily.sh | markets/daily/ |
| session.py | Python | One completed session's table for the Daily Market Intelligence page: every NSE share that traded, with the measures the page ranks and filters by. | ″ | daily, infrastructure.redis.client, prices.benchmarks, prices.live | Supporting module | markets/daily/ |

#### `backend/app/data/`

| File | Type | Responsibility | Use case | Key internal deps | Entry point | Suggested category |
|---|---|---|---|---|---|---|
| __init__.py | Python | Package marker (empty). | ″ | — | Supporting module | ingestion/ (yfinance_client.py) |
| yfinance_client.py | Python | Fetches historical financial statements from yfinance for Indian stocks. | ″ | infrastructure.redis.client, logger | Supporting module | ingestion/ (yfinance_client.py) |

#### `backend/app/framework/`

| File | Type | Responsibility | Use case | Key internal deps | Entry point | Suggested category |
|---|---|---|---|---|---|---|
| __init__.py | Python | Stock Quality & Portfolio Replacement framework. | ″ | — | Supporting module | fundamental/framework/ |
| business_quality.py | Python | Business Quality — "is this a good business?" (framework section 3). | ″ | calculations.governance_scoring, calculations.scoring, framework.screener_series, infrastructure.database.models, risk.record | Supporting module | fundamental/framework/ |
| decision.py | Python | Decision engine — classification, action and position-size guidance from the framework's separate scores (sections 13, 15, 16, 17, 20, 22). | ″ | — | Supporting module | fundamental/framework/ |
| decisions.py | Python | Stores the decision engine's result on each stock's latest `fw_scores` row, and finds the best same-sector alternative (section 20's "vs best same-sector alternative" and the replacement recommendation). | ″ | framework, framework.decision, infrastructure.database.models, risk.record | Supporting module | fundamental/framework/ |
| engine.py | Python | Runs the framework's scores for one company from data the app already has and stores them. | ″ | framework, framework.business_quality, framework.decisions, framework.fundamental, framework.momentum, framework.quality +7 | Supporting module | fundamental/framework/ |
| explain.py | Python | Plain-language reasoning for a stock's decision (framework section 21's agent prompt), written by the configured model (gpt-oss) from the stored numbers only. | ″ | bie.llm_assist, config, framework.decision, llm.schemas.batch3 | Supporting module | fundamental/framework/ |
| fundamental.py | Python | Fundamental Score — "are the financial numbers strong?" (framework section 4). | ″ | calculations.scoring, framework, framework.screener_series | Supporting module | fundamental/framework/ |
| inputs.py | Python | The four Fundamental Score inputs the older category scores did not cover (share dilution, dividend sustainability, earnings consistency, working-capital trend) and the "double in" measure. | ″ | calculations.scoring, framework.screener_series, infrastructure.database.metric_store, nse_mcp, nse_mcp.corporate_actions | Supporting module | fundamental/framework/ |
| momentum.py | Python | Quality Momentum — how the Quality Score is changing (framework section 10). | ″ | calculations.quarterly_growth, calculations.scoring, framework.business_quality, framework.fundamental, framework.quality, framework.screener_series +2 | Supporting module | fundamental/framework/ |
| price_stats.py | Python | Price statistics from the stored daily history (app/prices/). | ″ | infrastructure.database.client, prices | Supporting module | fundamental/framework/ |
| quality.py | Python | Quality Score — the framework's first gate (section 2). | ″ | — | Supporting module | fundamental/framework/ |
| quantitative.py | Python | Quantitative Score — "are the measurable numbers getting better or worse?" (framework section 5). | ″ | calculations.scoring, framework, framework.screener_series | Supporting module | fundamental/framework/ |
| relative_strength.py | Python | Relative Strength Score — "is the stock doing better than the market, its sector and its peers?" (framework section 6). | ″ | calculations.scoring, framework, infrastructure.database.models, prices | Supporting module | fundamental/framework/ |
| screener_series.py | Python | A company's Screener annual history from the ledger, one basis throughout. | ″ | calculations, infrastructure.database.models | Supporting module | fundamental/framework/ |
| sector_rank.py | Python | Peer-relative quality (framework section 11): where a stock's Quality Score ranks among stocks in the same line of business — "Pharma stock A: 58, rank #3 of 30" can be the stronger holding than "IT stock B: 65, rank #15 of 25". | ″ | — | Supporting module | fundamental/framework/ |
| store.py | Python | `fw_scores`: one row per stock, per day, per basis. | ″ | infrastructure.database.models | Supporting module | fundamental/framework/ |
| technical.py | Python | Technical Score — "is price behaviour confirming strength or reversal?" (framework section 7). | ″ | calculations.scoring, prices, technical.divergence.engine, technical.indicators.plugin, technical.indicators.plugins.macd, technical.indicators.plugins.rsi | Supporting module | fundamental/framework/ |
| trend.py | Python | Trend classification — the direction of the business, not of the price (framework section 9): Improving, Stable, Cyclical, Declining or Insufficient data. | ″ | — | Supporting module | fundamental/framework/ |
| valuation.py | Python | Valuation Score — "is the current price reasonable?" (framework section 8). | ″ | calculations.scoring, framework.screener_series, infrastructure.database.client | Supporting module | fundamental/framework/ |

#### `backend/app/infrastructure/`

| File | Type | Responsibility | Use case | Key internal deps | Entry point | Suggested category |
|---|---|---|---|---|---|---|
| __init__.py | Python | Package marker (empty). | ″ | — | Supporting module | infrastructure/ (stays) |

#### `backend/app/infrastructure/database/`

| File | Type | Responsibility | Use case | Key internal deps | Entry point | Suggested category |
|---|---|---|---|---|---|---|
| __init__.py | Python | Package marker (empty). | ″ | — | Supporting module | infrastructure/ (stays) |
| client.py | Python | SQLAlchemy engine and session factory (`get_db`, `get_session_factory`), DB health check and shutdown. | ″ | config, logger | Supporting module | infrastructure/ (stays) |
| metric_store.py | Python | Provenance-aware store for sector metrics that don't come from yfinance. | ″ | infrastructure.database.models, logger | Supporting module | infrastructure/ (stays) |
| models.py | Python | Every SQLAlchemy ORM model (109 tables): stocks, analyses, metric ledger, BIE facts/documents, scores, prices, scans, portfolio, auth, validation results. | ″ | — | Supporting module | infrastructure/ (stays) |

#### `backend/app/infrastructure/redis/`

| File | Type | Responsibility | Use case | Key internal deps | Entry point | Suggested category |
|---|---|---|---|---|---|---|
| __init__.py | Python | Package marker (empty). | ″ | — | Supporting module | infrastructure/ (stays) |
| client.py | Python | App-wide Redis cache helpers (`cache_get/set/delete`, JSON variants) under the `fa:` key prefix. | ″ | config, logger | Supporting module | infrastructure/ (stays) |

#### `backend/app/infrastructure/storage/`

| File | Type | Responsibility | Use case | Key internal deps | Entry point | Suggested category |
|---|---|---|---|---|---|---|
| __init__.py | Python | Package marker (empty). | ″ | — | Supporting module | infrastructure/ (stays) |
| minio_client.py | Python | Thin MinIO (S3-compatible) wrapper — Architecture v2 Stage 7. Durable raw document storage, closing a real gap: BSE filing PDFs previously only existed in Redis with a 24h TTL and were gone after that (an extracted GNPA/NNPA/CAR value could… | ″ | config, logger | Supporting module | infrastructure/ (stays) |

#### `backend/app/ingestion/`

| File | Type | Responsibility | Use case | Key internal deps | Entry point | Suggested category |
|---|---|---|---|---|---|---|
| __init__.py | Python | Package marker (empty). | ″ | — | Supporting module | ingestion/ (stays) |
| annual_report_ingestion.py | Python | THE Annual Report Extraction Engine — canonical reference for every sector-specific note-extraction area in this app. | ″ | config, infrastructure.database, infrastructure.database.models, infrastructure.redis.client, infrastructure.storage.minio_client, ingestion +6 | Supporting module | ingestion/ (stays) |
| annual_report_locator.py | Python | Locates the pages worth reading in a 600+ page annual report — pure Python text search, zero LLM cost. | ″ | validation.grounding | Supporting module | ingestion/ (stays) |
| arthneeti_client.py | Python | Results & Concall Highlights scraper — arthneeti.com, primary source (2026-09-15 user directive: arthneeti.com already runs its own AI pass over every concall and publishes readable highlight bullets per topic; re-deriving the same narrativ… | ″ | infrastructure.database.models, infrastructure.redis.client, logger | Supporting module | ingestion/ (stays) |
| banking_ingestion.py | Python | Orchestrates banking-metric ingestion for the pilot sector, per sector_frameworks/banking.md sections 20-26 (source hierarchy + provenance). | ″ | bie, bie.nse_filings, infrastructure.database, infrastructure.database.models, infrastructure.redis.client, infrastructure.storage.minio_client +7 | Supporting module | ingestion/ (stays) |
| bse_client.py | Python | Client for BSE's public (unofficial, reverse-engineered) JSON API. | ″ | config, infrastructure.redis.client, logger | Supporting module | ingestion/ (stays) |
| cea_client.py | Python | CEA monthly Executive Summary -> all-India thermal PLF by ownership sector. | ″ | infrastructure.database, ingestion, logger | Supporting module | ingestion/ (stays) |
| concall_parser.py | Python | Speaker/section transcript parsing — Concall Intelligence System, Stage C1. Pure deterministic parsing, no LLM — confirmed live-testing two real transcripts (HDFC Bank, TCS) that the "SpeakerName: text" format with indented continuation lin… | ″ | infrastructure.database.models, infrastructure.storage.minio_client, logger | Supporting module | ingestion/ (stays) |
| earnings_call_client.py | Python | Earnings-call transcript ingestion — sector-agnostic by design, not IT-only. | ″ | infrastructure.database, infrastructure.database.models, infrastructure.storage.minio_client, ingestion, ingestion.nse_concall_client, llm.client +3 | Supporting module | ingestion/ (stays) |
| estimate_revisions_client.py | Python | Earnings estimate revisions, from Yahoo Finance. | ″ | infrastructure.database.client, infrastructure.database.models, logger | CLI: `python -m app.ingestion.estimate_revisions_client`, weekly.sh | ingestion/ (stays) |
| indianapi_client.py | Python | IndianAPI.in (stock.indianapi.in) — Free plan. | ″ | config, infrastructure.database.models, infrastructure.redis.client, logger | Supporting module | ingestion/ (stays) |
| live_price.py | Python | Current-price snapshot, fetched fresh at the moment it's needed (analysis run, or report generation later) rather than reused from Stage 2's financial data collection, which can be hours old by the time a PDF is (re)generated. | ″ | logger, prices.nse_market | Supporting module | ingestion/ (stays) |
| news_feeds.py | Python | Headlines from publishers' RSS feeds, matched to listed companies. | ″ | infrastructure.database.models, logger, risk.names | Supporting module | ingestion/ (stays) |
| news_search_client.py | Python | Broader news search — Deep Research System, Stage R2. Extends the existing `company_news` table (already has provider/source/dedup-by-URL, populated so far only by yfinance_extended_client.py's Yahoo-sourced rows — a handful of headlines pe… | ″ | infrastructure.database.models, ingestion.yfinance_extended_client, logger | Supporting module | ingestion/ (stays) |
| nse_client.py | Python | Client for NSE's annual-reports API. nseindia.com was Akamai-blocked (403 on everything) earlier in this project's life — that turned out to be transient/IP-reputation-based, not a permanent wall: re-tested 2026-09-06 and found fully reacha… | ″ | config, logger | Supporting module | ingestion/ (stays) |
| nse_concall_client.py | Python | NSE earnings-call transcript discovery + raw storage — Concall Intelligence System, Stage C0. Deliberately narrow: find the filing, download it, store it durably, parse only the cover-page metadata (quarter/call date/management participants). | ″ | infrastructure.database.models, infrastructure.storage.minio_client, ingestion, logger | Supporting module | ingestion/ (stays) |
| nse_equity_list_client.py | Python | NSE's official full equity list (`EQUITY_L.csv`, ~2,580 rows, every listed EQ/BE/BZ symbol) — used to fill gaps in the `stocks` universe, which was originally built from Screener's "market cap > 1000cr" screen (`scripts/classify_stocks_scre… | ″ | data.yfinance_client, infrastructure.database.models, logger, quick_analysis.runner, quick_analysis.scorer, quick_analysis.store | Supporting module | ingestion/ (stays) |
| nse_investor_presentation_client.py | Python | NSE quarterly Investor Presentation discovery + download — the fetch half of the Quarterly Sector KPI Extraction Engine (2026-09-20). | ″ | infrastructure.database.models, infrastructure.storage.minio_client, ingestion, logger | Supporting module | ingestion/ (stays) |
| nse_ipo_client.py | Python | NSE IPO issue tracking — fetches the full public-issue archive (`/api/public-past-issues`, confirmed live: 1,452 rows across every security type back to 2016 — this is the same data NSE's own "IPO-PastIssue" CSV export on https://www.nseind… | ″ | data.yfinance_client, infrastructure.database.models, logger, quick_analysis.scorer, quick_analysis.store | Supporting module | ingestion/ (stays) |
| nse_toll_disclosure_client.py | Python | Monthly toll-revenue disclosures (road operators, e.g. | ″ | infrastructure.database, ingestion, logger | Supporting module | ingestion/ (stays) |
| pdf_ocr.py | Python | OCR for BSE's scanned quarterly-results filings. | ″ | ingestion.pdfium_lock | Supporting module | ingestion/ (stays) |
| pdfium_lock.py | Python | One lock for every PDFium call in the process. | ″ | — | Supporting module | ingestion/ (stays) |
| pnl_history_client.py | Python | Multi-year P&L ingestion — P&L Analysis System, Stage P0. Screener.in's `profit_loss()` returns 12 years + TTM for every company checked (TCS, Maruti, live-probed 2026-09-13) — sales, expenses (one aggregate line, no material/employee/power… | ″ | infrastructure.database, ingestion.screener_client, ingestion.screener_pages, logger | Supporting module | ingestion/ (stays) |
| ppac_client.py | Python | PPAC (Petroleum Planning & Analysis Cell) monthly "Snapshot of India's Oil & Gas data". | ″ | infrastructure.database, ingestion, logger | Supporting module | ingestion/ (stays) |
| quarterly_operating_metrics_ingestion.py | Python | Quarterly Sector KPI Extraction Engine (2026-09-20) — the quarterly counterpart to `annual_report_ingestion.py`'s per-sector "operating metrics" areas, sourced from a different document type entirely: NSE quarterly Investor Presentation fil… | ″ | calculations.quarterly_intelligence.series, infrastructure.database, ingestion, ingestion.annual_report_locator, ingestion.cea_client, ingestion.nse_concall_client +7 | Supporting module | ingestion/ (stays) |
| quarterly_results_client.py | Python | Quarterly Report Extraction Engine — Tier 1. Screener.in's `quarterly_results()` returns the same per-quarter P&L shape as `profit_loss()` (confirmed live on PIDILITIND: 13 quarters, both statement types), keyed `date` ("Mon YYYY") instead … | ″ | infrastructure.database, ingestion.pnl_history_client, ingestion.screener_client, ingestion.screener_pages, logger | Supporting module | ingestion/ (stays) |
| screener_client.py | Python | Ingests figures from Screener.in via the locally-installed `openscreener` package (Playwright-based scraper) — both standalone and consolidated, stored as separate rows (see metric_store.py's statement_type axis) so neither silently overwri… | ″ | config, infrastructure.database, infrastructure.database.models, ingestion.screener_pages, logger | Supporting module | ingestion/ (stays) |
| screener_pages.py | Python | One read of a company's Screener page, shared by every Screener ingest. | ″ | — | Supporting module | ingestion/ (stays) |
| screener_shareholding_client.py | Python | Screener.in shareholding pattern — supplementary promoter/FII/DII/public holding history alongside Stage 3's NSE-sourced shareholding_client.py. | ″ | infrastructure.database.models, ingestion.screener_pages, logger | Supporting module | ingestion/ (stays) |
| shareholding_client.py | Python | NSE shareholding-pattern ingestion — Architecture v2 Stage 3, the governance/integrity layer's data source. | ″ | infrastructure.database.models, ingestion, logger | Supporting module | ingestion/ (stays) |
| tradingview_segments_client.py | Python | Business segment revenue — Deep Research System, Stage R1. Sourced from TradingView's financials-segments page (free, no login wall) — confirmed live (Jyothy Labs, 2026-09-14) to return a genuine multi-segment revenue table. | ″ | infrastructure.database, infrastructure.database.models, logger | Supporting module | ingestion/ (stays) |
| trai_client.py | Python | TRAI monthly telecom-subscription report -> operator market shares. | ″ | infrastructure.database, ingestion, logger | Supporting module | ingestion/ (stays) |
| trendlyne_client.py | Python | Trendlyne.com — broker research-report history, free table only. | ″ | infrastructure.database.models, logger | Supporting module | ingestion/ (stays) |
| valuation_history_client.py | Python | Historical P/E and P/B ingestion — Architecture v2 Stage 4. Combines three independent things, per-field, taking whichever source actually has data for a given fiscal year rather than picking one source and accepting its gaps: - EPS per yea… | ″ | calculations.engine, data.yfinance_client, infrastructure.database.models, logger, prices.store | Supporting module | ingestion/ (stays) |
| yfinance_extended_client.py | Python | Yahoo Finance extended fundamental data — every "available, unused" item from the 2026-09-13 yfinance API audit, all pulled from the same Ticker object. | ″ | infrastructure.database.models, logger | Supporting module | ingestion/ (stays) |

#### `backend/app/interpretation/`

| File | Type | Responsibility | Use case | Key internal deps | Entry point | Suggested category |
|---|---|---|---|---|---|---|
| __init__.py | Python | Package marker (empty). | ″ | — | Supporting module | fundamental/interpretation/ |
| blueprint_validator.py | Python | Output validator — Stage L2. Summary.md section 20: check that a generated section doesn't introduce a number the master object never supplied, before it reaches a rendered report. | ″ | logger | Supporting module | legacy/ then remove (unused Llama pipeline) |
| brand_extraction.py | Python | Structured brand extraction — Premium PDF System, Stage B1. Uses `local_llm_client` (local Llama primary, same client the report-blueprint narrative pipeline uses — see llama_interpreter.py) rather than `llm_client` (the concall system's Gr… | ″ | config, infrastructure.database.models, llm.client, llm.schemas.brands, logger | Supporting module | fundamental/interpretation/ |
| concall_highlights_fallback.py | Python | Deterministic "Results & Concall Highlights" fallback — used only when `arthneeti_client.ingest_concall_highlights` finds no matching page for a company+quarter (2026-09-15). | ″ | infrastructure.database.models, interpretation.concall_report_data | Supporting module | fundamental/interpretation/ |
| concall_report_data.py | Python | Shared query layer for rendering Concall Intelligence data into both PDF report paths — Stage C5, extended by the Premium PDF System's Stages B2/B3/ B5 (2026-09-14: topic-sentiment grid, quarter-over-quarter change detection, guidance consistency score). | ″ | infrastructure.database.models | Supporting module | fundamental/interpretation/ |
| concall_retrieval.py | Python | Embedding + vector retrieval — Concall Intelligence System, Stage C2. Builds `concall_chunks` from Stage C1's parsed utterances and answers "what did management say about X" via pgvector cosine similarity — the doc's explicit division of la… | ″ | infrastructure.database.models, interpretation.embeddings, logger | Supporting module | fundamental/interpretation/ |
| context_builder.py | Python | Context Builder — Stage L0, second half. | ″ | calculations.balance_sheet_intelligence.coverage, calculations.cash_flow_intelligence.coverage | Supporting module | legacy/ then remove (only tests import it) |
| credibility.py | Python | Guidance consistency + promise tracking — Concall Intelligence System, Stage C4. Pure deterministic Python, no LLM anywhere in this file. | ″ | infrastructure.database.models | Supporting module | fundamental/interpretation/ |
| embeddings.py | Python | Local embedding client — Concall Intelligence System, Stage C2. The concall doc specifies EmbeddingGemma; that's not pulled locally (only `qwen3-embedding` and `llama3.2:3b` are, confirmed via `ollama list`). | ″ | config, logger | Supporting module | fundamental/interpretation/ |
| guidance_extraction.py | Python | Management guidance extraction — Concall Intelligence System, Stage C3. Uses `llm_client` (Groq gpt-oss-20b primary, local Llama fallback on rate limit) rather than `local_llm_client` (the inverse, local-primary) that the rest of this sessi… | ″ | config, infrastructure.database.models, llm.client, llm.schemas.batch3, logger | Supporting module | fundamental/interpretation/ |
| llama_interpreter.py | Python | Blueprint generator — Stage L1. Calls the local-Llama-primary client (`app/llm/client.py::local_llm_client`) once per modular section (`app/interpretation/prompts/sections.py`), assembling Summary.md section 9's Report Blueprint shape: `{re… | ″ | interpretation.blueprint_validator, interpretation.context_builder, interpretation.prompts.sections, llm.client, logger | Supporting module | legacy/ then remove (unused Llama pipeline) |
| master_object.py | Python | Master Company Data Object — Stage L0 of the Llama Report Interpretation Architecture (see `Sector md files/Summary.md`, section 6). | ″ | calculations.balance_sheet_intelligence, calculations.cash_flow_intelligence, calculations.pl_intelligence, calculations.pnl_engine, infrastructure.database, infrastructure.database.models +1 | Supporting module | legacy/ then remove (unused Llama pipeline) |
| peer_price_performance.py | Python | Rebased peer price performance — Premium PDF System, Stage B4. Fetches 1Y daily close history via yfinance for the subject company + its peers (same `.NS`/`.BO` suffix convention already used in valuation_history_client.py's `_monthly_price… | ″ | logger, prices.store | Supporting module | fundamental/interpretation/ |
| price_chart.py | Python | 1-year and 5-year price history — NSE's stored prices (app/prices/nse_stocks.py) since 15 Nov 2026; yfinance before, and still for BSE-only stocks, no login/broker dependency (2026-09-15: TradingView Desktop wouldn't stay running long enoug… | ″ | logger, prices.store | Supporting module | fundamental/interpretation/ |

#### `backend/app/interpretation/prompts/`

| File | Type | Responsibility | Use case | Key internal deps | Entry point | Suggested category |
|---|---|---|---|---|---|---|
| __init__.py | Python | Package marker (empty). | ″ | — | Supporting module | legacy/ then remove (unused Llama pipeline) |
| sections.py | Python | Modular prompt definitions — Stage L1, Summary.md section 16 ("modular prompts, not one massive prompt") and section 17 (the strict system rules). | ″ | — | Supporting module | legacy/ then remove (unused Llama pipeline) |

#### `backend/app/jobs/`

| File | Type | Responsibility | Use case | Key internal deps | Entry point | Suggested category |
|---|---|---|---|---|---|---|
| __init__.py | Python | Scheduled job chains (plan Phase 8): the cross-process lock and the nightly/weekly chains on the task runner. | ″ | — | Supporting module | jobs/ (stays) |
| lock.py | Python | One lock across processes for the jobs that rebuild prices and the price-based pages (plan Phase 8). | ″ | — | Supporting module | jobs/ (stays) |
| nightly.py | Python | The nightly and weekly job chains on the task runner, under the price-jobs lock (plan Phase 8). cd backend && .venv/bin/python -m app.jobs.nightly daily # what daily.sh runs when NIGHTLY_RUNNER=chain cd backend && .venv/bin/python -m app.jo… | ″ | config, jobs.lock, logger, orchestration, orchestration.tasks | CLI: `python -m app.jobs.nightly`, daily.sh, weekly.sh | jobs/ (stays) |

#### `backend/app/llm/`

| File | Type | Responsibility | Use case | Key internal deps | Entry point | Suggested category |
|---|---|---|---|---|---|---|
| __init__.py | Python | Package marker (empty). | ″ | — | Supporting module | llm/ (stays) |
| ai_schema.py | Python | Shape checks for the AI analyst's JSON (`fa_analyses.ai_analysis`). | ″ | — | Supporting module | llm/ (stays) |
| client.py | Python | LLM client: `LLMClient.chat/chat_json` (Groq gpt-oss primary, local Ollama fallback; `llm_client`, `local_llm_client`) and `ask`/`ask_turn` (Claude Haiku/Opus or Groq by LLM_PRIMARY, with deadline and leases). | ″ | config, llm, logger, orchestration, orchestration.deadline, orchestration.leases | Supporting module | llm/ (stays) |
| pricing.py | Python | Claude prices, for the cost of each call (app/llm/client.py::ask records it on every result). | ″ | — | Supporting module | llm/ (stays) |

#### `backend/app/llm/schemas/`

| File | Type | Responsibility | Use case | Key internal deps | Entry point | Suggested category |
|---|---|---|---|---|---|---|
| __init__.py | Python | Pydantic models for structured Claude output (app/llm/client.py::ask(output=...)). | ″ | — | Supporting module | llm/ (stays) |
| ai_analysis.py | Python | The full analysis's AI interpretation (`fa_analyses.ai_analysis`, written by app/pipeline/orchestrator.py::_run_ai_analysis). | ″ | — | Supporting module | llm/ (stays) |
| bank_filing.py | Python | Bank results-filing extraction from OCR text (app/ingestion/banking_ingestion.py). | ″ | — | Supporting module | llm/ (stays) |
| batch3.py | Python | Structured output for the batch 1e-3 call sites: concall guidance and topic tone (app/interpretation/guidance_extraction.py), the deep report's group entities, segment industries and operating measures (app/bie/entities_llm.py, app/bie/llm_… | ″ | interpretation | Supporting module | llm/ (stays) |
| brands.py | Python | Brand extraction output (app/interpretation/brand_extraction.py). | ″ | — | Supporting module | llm/ (stays) |
| company_kpis.py | Python | Structured output for app/company_kpis/extract.py on Claude (plan 1g). | ″ | — | Supporting module | llm/ (stays) |
| earnings_call.py | Python | Earnings-call KPI extraction (app/ingestion/earnings_call_client.py). | ″ | — | Supporting module | llm/ (stays) |
| prompt_fields.py | Python | Schemas built from an extraction prompt's own JSON block, for the extraction areas whose prompts already spell out every field (app/ingestion/annual_report_ingestion.py, quarterly_operating_metrics_ingestion.py: 13 + 19 areas). | ″ | — | Supporting module | llm/ (stays) |

#### `backend/app/macro/`

| File | Type | Responsibility | Use case | Key internal deps | Entry point | Suggested category |
|---|---|---|---|---|---|---|
| __init__.py | Python | Market and macro context: the Market & Macro page, and FPI flows by sector. | ″ | — | Supporting module | markets/macro/ |
| catalogue.py | Python | Every series on the Market & Macro page: what it is and where it comes from. | ″ | — | Supporting module | markets/macro/ |
| fpi.py | Python | FPI flows from NSDL (fpi.nsdl.co.in). | ″ | infrastructure.database.models, logger, macro.sources | Supporting module | markets/macro/ |
| overview.py | Python | What the Market & Macro page shows. | ″ | infrastructure.database.models, ingestion, macro.catalogue, macro.fpi | Supporting module | markets/macro/ |
| runner.py | Python | Bring every macro and FPI series up to date. cd backend && .venv/bin/python -m app.macro.runner # daily cd backend && .venv/bin/python -m app.macro.runner --history # first fill: FPI by month and sector, five years of global series RBI's pa… | ″ | bie.macro, infrastructure.database.client, ingestion, macro | CLI: `python -m app.macro.runner`, daily.sh | markets/macro/ |
| sources.py | Python | Reading each macro source into `macro_points`. | ″ | infrastructure.database.models, logger, nse_mcp.client | Supporting module | markets/macro/ |
| watch.py | Python | Market watch: a quick look at markets the macro tiles leave out (the earlier Zerodha dashboard's Market Watch page). | ″ | bie.nse_filings, infrastructure.redis.client, logger | Supporting module | markets/macro/ |

#### `backend/app/market/`

| File | Type | Responsibility | Use case | Key internal deps | Entry point | Suggested category |
|---|---|---|---|---|---|---|
| __init__.py | Python | Package marker (empty). | ″ | — | Supporting module | markets/structure/ |
| breadth.py | Python | How many stocks are taking part, from the stored prices of every stock. | ″ | — | Supporting module | markets/structure/ |
| brief.py | Python | A stock's sector reading, for other pages to show and filter on. | ″ | infrastructure.database.models, prices.benchmarks | Supporting module | markets/structure/ |
| history.py | Python | How sector leadership has behaved. | ″ | market | Supporting module | markets/structure/ |
| rs.py | Python | Relative strength of an index against a benchmark, for the rotation graph. | ″ | — | Supporting module | markets/structure/ |
| runner.py | Python | Rebuild the market structure tables from stored prices (nothing fetched). | ″ | infrastructure.database.client, infrastructure.database.models, market, prices.benchmarks | CLI: `python -m app.market.runner`, daily.sh | markets/structure/ |
| settings.py | Python | Windows and thresholds for the market structure screen. | ″ | infrastructure.database.models | Supporting module | markets/structure/ |
| structure.py | Python | An index's price state, what it means alongside relative strength, and the market's condition. | ″ | market, stages.indicators, trendlines | Supporting module | markets/structure/ |
| view.py | Python | Reading the stored market tables for the page and the assistant. | ″ | infrastructure.database.models, market | Supporting module | markets/structure/ |

#### `backend/app/mcp/`

| File | Type | Responsibility | Use case | Key internal deps | Entry point | Suggested category |
|---|---|---|---|---|---|---|
| __init__.py | Python | Package marker (empty). | ″ | — | Supporting module | mcp/ (stays: MCP server) |
| server.py | Python | MCP server layer — Architecture v2 Stage 1. Exposes read-only tools over the existing platform (Stage 0's metric registry, the provenance ledger, the analysis pipeline) via the Model Context Protocol. | ″ | calculations.engine, calculations.historical_valuation, data.yfinance_client, infrastructure.database, infrastructure.database.client, infrastructure.database.models +6 | Supporting module | mcp/ (stays: MCP server) |

#### `backend/app/metrics/`

| File | Type | Responsibility | Use case | Key internal deps | Entry point | Suggested category |
|---|---|---|---|---|---|---|
| __init__.py | Python | Package marker (empty). | ″ | — | Supporting module | fundamental/metrics/ |
| registry.py | Python | Canonical metric registry — Architecture v2 upgrade, Stage 0. Catalogs every metric_id already in use across the 34 sector frameworks (app/sectors/*.py's SectorMetric declarations) plus the operational metrics ingested straight into the pro… | ″ | — | Supporting module | fundamental/metrics/ |

#### `backend/app/mtf/`

| File | Type | Responsibility | Use case | Key internal deps | Entry point | Suggested category |
|---|---|---|---|---|---|---|
| __init__.py | Python | Multi-timeframe RSI and MACD screeners (asked 2026-11-20: "the same kinda page" as the Bollinger screener). | ″ | — | Supporting module | technical/mtf/ |
| confluence.py | Python | The multi-timeframe score (0–100) and readiness for the RSI and MACD screeners: the Bollinger screener's shape (app/bollinger/confluence.py), with each indicator's own rules (rsi.py / macd.py: tf_points, SETUP_POINTS, TRIGGERS, PREPARING, B… | ″ | — | Supporting module | technical/mtf/ |
| macd.py | Python | MACD on one timeframe (standard settings 12/26/9, EMA, close) from the MACD engine (technical/macd/engine.py), then one class. | ″ | bollinger.candles, technical.indicators.plugin, technical.macd.engine | Supporting module | technical/mtf/ |
| rsi.py | Python | RSI on one timeframe: value, zone, direction, momentum signal and divergences, then one class (standard settings). | ″ | bollinger.candles, technical.divergence.engine, technical.indicators.plugin, technical.indicators.plugins.rsi_momentum | Supporting module | technical/mtf/ |
| scan.py | Python | The RSI and MACD scan: every stock on 1M/1W/1D, the Bollinger intraday universe (Nifty 500, flagged and opened stocks) on the seven intraday timeframes. | ″ | bollinger, bollinger.sessions, bollinger.universe, infrastructure.database.client, logger, mtf | CLI: `python -m app.mtf.scan`, daily.sh | technical/mtf/ |

#### `backend/app/nse_mcp/`

| File | Type | Responsibility | Use case | Key internal deps | Entry point | Suggested category |
|---|---|---|---|---|---|---|
| __init__.py | Python | NSE's own MCP servers (https://www.nseindia.com/nse-mcp), used as an official data source by this backend: bhavcopy https://mcp.nseindia.in/bhavcopy/cm/mcp — daily OHLCV for every NSE security (five years, unadjusted, including SME listings… | ″ | — | Supporting module | ingestion/nse_mcp/ |
| client.py | Python | A small direct client for NSE's MCP servers (JSON-RPC over HTTP). | ″ | logger | Supporting module | ingestion/nse_mcp/ |
| corporate_actions.py | Python | NSE corporate actions: store them, and answer the two questions the Fundamental Score asks — which financial years had a split or bonus (so a jump in the share count is not mistaken for dilution), and what dividend per share was paid over t… | ″ | bie.nse_filings, infrastructure.database.models, nse_mcp.client | Supporting module | ingestion/nse_mcp/ |
| history.py | Python | Daily price history from NSE's bhavcopy server for stocks the price store has nothing on (Yahoo does not carry them: SME listings, recent listings). | ″ | infrastructure.database.models, nse_mcp, nse_mcp.client, prices | Supporting module | ingestion/nse_mcp/ |
| runner.py | Python | Bulk jobs against NSE's MCP servers. | ″ | infrastructure.database.client, infrastructure.database.models, nse_mcp | CLI: `python -m app.nse_mcp.runner`, weekly.sh | ingestion/nse_mcp/ |

#### `backend/app/opportunities/`

| File | Type | Responsibility | Use case | Key internal deps | Entry point | Suggested category |
|---|---|---|---|---|---|---|
| __init__.py | Python | Daily Technical Opportunity Dashboard: five independent shortlists built from the stored scans. | ″ | — | Supporting module | technical/opportunities/ |
| build.py | Python | Builds the dashboard from the stored scans: load every stock's readings once, run the five categories, rank each list by its own score, and attach the scan times, data freshness and market context. | ″ | infrastructure.database.client, infrastructure.redis.client, logger, market.view, opportunities, opportunities.rules | CLI: `python -m app.opportunities.build`, daily.sh | technical/opportunities/ |
| categories.py | Python | The five opportunity categories. | ″ | bollinger.confluence, bollinger.refine, opportunities.rules | Supporting module | technical/opportunities/ |
| rules.py | Python | Thresholds for the opportunity categories. | ″ | — | Supporting module | technical/opportunities/ |
| screens.py | Python | The added opportunity screens (phase 1 of the expansion): trendline breakout watch, volume buildup, Bollinger squeeze, relative strength leaders and breakout retest. | ″ | bollinger.confluence, opportunities.categories, opportunities.rules | Supporting module | technical/opportunities/ |
| screens_more.py | Python | The remaining opportunity screens (phase 3 of the expansion). | ″ | bollinger.confluence, opportunities.categories, opportunities.rules, opportunities.screens | Supporting module | technical/opportunities/ |
| structure.py | Python | Daily price structure for one stock: the readings the opportunity dashboard needs that no other engine stores. | ″ | technical.macd.engine, trendlines.engine | Supporting module | technical/opportunities/ |
| structure_job.py | Python | Stores app/opportunities/structure.py's reading for every active NSE stock in `daily_structure`. | ″ | infrastructure.database.client, logger, opportunities.structure, prices.benchmarks, prices.store | CLI: `python -m app.opportunities.structure_job`, daily.sh | technical/opportunities/ |
| top.py | Python | Today's Top Opportunities: one deduplicated list across every category, ranked by how many genuinely different conditions line up, not by how many lists a stock is on. | ″ | opportunities.categories | Supporting module | technical/opportunities/ |

#### `backend/app/orchestration/`

| File | Type | Responsibility | Use case | Key internal deps | Entry point | Suggested category |
|---|---|---|---|---|---|---|
| __init__.py | Python | Task graph and runners for the full analysis (Claude migration plan, Phase 4). tasks.py TaskSpec, the graph checks done when a task list is built (dependencies point backwards, no two tasks that could run at the same time write the same dat… | ″ | — | Supporting module | orchestration/ (stays) |
| deadline.py | Python | Per-task context the runner sets and lower layers read, without changing any signature. current_deadline the running task's absolute deadline (time.monotonic()); app/llm/client.py::ask caps its own deadline by it, so a task's budget covers … | ″ | — | Supporting module | orchestration/ (stays) |
| lanes.py | Python | The outside service each task mainly waits on. | ″ | — | Supporting module | orchestration/ (stays) |
| leases.py | Python | How many tasks may use an outside service at once, across every process (plan Phase 5). | ″ | config, logger, orchestration | Supporting module | orchestration/ (stays) |
| runner.py | Python | Run a built task list (tasks.build) on a PipelineContext. run_sequential the declared order, one task after another. run_dag a scheduler over the dependency graph that always starts the FIRST ready task in declared order. | ″ | logger, orchestration.deadline, orchestration.leases, orchestration.tasks | Supporting module | orchestration/ (stays) |
| tasks.py | Python | Task specs, the checks made when a task list is built, and the context the tasks share. | ″ | orchestration | Supporting module | orchestration/ (stays) |

#### `backend/app/pipeline/`

| File | Type | Responsibility | Use case | Key internal deps | Entry point | Suggested category |
|---|---|---|---|---|---|---|
| __init__.py | Python | Package marker (empty). | ″ | — | Supporting module | fundamental/pipeline/ |
| ai_context.py | Python | Extra inputs for the AI analysis (remediation Phase 4, 6 Dec 2026). | ″ | calculations.quarterly_intelligence.series | Supporting module | fundamental/pipeline/ |
| business_profile.py | Python | Fetch + store Yahoo's business description/industry for a stock. | ″ | data.yfinance_client, infrastructure.database.models | Supporting module | fundamental/pipeline/ |
| business_similarity.py | Python | TF-IDF cosine similarity over Yahoo business descriptions (no ML deps). | ″ | infrastructure.database.models | Supporting module | fundamental/pipeline/ |
| full_analysis_tasks.py | Python | The full analysis as a task list (Claude migration plan, Phase 4). | ″ | config, infrastructure.database.client, logger, orchestration, orchestration.leases, orchestration.tasks +1 | Supporting module | fundamental/pipeline/ |
| orchestrator.py | Python | Analysis pipeline orchestrator. Runs all stages sequentially, updating PostgreSQL state at each step. | ″ | bie.jobs, calculations.balance_sheet_intelligence, calculations.balance_sheet_intelligence.persistence, calculations.cash_flow_intelligence, calculations.cash_flow_intelligence.persistence, calculations.engine +58 | Supporting module | fundamental/pipeline/ |
| peer_selection.py | Python | Peer-candidate selection — extracted from `orchestrator.py::_find_peers()` so the P&L Analysis Engine's peer-percentile work (`app/calculations/pl_intelligence/peer_engine.py`) can reuse the exact same selection algorithm instead of re-implementing it. | ″ | infrastructure.database.models, pipeline.business_similarity | Supporting module | fundamental/pipeline/ |

#### `backend/app/portfolio/`

| File | Type | Responsibility | Use case | Key internal deps | Entry point | Suggested category |
|---|---|---|---|---|---|---|
| __init__.py | Python | Portfolio — framework sections 12 (comparison with what is owned), 13 (position sizing in portfolio context) and 14 (asset allocation). | ″ | — | Supporting module | portfolio/ (stays) |
| amfi.py | Python | AMFI's daily NAV file: value and classify mutual-fund holdings by ISIN. | ″ | infrastructure.database.models, portfolio.importers | Supporting module | portfolio/ (stays) |
| analysis.py | Python | Portfolio analysis — the end of the framework's decision flow (section 16): compare with what is owned, size the position, check sector allocation, check total asset allocation, then give the final action. | ″ | framework, framework.decisions, infrastructure.database.models | Supporting module | portfolio/ (stays) |
| brokers.py | Python | Holdings from broker APIs other than Kite — read only. | ″ | — | Supporting module | portfolio/ (stays) |
| connections.py | Python | A person's broker connections and the imports they drive. | ″ | auth, config, infrastructure.database.models, infrastructure.redis.client, portfolio | Supporting module | portfolio/ (stays) |
| fifo_ledger.py | Python | The FIFO allocation ledger: how each sale was matched, first in, first out, to purchases and opening lots, and the quantity left unmatched. | ″ | infrastructure.database.models, logger, portfolio | Supporting module | portfolio/ (stays) |
| global_assets.py | Python | US-listed shares and crypto: holdings no Indian broker reports (the earlier dashboard's US Investments and Crypto pages). | ″ | infrastructure.database.models, infrastructure.redis.client, macro.watch | Supporting module | portfolio/ (stays) |
| importers.py | Python | Turning a person's holdings from a broker into their `pf_holdings` rows. | ″ | infrastructure.database.models, portfolio | Supporting module | portfolio/ (stays) |
| indmoney.py | Python | INDmoney, through its official MCP server (https://mcp.indmoney.com/mcp), for each person's own account: their US shares and crypto, which no Indian broker reports. | ″ | auth, config, infrastructure.database.models, infrastructure.redis.client, logger, portfolio | Supporting module | portfolio/ (stays) |
| intraday_curve.py | Python | A person's holdings through one trading day, every five minutes: the day's profit in rupees and per cent, against the previous close or against the day's open, with Nifty 50 beside it. | ″ | infrastructure.database.models, infrastructure.redis.client, logger | Supporting module | portfolio/ (stays) |
| kite_connect.py | Python | Kite Connect, read only, with each person's own app (api.kite.trade, version 3). | ″ | — | Supporting module | portfolio/ (stays) |
| nightly.py | Python | Nightly: import again for everyone logged in to Kite today and every saved broker token (scripts/scheduled/daily.sh). | ″ | infrastructure.database.client, portfolio, portfolio.connections | CLI: `python -m app.portfolio.nightly`, daily.sh | portfolio/ (stays) |
| reconcile.py | Python | Trade reconciliation: the exceptions the FIFO ledger finds, and opening lots to resolve them. | ″ | infrastructure.database.models, portfolio, portfolio.trade_analytics, portfolio.tradebook | Supporting module | portfolio/ (stays) |
| trade_analytics.py | Python | A person's trade analytics: what the earlier Zerodha dashboard's /analytics routes answered, built on this app's data instead of a separate database and Kite's history calls. | ″ | infrastructure.database.models, infrastructure.redis.client, portfolio | Supporting module | portfolio/ (stays) |
| trade_engine.py | Python | Trade analytics arithmetic, ported from the earlier Zerodha dashboard (lib/fifo.ts, lib/xirr.ts, the charge calculator and the insight rules) so the same trades give the same numbers. | ″ | — | Supporting module | portfolio/ (stays) |
| trade_import.py | Python | Kite tradebook import: the CSV exactly as Kite / Console exports it, checked, previewed, then added to the trade ledger (pf_trades) once and only once. columns symbol, isin, trade_date, exchange, segment, series, trade_type, auction, quanti… | ″ | infrastructure.database.models, portfolio, portfolio.trade_analytics, portfolio.tradebook | Supporting module | portfolio/ (stays) |
| trade_reports.py | Python | One function per page of the trade analytics, each the earlier dashboard's /analytics answer for one person (same rules, this app's data). | ″ | portfolio | Supporting module | portfolio/ (stays) |
| tradebook.py | Python | A person's executed trades, the input to the trade analytics. | ″ | infrastructure.database.models | Supporting module | portfolio/ (stays) |

#### `backend/app/prices/`

| File | Type | Responsibility | Use case | Key internal deps | Entry point | Suggested category |
|---|---|---|---|---|---|---|
| __init__.py | Python | Price store — daily history for every stock and every NSE index. | ″ | — | Supporting module | prices/ (stays: shared price store) |
| benchmarks.py | Python | Which index a stock is measured against. | ″ | — | Supporting module | prices/ (stays: shared price store) |
| live.py | Python | Today's candle while the market is open, so every price-based screen reads it. | ″ | bie.nse_filings, bollinger.recorder, config, daily.bhavcopy, infrastructure.database.client, infrastructure.database.models +6 | Supporting module | prices/ (stays: shared price store) |
| nse_bhavcopy.py | Python | NSE's daily bhavcopy — the exchange's official close of every listed security — used to check the stored closes, not to build history (it is not adjusted for splits or bonuses). https://nsearchives.nseindia.com/content/cm/BhavCopy_NSE_CM_0_… | ″ | infrastructure.database.models, prices.nse_indices | Supporting module | prices/ (stays: shared price store) |
| nse_indices.py | Python | NSE's daily index file — every Nifty index's open, high, low, close, volume, turnover, P/E, P/B and dividend yield for one trading day. https://nsearchives.nseindia.com/content/indices/ind_close_all_DDMMYYYY.csv One file per trading day; a … | ″ | logger, prices | Supporting module | prices/ (stays: shared price store) |
| nse_market.py | Python | A stock's market figures as NSE publishes them (the user's rule, 15 Nov 2026: NSE is the source for every value it publishes). | ″ | bie.nse_filings, infrastructure.database.models, logger | Supporting module | prices/ (stays: shared price store) |
| nse_stocks.py | Python | Daily stock prices from NSE, the source for every value NSE publishes (the user's rule, 15 Nov 2026). | ″ | daily, infrastructure.database.models, logger, nse_mcp, nse_mcp.history, prices | Supporting module | prices/ (stays: shared price store) |
| runner.py | Python | Fill and refresh the price store. cd backend && .venv/bin/python -m app.prices.runner # daily update: new days only cd backend && .venv/bin/python -m app.prices.runner --years 3 # first fill / full re-read cd backend && .venv/bin/python -m … | ″ | infrastructure.database.client, infrastructure.database.models, prices | CLI: `python -m app.prices.runner`, daily.sh, weekly.sh | prices/ (stays: shared price store) |
| store.py | Python | Reads and writes for the two price tables. | ″ | infrastructure.database.client, infrastructure.database.models | Supporting module | prices/ (stays: shared price store) |
| yahoo.py | Python | Daily stock history from Yahoo Finance. | ″ | infrastructure.database.models, logger, prices | Supporting module | prices/ (stays: shared price store) |

#### `backend/app/quick_analysis/`

| File | Type | Responsibility | Use case | Key internal deps | Entry point | Suggested category |
|---|---|---|---|---|---|---|
| README.md | Markdown | Readme of the Yahoo-only quick analysis package. | ″ | — | — | fundamental/quick_analysis/ |
| __init__.py | Python | Quick analysis — Yahoo Finance-only scoring for the whole stock universe. | ″ | — | Supporting module | fundamental/quick_analysis/ |
| approx.py | Python | Yahoo-derived approximation of the full pipeline's score-refinement stage. | ″ | calculations.balance_sheet_intelligence, calculations.balance_sheet_intelligence.archetype, calculations.cash_flow_intelligence.archetype, calculations.cash_flow_intelligence.conversion, calculations.cash_flow_intelligence.volatility, calculations.governance_scoring +3 | Supporting module | fundamental/quick_analysis/ |
| fidelity.py | Python | How close is the Yahoo-only quick score to the full pipeline's score? | ″ | calculations.scoring, infrastructure.database.client, infrastructure.database.models, quick_analysis.scorer | CLI: `python -m app.quick_analysis.fidelity` | fundamental/quick_analysis/ |
| other_income_flag.py | Python | Other-income-dependency signal for quick analysis (2026-09-28, explicit user request — surfaced by I S T Limited: Other Income was 78-88% of PBT across its last 3 reported quarters, meaning reported profit was overwhelmingly non-core, somet… | ″ | calculations.quarterly_intelligence.flags, infrastructure.database, ingestion.quarterly_results_client, logger | Supporting module | fundamental/quick_analysis/ |
| quarterly_growth.py | Python | Quick-analysis (Yahoo-only) counterpart to `app/calculations/quarterly_growth.py` — same recent-quarters-first brief, but reading from `fetch_financial_data()`'s `quarterly` block instead of the Screener-sourced `qtr_*` ledger, since quick … | ″ | calculations.quarterly_growth, calculations.quarterly_intelligence.growth, calculations.scoring | Supporting module | fundamental/quick_analysis/ |
| runner.py | Python | Run the quick (Yahoo-only) scorer over stocks, storing each result to `fa_quick_scores` the moment it finishes (one by one — a crash or Ctrl-C loses nothing already scored). cd backend && .venv/bin/python -m app.quick_analysis.runner --limi… | ″ | data.yfinance_client, framework, framework.decisions, infrastructure.database.client, infrastructure.database.models, ingestion.screener_pages +3 | CLI: `python -m app.quick_analysis.runner` | fundamental/quick_analysis/ |
| scorer.py | Python | Yahoo-only scoring of one company — see the package docstring. | ″ | calculations.engine, calculations.scoring, quick_analysis.approx, quick_analysis.quarterly_growth, quick_analysis.screener_annual, quick_analysis.screener_quarterly_fallback +1 | Supporting module | fundamental/quick_analysis/ |
| screener_annual.py | Python | Screener first, Yahoo as fallback — the same order the full analysis uses. | ″ | calculations.screener_metrics_override, infrastructure.database, infrastructure.database.models, ingestion.pnl_history_client, ingestion.quarterly_results_client, ingestion.screener_client +3 | Supporting module | fundamental/quick_analysis/ |
| screener_quarterly_fallback.py | Python | Screener consolidated-quarterly fallback for quick analysis's quarterly growth score (2026-09-28, explicit user request) — used only when Yahoo's own quarterly data (`quick_analysis/quarterly_growth.py`) comes back empty or insufficient (fe… | ″ | calculations.quarterly_growth, ingestion.quarterly_results_client, logger | Supporting module | fundamental/quick_analysis/ |
| store.py | Python | Persistence for quick-analysis scores -> `fa_quick_scores` (never `fa_company_scores`, which holds full-pipeline scores; the two are kept apart on purpose). | ″ | infrastructure.database.models, quick_analysis.scorer | Supporting module | fundamental/quick_analysis/ |

#### `backend/app/reporting/`

| File | Type | Responsibility | Use case | Key internal deps | Entry point | Suggested category |
|---|---|---|---|---|---|---|
| __init__.py | Python | Package marker (empty). | ″ | — | Supporting module | reporting/ (stays) |
| change_log.py | Python | Research change log — Premium PDF System, Stage B7. "What changed since the last report" (pdf generation.md §47), built by diffing the current FundamentalAnalysis row against the company's own immediately-prior COMPLETED one — no new storag… | ″ | infrastructure.database.models | Supporting module | reporting/ (stays) |
| charts.py | Python | Hand-rolled inline SVG charts — no JS charting library, no CDN. | ″ | — | Supporting module | legacy/ then remove |
| data_builder.py | Python | Builds the template context for the banking HTML/PDF report. | ″ | calculations.pnl_engine, infrastructure.database, infrastructure.database.models, ingestion.live_price, interpretation.concall_report_data, reporting +3 | Supporting module | legacy/ then remove |
| editorial_pdf_service.py | Python | Renders the Editorial Report tab (frontend/src/components/EditorialReport.tsx) to PDF via headless Chromium — same technique `pdf_report_service.py` already proved out for the older banking Jinja report, pointed at a different target: the e… | ″ | config, logger, reporting.html_export_service | Supporting module | reporting/ (stays) |
| equity_report_mapper.py | Python | Maps this app's existing analysis data into the `EquityReport` JSON contract consumed by the Node/PDFKit renderer at `pdf-renderer/` (ported from the user's Replit "equity-pdf-renderer" project, 2026-09-15). | ″ | infrastructure.database.models, ingestion.live_price, interpretation.concall_report_data | Supporting module | legacy/ then remove (only the unused Node PDF path) |
| governance.py | Python | Management and governance from NSE's own filings (Mindful gap E, 15 Nov 2026). board the latest quarterly corporate-governance report (`corporate-governance-master` → its XBRL): every director with their positions on the board, appointment … | ″ | bie.nse_filings, infrastructure.redis.client, logger | Supporting module | reporting/ (stays) |
| html_export_service.py | Python | Builds the standalone "Download HTML" export — an interactive replica of the live dashboard (same React app, same tab-switching, same Recharts tooltips), not a re-implementation like the PDF/banking-report paths. | ″ | config, logger, routes.analyst_consensus, routes.balance_sheet_intelligence, routes.bank_roe, routes.bie +13 | Supporting module | reporting/ (stays) |
| html_report_service.py | Python | Renders the banking HTML report (primary artifact) and its JSON companion (section 43/45 reproducibility). | ″ | config, logger, reporting, reporting.data_builder | Supporting module | legacy/ then remove (unused banking report) |
| pdf_report_service.py | Python | Renders the PDF export as a true snapshot of the generated HTML, via headless Chromium (Playwright) — see banking_stock_analysis_report.md section 52 for why this was chosen over a pure-Python CSS renderer. | ″ | logger | Supporting module | legacy/ then remove |
| premium_report_data.py | Python | Shared query/compute layer for the Premium PDF System's remaining stages (B1, B4, B6, B7) plus the arthneeti highlights block — mirrors `concall_report_data.py`'s role for B2/B3/B5 (already handled there and not duplicated here) and `pnl_en… | ″ | infrastructure.database.models, interpretation.peer_price_performance, interpretation.price_chart, reporting.change_log, reporting.source_ledger | Supporting module | reporting/ (stays) |
| report_check.py | Python | The report check (plan B, 15 Nov 2026): every figure the report prints in more than one place is read from each place and compared. | ″ | calculations.pl_intelligence, calculations.pnl_engine, logger, routes.history_charts | Supporting module | reporting/ (stays) |
| research_context.py | Python | Summary cards for the Editorial report (plan: `Important md files/editorial_report_audit_and_plan.md`, Part C). | ″ | app, bie.jobs, bie.report.builder, glance, infrastructure.database.models, logger +4 | Supporting module | reporting/ (stays) |
| research_more.py | Python | More research cards (Mindful gaps A, B, D, F, G — 15 Nov 2026). | ″ | bie.official_data, bie.sector, bie.volumes, calculations.pl_intelligence.cascade, calculations.pnl_engine, calculations.quarterly_sector_kpis +4 | Supporting module | reporting/ (stays) |
| source_ledger.py | Python | Sources & Evidence ledger — Premium PDF System, Stage B6. No new ingestion: every row aggregated here already carries source/date metadata from when it was originally stored (metric_store's per-row source/tier/ source_date, and the source/r… | ″ | infrastructure.database.models | Supporting module | reporting/ (stays) |

#### `backend/app/reporting/fonts/`

| File | Type | Responsibility | Use case | Key internal deps | Entry point | Suggested category |
|---|---|---|---|---|---|---|
| Fraunces-Variable.ttf | Font | Fraunces font embedded in the deep report and ReportLab PDFs. | ″ | — | — | reporting/ (stays) |

#### `backend/app/reporting/integrated/`

| File | Type | Responsibility | Use case | Key internal deps | Entry point | Suggested category |
|---|---|---|---|---|---|---|
| __init__.py | Python | One integrated report per company: the Stock Quality framework section (new), then the existing editorial report, then the deep report — bound into a single PDF. | ″ | — | Supporting module | reporting/ (stays) |
| build.py | Python | Builds the integrated report PDF. | ″ | bie.jobs, bie.report.render, config, framework, framework.decisions, framework.explain +3 | Supporting module | reporting/ (stays) |
| framework.html.jinja | Jinja HTML | Jinja template of the integrated report's framework section. | ″ | — | — | reporting/ (stays) |

#### `backend/app/reporting/templates/`

| File | Type | Responsibility | Use case | Key internal deps | Entry point | Suggested category |
|---|---|---|---|---|---|---|
| banking_report.html.jinja | Jinja HTML | Jinja template of the banking HTML report (html_report_service path). | ″ | — | — | legacy/ then remove |
| export_dashboard_template.html | HTML | Built single-file frontend bundle (npm run build:export) used for HTML export and the editorial PDF. | ″ | — | — | reporting/ (stays) |

#### `backend/app/results/`

| File | Type | Responsibility | Use case | Key internal deps | Entry point | Suggested category |
|---|---|---|---|---|---|---|
| __init__.py | Python | Results calendar: re-read a stock the day after its results, not the whole market. | ″ | — | Supporting module | fundamental/results/ |
| calendar.py | Python | NSE's calendar of results meetings, and which stocks are due a re-read. | ″ | bie.nse_filings, infrastructure.database.models | Supporting module | fundamental/results/ |
| estimates.py | Python | Expected earnings for stocks about to report, from Yahoo Finance. | ″ | infrastructure.database.client, infrastructure.database.models | CLI: `python -m app.results.estimates`, daily.sh | fundamental/results/ |
| full_analysis.py | Python | Redo a stock's full analysis once its new quarter is in. | ″ | infrastructure.database.client, infrastructure.database.models, logger, pipeline.orchestrator, routes.fundamental | CLI: `python -m app.results.full_analysis`, daily.sh | fundamental/results/ |
| runner.py | Python | The daily results job: sync NSE's calendar, then re-read and re-score only the stocks whose results were yesterday or earlier and are not in yet. cd backend && .venv/bin/python -m app.results.runner | ″ | framework.decisions, infrastructure.database.client, infrastructure.database.models, logger, quick_analysis, results | CLI: `python -m app.results.runner`, daily.sh | fundamental/results/ |

#### `backend/app/risk/`

| File | Type | Responsibility | Use case | Key internal deps | Entry point | Suggested category |
|---|---|---|---|---|---|---|
| __init__.py | Python | Package marker (empty). | ″ | — | Supporting module | fundamental/risk/ |
| credit_ratings.py | Python | Credit ratings from the letters companies file with NSE. | ″ | bie.nse_filings, infrastructure.database.models, logger, risk.rating_text | Supporting module | fundamental/risk/ |
| names.py | Python | Find listed companies named in free text (SEBI order titles). | ″ | infrastructure.database.models, ingestion.nse_equity_list_client | Supporting module | fundamental/risk/ |
| rating_text.py | Python | Read a credit rating out of the letter a company files with NSE. | ″ | — | Supporting module | fundamental/risk/ |
| record.py | Python | A stock's regulatory record, as the framework uses it, and its credit ratings, as the report shows them. | ″ | infrastructure.database.models | Supporting module | fundamental/risk/ |
| runner.py | Python | Bulk jobs for the regulatory record and credit ratings. cd backend && .venv/bin/python -m app.risk.runner --sebi [--since 2021-10-01] cd backend && .venv/bin/python -m app.risk.runner --read-orders cd backend && .venv/bin/python -m app.risk… | ″ | framework.decisions, infrastructure.database.client, risk | CLI: `python -m app.risk.runner`, weekly.sh | fundamental/risk/ |
| sebi_orders.py | Python | SEBI enforcement orders: read the listing, match titles to listed companies, and read the operative part of the orders that name one. | ″ | infrastructure.database.models, logger, risk.names | Supporting module | fundamental/risk/ |

#### `backend/app/routes/`

| File | Type | Responsibility | Use case | Key internal deps | Entry point | Suggested category |
|---|---|---|---|---|---|---|
| __init__.py | Python | Package marker (empty). | ″ | — | Supporting module | routes/ (stays) |
| admin.py | Python | Admin: approve, create, switch off and remove accounts; the kill switches; the audit log. | ″ | auth, auth.middleware, infrastructure.database.client, infrastructure.database.models, portfolio.connections | API route module (/api/admin) | routes/platform/ |
| analyst_consensus.py | Python | Third-party analyst consensus — store + serve only, never computed here. | ″ | infrastructure.database.client, infrastructure.database.models | API route module (/api/analyst-consensus) | routes/analysis/ |
| auth.py | Python | Sign in, sign up, sign out, change password; Google sign-in. | ″ | auth, auth.middleware, config, infrastructure.database.client, infrastructure.database.models | API route module (/api/auth) | routes/platform/ |
| balance_sheet_intelligence.py | Python | Balance Sheet Analysis Engine — read-only, frontend-facing REST surface. | ″ | calculations.balance_sheet_intelligence, infrastructure.database.client, infrastructure.database.models | API route module (/api/balance-sheet-intelligence) | routes/analysis/ |
| bank_roe.py | Python | ROE -> P/B diagnostics + precomputed scenarios for lenders (banks/NBFCs/HFCs/MFIs). | ″ | calculations, data, infrastructure.database, infrastructure.database.client, infrastructure.database.models, logger +1 | API route module (/api/bank-roe) | routes/analysis/ |
| banking_data.py | Python | Manual entry/override and provenance-history endpoints for banking metrics. | ″ | infrastructure.database, infrastructure.database.client, infrastructure.database.models, ingestion.annual_report_ingestion, ingestion.banking_ingestion, logger | API route module (/api/banking) | routes/analysis/ |
| bie.py | Python | Business Intelligence Engine endpoints (app/bie): build a company's sourced facts and download its sector-first report. | ″ | bie, bie.jobs, bie.overrides, bie.report.builder, bie.report.render, bie.report.workbook +4 | API route module (/api/bie) | routes/analysis/ |
| brands.py | Python | Structured brand intelligence — read-only. | ″ | infrastructure.database.client, infrastructure.database.models | API route module (/api/brands) | routes/analysis/ |
| broker_reports.py | Python | Broker research-report history (Trendlyne, free table only) — read-only. | ″ | infrastructure.database.client, infrastructure.database.models | API route module (/api/broker-reports) | routes/analysis/ |
| canslim.py | Python | CANSLIM screen for every stock (app/canslim/). | ″ | infrastructure.database.client, infrastructure.database.models | API route module (/api/canslim) | routes/screens/ |
| cash_flow_intelligence.py | Python | Cash Flow Analysis Engine — read-only, frontend-facing REST surface. | ″ | calculations.balance_sheet_intelligence, calculations.cash_flow_intelligence, infrastructure.database.client, infrastructure.database.models | API route module (/api/cash-flow-intelligence) | routes/analysis/ |
| company_kpis.py | Python | What each company published in its quarterly filing (app/company_kpis/). | ″ | company_kpis, infrastructure.database.client, infrastructure.database.models | API route module (/api/company-kpis) | routes/analysis/ |
| company_scores.py | Python | Filter/sort companies by their six category scores (+ overall), one at a time or combined. | ″ | infrastructure.database.client, infrastructure.database.models, services.company_scores | API route module (/api/company-scores) | routes/screens/ |
| company_summary.py | Python | Screener.in company summary (about + key_points) — read-only. | ″ | infrastructure.database.client, infrastructure.database.models | API route module (/api/company-summary) | routes/analysis/ |
| concall.py | Python | Concall Intelligence data — read-only, frontend-facing. | ″ | infrastructure.database.client, infrastructure.database.models, interpretation.concall_report_data | API route module (/api/concall) | routes/analysis/ |
| daily.py | Python | Daily Market Intelligence (app/daily/): a daily discovery layer. | ″ | daily, infrastructure.database.client | API route module (/api/daily) | routes/markets/ |
| documents.py | Python | Raw source document provenance — Architecture v2 Stage 7. Metadata lives in Postgres (documents table); bytes live in MinIO (app/infrastructure/storage/minio_client.py). | ″ | infrastructure.database.client, infrastructure.database.models, infrastructure.storage.minio_client | API route module (/api/documents) | routes/platform/ |
| framework.py | Python | Stock Quality framework scores (app/framework/), with the convergence read (app/convergence/) and the Stage Screener's results alongside them. | ″ | auth, convergence, convergence.score, framework, framework.decisions, framework.explain +8 | API route module (/api/framework) | routes/screens/ |
| fundamental.py | Python | Fundamental analysis API endpoints. | ″ | config, infrastructure.database.client, infrastructure.database.models, logger, pipeline.orchestrator, reporting.editorial_pdf_service +2 | API route module (/api/fundamental) | routes/analysis/ |
| governance.py | Python | Governance/integrity read + trigger endpoints — Architecture v2 Stage 3. Sector-agnostic (unlike app/routes/banking_data.py): shareholding pattern is filed by every listed company, not just banks. | ″ | infrastructure.database.client, infrastructure.database.models, ingestion.screener_shareholding_client, ingestion.shareholding_client, logger, risk.record | API route module (/api/governance) | routes/analysis/ |
| health.py | Python | GET /health liveness endpoint for the main API. | ″ | infrastructure.database.client | API route module (no prefix) | routes/platform/ |
| history_charts.py | Python | Long-history trend data — read-only, frontend-facing (2026-09-15). | ″ | calculations.pnl_engine, infrastructure.database, infrastructure.database.client, infrastructure.database.models | API route module (/api/history-charts) | routes/analysis/ |
| ipo_issues.py | Python | Read-only browse of the raw NSE IPO issue archive (`fa_ipo_issues`) — company name, price band, issue dates, listing date, and (once promoted) the linked `stock_id`. | ″ | infrastructure.database.client, infrastructure.database.models, ingestion.nse_ipo_client | API route module (/api/ipo-issues) | routes/markets/ |
| macro.py | Python | Market & Macro page (app/macro/): context only, nothing here feeds a score. | ″ | auth, framework.screener_series, infrastructure.database.client, infrastructure.database.models, macro.overview, macro.watch +1 | API route module (/api/macro) | routes/markets/ |
| market.py | Python | Market structure and breadth (app/market/). | ″ | infrastructure.database.client, infrastructure.database.models, market, routes | API route module (/api/market) | routes/markets/ |
| market_movers.py | Python | Market-wide movers (IndianAPI.in) — top gainers/losers, most active on NSE/BSE, price shockers, 52-week highs/lows. | ″ | ingestion.indianapi_client | API route module (/api/market-movers) | routes/markets/ |
| nse.py | Python | NSE's MCP servers: status, live quote, market breadth (app/nse_mcp/). | ″ | infrastructure.redis.client, nse_mcp.client | API route module (/api/nse) | routes/markets/ |
| pl_intelligence.py | Python | P&L Analysis Engine — read-only, frontend-facing REST surface (spec Stage 26). | ″ | calculations.pl_intelligence, infrastructure.database.client, infrastructure.database.models | API route module (/api/pl-intelligence) | routes/analysis/ |
| portfolio.py | Python | Portfolio, per person: holdings, analysis, Broker settings (their own Kite Connect app with the day's session, Dhan / Upstox / Groww tokens, a Google Sheet tradebook, INDmoney's sign-in), tradebook CSV, holdings CSV, manual entries, settings. | ″ | auth, auth.vault, config, infrastructure.database.client, infrastructure.database.models, nse_mcp.client +2 | API route module (/api/portfolio) | routes/portfolio/ |
| portfolio_analytics.py | Python | Trade analytics for the signed-in person (app/portfolio/trade_reports.py). | ″ | auth, infrastructure.database.client, portfolio | API route module (/api/portfolio/analytics) | routes/portfolio/ |
| premium.py | Python | Premium PDF System's remaining frontend-facing data — read-only. | ″ | infrastructure.database.client, infrastructure.database.models, reporting.premium_report_data | API route module (/api/premium) | routes/analysis/ |
| prices.py | Python | Price store: stored daily history and what it covers. | ″ | infrastructure.database.client, infrastructure.database.models, infrastructure.redis.client, prices, prices.live | API route module (/api/prices) | routes/markets/ |
| quarterly_intelligence.py | Python | Quarterly Report Extraction Engine — read-only, frontend-facing REST surface. | ″ | calculations.quarterly_intelligence, calculations.quarterly_sector_kpis, infrastructure.database.client, infrastructure.database.models | API route module (/api/quarterly-intelligence) | routes/analysis/ |
| quick_scores.py | Python | Quick-analysis (Yahoo-only) scores — same filters/sorting as /api/company-scores but over `fa_quick_scores`, a separate table: quick and full-pipeline scores are never mixed. | ″ | infrastructure.database.client, infrastructure.database.models, routes.company_scores | API route module (/api/quick-scores) | routes/screens/ |
| screening.py | Python | Cascading Macro Sector -> Sector -> Industry -> Basic Industry screening over `stocks` (all ~1610 stocks classified via Screener.in, scripts/classify_stocks_screener.py). | ″ | infrastructure.database.client, logger, screening.bulk_metrics, screening.engine | API route module (/api/screening) | routes/screens/ |
| sectors.py | Python | Sector framework metadata — Architecture v2 Stage 5. Exposes the declarative "which metrics does this sector need" view (SectorFramework.required_metric_ids(), derived from each sector's real key_metrics() rather than a separate config file… | ″ | sectors.registry | API route module (/api/sectors) | routes/screens/ |
| segments.py | Python | Business segment revenue history — read-only. | ″ | infrastructure.database.client, infrastructure.database.models | API route module (/api/segments) | routes/analysis/ |
| sources.py | Python | Source status endpoint — Architecture v2 Stage 6 (reframed). | ″ | sources.registry | API route module (/api/sources) | routes/platform/ |
| stages.py | Python | Weinstein stage screener for every stock with prices (app/stages/). | ″ | infrastructure.database.client, infrastructure.database.models, market, stages, trendlines | API route module (/api/stages) | routes/technical/ |
| stocks.py | Python | Read-only stock lookup endpoints — uses the existing stocks table. | ″ | app, infrastructure.database.client, infrastructure.database.models, sectors.registry | API route module (/api/stocks) | routes/platform/ |
| trendlines.py | Python | Trendline Pressure screener (app/trendlines/). | ″ | infrastructure.database.client, infrastructure.database.models, market, stages.indicators, technical.data.stored_bars, trendlines | API route module (/api/trendlines) | routes/technical/ |
| valuation.py | Python | Historical valuation endpoints — Architecture v2 Stage 4. | ″ | calculations.engine, calculations.historical_valuation, data.yfinance_client, infrastructure.database.client, infrastructure.database.models, ingestion.valuation_history_client +1 | API route module (/api/valuation) | routes/analysis/ |
| voice.py | Python | The assistant's microphone: audio from the browser to text, through Groq's Whisper. | ″ | config | API route module (/api/voice) | routes/platform/ |
| yfinance_extended.py | Python | Yahoo Finance extended fundamental data — read endpoints. | ″ | infrastructure.database.client, infrastructure.database.models | API route module (/api/yfinance) | routes/analysis/ |

#### `backend/app/screening/`

| File | Type | Responsibility | Use case | Key internal deps | Entry point | Suggested category |
|---|---|---|---|---|---|---|
| __init__.py | Python | Package marker (empty). | ″ | — | Supporting module | fundamental/screening/ |
| bulk_metrics.py | Python | Bounded, resumable batch job that fills fa_bulk_metrics — Architecture v2 Stage 2. Runs only the cheap, deterministic first half of the analysis pipeline (fetch_financial_data + compute_metrics, both pure Python/yfinance, no LLM, no OCR) ac… | ″ | calculations.engine, data.yfinance_client, infrastructure.database.models, logger | Supporting module | fundamental/screening/ |
| engine.py | Python | Declarative screening engine — Architecture v2 Stage 2. Evaluates a named rule set (app/screening/rules.yaml) against every active stock the app can resolve a sector and look up metrics for. | ″ | infrastructure.database, infrastructure.database.models, metrics.registry, sectors.base, sectors.registry | Supporting module | fundamental/screening/ |
| rules.yaml | YAML | Named screening rule sets evaluated by app/screening/engine.py. | ″ | — | — | fundamental/screening/ |

#### `backend/app/sectors/`

| File | Type | Responsibility | Use case | Key internal deps | Entry point | Suggested category |
|---|---|---|---|---|---|---|
| __init__.py | Python | Package marker (empty). | ″ | — | Supporting module | fundamental/sectors/ |
| auto_ancillaries.py | Python | Before adding sector-specific annual-report or quarterly-report note extraction for this sector, check the two dedicated extraction engines' Area Registries first — app/ingestion/annual_report_ingestion.py and app/ingestion/quarterly_result… | ″ | sectors.automobile, sectors.base | Supporting module | fundamental/sectors/ |
| automobile.py | Python | Before adding sector-specific annual-report or quarterly-report note extraction for this sector, check the two dedicated extraction engines' Area Registries first — app/ingestion/annual_report_ingestion.py and app/ingestion/quarterly_result… | ″ | sectors.base | Supporting module | fundamental/sectors/ |
| aviation.py | Python | Before adding sector-specific annual-report or quarterly-report note extraction for this sector, check the two dedicated extraction engines' Area Registries first — app/ingestion/annual_report_ingestion.py and app/ingestion/quarterly_result… | ″ | sectors.base | Supporting module | fundamental/sectors/ |
| banking.py | Python | Before adding sector-specific annual-report or quarterly-report note extraction for this sector, check the two dedicated extraction engines' Area Registries first — app/ingestion/annual_report_ingestion.py and app/ingestion/quarterly_result… | ″ | calculations.bank_roe_engine, sectors.base | Supporting module | fundamental/sectors/ |
| banking_data_bridge.py | Python | Bridges the DB-backed banking metric ledger (app/infrastructure/database/ metric_store.py) into the sector-framework `financial_data` dict, without touching the SectorFramework base-class contract shared by all 34 sectors. | ″ | infrastructure.database | Supporting module | fundamental/sectors/ |
| base.py | Python | Base sector framework — enhanced with thresholds, scoring, and metric status. | ″ | metrics.registry | Supporting module | fundamental/sectors/ |
| capital_goods.py | Python | Before adding sector-specific annual-report or quarterly-report note extraction for this sector, check the two dedicated extraction engines' Area Registries first — app/ingestion/annual_report_ingestion.py and app/ingestion/quarterly_result… | ″ | sectors.base, sectors.construction | Supporting module | fundamental/sectors/ |
| cement.py | Python | Before adding sector-specific annual-report or quarterly-report note extraction for this sector, check the two dedicated extraction engines' Area Registries first — app/ingestion/annual_report_ingestion.py and app/ingestion/quarterly_result… | ″ | sectors.base | Supporting module | fundamental/sectors/ |
| classification_map.py | Python | Exact `basic_industry` -> framework lookup, built from NSE's own official taxonomy (`fa_stock_classification`, scraped from Screener.in's breadcrumb — see `scripts/classify_stocks_screener.py`). | ″ | — | Supporting module | fundamental/sectors/ |
| commodities_chemicals.py | Python | Before adding sector-specific annual-report or quarterly-report note extraction for this sector, check the two dedicated extraction engines' Area Registries first — app/ingestion/annual_report_ingestion.py and app/ingestion/quarterly_result… | ″ | sectors.base | Supporting module | fundamental/sectors/ |
| commodities_forest_materials.py | Python | Before adding sector-specific annual-report or quarterly-report note extraction for this sector, check the two dedicated extraction engines' Area Registries first — app/ingestion/annual_report_ingestion.py and app/ingestion/quarterly_result… | ″ | sectors.base | Supporting module | fundamental/sectors/ |
| construction.py | Python | Before adding sector-specific annual-report or quarterly-report note extraction for this sector, check the two dedicated extraction engines' Area Registries first — app/ingestion/annual_report_ingestion.py and app/ingestion/quarterly_result… | ″ | sectors.base | Supporting module | fundamental/sectors/ |
| consumer_durables.py | Python | Before adding sector-specific annual-report or quarterly-report note extraction for this sector, check the two dedicated extraction engines' Area Registries first — app/ingestion/annual_report_ingestion.py and app/ingestion/quarterly_result… | ″ | sectors.base | Supporting module | fundamental/sectors/ |
| diversified.py | Python | Before adding sector-specific annual-report or quarterly-report note extraction for this sector, check the two dedicated extraction engines' Area Registries first — app/ingestion/annual_report_ingestion.py and app/ingestion/quarterly_result… | ″ | sectors.base | Supporting module | fundamental/sectors/ |
| electronics.py | Python | Before adding sector-specific annual-report or quarterly-report note extraction for this sector, check the two dedicated extraction engines' Area Registries first — app/ingestion/annual_report_ingestion.py and app/ingestion/quarterly_result… | ″ | sectors.base | Supporting module | fundamental/sectors/ |
| fintech.py | Python | Before adding sector-specific annual-report or quarterly-report note extraction for this sector, check the two dedicated extraction engines' Area Registries first — app/ingestion/annual_report_ingestion.py and app/ingestion/quarterly_result… | ″ | sectors.base | Supporting module | fundamental/sectors/ |
| fmcg.py | Python | Before adding sector-specific annual-report or quarterly-report note extraction for this sector, check the two dedicated extraction engines' Area Registries first — app/ingestion/annual_report_ingestion.py and app/ingestion/quarterly_result… | ″ | sectors.base | Supporting module | fundamental/sectors/ |
| framework_loader.py | Python | Loads canonical sector framework markdown docs (sector_frameworks/*.md) so the AI-analysis stage can follow them directly, per each doc's "AI Interpretation Rules" section. | ″ | — | Supporting module | fundamental/sectors/ |
| generic.py | Python | `GenericSector`: fallback sector framework used when no specific framework matches a stock's industry. | ″ | sectors.base | Supporting module | fundamental/sectors/ |
| hotels.py | Python | Before adding sector-specific annual-report or quarterly-report note extraction for this sector, check the two dedicated extraction engines' Area Registries first — app/ingestion/annual_report_ingestion.py and app/ingestion/quarterly_result… | ″ | sectors.base | Supporting module | fundamental/sectors/ |
| insurance.py | Python | Before adding sector-specific annual-report or quarterly-report note extraction for this sector, check the two dedicated extraction engines' Area Registries first — app/ingestion/annual_report_ingestion.py and app/ingestion/quarterly_result… | ″ | sectors.base | Supporting module | fundamental/sectors/ |
| it_services.py | Python | Before adding sector-specific annual-report or quarterly-report note extraction for this sector, check the two dedicated extraction engines' Area Registries first — app/ingestion/annual_report_ingestion.py and app/ingestion/quarterly_result… | ″ | sectors.base | Supporting module | fundamental/sectors/ |
| ledger_bridge.py | Python | Generic provenance-ledger bridge — 2026-09-12. Injects every available ledger value for a sector's declared "not from yfinance" metrics into financial_data["_ledger_metrics"], so SectorFramework.extract_sector_metrics() (app/sectors/base.py… | ″ | infrastructure.database | Supporting module | fundamental/sectors/ |
| logistics.py | Python | Before adding sector-specific annual-report or quarterly-report note extraction for this sector, check the two dedicated extraction engines' Area Registries first — app/ingestion/annual_report_ingestion.py and app/ingestion/quarterly_result… | ″ | sectors.base | Supporting module | fundamental/sectors/ |
| media.py | Python | Before adding sector-specific annual-report or quarterly-report note extraction for this sector, check the two dedicated extraction engines' Area Registries first — app/ingestion/annual_report_ingestion.py and app/ingestion/quarterly_result… | ″ | sectors.base | Supporting module | fundamental/sectors/ |
| metals.py | Python | Before adding sector-specific annual-report or quarterly-report note extraction for this sector, check the two dedicated extraction engines' Area Registries first — app/ingestion/annual_report_ingestion.py and app/ingestion/quarterly_result… | ″ | sectors.base | Supporting module | fundamental/sectors/ |
| nbfc.py | Python | Before adding sector-specific annual-report or quarterly-report note extraction for this sector, check the two dedicated extraction engines' Area Registries first — app/ingestion/annual_report_ingestion.py and app/ingestion/quarterly_result… | ″ | calculations.bank_roe_engine, sectors.base | Supporting module | fundamental/sectors/ |
| oil_gas.py | Python | Before adding sector-specific annual-report or quarterly-report note extraction for this sector, check the two dedicated extraction engines' Area Registries first — app/ingestion/annual_report_ingestion.py and app/ingestion/quarterly_result… | ″ | sectors.base | Supporting module | fundamental/sectors/ |
| other_utilities.py | Python | Other Utilities framework (Utilities -> Utilities spec): water supply & treatment, waste management, municipal / other regulated infrastructure services. | ″ | sectors.base | Supporting module | fundamental/sectors/ |
| pharma.py | Python | Before adding sector-specific annual-report or quarterly-report note extraction for this sector, check the two dedicated extraction engines' Area Registries first — app/ingestion/annual_report_ingestion.py and app/ingestion/quarterly_result… | ″ | sectors.base | Supporting module | fundamental/sectors/ |
| power.py | Python | Before adding sector-specific annual-report or quarterly-report note extraction for this sector, check the two dedicated extraction engines' Area Registries first — app/ingestion/annual_report_ingestion.py and app/ingestion/quarterly_result… | ″ | sectors.base | Supporting module | fundamental/sectors/ |
| real_estate.py | Python | Before adding sector-specific annual-report or quarterly-report note extraction for this sector, check the two dedicated extraction engines' Area Registries first — app/ingestion/annual_report_ingestion.py and app/ingestion/quarterly_result… | ″ | sectors.base | Supporting module | fundamental/sectors/ |
| registry.py | Python | Sector registry — single source of truth for sector detection and framework lookup. | ″ | sectors.auto_ancillaries, sectors.automobile, sectors.aviation, sectors.banking, sectors.base, sectors.capital_goods +27 | Supporting module | fundamental/sectors/ |
| retail.py | Python | Before adding sector-specific annual-report or quarterly-report note extraction for this sector, check the two dedicated extraction engines' Area Registries first — app/ingestion/annual_report_ingestion.py and app/ingestion/quarterly_result… | ″ | sectors.base | Supporting module | fundamental/sectors/ |
| services.py | Python | Commercial / business / engineering services framework (Services -> Services spec, sections 2.1, 2.2, 2.4, 6, 9). | ″ | sectors.base | Supporting module | fundamental/sectors/ |
| telecom.py | Python | Before adding sector-specific annual-report or quarterly-report note extraction for this sector, check the two dedicated extraction engines' Area Registries first — app/ingestion/annual_report_ingestion.py and app/ingestion/quarterly_result… | ″ | sectors.base | Supporting module | fundamental/sectors/ |
| textiles.py | Python | Before adding sector-specific annual-report or quarterly-report note extraction for this sector, check the two dedicated extraction engines' Area Registries first — app/ingestion/annual_report_ingestion.py and app/ingestion/quarterly_result… | ″ | sectors.base | Supporting module | fundamental/sectors/ |

#### `backend/app/services/`

| File | Type | Responsibility | Use case | Key internal deps | Entry point | Suggested category |
|---|---|---|---|---|---|---|
| __init__.py | Python | Package marker (empty). | ″ | — | Supporting module | fundamental/pipeline/ |
| company_scores.py | Python | Keeps `fa_company_scores` (one latest-score row per company) in sync with completed analyses — see `CompanyScore`'s docstring for why the table exists. | ″ | infrastructure.database, infrastructure.database.models | Supporting module | fundamental/pipeline/ |
| equity_pdf_service.py | Python | Generates the PDF report via the Node/PDFKit renderer at `pdf-renderer/` (ported from the user's Replit "equity-pdf-renderer" project, 2026-09-15), replacing both of this app's previous PDF paths — the ReportLab "Mindful Finance" renderer (… | ″ | calculations.balance_sheet_intelligence, calculations.cash_flow_intelligence, calculations.pl_intelligence, calculations.pnl_engine, calculations.quarterly_sector_kpis, config +5 | Supporting module | legacy/ then remove (unused Node PDF path) |
| full_analysis_service.py | Python | The single source of truth for the full-analysis JSON shape returned by `GET /api/fundamental/analyses/{id}` — extracted so the standalone HTML export (`app/reporting/html_export_service.py`) can build the exact same payload it embeds witho… | ″ | infrastructure.database.models | Supporting module | fundamental/pipeline/ |
| report_service.py | Python | PDF report generation using ReportLab. | ″ | calculations.engine, calculations.pnl_engine, config, infrastructure.database.models, ingestion.live_price, interpretation.concall_report_data +3 | Supporting module | legacy/ then remove (unused ReportLab PDF) |

#### `backend/app/sources/`

| File | Type | Responsibility | Use case | Key internal deps | Entry point | Suggested category |
|---|---|---|---|---|---|---|
| __init__.py | Python | Package marker (empty). | ″ | — | Supporting module | sources/ (stays) |
| registry.py | Python | Source status registry — Architecture v2 Stage 6 (reframed 2026-09-12). | ″ | — | Supporting module | sources/ (stays) |

#### `backend/app/stages/`

| File | Type | Responsibility | Use case | Key internal deps | Entry point | Suggested category |
|---|---|---|---|---|---|---|
| __init__.py | Python | Weinstein stage analysis for every stock with prices. | ″ | — | Supporting module | technical/stages/ |
| classify.py | Python | Weinstein stage classifier. Rules only, no model. | ″ | stages.indicators | Supporting module | technical/stages/ |
| indicators.py | Python | Weekly bars and every indicator the classifier reads, from stored daily prices. | ″ | technical.macd.engine | Supporting module | technical/stages/ |
| runner.py | Python | Classify every active stock from stored daily prices (about a minute, nothing fetched). cd backend && .venv/bin/python -m app.stages.runner | ″ | framework, infrastructure.database.client, infrastructure.database.models, prices.benchmarks, stages | CLI: `python -m app.stages.runner`, daily.sh | technical/stages/ |
| settings.py | Python | Every threshold the classifier uses. | ″ | infrastructure.database.models | Supporting module | technical/stages/ |

#### `backend/app/technical/`

| File | Type | Responsibility | Use case | Key internal deps | Entry point | Suggested category |
|---|---|---|---|---|---|---|
| __init__.py | Python | Package marker (empty). | ″ | — | Supporting module | technical/ (stays) |
| router.py | Python | Everything the technical screener serves, under one prefix. | ″ | technical.agents.chat_agent, technical.agents.classification_agent, technical.agents.explanation_agent, technical.agents.filter_agent, technical.agents.fundamental_agent, technical.agents.indicator_agent +7 | API route module (/api/technical) | routes/technical/__init__.py (router assembly) |

#### `backend/app/technical/agents/`

| File | Type | Responsibility | Use case | Key internal deps | Entry point | Suggested category |
|---|---|---|---|---|---|---|
| __init__.py | Python | Package marker (empty). | ″ | — | Supporting module | agents/technical/ |
| chat_agent.py | Python | `LLMChatAgent` (985 lines): parses a natural-language screening request (symbols, universe, market cap, RSI/MACD/timeframe), runs scans through the agent bus and writes the reply with the configured LLM provider. | ″ | config, llm.schemas.batch3, logger, technical.agents.message_bus, technical.llm.factory, technical.llm.providers.claude +2 | Supporting module | agents/chat/ |
| classification_agent.py | Python | `ClassificationAgent`: answers stock/universe classification tasks on the agent bus via ClassificationService. | ″ | logger, technical.services.classification_service, technical.shared.schemas | Supporting module | agents/technical/ |
| explanation_agent.py | Python | ExplanationAgent — explains why a stock passed or failed a screen. | ″ | logger, technical.screening.dsl, technical.shared.schemas | Supporting module | agents/technical/ |
| filter_agent.py | Python | `FilterAgent`: runs a parsed screen (DSL filter) over a universe via ScreeningService. | ″ | logger, technical.screening.dsl, technical.services.screening_service, technical.shared.schemas | Supporting module | agents/technical/ |
| fundamental_agent.py | Python | FundamentalAgent — fundamental data for a stock. | ″ | logger, technical.infrastructure.redis.client, technical.shared.schemas | Supporting module | agents/technical/ |
| indicator_agent.py | Python | `IndicatorAgent`: computes indicator snapshots for one stock (indicator registry + market data), cached in the technical Redis. | ″ | logger, technical.data.market_data, technical.indicators.engine, technical.indicators.registry, technical.infrastructure.redis.client, technical.shared.errors +2 | Supporting module | agents/technical/ |
| market_data_agent.py | Python | MarketDataAgent — live quotes and OHLCV via yfinance. | ″ | logger, technical.infrastructure.redis.client, technical.shared.schemas | Supporting module | agents/technical/ |
| message_bus.py | Python | `AgentMessageBus`: dispatches an `AgentTask` to the registered agent for its task type and returns an `AgentResult`. | ″ | logger, technical.agents.registry, technical.shared.schemas | Supporting module | agents/ (bus) |
| nifty_index_agent.py | Python | `NiftyIndexAgent`: Nifty index constituent ingestion and stock-to-index lookups as agent tasks. | ″ | logger, technical.services.nifty_index_ingestion_service, technical.services.stock_index_classification_service, technical.shared.schemas | Supporting module | agents/technical/ |
| registry.py | Python | `AgentRegistry`: maps task types to agent instances (filled by `technical/router.register_agents`). | ″ | technical.shared.schemas | Supporting module | agents/ (bus) |
| research_agent.py | Python | ResearchAgent — stub for Phase 9 (news, FII/DII, analyst ratings). | ″ | technical.shared.schemas | Supporting module | agents/technical/ |
| scoring_agent.py | Python | `ScoringAgent`: composite 0-10 technical score for screen results via technical/scoring/engine. | ″ | logger, technical.scoring.engine, technical.shared.schemas | Supporting module | agents/technical/ |
| types.py | Python | `Agent` protocol (handle(task) -> result) for technical agents. No importer found. | ″ | technical.shared.schemas | Supporting module | agents/ (bus) or remove (unused) |
| universe_agent.py | Python | `UniverseAgent`: lists stock universes and their members via ClassificationService. | ″ | logger, technical.services.classification_service, technical.shared.schemas | Supporting module | agents/technical/ |

#### `backend/app/technical/data/`

| File | Type | Responsibility | Use case | Key internal deps | Entry point | Suggested category |
|---|---|---|---|---|---|---|
| __init__.py | Python | Package marker (empty). | ″ | — | Supporting module | technical/ (stays) |
| market_data.py | Python | `get_ohlcv`: OHLCV bars for the technical screener from the NSE price store (with resampling), Yahoo for gaps. | ″ | infrastructure.database.client, infrastructure.database.models, logger, technical.indicators.plugin, technical.shared.errors | Supporting module | technical/ (stays) |
| stored_bars.py | Python | End-of-day bars from the price store (app/prices/), for scans of every stock. | ″ | infrastructure.database.client, technical.data.market_data, technical.indicators.plugin, technical.shared.errors | Supporting module | technical/ (stays) |

#### `backend/app/technical/data/tv_fields/`

| File | Type | Responsibility | Use case | Key internal deps | Entry point | Suggested category |
|---|---|---|---|---|---|---|
| bond.json | JSON | TradingView field catalog for `bond` markets (tv_screener_service). | ″ | — | — | technical/ (stays) |
| bonds.json | JSON | TradingView field catalog for `bonds` markets (tv_screener_service). | ″ | — | — | technical/ (stays) |
| cfd.json | JSON | TradingView field catalog for `cfd` markets (tv_screener_service). | ″ | — | — | technical/ (stays) |
| coin.json | JSON | TradingView field catalog for `coin` markets (tv_screener_service). | ″ | — | — | technical/ (stays) |
| crypto.json | JSON | TradingView field catalog for `crypto` markets (tv_screener_service). | ″ | — | — | technical/ (stays) |
| economics2.json | JSON | TradingView field catalog for `economics2` markets (tv_screener_service). | ″ | — | — | technical/ (stays) |
| forex.json | JSON | TradingView field catalog for `forex` markets (tv_screener_service). | ″ | — | — | technical/ (stays) |
| futures.json | JSON | TradingView field catalog for `futures` markets (tv_screener_service). | ″ | — | — | technical/ (stays) |
| options.json | JSON | TradingView field catalog for `options` markets (tv_screener_service). | ″ | — | — | technical/ (stays) |
| stocks.json | JSON | TradingView field catalog for `stocks` markets (tv_screener_service). | ″ | — | — | technical/ (stays) |

#### `backend/app/technical/divergence/`

| File | Type | Responsibility | Use case | Key internal deps | Entry point | Suggested category |
|---|---|---|---|---|---|---|
| __init__.py | Python | Package marker (empty). | ″ | — | Supporting module | technical/ (stays) |
| engine.py | Python | RSI Divergence Detection Engine Detects pivot-to-pivot RSI divergences by: 1. Computing a full RSI time series for all bars. 2. Finding confirmed swing lows/highs using a left/right pivot rule. 3. Comparing consecutive pivot pairs for price… | ″ | technical.indicators.plugin | Supporting module | technical/ (stays) |

#### `backend/app/technical/indicators/`

| File | Type | Responsibility | Use case | Key internal deps | Entry point | Suggested category |
|---|---|---|---|---|---|---|
| __init__.py | Python | Package marker (empty). | ″ | — | Supporting module | technical/ (stays) |
| engine.py | Python | `IndicatorEngine`: runs registered indicator plugins over bars and assembles a TechnicalSnapshot. | ″ | logger, technical.indicators.plugin, technical.indicators.registry, technical.shared.utils | Supporting module | technical/ (stays) |
| plugin.py | Python | Indicator plugin contract: OHLCVBar, IndicatorResult, DataProvenanceItem, IndicatorPlugin, TechnicalSnapshot. | ″ | — | Supporting module | technical/ (stays) |
| registry.py | Python | `IndicatorRegistry`: registers the five indicator plugins by name. | ″ | logger, technical.indicators.plugin, technical.indicators.plugins.bollinger, technical.indicators.plugins.macd, technical.indicators.plugins.rsi, technical.indicators.plugins.rsi_momentum +1 | Supporting module | technical/ (stays) |

#### `backend/app/technical/indicators/plugins/`

| File | Type | Responsibility | Use case | Key internal deps | Entry point | Suggested category |
|---|---|---|---|---|---|---|
| __init__.py | Python | Package marker (empty). | ″ | — | Supporting module | technical/ (stays) |
| bollinger.py | Python | Bollinger Bands indicator plugin for the indicator engine. | ″ | technical.indicators.plugin | Supporting module | technical/ (stays) |
| macd.py | Python | MACD indicator plugin (EMA series) for the indicator engine; also used by framework/technical.py. | ″ | technical.indicators.plugin | Supporting module | technical/ (stays) |
| rsi.py | Python | RSI indicator plugin for the indicator engine; also used by framework/technical.py. | ″ | technical.indicators.plugin | Supporting module | technical/ (stays) |
| rsi_momentum.py | Python | RSI momentum plugin (RSI series + momentum signal); used by the RSI momentum scan and mtf/rsi.py. | ″ | technical.indicators.plugin | Supporting module | technical/ (stays) |
| volume_strength.py | Python | Volume-strength plugin (volume vs average) for the indicator engine. | ″ | technical.indicators.plugin | Supporting module | technical/ (stays) |

#### `backend/app/technical/infrastructure/`

| File | Type | Responsibility | Use case | Key internal deps | Entry point | Suggested category |
|---|---|---|---|---|---|---|
| __init__.py | Python | Package marker (empty). | ″ | — | Supporting module | infrastructure/redis/ (second prefix kept) |

#### `backend/app/technical/infrastructure/redis/`

| File | Type | Responsibility | Use case | Key internal deps | Entry point | Suggested category |
|---|---|---|---|---|---|---|
| __init__.py | Python | Package marker (empty). | ″ | — | Supporting module | infrastructure/redis/ (second prefix kept) |
| client.py | Python | Technical screener's own Redis helpers under the `screener:` key prefix (kept from the separate app), with health check. | ″ | config, logger | Supporting module | infrastructure/redis/ (second prefix kept) |

#### `backend/app/technical/llm/`

| File | Type | Responsibility | Use case | Key internal deps | Entry point | Suggested category |
|---|---|---|---|---|---|---|
| __init__.py | Python | Package marker (empty). | ″ | — | Supporting module | llm/providers/ |
| factory.py | Python | Creates the technical screener's LLM provider (always `GPTOSSProvider` today, whatever `llm_provider` says). | ″ | config, technical.llm.providers.gpt_oss | Supporting module | llm/providers/ |
| types.py | Python | LLM provider contract for the technical screener: LLMMessage, options, result, LLMProvider. | ″ | — | Supporting module | llm/providers/ |

#### `backend/app/technical/llm/providers/`

| File | Type | Responsibility | Use case | Key internal deps | Entry point | Suggested category |
|---|---|---|---|---|---|---|
| __init__.py | Python | Package marker (empty). | ″ | — | Supporting module | llm/providers/ |
| claude.py | Python | Claude for the technical screener (Claude migration, plan Phase 1). | ″ | config, llm.client, technical.llm.types | Supporting module | llm/providers/ |
| gpt_oss.py | Python | `GPTOSSProvider`: Groq GPT-OSS completion for the technical chat, with retry-after handling. | ″ | config, logger, technical.llm.types, technical.shared.errors | Supporting module | llm/providers/ |

#### `backend/app/technical/macd/`

| File | Type | Responsibility | Use case | Key internal deps | Entry point | Suggested category |
|---|---|---|---|---|---|---|
| __init__.py | Python | Package marker (empty). | ″ | — | Supporting module | technical/ (stays) |
| engine.py | Python | MACD Analysis Engine Computes MACD with configurable source, MA types (EMA/SMA), and periods. | ″ | technical.indicators.plugin | Supporting module | technical/ (stays) |

#### `backend/app/technical/mcp/`

| File | Type | Responsibility | Use case | Key internal deps | Entry point | Suggested category |
|---|---|---|---|---|---|---|
| __init__.py | Python | Package marker (empty). | ″ | — | Supporting module | technical/mcp/ (stays; stubs imported by the health route) |
| registry.py | Python | `MCPRegistry`: the three MCP adapter stubs, reported by GET /api/technical/health. | ″ | technical.mcp.adapters.indmoney, technical.mcp.adapters.kite, technical.mcp.adapters.tradingview, technical.mcp.types | Supporting module | technical/mcp/ (stays; stubs imported by the health route) |
| types.py | Python | MCP adapter contract: MCPProviderHealth, MCPQuoteResult, MCPAdapter. | ″ | — | Supporting module | technical/mcp/ (stays; stubs imported by the health route) |

#### `backend/app/technical/mcp/adapters/`

| File | Type | Responsibility | Use case | Key internal deps | Entry point | Suggested category |
|---|---|---|---|---|---|---|
| __init__.py | Python | Package marker (empty). | ″ | — | Supporting module | technical/mcp/ (stays; stubs imported by the health route) |
| indmoney.py | Python | Stub INDmoney MCP adapter (health only); used by the technical health route via MCPRegistry. | ″ | technical.mcp.types | Supporting module | technical/mcp/ (stays; stubs imported by the health route) |
| kite.py | Python | Stub Kite MCP adapter (health/quote interface); used by the technical health route via MCPRegistry. | ″ | technical.mcp.types | Supporting module | technical/mcp/ (stays; stubs imported by the health route) |
| tradingview.py | Python | Stub TradingView MCP adapter (health only); used by the technical health route via MCPRegistry. | ″ | technical.mcp.types | Supporting module | technical/mcp/ (stays; stubs imported by the health route) |

#### `backend/app/technical/middleware/`

| File | Type | Responsibility | Use case | Key internal deps | Entry point | Suggested category |
|---|---|---|---|---|---|---|
| __init__.py | Python | Package marker (empty). | ″ | — | Supporting module | infrastructure/middleware/ |
| correlation.py | Python | `CorrelationMiddleware`: sets request.state.correlation_id for every request (used in technical error responses). | ″ | — | Supporting module | infrastructure/middleware/ |

#### `backend/app/technical/routes/`

| File | Type | Responsibility | Use case | Key internal deps | Entry point | Suggested category |
|---|---|---|---|---|---|---|
| __init__.py | Python | Package marker (empty). | ″ | — | Supporting module | routes/technical/ |
| admin.py | Python | POST/GET /api/technical/admin/*: refresh Nifty universes, seed and ingest Nifty index lists, ingestion status. | ″ | technical.agents.message_bus, technical.services.nifty_refresh_service, technical.shared.schemas | API route module (/admin) | routes/technical/ |
| bollinger.py | Python | Multi-timeframe Bollinger Bands (app/bollinger): one stock's ten timeframes, and the stored scan. | ″ | bollinger, bollinger.backfill, bollinger.classify, bollinger.confluence, bollinger.engine, bollinger.refine +5 | API route module (no prefix) | routes/technical/ |
| chat.py | Python | /api/technical/chat/sessions*: AI Assistant conversations (create/list/delete, send message -> app/assistant/chat.reply). | ″ | assistant, auth, config, infrastructure.database.client, technical.services.chat_service | API route module (/chat) | routes/technical/ |
| explain.py | Python | POST /api/technical/stocks/explain: why a stock passed or failed a screen (ExplanationAgent via the bus). | ″ | technical.agents.message_bus, technical.shared.schemas, technical.shared.utils | API route module (no prefix) | routes/technical/ |
| fundamentals.py | Python | GET /api/technical/stocks/{exchange}/{symbol}/fundamentals via FundamentalAgent (yfinance). | ″ | technical.agents.message_bus, technical.shared.schemas, technical.shared.utils | API route module (no prefix) | routes/technical/ |
| health.py | Python | GET /api/technical/health[/live]: DB, technical Redis, LLM provider and MCP adapter status. | ″ | infrastructure.database.client, technical.infrastructure.redis.client, technical.llm.factory, technical.mcp.registry | API route module (no prefix) | routes/technical/ |
| indicators.py | Python | GET /api/technical/stocks/{exchange}/{symbol}/indicators via IndicatorAgent. | ″ | technical.agents.message_bus, technical.shared.schemas, technical.shared.utils | API route module (no prefix) | routes/technical/ |
| macd.py | Python | POST /api/technical/macd/scan and /macd/chart via MACDService. | ″ | technical.services.macd_service | API route module (no prefix) | routes/technical/ |
| mtf.py | Python | Multi-timeframe RSI and MACD screeners (app/mtf): the stored matrix, one stock's ten timeframes, and chart series. | ″ | bollinger, bollinger.backfill, bollinger.sessions, bollinger.universe, glance, infrastructure.database.client +3 | API route module (no prefix) | routes/technical/ |
| nifty_index.py | Python | Nifty Index Classification API. GET /nifty/indices — list all known indices GET /nifty/indices/{index_code}/constituents — stocks in an index GET /nifty/stocks/{symbol}/indices — which indices a stock belongs to | ″ | technical.agents.message_bus, technical.shared.schemas | API route module (/nifty) | routes/technical/ |
| opportunities.py | Python | Daily Technical Opportunity Dashboard (app/opportunities): the five shortlists, and one stock's reasons for being on them. | ″ | bollinger.refine, infrastructure.database.client, opportunities.build, opportunities.rules | API route module (no prefix) | routes/technical/ |
| quotes.py | Python | GET /api/technical/stocks/{exchange}/{symbol}/quote via MarketDataAgent. | ″ | technical.agents.message_bus, technical.shared.schemas, technical.shared.utils | API route module (no prefix) | routes/technical/ |
| rsi_divergence.py | Python | POST /api/technical/rsi-divergence/scan via RSIDivergenceService. | ″ | technical.services.rsi_divergence_service | API route module (no prefix) | routes/technical/ |
| rsi_momentum.py | Python | POST /api/technical/rsi-momentum/scan via RSIMomentumService. | ″ | technical.services.rsi_momentum_service | API route module (no prefix) | routes/technical/ |
| screens.py | Python | POST /api/technical/screens/run: parse a DSL screen and run it through FilterAgent. | ″ | technical.agents.message_bus, technical.screening.dsl, technical.shared.schemas, technical.shared.utils | API route module (no prefix) | routes/technical/ |
| stocks.py | Python | GET /api/technical/stocks[/{exchange}/{symbol}]: technical-screener stock list from ClassificationService. | ″ | technical.services.classification_service, technical.shared.errors | API route module (no prefix) | routes/technical/ |
| tv_screener.py | Python | /api/technical/tv/*: TradingView screener markets, field catalog, presets and scan. | ″ | technical.services.tv_screener_service | API route module (/tv) | routes/technical/ |
| universes.py | Python | GET /api/technical/universes[/{id}/stocks]: stock universes (Nifty lists). | ″ | technical.services.classification_service | API route module (no prefix) | routes/technical/ |

#### `backend/app/technical/scoring/`

| File | Type | Responsibility | Use case | Key internal deps | Entry point | Suggested category |
|---|---|---|---|---|---|---|
| __init__.py | Python | Package marker (empty). | ″ | — | Supporting module | technical/ (stays) |
| engine.py | Python | Composite scoring engine. Each ScoreCriterion maps one indicator field to a weight + direction. | ″ | — | Supporting module | technical/ (stays) |

#### `backend/app/technical/screening/`

| File | Type | Responsibility | Use case | Key internal deps | Entry point | Suggested category |
|---|---|---|---|---|---|---|
| __init__.py | Python | Package marker (empty). | ″ | — | Supporting module | technical/ (stays) |
| dsl.py | Python | Screen DSL: classification/indicator filters, AND/OR groups, parser, indicator-needs extraction, rank spec. | ″ | — | Supporting module | technical/ (stays) |
| filter_engine.py | Python | `FilterEngine`: evaluates a parsed DSL filter against stock classification and indicator values. | ″ | technical.screening.dsl, technical.services.classification_service | Supporting module | technical/ (stays) |
| ranking.py | Python | `rank_results`: orders screen results by a RankSpec. | ″ | technical.screening.dsl | Supporting module | technical/ (stays) |

#### `backend/app/technical/services/`

| File | Type | Responsibility | Use case | Key internal deps | Entry point | Suggested category |
|---|---|---|---|---|---|---|
| __init__.py | Python | Package marker (empty). | ″ | — | Supporting module | technical/ (stays) |
| chat_service.py | Python | `ChatService`: stores and lists assistant chat sessions and messages in Postgres. | ″ | config, infrastructure.database.client, infrastructure.database.models, logger | Supporting module | technical/ (stays) |
| classification_service.py | Python | `ClassificationService`: stock and universe lookups (market-cap class, index membership) from the DB for screens. | ″ | infrastructure.database.client, infrastructure.database.models, technical.data.stored_bars, technical.shared.errors | Supporting module | technical/ (stays) |
| macd_service.py | Python | MACD Scan Service Scans a stock universe using the MACD engine. | ″ | logger, technical.data.market_data, technical.data.stored_bars, technical.infrastructure.redis.client, technical.macd.engine, technical.services.classification_service +1 | Supporting module | technical/ (stays) |
| nifty_index_ingestion_service.py | Python | Nifty Index Data Ingestion Service. | ″ | infrastructure.database.client, infrastructure.database.models, logger | Supporting module | technical/ (stays) |
| nifty_refresh_service.py | Python | Refreshes Nifty index universe data from the official NSE CSV files. | ″ | infrastructure.database.client, infrastructure.database.models, logger | Supporting module | technical/ (stays) |
| rsi_divergence_service.py | Python | RSI Divergence Scan Service Scans a universe of stocks for recent RSI divergences. | ″ | logger, technical.data.market_data, technical.data.stored_bars, technical.divergence.engine, technical.infrastructure.redis.client, technical.services.classification_service +1 | Supporting module | technical/ (stays) |
| rsi_momentum_service.py | Python | `RSIMomentumService`: threaded RSI-momentum scan of a universe with per-stock Redis cache. | ″ | logger, technical.data.market_data, technical.data.stored_bars, technical.indicators.plugins.rsi_momentum, technical.infrastructure.redis.client, technical.services.classification_service +1 | Supporting module | technical/ (stays) |
| screening_service.py | Python | `ScreeningService`: runs a DSL screen: classification pre-pass, indicator fetch per stock (cached), filter and score. | ″ | logger, technical.data.market_data, technical.data.stored_bars, technical.indicators.engine, technical.infrastructure.redis.client, technical.scoring.engine +5 | Supporting module | technical/ (stays) |
| stock_index_classification_service.py | Python | Stock Index Classification Service. | ″ | infrastructure.database.client | Supporting module | technical/ (stays) |
| stock_seed_loader.py | Python | `StockSeedLoader`: loads Nifty seed JSON into the stocks table (used by scripts/technical/seed_*.py). | ″ | infrastructure.database.client, infrastructure.database.models, logger | Supporting module | technical/ (stays) |
| tv_screener_service.py | Python | TradingView screener service: field catalog (technical/data/tv_fields), field validation, condition building, scan via the vendored library. | ″ | logger, technical.infrastructure.redis.client, technical.shared.errors, technical.tradingview_screener | Supporting module | technical/ (stays) |

#### `backend/app/technical/shared/`

| File | Type | Responsibility | Use case | Key internal deps | Entry point | Suggested category |
|---|---|---|---|---|---|---|
| __init__.py | Python | Package marker (empty). | ″ | — | Supporting module | technical/ (stays) |
| errors.py | Python | Technical screener exception hierarchy (AppError, NotFound, MCP*, LLMNotConfigured, DataUnavailable), handled in main.py. | ″ | — | Supporting module | technical/ (stays) |
| schemas.py | Python | Pydantic agent-bus messages (AgentTask, AgentResult, provenance) and DSL condition models. | ″ | — | Supporting module | technical/ (stays) |
| types.py | Python | Type aliases/enums carried over from the separate technical app. No importer found. | ″ | — | Supporting module | technical/ (stays) |
| utils.py | Python | Small helpers: ids, ISO time, cache keys, chunking, bounded parallelism. | ″ | — | Supporting module | technical/ (stays) |

#### `backend/app/technical/tradingview_screener/`

| File | Type | Responsibility | Use case | Key internal deps | Entry point | Suggested category |
|---|---|---|---|---|---|---|
| LICENSE | — | MIT licence of the vendored TradingView-Screener. | ″ | — | — | technical/ (stays) |
| README.md | Markdown | Vendored TradingView-Screener readme. | ″ | — | — | technical/ (stays) |
| __init__.py | Python | Vendored copy of TradingView-Screener v3.2.2 (MIT, see LICENSE). | ″ | technical.tradingview_screener.column, technical.tradingview_screener.query, technical.tradingview_screener.screeners | Supporting module | technical/ (stays) |
| column.py | Python | Vendored TradingView-Screener: `Column` expression builder. | ″ | technical.tradingview_screener.models | Supporting module | technical/ (stays) |
| models.py | Python | Vendored TradingView-Screener: query/filter TypedDicts. | ″ | — | Supporting module | technical/ (stays) |
| py.typed | TYPED | PEP 561 marker of the vendored library. | ″ | — | — | technical/ (stays) |
| query.py | Python | Vendored TradingView-Screener: `Query` builder and scanner request. | ″ | technical.tradingview_screener.column, technical.tradingview_screener.models | Supporting module | technical/ (stays) |
| screeners.py | Python | Vendored TradingView-Screener: market-specific query factories (stocks, crypto, forex, bond...). | ″ | technical.tradingview_screener.query | Supporting module | technical/ (stays) |
| util.py | Python | Vendored TradingView-Screener: technical-rating formatter. No importer in the app. | ″ | — | Supporting module | technical/ (stays) |

#### `backend/app/trendlines/`

| File | Type | Responsibility | Use case | Key internal deps | Entry point | Suggested category |
|---|---|---|---|---|---|---|
| __init__.py | Python | Trendline Pressure: stocks under a falling resistance line, tightening and being accumulated, before the breakout. | ″ | — | Supporting module | technical/trendlines/ |
| backtest.py | Python | What past setups went on to do. Every stock is replayed bar by bar: each reading sees only that bar and earlier, and a setup is recorded the first time a line reaches a status. | ″ | infrastructure.database.client, infrastructure.database.models, prices.benchmarks, stages.runner, technical.data.stored_bars, trendlines | CLI: `python -m app.trendlines.backtest`, weekly.sh | technical/trendlines/ |
| brief.py | Python | A stock's trendline reading in one line, for other pages to show beside their own scores. | ″ | infrastructure.database.models | Supporting module | technical/trendlines/ |
| engine.py | Python | Falling resistance lines and their lifecycle, and the setup around the active one. | ″ | calculations.scoring | Supporting module | technical/trendlines/ |
| runner.py | Python | Scan every stock's stored prices for falling resistance lines (nothing fetched). cd backend && .venv/bin/python -m app.trendlines.runner | ″ | framework, infrastructure.database.client, infrastructure.database.models, stages.indicators, stages.runner, technical.data.stored_bars +1 | CLI: `python -m app.trendlines.runner`, daily.sh | technical/trendlines/ |
| settings.py | Python | The scanner's thresholds. Weekly and daily differ only where a bar means a different time. | ″ | infrastructure.database.models | Supporting module | technical/trendlines/ |

#### `backend/app/validation/`

| File | Type | Responsibility | Use case | Key internal deps | Entry point | Suggested category |
|---|---|---|---|---|---|---|
| __init__.py | Python | Deterministic checks on extracted data (plan Phase 2). grounding.py: is an extracted number in its source text? | ″ | — | Supporting module | fundamental/validation/ |
| advisor.py | Python | Opus advisory verifier (Claude migration plan, Phase 6). | ″ | llm.client, logger, validation.result | Supporting module | fundamental/validation/ |
| gate.py | Python | Run every deterministic check on a company and record the results (plan Phase 2, shadow mode). cd backend && uv run python -m app.validation.gate --symbols MARUTI,HDFCBANK # print and record cd backend && uv run python -m app.validation.gat… | ″ | config, infrastructure.database.client, logger, validation, validation.result | CLI: `python -m app.validation.gate` | fundamental/validation/ |
| grounding.py | Python | Is an extracted number actually in the text the model was given, and in what unit is it written there? | ″ | — | Supporting module | fundamental/validation/ |
| registry.py | Python | The checks that run on a company, in order. | ″ | validation.checks | Supporting module | fundamental/validation/ |
| result.py | Python | One check's outcome (plan Phase 2: deterministic validation, recorded in shadow mode). | ″ | — | Supporting module | fundamental/validation/ |
| store.py | Python | Write a run's results to fa_verification_results (one row per result, sharing run_id). | ″ | infrastructure.database.models, validation.result | Supporting module | fundamental/validation/ |

#### `backend/app/validation/checks/`

| File | Type | Responsibility | Use case | Key internal deps | Entry point | Suggested category |
|---|---|---|---|---|---|---|
| __init__.py | Python | Package marker (empty). | ″ | — | Supporting module | fundamental/validation/ |
| common.py | Python | Shared by the statement checks: reading one statement source from the ledger, units, rounding, bands. | ″ | validation.result | Supporting module | fundamental/validation/ |
| prices.py | Python | Daily price bars (price_bars_daily): OHLC order, positive prices, non-negative volume, unique ordered dates, and how old the latest bar is. | ″ | validation.result | Supporting module | fundamental/validation/ |
| statements.py | Python | Arithmetic the statements must satisfy (plan Phase 2), on Screener's lines, per statement type and period. / Check / Difference / Denominator / PASS / WARNING / REJECT / / balance sheet, liabilities side / TA - (equity + reserves + borrowin… | ″ | validation.checks.common, validation.result | Supporting module | fundamental/validation/ |

#### `backend/tests/`

| File | Type | Responsibility | Use case | Key internal deps | Entry point | Suggested category |
|---|---|---|---|---|---|---|
| __init__.py | Python | Package marker (empty). | ″ | — | Supporting module | backend/tests/ (stays; mirrors moved modules only in imports) |
| conftest.py | Python | Shared pytest fixtures for backend/tests. | ″ | config, infrastructure.database.client | Supporting module | backend/tests/ (stays; mirrors moved modules only in imports) |
| test_ai_analysis_claude.py | Python | orchestrator._run_ai_analysis on the Claude path (step 1c) and the unchanged GPT-OSS path, with fake calls. | ″ | llm, llm.schemas.ai_analysis, pipeline | pytest module | backend/tests/ (stays; mirrors moved modules only in imports) |
| test_ai_claim_checks.py | Python | Phase 5: deterministic checks on the AI text (no second model). | ″ | llm, llm.ai_schema, pipeline | pytest module | backend/tests/ (stays; mirrors moved modules only in imports) |
| test_ai_context.py | Python | Phase 4: stored facts added to the AI analysis context (pipeline/ai_context.py). | ″ | llm, pipeline | pytest module | backend/tests/ (stays; mirrors moved modules only in imports) |
| test_annual_report_bse_fallback.py | Python | Tests for `annual_report_ingestion.py`'s NSE-primary/BSE-secondary fallback (real gap found live 2026-09-16 on Pine Labs, a very recently listed company with zero NSE annual-report coverage but a real FY2025-26 report on BSE — confirmed live, scrip 544606). | ″ | infrastructure.database.models, ingestion | pytest module | backend/tests/ (stays; mirrors moved modules only in imports) |
| test_annual_report_llm_fallback_guard.py | Python | Tests for `ingest_annual_report()`'s LLM-fallback guard (real bug found live 2026-09-20 while building the Chemicals-sector note-extraction areas): `default_llm_client.last_used_fallback` was never checked after `extract_area()`, so a Groq … | ″ | infrastructure.database, ingestion | pytest module | backend/tests/ (stays; mirrors moved modules only in imports) |
| test_assistant.py | Python | The assistant (app/assistant/). Offline: a fake model and fake data, no Groq and no real analysis. | ″ | assistant, config | pytest module | backend/tests/ (stays; mirrors moved modules only in imports) |
| test_assistant_claude_loop.py | Python | The assistant's Claude loop (app/assistant/chat.py::_claude_reply, plan 1f). | ″ | assistant, llm | pytest module | backend/tests/ (stays; mirrors moved modules only in imports) |
| test_assistant_guards.py | Python | The assistant's Phase 6 conditions: argument guard, call limits, figure check, freshness note, 24-hour reuse, tool descriptions. | ″ | assistant, llm | pytest module | backend/tests/ (stays; mirrors moved modules only in imports) |
| test_auth.py | Python | Accounts: nobody gets in without approval, and the admin's switches apply on the next request. | ″ | auth, infrastructure.database.client, infrastructure.database.models, main | pytest module | backend/tests/ (stays; mirrors moved modules only in imports) |
| test_automobile_operating_metrics.py | Python | Tests for the Automobile (OEM)-sector `automobile_operating_metrics` annual-report area and its derived ratios. | ″ | infrastructure.database, ingestion | pytest module | backend/tests/ (stays; mirrors moved modules only in imports) |
| test_balance_sheet_ingestion.py | Python | Tests for `screener_client.ingest_cash_flow()`/`ingest_ratios()` (Balance Sheet Analysis Engine, Milestone 1). | ″ | infrastructure.database, infrastructure.database.models | pytest module | backend/tests/ (stays; mirrors moved modules only in imports) |
| test_bank_efficiency_score.py | Python | Tests for `_bank_efficiency_score()`/`_nbfc_efficiency_score()` — 2026-09-27 fix: these used to be an unconditional `return 50.0` regardless of data availability. | ″ | calculations.scoring | pytest module | backend/tests/ (stays; mirrors moved modules only in imports) |
| test_bank_roe_engine.py | Python | Tests for `app/calculations/bank_roe_engine.py` — the port of the mentor's IDFC FIRST ROE simulator. | ″ | calculations, sectors.banking, sectors.nbfc | pytest module | backend/tests/ (stays; mirrors moved modules only in imports) |
| test_banking_nse.py | Python | banking_ingestion on NSE (2026-12-05): results data file (XBRL) first, results-PDF OCR for the rest. | ″ | bie.nse_filings, infrastructure.database, ingestion | pytest module | backend/tests/ (stays; mirrors moved modules only in imports) |
| test_batch2_extraction.py | Python | Batch 1e-2: annual-report areas and quarterly sector KPIs routed through extract_json, with schemas built from each area's own prompt. | ″ | infrastructure.database, ingestion, llm, llm.schemas.prompt_fields | pytest module | backend/tests/ (stays; mirrors moved modules only in imports) |
| test_batch3_routing.py | Python | Batch 1e-3 call sites: Claude with a schema when config.llm_primary == "claude", the previous calls otherwise. | ″ | bie, interpretation, llm, llm.schemas.batch3, technical.agents | pytest module | backend/tests/ (stays; mirrors moved modules only in imports) |
| test_batch4_routing.py | Python | Batch 1e-4 (Opus): deep-report narrative, framework explanation, technical chat reply. | ″ | bie, framework, llm, llm.schemas.batch3, technical.agents | pytest module | backend/tests/ (stays; mirrors moved modules only in imports) |
| test_bench_env.py | Python | The bench environment (scripts/bench_env.sh) must never resolve to production: not the production database, not a production Redis prefix, and no document writes. | ″ | bench, config, infrastructure.storage | pytest module | backend/tests/ (stays; mirrors moved modules only in imports) |
| test_benchmark_script.py | Python | scripts/benchmark_full_analysis.py: the parts that need no database (Phase 7). | ″ | — | pytest module | backend/tests/ (stays; mirrors moved modules only in imports) |
| test_bie.py | Python | Business Intelligence Engine, phase 1: the evidence gate, the data-file reader's period handling, and the annual-report locators. | ″ | bie, bie.acquisitions, bie.derive, bie.evidence, bie.facts, bie.kpis +7 | pytest module | backend/tests/ (stays; mirrors moved modules only in imports) |
| test_bie_quote_date_and_watch.py | Python | Phase 7: (1) the NSE price is dated by NSE's own quote time, not the day it was fetched (TANLA's quote fetched on Saturday 5 Dec 2026 carries lastUpdateTime "04-Dec-2026 16:00:00"); (2) the watch list words each disclosed event by its kind … | ″ | bie | pytest module | backend/tests/ (stays; mirrors moved modules only in imports) |
| test_bollinger_classify.py | Python | Bollinger screener, phase 2: signal classes (brief §5) and the false-signal rules (§12). | ″ | bollinger.classify, bollinger.scan | pytest module | backend/tests/ (stays; mirrors moved modules only in imports) |
| test_bollinger_confluence.py | Python | Bollinger screener, phase 4: confluence score and entry readiness (brief §7, §8, §12). | ″ | bollinger.confluence | pytest module | backend/tests/ (stays; mirrors moved modules only in imports) |
| test_bollinger_engine.py | Python | Bollinger screener, phase 1: calculation engine, NSE session alignment, completed vs in-progress candles, and the NSE minute recorder (brief: Important md files/Bollinger band.md §3, §2, §14). | ″ | bollinger.candles, bollinger.engine, bollinger.recorder, bollinger.sessions | pytest module | backend/tests/ (stays; mirrors moved modules only in imports) |
| test_bollinger_phase6.py | Python | Bollinger screener, phase 6: incremental scans, split adjustment of intraday candles, lean reads. | ″ | bollinger, bollinger.candles, bollinger.engine, bollinger.sessions | pytest module | backend/tests/ (stays; mirrors moved modules only in imports) |
| test_bollinger_refine.py | Python | Bollinger screener, phase 5: entry refinement (brief §10C, §10D). | ″ | bollinger.candles, bollinger.refine | pytest module | backend/tests/ (stays; mirrors moved modules only in imports) |
| test_brand_extraction_claude.py | Python | brand_extraction on the Claude path (step 1b) and the unchanged rollback path, with fake model calls. | ″ | interpretation, llm, llm.schemas.brands | pytest module | backend/tests/ (stays; mirrors moved modules only in imports) |
| test_bsi_archetype_red_flags_trends.py | Python | Tests for `balance_sheet_intelligence.archetype`/`red_flags`/ `historical_trends` (Balance Sheet Analysis Engine, Milestone 4). | ″ | calculations.balance_sheet_intelligence | pytest module | backend/tests/ (stays; mirrors moved modules only in imports) |
| test_bsi_context_builder.py | Python | Context-builder dispatch tests for the 5 new `bs_*` narrative sections (Balance Sheet Analysis Engine, Milestone 6) — pure dict slicing, no DB/LLM involved, matching `context_builder.py`'s own architectural contract (mirrors `test_pl_intell… | ″ | interpretation.context_builder | pytest module | backend/tests/ (stays; mirrors moved modules only in imports) |
| test_bsi_coverage_sector_routing.py | Python | Tests for `balance_sheet_intelligence.coverage`/`sector_routing` (Balance Sheet Analysis Engine, Milestone 5) — the mandatory coverage audit is the highest-value test in this whole plan: it locks down that every structurally-absent spec ite… | ″ | calculations.balance_sheet_intelligence, calculations.balance_sheet_intelligence.canonical_fields | pytest module | backend/tests/ (stays; mirrors moved modules only in imports) |
| test_bsi_integrity_common_size_house.py | Python | Tests for `balance_sheet_intelligence.integrity`/`common_size`/ `sources_applications`/`snapshot` (Balance Sheet Analysis Engine, Milestone 2). | ″ | calculations.balance_sheet_intelligence, infrastructure.database, infrastructure.database.models | pytest module | backend/tests/ (stays; mirrors moved modules only in imports) |
| test_bsi_leverage_roce_working_capital.py | Python | Tests for `balance_sheet_intelligence.leverage`/`roce`/`working_capital` and `snapshot`'s cross-source fiscal-year bridge (Balance Sheet Analysis Engine, Milestone 3). | ″ | calculations.balance_sheet_intelligence | pytest module | backend/tests/ (stays; mirrors moved modules only in imports) |
| test_bsi_orchestrator.py | Python | End-to-end tests for `balance_sheet_intelligence.compute_balance_sheet_intelligence()` (the package's orchestrator). | ″ | calculations.balance_sheet_intelligence, infrastructure.database, infrastructure.database.models | pytest module | backend/tests/ (stays; mirrors moved modules only in imports) |
| test_bsi_persistence_api.py | Python | Tests for `balance_sheet_intelligence.persistence` and the `/api/balance-sheet-intelligence/*` route (Balance Sheet Analysis Engine, Milestone 7) — mirrors `test_pl_intelligence_persistence.py`/ `test_pl_intelligence_api.py`. | ″ | calculations.balance_sheet_intelligence.persistence, infrastructure.database.models, main | pytest module | backend/tests/ (stays; mirrors moved modules only in imports) |
| test_canslim.py | Python | CANSLIM letters (app/canslim/score.py). | ″ | canslim | pytest module | backend/tests/ (stays; mirrors moved modules only in imports) |
| test_capital_goods_orders.py | Python | Capital Goods order-book KPIs: storage/derivation in the quarterly engine and the bridge into sector scoring. | ″ | calculations.quarterly_sector_kpis, infrastructure.database, infrastructure.database.models, ingestion, sectors.classification_map, sectors.ledger_bridge | pytest module | backend/tests/ (stays; mirrors moved modules only in imports) |
| test_cash_flow_schedules_ingestion.py | Python | Tests for `screener_client.ingest_cash_flow_schedules()` (Cash Flow Analysis Engine, Milestone 1). | ″ | infrastructure.database.models, ingestion.screener_client | pytest module | backend/tests/ (stays; mirrors moved modules only in imports) |
| test_cement_operating_metrics.py | Python | Tests for the Cement-sector `cement_operating_metrics` annual-report area and its derived ratios (`volume_growth_yoy`, `realisation_per_tonne`, `ebitda_per_tonne`, `cost_per_tonne`). | ″ | infrastructure.database, ingestion | pytest module | backend/tests/ (stays; mirrors moved modules only in imports) |
| test_cfi_coverage_orchestrator.py | Python | Tests for `cash_flow_intelligence.coverage` and the package orchestrator `compute_cash_flow_intelligence()` (Cash Flow Analysis Engine, Milestone 5). | ″ | calculations.cash_flow_intelligence, infrastructure.database, infrastructure.database.models | pytest module | backend/tests/ (stays; mirrors moved modules only in imports) |
| test_cfi_investing_financing_fcf_conversion.py | Python | Tests for `cash_flow_intelligence.investing`/`financing`/`fcf`/ `conversion` (Cash Flow Analysis Engine, Milestone 3). | ″ | calculations.cash_flow_intelligence | pytest module | backend/tests/ (stays; mirrors moved modules only in imports) |
| test_cfi_reconciliation_wc_impact.py | Python | Tests for `cash_flow_intelligence.reconciliation`/`working_capital_impact`/ `snapshot` (Cash Flow Analysis Engine, Milestone 2). | ″ | calculations.cash_flow_intelligence, infrastructure.database.models | pytest module | backend/tests/ (stays; mirrors moved modules only in imports) |
| test_cfi_volatility_forensic_archetype_flags.py | Python | Tests for `cash_flow_intelligence.volatility`/`forensic_patterns`/ `archetype`/`red_flags` (Cash Flow Analysis Engine, Milestone 4). | ″ | calculations.cash_flow_intelligence | pytest module | backend/tests/ (stays; mirrors moved modules only in imports) |
| test_company_kpis.py | Python | Company KPI reader (app/company_kpis/). | ″ | company_kpis, company_kpis.pages, quick_analysis.runner, results, routes.company_kpis | pytest module | backend/tests/ (stays; mirrors moved modules only in imports) |
| test_company_kpis_claude.py | Python | app/company_kpis/extract.py on Claude (plan 1g). | ″ | company_kpis, llm, llm.schemas.company_kpis | pytest module | backend/tests/ (stays; mirrors moved modules only in imports) |
| test_company_scores.py | Python | fa_company_scores: upsert semantics + the combined-filter API. | ″ | infrastructure.database.models, main, services.company_scores | pytest module | backend/tests/ (stays; mirrors moved modules only in imports) |
| test_concall_guidance_dedupe.py | Python | Tests for `concall_report_data._dedupe_guidance()` — pure function, no DB needed (operates on already-fetched ManagementGuidance rows). | ″ | infrastructure.database.models, interpretation.concall_report_data | pytest module | backend/tests/ (stays; mirrors moved modules only in imports) |
| test_convergence.py | Python | Investment convergence (app/convergence/): reward/risk, the combined score and the gates. | ″ | convergence, routes.framework, stages | pytest module | backend/tests/ (stays; mirrors moved modules only in imports) |
| test_daily.py | Python | Daily Market Intelligence (app/daily/): NSE's bhavcopy file, and the session table's formulas. | ″ | daily, infrastructure.database.models | pytest module | backend/tests/ (stays; mirrors moved modules only in imports) |
| test_day_curve.py | Python | The holdings through the day (app/portfolio/intraday_curve.py). | ″ | auth, infrastructure.database.models, portfolio | pytest module | backend/tests/ (stays; mirrors moved modules only in imports) |
| test_earnings_call_fmcg.py | Python | FMCG extraction job in `earnings_call_client._EXTRACTION_JOBS` — fills the FMCG NA fields that quarterly decks usually can't (Britannia/Nestle: no numeric volume growth in the deck, but management states it on the call). | ″ | infrastructure.database, ingestion, sectors.fmcg | pytest module | backend/tests/ (stays; mirrors moved modules only in imports) |
| test_engine_calculate_cagr.py | Python | Regression tests for `app/calculations/engine.py::calculate_cagr` — a real bug found live-testing Tata Technologies' cash-flow historical trends: a series with a positive start but a NEGATIVE end value (legitimate for cash-flow figures, whi… | ″ | calculations.engine | pytest module | backend/tests/ (stays; mirrors moved modules only in imports) |
| test_engine_flip_trend.py | Python | Regression tests for `app/calculations/engine.py::flip_trend` — a real bug found live: Debt/Equity is a "lower is better" metric (falling leverage is good), but `debt_trend` was built by feeding its raw value series straight into `trend_dir… | ″ | calculations.engine | pytest module | backend/tests/ (stays; mirrors moved modules only in imports) |
| test_export_template_freshness.py | Python | The PDF and HTML exports must come from the current frontend bundle. | ″ | reporting.editorial_pdf_service, reporting.html_export_service | pytest module | backend/tests/ (stays; mirrors moved modules only in imports) |
| test_extract_json_batch1.py | Python | extract_json() and the batch 1e-1 call sites (earnings-call KPIs, bank-filing OCR), with fake model calls. | ″ | ingestion, llm, llm.schemas.bank_filing, llm.schemas.earnings_call | pytest module | backend/tests/ (stays; mirrors moved modules only in imports) |
| test_framework.py | Python | Stock Quality framework — Fundamental Score, its inputs, and the Trend label. | ″ | calculations.scoring, framework, framework.fundamental, framework.quality, framework.screener_series, framework.trend +7 | pytest module | backend/tests/ (stays; mirrors moved modules only in imports) |
| test_glance.py | Python | One stock across every page (app/glance.py): display only, and one missing page never hides the others. | ″ | app, auth, infrastructure.database.models | pytest module | backend/tests/ (stays; mirrors moved modules only in imports) |
| test_global_and_watch.py | Python | US shares and crypto (app/portfolio/global_assets.py), the market watch (app/macro/watch.py) and the assistant's portfolio insights tool. | ″ | assistant, auth, infrastructure.database.models, macro, portfolio | pytest module | backend/tests/ (stays; mirrors moved modules only in imports) |
| test_governance_scoring.py | Python | Tests for `app/calculations/governance_scoring.py` — the promoter- pledge / promoter-holding-decline penalty (2026-09-28, explicit user request: promoter holding data was ingested and displayed but never touched a score). | ″ | calculations.governance_scoring, infrastructure.database.models | pytest module | backend/tests/ (stays; mirrors moved modules only in imports) |
| test_grounding.py | Python | app/validation/grounding.py, on snippets taken from the batch-2 pilot documents. | ″ | validation.grounding | pytest module | backend/tests/ (stays; mirrors moved modules only in imports) |
| test_guidance_extraction_validator.py | Python | Tests for `guidance_extraction._validate_item()` — pure-function structural/numeric-grounding checks (no DB/LLM), plus the question-mark guard added 2026-09-22. | ″ | interpretation.guidance_extraction | pytest module | backend/tests/ (stays; mirrors moved modules only in imports) |
| test_history_charts_roce.py | Python | Tests for `history_charts._screener_ratio_series()` — exposes the multi-year `bs_ratio_roce_percent` series `ingest_ratios()` now stores (2026-09-22 fix, see screener_client.py's docstring) to the "Revenue & ROCE" history charts. | ″ | infrastructure.database.models, routes.history_charts | pytest module | backend/tests/ (stays; mirrors moved modules only in imports) |
| test_indmoney.py | Python | INDmoney through its MCP server (app/portfolio/indmoney.py). | ″ | auth, infrastructure.database.models, portfolio | pytest module | backend/tests/ (stays; mirrors moved modules only in imports) |
| test_ipo_date_filter.py | Python | `ipo_only` / `ipo_since` filters on /api/quick-scores and /api/company-scores — "recent IPOs only" plus a user-chosen listing-date cutoff (2026-09-28 follow-up: a fixed toggle wasn't enough, the user wanted to pick the date). | ″ | infrastructure.database.models, main | pytest module | backend/tests/ (stays; mirrors moved modules only in imports) |
| test_it_quarterly.py | Python | IT services quarterly KPIs: storage, derived revenue/employee, bridge into scoring. | ″ | calculations.quarterly_sector_kpis, ingestion, sectors.ledger_bridge | pytest module | backend/tests/ (stays; mirrors moved modules only in imports) |
| test_kite_daily.py | Python | Keeping Kite trades every day (app/portfolio/connections.py): the trading day a Kite read belongs to, the days with no trades stored, and when the page asks for a login. | ″ | auth, infrastructure.database.models, portfolio | pytest module | backend/tests/ (stays; mirrors moved modules only in imports) |
| test_live_prices.py | Python | Tests app/prices/live.py: NSE session line, ex-date stocks skipped, day range kept, live candle not stored. | ″ | prices, prices.live | pytest module | backend/tests/ (stays; mirrors moved modules only in imports) |
| test_llm_claude_client.py | Python | app/llm/client.py::ask with fake Anthropic and Groq clients and a fake clock: every row of the failure policy, deadlines, streaming discard, tier -> model, schema validation, thread-local flags, cost maths. | ″ | llm | pytest module | backend/tests/ (stays; mirrors moved modules only in imports) |
| test_macro.py | Python | Phases C and D: macro sources and FPI flows (app/macro/). | ″ | framework, ingestion, ingestion.estimate_revisions_client, ingestion.news_feeds, macro, risk.names | pytest module | backend/tests/ (stays; mirrors moved modules only in imports) |
| test_market.py | Python | Market structure (app/market/) on made-up prices. | ″ | market | pytest module | backend/tests/ (stays; mirrors moved modules only in imports) |
| test_metals_operating_metrics.py | Python | Tests for the Metals & Mining-sector `metals_operating_metrics` annual-report area and its derived ratios. | ″ | infrastructure.database, ingestion | pytest module | backend/tests/ (stays; mirrors moved modules only in imports) |
| test_metric_store_dedupe.py | Python | metric_store.insert_metric_value refreshes an identical row instead of copying it (2026-12-05). | ″ | infrastructure.database, infrastructure.database.models | pytest module | backend/tests/ (stays; mirrors moved modules only in imports) |
| test_metric_store_statement_type_default.py | Python | Tests for metric_store's 2026-09-23 fix: `get_authoritative_value()`/ `get_latest_period_value()` now default to a CONSOLIDATED-preferred, STANDALONE-fallback resolution when the caller omits `statement_type`, instead of silently always meaning STANDALONE. | ″ | infrastructure.database, infrastructure.database.models | pytest module | backend/tests/ (stays; mirrors moved modules only in imports) |
| test_mtf_rsi_macd.py | Python | Multi-timeframe RSI and MACD screeners (app/mtf), phase 1: readings, classes, score and readiness. | ″ | bollinger.candles, mtf | pytest module | backend/tests/ (stays; mirrors moved modules only in imports) |
| test_nightly_chain.py | Python | Phase 8: the cross-process price-jobs lock and the nightly/weekly chains on the task runner. | ″ | jobs, prices | pytest module | backend/tests/ (stays; mirrors moved modules only in imports) |
| test_nse_equity_list_client.py | Python | Tests for `app/ingestion/nse_equity_list_client.py` — syncing `stocks` against NSE's full EQUITY_L.csv (the ~950-company gap confirmed live, 2026-09-28: the existing universe was built from a market-cap>1000cr Screener screen and never had … | ″ | infrastructure.database.models, ingestion | pytest module | backend/tests/ (stays; mirrors moved modules only in imports) |
| test_nse_first.py | Python | NSE as the source of truth (15 Nov 2026): prices adjusted from NSE's listed corporate actions (demergers from the special-session open, missing splits inferred), market figures from NSE's quote, plus the Editorial report fixes found compari… | ″ | calculations.balance_sheet_intelligence, llm.ai_schema, prices, reporting.report_check, reporting.research_context | pytest module | backend/tests/ (stays; mirrors moved modules only in imports) |
| test_nse_ipo_client.py | Python | Tests for `app/ingestion/nse_ipo_client.py` — NSE public-past-issues/ all-upcoming-issues parsing, and the within-fetch duplicate-key dedup that `ingest_ipo_issues` needs (NSE's own past-issues endpoint repeats several rows verbatim, e.g. e… | ″ | infrastructure.database.models, ingestion | pytest module | backend/tests/ (stays; mirrors moved modules only in imports) |
| test_opportunities.py | Python | Daily Technical Opportunity Dashboard (app/opportunities): touch freshness, each category's qualification, settings. | ″ | bollinger.candles, bollinger.engine, opportunities, opportunities.rules | pytest module | backend/tests/ (stays; mirrors moved modules only in imports) |
| test_opportunity_screens.py | Python | The opportunity dashboard's added screens: the daily structure engine, the new categories and the Top list. | ″ | opportunities, opportunities.rules | pytest module | backend/tests/ (stays; mirrors moved modules only in imports) |
| test_orchestration.py | Python | app/orchestration/ and app/pipeline/full_analysis_tasks.py (plan Phase 4). | ″ | llm, orchestration, orchestration.deadline, orchestration.tasks, pipeline | pytest module | backend/tests/ (stays; mirrors moved modules only in imports) |
| test_orchestrator_consolidated_gap_retry.py | Python | Tests for `orchestrator._has_consolidated_rows()` — the gate that decides whether a dual STANDALONE/CONSOLIDATED ingestion call gets the long cache TTL or the short `_CONSOLIDATED_GAP_RETRY_TTL` retry window. 2026-09-22: this gating was ext… | ″ | pipeline.orchestrator | pytest module | backend/tests/ (stays; mirrors moved modules only in imports) |
| test_other_income_flag.py | Python | Tests for `app/quick_analysis/other_income_flag.py` — the other-income dependency signal (2026-09-28, explicit user request, surfaced by I S T Limited: Other Income was 78-88% of PBT across its last 3 quarters, and Yahoo's own quarterly dat… | ″ | infrastructure.database, infrastructure.database.models, quick_analysis | pytest module | backend/tests/ (stays; mirrors moved modules only in imports) |
| test_paper_operating_metrics.py | Python | Tests for the Forest Materials (Paper)-sector `paper_operating_metrics` annual-report area and its derived ratios. | ″ | infrastructure.database, ingestion | pytest module | backend/tests/ (stays; mirrors moved modules only in imports) |
| test_peer_pe_benchmark.py | Python | Peer P/E benchmark: aggregate (total market cap ÷ total earnings) is the headline, median second (user's choice, 6 Dec 2026). | ″ | pipeline.orchestrator | pytest module | backend/tests/ (stays; mirrors moved modules only in imports) |
| test_peer_selection.py | Python | Tests for `peer_selection.select_peer_candidates()`'s basic_industry-first tiering (2026-09-21) — real bug found live on Action Construction Equipment (ACE): NSE's `industry` field ("Agricultural, Commercial & Construction Vehicles") lumps … | ″ | infrastructure.database.models, pipeline.peer_selection | pytest module | backend/tests/ (stays; mirrors moved modules only in imports) |
| test_pl_intelligence_api.py | Python | Route smoke tests for `/api/pl-intelligence/*` (P&L Analysis Engine plan, Milestone 5) — the first route-level test in this codebase (no existing route had a `TestClient`-based test to mirror). | ″ | main | pytest module | backend/tests/ (stays; mirrors moved modules only in imports) |
| test_pl_intelligence_cascade.py | Python | Formula + edge-case tests for `pl_intelligence/cascade.py` and `cost_structure.py` (P&L Analysis Engine plan, Milestone 1). | ″ | calculations.pl_intelligence.cascade, calculations.pl_intelligence.cost_structure, infrastructure.database.models | pytest module | backend/tests/ (stays; mirrors moved modules only in imports) |
| test_pl_intelligence_context_builder.py | Python | Context-builder dispatch tests for the 5 new `pl_*` narrative sections (P&L Analysis Engine plan, Milestone 4c) — pure dict slicing, no DB/LLM involved, matching `context_builder.py`'s own architectural contract. | ″ | interpretation.context_builder | pytest module | backend/tests/ (stays; mirrors moved modules only in imports) |
| test_pl_intelligence_doubling.py | Python | Doubling-velocity tests (P&L Analysis Engine plan, Milestone 2) — Stage 31's edge-case list: already >2x, never doubles, declining, invalid/negative CAGR. | ″ | calculations.pl_intelligence.doubling_velocity | pytest module | backend/tests/ (stays; mirrors moved modules only in imports) |
| test_pl_intelligence_earnings_quality.py | Python | EQI + diagnostics formula tests (P&L Analysis Engine plan, Milestone 3). | ″ | calculations.pl_intelligence.diagnostics, calculations.pl_intelligence.earnings_quality | pytest module | backend/tests/ (stays; mirrors moved modules only in imports) |
| test_pl_intelligence_orchestrator.py | Python | Regression test for `compute_pl_intelligence()`'s statement-type fallback — a real bug found live-testing Tata Technologies (and confirmed to affect several other companies too, per `test_pnl_engine_existing.py`'s own fixture-choice docstri… | ″ | calculations.pl_intelligence, infrastructure.database, infrastructure.database.models | pytest module | backend/tests/ (stays; mirrors moved modules only in imports) |
| test_pl_intelligence_peers.py | Python | Peer-engine tests (P&L Analysis Engine plan, Milestone 2) — Stage 31's peer-test list: 1-company/2-company/missing-peer groups, percentile correctness. | ″ | calculations.pl_intelligence.peer_engine, infrastructure.database, infrastructure.database.models | pytest module | backend/tests/ (stays; mirrors moved modules only in imports) |
| test_pl_intelligence_persistence.py | Python | Persistence idempotency tests (P&L Analysis Engine plan, Milestone 5). | ″ | calculations.pl_intelligence.persistence, infrastructure.database.models | pytest module | backend/tests/ (stays; mirrors moved modules only in imports) |
| test_pl_intelligence_rules.py | Python | Rule-engine tests (P&L Analysis Engine plan, Milestone 3) — each of the 8 rules independently true/false-tested with synthetic facts. | ″ | calculations.pl_intelligence.rules | pytest module | backend/tests/ (stays; mirrors moved modules only in imports) |
| test_pl_intelligence_scoring.py | Python | M1-M5 scoring tests (P&L Analysis Engine plan, Milestone 3) — boundary values, weighted-sum arithmetic, `components`/`algorithm_version` always present. | ″ | calculations.pl_intelligence.scoring | pytest module | backend/tests/ (stays; mirrors moved modules only in imports) |
| test_pl_intelligence_standalone_consolidated.py | Python | CSR + subsidiary-contribution tests (P&L Analysis Engine plan, Milestone 2). | ″ | calculations.pl_intelligence.standalone_consolidated, infrastructure.database, infrastructure.database.models | pytest module | backend/tests/ (stays; mirrors moved modules only in imports) |
| test_pnl_engine_existing.py | Python | Regression tripwire for the EXISTING `pnl_engine.py`, written before any new `pl_intelligence/` code touches shared helpers it depends on (`app/calculations/engine.py::calculate_cagr`/`safe_div`/`trend_direction`, `metric_store.py`). | ″ | calculations.pnl_engine, infrastructure.database.models | pytest module | backend/tests/ (stays; mirrors moved modules only in imports) |
| test_pnl_engine_statement_type_fallback.py | Python | Regression test for `pnl_engine.py::compute_pnl_analysis()`'s STANDALONE fallback — a real gap found live on two separate companies (Tata Technologies, then Coforge): Screener's CONSOLIDATED P&L schedule ingestion occasionally doesn't compl… | ″ | calculations.pnl_engine, infrastructure.database, infrastructure.database.models | pytest module | backend/tests/ (stays; mirrors moved modules only in imports) |
| test_pnl_history_growth_widget.py | Python | Tests for `pnl_history_client.py`'s `_parse_compounded_growth_widgets()` — the "Compounded Sales/Profit Growth" `table.ranges-table` grid Screener renders directly below the main P&L table (real markup shape confirmed live on Pine Labs, 202… | ″ | ingestion.pnl_history_client | pytest module | backend/tests/ (stays; mirrors moved modules only in imports) |
| test_portfolio.py | Python | Portfolio (framework sections 12-14): importers, comparison rule, analysis. | ″ | auth, framework, infrastructure.database.models, portfolio | pytest module | backend/tests/ (stays; mirrors moved modules only in imports) |
| test_portfolio_connections.py | Python | Per-person broker connections, the tradebook, and active-time tracking. | ″ | auth, infrastructure.database.models, portfolio | pytest module | backend/tests/ (stays; mirrors moved modules only in imports) |
| test_portfolio_sources.py | Python | Phase B: AMFI NAV file and broker holdings parsers (app/portfolio/amfi.py, brokers.py). | ″ | portfolio | pytest module | backend/tests/ (stays; mirrors moved modules only in imports) |
| test_power_quarterly.py | Python | Power quarterly KPIs: storage, derived growth/margins, bridge (thermal PLF vs renewable CUF). | ″ | calculations.quarterly_sector_kpis, infrastructure.database, ingestion, ingestion.cea_client, sectors.ledger_bridge | pytest module | backend/tests/ (stays; mirrors moved modules only in imports) |
| test_prices.py | Python | Price store: parsing NSE's files, the Yahoo frame, upserts and benchmarks. | ″ | infrastructure.database.models, prices | pytest module | backend/tests/ (stays; mirrors moved modules only in imports) |
| test_quarterly_growth.py | Python | Tests for `app/calculations/quarterly_growth.py` — the recent-quarters- first growth score (2026-09-27 brief). | ″ | calculations.quarterly_growth, calculations.scoring, infrastructure.database, infrastructure.database.models | pytest module | backend/tests/ (stays; mirrors moved modules only in imports) |
| test_quarterly_intelligence.py | Python | Tests for `app/calculations/quarterly_intelligence/` — pure-function tests for growth/margin-trend/flags, no DB needed, same style as `test_pnl_history_growth_widget.py`. | ″ | calculations.pl_intelligence.margin_trends, calculations.quarterly_intelligence, calculations.quarterly_intelligence.flags, calculations.quarterly_intelligence.growth | pytest module | backend/tests/ (stays; mirrors moved modules only in imports) |
| test_quarterly_operating_metrics_ingestion.py | Python | Tests for the Quarterly Sector KPI Extraction Engine (`app/ingestion/quarterly_operating_metrics_ingestion.py`) — sourced from NSE quarterly Investor Presentation filings, a different document type than every other annual-report-sourced area in this app. | ″ | infrastructure.database, ingestion | pytest module | backend/tests/ (stays; mirrors moved modules only in imports) |
| test_quarterly_results_client.py | Python | Tests for `app/ingestion/quarterly_results_client.py` — the Quarterly Report Extraction Engine's Tier-1 Screener ingestion. | ″ | infrastructure.database, infrastructure.database.models, ingestion, ingestion.pnl_history_client | pytest module | backend/tests/ (stays; mirrors moved modules only in imports) |
| test_quarterly_sector_kpis.py | Python | Tests for `app/calculations/quarterly_sector_kpis.py` — the read-side compute function surfacing the Quarterly Sector KPI Extraction Engine's data. | ″ | calculations.quarterly_sector_kpis, infrastructure.database | pytest module | backend/tests/ (stays; mirrors moved modules only in imports) |
| test_quick_analysis.py | Python | app/quick_analysis — Yahoo-only quick scoring. | ″ | calculations.scoring, infrastructure.database.models, main, quick_analysis.approx, quick_analysis.runner, quick_analysis.scorer +1 | pytest module | backend/tests/ (stays; mirrors moved modules only in imports) |
| test_quick_analysis_quarterly_growth.py | Python | Tests for the quick-analysis (Yahoo-only) quarterly growth path — `app/data/yfinance_client.py`'s dated quarterly extraction and `app/quick_analysis/quarterly_growth.py`'s scoring on top of it. | ″ | data.yfinance_client, quick_analysis.quarterly_growth | pytest module | backend/tests/ (stays; mirrors moved modules only in imports) |
| test_quick_scores_growth_split.py | Python | fa_quick_scores.growth_annual / growth_quarterly — filtering, sorting, and the /api/company-scores 400-on-typo contract must NOT accept these QuickScore-only fields (they're not real columns on CompanyScore). | ″ | infrastructure.database.models, main | pytest module | backend/tests/ (stays; mirrors moved modules only in imports) |
| test_reconciliation.py | Python | Opening lots, the FIFO allocation ledger and the reconciliation page (app/portfolio/reconcile.py, fifo_ledger.py): IPO allotments and older holdings close sales that have no purchase in the tradebook, an unknown cost stays pending (never ze… | ″ | auth, infrastructure.database.client, infrastructure.database.models, portfolio | pytest module | backend/tests/ (stays; mirrors moved modules only in imports) |
| test_redis_lease.py | Python | app/orchestration/leases.py against the local Redis, under a throwaway key prefix (plan Phase 5). | ″ | config, orchestration, orchestration.leases | pytest module | backend/tests/ (stays; mirrors moved modules only in imports) |
| test_research_more.py | Python | The research cards added for the remaining Mindful Finance gaps (15 Nov 2026). | ″ | bie.acquisitions, reporting.governance, reporting.research_more | pytest module | backend/tests/ (stays; mirrors moved modules only in imports) |
| test_results_calendar.py | Python | Results calendar (app/results/). | ″ | results, results.estimates, results.full_analysis, routes.macro | pytest module | backend/tests/ (stays; mirrors moved modules only in imports) |
| test_risk.py | Python | Phase A: SEBI orders and credit ratings (app/risk/). | ″ | framework, framework.quality, risk, risk.names, risk.rating_text, risk.sebi_orders | pytest module | backend/tests/ (stays; mirrors moved modules only in imports) |
| test_runner_deadlines.py | Python | The parallel runner (app/orchestration/runner.py, plan Phase 5). | ″ | llm, orchestration, orchestration.deadline, orchestration.leases, orchestration.tasks, pipeline | pytest module | backend/tests/ (stays; mirrors moved modules only in imports) |
| test_score_refinement.py | Python | Tests for `app/calculations/score_refinement.py` — the explicit "fold the new intelligence engines into the overall score" deliverable. | ″ | calculations.score_refinement, calculations.scoring | pytest module | backend/tests/ (stays; mirrors moved modules only in imports) |
| test_screener_metrics_override.py | Python | Tests for `app/calculations/screener_metrics_override.py` (Screener.in as Primary Source of Truth, Milestone 2 — P&L overrides). | ″ | calculations, framework.screener_series, infrastructure.database, infrastructure.database.models | pytest module | backend/tests/ (stays; mirrors moved modules only in imports) |
| test_screener_quarterly_fallback.py | Python | Tests for `app/quick_analysis/screener_quarterly_fallback.py` — the Screener consolidated-quarterly fallback used when Yahoo's own quarterly data (`quick_analysis/quarterly_growth.py`) is empty or too thin (2026-09-28, explicit user request… | ″ | infrastructure.database, infrastructure.database.models, quick_analysis | pytest module | backend/tests/ (stays; mirrors moved modules only in imports) |
| test_screener_summary_ratios_ingestion.py | Python | Tests for `screener_client.ingest_company_summary()`'s new `sr_*` summary-ratios ingestion (Screener.in as Primary Source of Truth, Milestone 1). | ″ | infrastructure.database.models | pytest module | backend/tests/ (stays; mirrors moved modules only in imports) |
| test_sector_kpi_surfaces.py | Python | Guards that every place a sector KPI can appear stays in sync — so a new sector added to the Quarterly Sector KPI engine shows up in the dashboard, the PDF and the offline HTML export automatically, and its figures reach the sector score, i… | ″ | calculations, infrastructure.database, ingestion, reporting, reporting.equity_report_mapper, sectors +1 | pytest module | backend/tests/ (stays; mirrors moved modules only in imports) |
| test_services_sector.py | Python | Services framework routing + services quarterly KPIs. | ″ | calculations.quarterly_sector_kpis, infrastructure.database, ingestion, ingestion.nse_toll_disclosure_client, sectors.classification_map, sectors.ledger_bridge +1 | pytest module | backend/tests/ (stays; mirrors moved modules only in imports) |
| test_software_products_flags.py | Python | NSE "Software Products" companies are scored by the IT framework, but services-only red flags (the 12-16% EBIT "Below-Par" band, attrition) and the billed-headcount driver are not shown for them (user decision, 6 Dec 2026). | ″ | bie.sector, sectors.it_services | pytest module | backend/tests/ (stays; mirrors moved modules only in imports) |
| test_source_replay.py | Python | app/bench/replay.py: sources recorded once replay exactly, with no network access, and secrets in URLs never reach the cassette. | ″ | bench, bench.replay, bench.trace | pytest module | backend/tests/ (stays; mirrors moved modules only in imports) |
| test_stage_label.py | Python | Phase 6: the report's Stage Screener line says why the screener flagged the stock. | ″ | app, reporting.research_more | pytest module | backend/tests/ (stays; mirrors moved modules only in imports) |
| test_stages.py | Python | Weinstein stage classifier (app/stages/) on synthetic weekly prices. | ″ | stages, technical.indicators.plugin, technical.indicators.plugins.rsi | pytest module | backend/tests/ (stays; mirrors moved modules only in imports) |
| test_statement_type_resolution.py | Python | Tests for `statement_type_resolution.prefer_current_statement_type()` — the shared "pick whichever side is actually current" helper used by pl_intelligence, balance_sheet_intelligence and cash_flow_intelligence's auto-detect (no explicit toggle) path. | ″ | calculations.statement_type_resolution | pytest module | backend/tests/ (stays; mirrors moved modules only in imports) |
| test_tanla_report_fixes.py | Python | Fixes from the TANLA report review (2026-12-06): payable days vs the cash conversion cycle, net debt across dates, revenue per employee's unit, the deleveraging catalyst, conviction vs wording. | ″ | calculations.balance_sheet_intelligence, calculations.balance_sheet_intelligence.working_capital, llm.ai_schema, pipeline.orchestrator, sectors.it_services | pytest module | backend/tests/ (stays; mirrors moved modules only in imports) |
| test_telecom_quarterly.py | Python | Telecom quarterly KPIs: storage, derived metrics, results-filing layer, bridge. | ″ | calculations.quarterly_sector_kpis, infrastructure.database, ingestion, ingestion.annual_report_locator, ingestion.trai_client, sectors.classification_map +1 | pytest module | backend/tests/ (stays; mirrors moved modules only in imports) |
| test_theme_tokens.py | Python | Both themes read the same colour tokens from frontend/src/index.css. | ″ | — | pytest module | backend/tests/ (stays; mirrors moved modules only in imports) |
| test_trace_recorder.py | Python | app/bench/trace.py: what a run did, recorded in order, comparable between runs. | ″ | bench.trace, config, infrastructure.redis, infrastructure.storage, llm.client, pipeline | pytest module | backend/tests/ (stays; mirrors moved modules only in imports) |
| test_trade_engine.py | Python | Trade analytics arithmetic (app/portfolio/trade_engine.py), the broker trade-history parsers, and the rule that a broker's own record of a trade wins over a file's or the sheet's. | ″ | infrastructure.database.models, portfolio | pytest module | backend/tests/ (stays; mirrors moved modules only in imports) |
| test_trade_import.py | Python | Kite tradebook import (app/portfolio/trade_import.py): idempotent, atomic, conflicts flagged, rows validated, the per-stock reconciliation report. | ″ | auth, infrastructure.database.client, infrastructure.database.models, portfolio | pytest module | backend/tests/ (stays; mirrors moved modules only in imports) |
| test_tradebook_scenarios.py | Python | The twelve scenarios of the tradebook import and reconciliation spec, each checking the FIFO ledger, realised P&L, what is held and XIRR together. | ″ | infrastructure.database.models, portfolio | pytest module | backend/tests/ (stays; mirrors moved modules only in imports) |
| test_trendlines.py | Python | Trendline Pressure engine (app/trendlines/) on made-up prices. | ″ | trendlines | pytest module | backend/tests/ (stays; mirrors moved modules only in imports) |
| test_utilities_sector.py | Python | Utilities -> Utilities (water / waste / other) framework, routing and quarterly KPIs. | ″ | calculations.quarterly_sector_kpis, ingestion, ingestion.ppac_client, sectors.classification_map, sectors.ledger_bridge, sectors.registry | pytest module | backend/tests/ (stays; mirrors moved modules only in imports) |
| test_validation.py | Python | app/validation/ (plan Phase 2): every band boundary on synthetic figures, the price checks, the gate's mapping of the older checks, and Screener's real Maruti FY2026 lines read from the database (read-only). | ″ | config, infrastructure.database.client, validation, validation.checks, validation.result | pytest module | backend/tests/ (stays; mirrors moved modules only in imports) |
| test_validation_advisor.py | Python | app/validation/advisor.py (plan Phase 6). | ″ | llm, validation, validation.result | pytest module | backend/tests/ (stays; mirrors moved modules only in imports) |
| test_voice.py | Python | The assistant's microphone (app/routes/voice.py). | ″ | config, main, routes | pytest module | backend/tests/ (stays; mirrors moved modules only in imports) |
| test_yfinance_extended_isolation.py | Python | yfinance_extended: Yahoo repeating an insider transaction (INFY, 2026-12-05) must not fail the step, and a failing step must not take the other steps down with it. | ″ | infrastructure.database.models, ingestion | pytest module | backend/tests/ (stays; mirrors moved modules only in imports) |

#### `backend/tests/gold/`

| File | Type | Responsibility | Use case | Key internal deps | Entry point | Suggested category |
|---|---|---|---|---|---|---|
| README.md | Markdown | Gold-set fixture of verified values (README.md) used by gates and tests. | ″ | — | — | backend/tests/ (stays; mirrors moved modules only in imports) |

#### `backend/tests/gold/company_kpis/`

| File | Type | Responsibility | Use case | Key internal deps | Entry point | Suggested category |
|---|---|---|---|---|---|---|
| HINDUNILVR.yaml | YAML | Gold-set fixture of verified values (company_kpis) used by gates and tests. | ″ | — | — | backend/tests/ (stays; mirrors moved modules only in imports) |
| INFY.yaml | YAML | Gold-set fixture of verified values (company_kpis) used by gates and tests. | ″ | — | — | backend/tests/ (stays; mirrors moved modules only in imports) |
| MARUTI.yaml | YAML | Gold-set fixture of verified values (company_kpis) used by gates and tests. | ″ | — | — | backend/tests/ (stays; mirrors moved modules only in imports) |

#### `backend/tests/gold/extracted_fields/`

| File | Type | Responsibility | Use case | Key internal deps | Entry point | Suggested category |
|---|---|---|---|---|---|---|
| HDFCBANK.yaml | YAML | Gold-set fixture of verified values (extracted_fields) used by gates and tests. | ″ | — | — | backend/tests/ (stays; mirrors moved modules only in imports) |
| HINDUNILVR.yaml | YAML | Gold-set fixture of verified values (extracted_fields) used by gates and tests. | ″ | — | — | backend/tests/ (stays; mirrors moved modules only in imports) |
| INFY.yaml | YAML | Gold-set fixture of verified values (extracted_fields) used by gates and tests. | ″ | — | — | backend/tests/ (stays; mirrors moved modules only in imports) |
| MARUTI.yaml | YAML | Gold-set fixture of verified values (extracted_fields) used by gates and tests. | ″ | — | — | backend/tests/ (stays; mirrors moved modules only in imports) |
| PTCIL.yaml | YAML | Gold-set fixture of verified values (extracted_fields) used by gates and tests. | ″ | — | — | backend/tests/ (stays; mirrors moved modules only in imports) |

#### `backend/tests/gold/financials/`

| File | Type | Responsibility | Use case | Key internal deps | Entry point | Suggested category |
|---|---|---|---|---|---|---|
| HDFCBANK.yaml | YAML | Gold-set fixture of verified values (financials) used by gates and tests. | ″ | — | — | backend/tests/ (stays; mirrors moved modules only in imports) |
| HINDUNILVR.yaml | YAML | Gold-set fixture of verified values (financials) used by gates and tests. | ″ | — | — | backend/tests/ (stays; mirrors moved modules only in imports) |
| INFY.yaml | YAML | Gold-set fixture of verified values (financials) used by gates and tests. | ″ | — | — | backend/tests/ (stays; mirrors moved modules only in imports) |
| MARUTI.yaml | YAML | Gold-set fixture of verified values (financials) used by gates and tests. | ″ | — | — | backend/tests/ (stays; mirrors moved modules only in imports) |
| PTCIL.yaml | YAML | Gold-set fixture of verified values (financials) used by gates and tests. | ″ | — | — | backend/tests/ (stays; mirrors moved modules only in imports) |

#### `backend/tests/technical/`

| File | Type | Responsibility | Use case | Key internal deps | Entry point | Suggested category |
|---|---|---|---|---|---|---|
| __init__.py | Python | Package marker (empty). | ″ | — | Supporting module | backend/tests/ (stays; mirrors moved modules only in imports) |
| test_stored_bars.py | Python | All Stocks scans read the price store instead of Yahoo (app/technical/data/stored_bars.py). | ″ | technical.data, technical.data.market_data, technical.shared.errors | pytest module | backend/tests/ (stays; mirrors moved modules only in imports) |
| test_tv_screener_service.py | Python | Tests the TradingView screener service: catalogs, field validation, condition building, scan rejections. | ″ | technical.services, technical.shared.errors | pytest module | backend/tests/ (stays; mirrors moved modules only in imports) |
| test_volume_strength.py | Python | Tests for VolumeStrengthPlugin. Volume Ratio = (today_volume / avg_of_prev_30_bars) * 100 Classifications: BELOW_AVERAGE < 100% → score 0 ABOVE_AVERAGE 100-149% → score 2 STRONG 150-199% → score 3 EXCEPTIONAL >= 200% → score 5 | ″ | technical.indicators.plugin, technical.indicators.plugins.volume_strength | pytest module | backend/tests/ (stays; mirrors moved modules only in imports) |

#### `backend/tests/technical/tradingview_screener/`

| File | Type | Responsibility | Use case | Key internal deps | Entry point | Suggested category |
|---|---|---|---|---|---|---|
| __init__.py | Python | Package marker (empty). | ″ | — | Supporting module | backend/tests/ (stays; mirrors moved modules only in imports) |
| test_query.py | Python | Tests of the vendored TradingView `Query` builder (some call the live TradingView API). | ″ | technical.tradingview_screener.column, technical.tradingview_screener.query | pytest module | backend/tests/ (stays; mirrors moved modules only in imports) |
| test_query_copy.py | Python | Query-copy regressions: no scanner requests are made. | ″ | technical.tradingview_screener.query, technical.tradingview_screener.screeners | pytest module | backend/tests/ (stays; mirrors moved modules only in imports) |
| test_readme.py | Python | Runs the vendored library's README examples (helper; tests prefixed `_` are not collected). | ″ | technical.tradingview_screener | pytest module | backend/tests/ (stays; mirrors moved modules only in imports) |
| test_screeners.py | Python | Tests the vendored screener factories; `test_bond_returns_data` calls TradingView live and fails today. | ″ | technical.tradingview_screener.column, technical.tradingview_screener.query, technical.tradingview_screener.screeners | pytest module | backend/tests/ (stays; mirrors moved modules only in imports) |

#### `backend/scripts/`

| File | Type | Responsibility | Use case | Key internal deps | Entry point | Suggested category |
|---|---|---|---|---|---|---|
| backfill_banking_nim_cost_to_income.py | Python | One-off backfill: NIM + Cost-to-Income Ratio for every Bank/NBFC/Housing Finance/Microfinance/Gold Loans stock, via the new Investor-Presentation- cascade extraction (quarterly_operating_metrics_ingestion.py's "banking" prompt, 2026-09-27) … | ″ | infrastructure.database.client, infrastructure.database.models, ingestion.quarterly_operating_metrics_ingestion, sectors.registry | CLI: `python -m scripts.backfill_banking_nim_cost_to_income` | backend/scripts/ (stays) |
| backfill_business_profiles.py | Python | Resumable, paced backfill of Yahoo business profiles for every active stock. | ″ | infrastructure.database.client, infrastructure.database.models, pipeline.business_profile | CLI: `python -m scripts.backfill_business_profiles` | backend/scripts/ (stays) |
| backfill_company_scores.py | Python | One-off/idempotent backfill of `fa_company_scores` from every company's latest COMPLETED analysis (the pipeline maintains the table itself from now on). | ″ | infrastructure.database.client, infrastructure.database.models, services.company_scores | CLI: `python -m scripts.backfill_company_scores` | backend/scripts/ (stays) |
| backfill_framework_scores.py | Python | Framework scores (FULL basis) for companies whose full analysis finished before the framework existed — computed from each stock's latest completed analysis as stored, without re-running it. cd backend && .venv/bin/python -m scripts.backfil… | ″ | framework, infrastructure.database.client, infrastructure.database.models, sectors.registry | CLI: `python -m scripts.backfill_framework_scores` | backend/scripts/ (stays) |
| backfill_roce_and_direction.py | Python | Brings stored full analyses in line with two 2026-10-06 changes, without re-running them: 1. ROCE everywhere is Screener's own published figure (app/calculations/screener_roce.py) — the stored metrics' ROCE value, series, trend and averages… | ″ | calculations, calculations.scoring, infrastructure.database.client, infrastructure.database.models, sectors.registry, services.company_scores | CLI: `python -m scripts.backfill_roce_and_direction` | backend/scripts/ (stays) |
| baseline_capture.py | Python | Phase 0 baseline: run today's full analysis on a few stocks in the bench environment, recording every external source, then replay the run offline and check that it reproduces the same result. source scripts/bench_env.sh caffeinate -i uv ru… | ″ | bench, bench.replay, bench.trace, bie.jobs, config, infrastructure.database.client +2 | CLI: `python -m scripts.baseline_capture` | backend/scripts/ (stays) |
| bench_env.sh | Shell | Sources the bench environment: bench DB, bench Redis prefixes, read-only MinIO. | ″ | — | — | backend/scripts/ (stays) |
| bench_reset.sh | Shell | Resets the bench database to its seed. | ″ | — | — | backend/scripts/ (stays) |
| benchmark_full_analysis.py | Python | Phase 7 benchmark: the full analysis under each runner configuration, on the bench, with identical sources. source scripts/bench_env.sh caffeinate -i uv run python scripts/benchmark_full_analysis.py run --out reports/benchmark/<date>/<label… | ″ | bench, bench.replay, bench.trace, bie.jobs, config, infrastructure.database.client +5 | CLI: `python -m scripts.benchmark_full_analysis` | backend/scripts/ (stays) |
| check_metric_registry_consistency.py | Python | Architecture v2 Stage 5 consistency check: every metric_id every sector framework's key_metrics() declares should have a matching entry in app/metrics/registry.py (built in Stage 0 by walking these same files' ASTs). | ″ | metrics.registry, sectors.registry | CLI: `python -m scripts.check_metric_registry_consistency` | backend/scripts/ (stays) |
| classify_stocks_screener.py | Python | One-off script: for every (symbol, name, market_cap) resolved from Screener.in's Market-cap-1000+ screen, fetch that company's own page and extract the 4-level classification breadcrumb shown under "Peer comparison" (Macro-economic Sector /… | ″ | infrastructure.database.client, infrastructure.database.models | CLI: `python -m scripts.classify_stocks_screener` | backend/scripts/ (stays) |
| dedupe_metric_ledger.py | Python | Remove identical copies from the metric ledger (fa_metric_data_points), keeping the most recent of each. | ″ | bench, config, infrastructure.database.client | CLI: `python -m scripts.dedupe_metric_ledger` | backend/scripts/ (stays) |
| idempotency_audit.py | Python | Phase 0 idempotency audit: run each ingest the full analysis uses twice on one stock in the bench database and compare the stock's rows after each run. | ″ | bench, bench.replay, bie.jobs, infrastructure.database.client, infrastructure.database.models, ingestion +15 | CLI: `python -m scripts.idempotency_audit` | backend/scripts/ (stays) |
| reclassify_market_cap.py | Python | Rank-based market-cap tiers: 1-100 LARGE, 101-250 MID, rest (251+) SMALL. | ″ | infrastructure.database.client | Supporting module | backend/scripts/ (stays) |
| recompute_quantitative.py | Python | Recompute only the Quantitative Score for every stock's latest row, from stored data (no Screener reads, no other score touched), then refresh decisions. cd backend && .venv/bin/python -m scripts.recompute_quantitative | ″ | framework, framework.decisions, framework.fundamental, framework.quantitative, framework.screener_series, infrastructure.database.client +1 | CLI: `python -m scripts.recompute_quantitative` | backend/scripts/ (stays) |
| refresh_nifty_lists.py | Python | Refresh NSE's index constituent lists (Nifty 500 and the rest), for the technical screener. | ″ | technical.services.nifty_index_ingestion_service | CLI: `python -m scripts.refresh_nifty_lists`, weekly.sh | backend/scripts/ (stays) |
| refresh_price_scores.py | Python | Refresh the scores that move with price, Relative Strength and Technical, on every stock's latest row from stored prices (no Screener reads, nothing else touched), then refresh decisions. | ″ | framework, framework.decisions, framework.relative_strength, framework.technical, infrastructure.database.client, infrastructure.database.models | CLI: `python -m scripts.refresh_price_scores`, daily.sh | backend/scripts/ (stays) |
| update_ipo_universe.py | Python | Weekly IPO universe refresh — entry point for the launchd job (see HOW_TO_RUN.md's "Recent IPOs" section for the install command). 1. Re-fetches NSE's full public-issue archive + currently-open issues into `fa_ipo_issues` (every security ty… | ″ | infrastructure.database.client, ingestion.nse_ipo_client | CLI: `python -m scripts.update_ipo_universe`, weekly.sh | backend/scripts/ (stays) |

#### `backend/scripts/gates/`

| File | Type | Responsibility | Use case | Key internal deps | Entry point | Suggested category |
|---|---|---|---|---|---|---|
| annual_report_gate.py | Python | Batch 1e-2 gate: run the real annual-report ingest in Claude mode on the bench for five archived reports and score the stored ledger rows against tests/gold/extracted_fields/ (value + standalone/consolidated basis). source scripts/bench_env… | ″ | bench, config, infrastructure.database.client, ingestion, llm | Supporting module | backend/scripts/ (stays) |
| company_kpi_gate.py | Python | Plan 1g gate: the company-KPI reader against the verified gold set (tests/gold/company_kpis/). cd backend && uv run python scripts/gates/company_kpi_gate.py --pdfs reports/baseline/2026-12-05/gold_docs --out reports/baseline/2026-12-05/pilo… | ″ | company_kpis, config, llm | CLI: `python -m scripts.gates.company_kpi_gate` | backend/scripts/ (stays) |

#### `backend/scripts/scheduled/`

| File | Type | Responsibility | Use case | Key internal deps | Entry point | Suggested category |
|---|---|---|---|---|---|---|
| _common.sh | Shell | Shared setup for the launchd jobs: cd backend, venv python, logging. | ″ | — | — | backend/scripts/ (stays) |
| com.fundamentalscreener.daily.plist | plist | launchd definition (20:30) that starts ~/Applications/Screener Daily.app, which runs daily.sh. | ″ | — | — | backend/scripts/ (stays) |
| com.fundamentalscreener.weekly.plist | plist | launchd definition (Sunday 09:00) that starts ~/Applications/Screener Weekly.app, which runs weekly.sh. | ″ | — | — | backend/scripts/ (stays) |
| daily.sh | Shell | Nightly job chain (launchd): portfolio, prices, results, scores, scans, market, daily, macro, KPIs, full analyses. | ″ | — | — | backend/scripts/ (stays) |
| weekly.sh | Shell | Sunday job chain: SEBI/ratings, estimates, corporate actions, shares, IPOs, Nifty lists, trendline backtest, Bollinger upkeep. | ″ | — | — | backend/scripts/ (stays) |

#### `backend/scripts/technical/`

| File | Type | Responsibility | Use case | Key internal deps | Entry point | Suggested category |
|---|---|---|---|---|---|---|
| __init__.py | Python | Package marker (empty). | ″ | — | Supporting module | backend/scripts/ (stays) |
| generate_ntm_seed.py | Python | Generate nifty_total_market.json seed file. | ″ | — | CLI: `python -m scripts.technical.generate_ntm_seed` | backend/scripts/ (stays) |
| generate_tv_fields.py | Python | Regenerate the TradingView field catalog (JSON) from the public fields pages. | ″ | — | CLI: `python -m scripts.technical.generate_tv_fields` | backend/scripts/ (stays) |
| seed_ntm.py | Python | Seed the database with Nifty Total Market stocks from scripts/seeds/nifty_total_market.json. | ″ | infrastructure.database.client, technical.services.stock_seed_loader | CLI: `python -m scripts.technical.seed_ntm` | backend/scripts/ (stays) |
| seed_stocks.py | Python | Seed the database with Nifty 50 stock data from scripts/seeds/nifty50.json. | ″ | infrastructure.database.client, technical.services.stock_seed_loader | CLI: `python -m scripts.technical.seed_stocks` | backend/scripts/ (stays) |

#### `backend/scripts/technical/seeds/`

| File | Type | Responsibility | Use case | Key internal deps | Entry point | Suggested category |
|---|---|---|---|---|---|---|
| nifty50.json | JSON | Seed list of Nifty 50 stocks for the technical screener. | ″ | — | — | backend/scripts/ (stays) |
| nifty_total_market.json | JSON | Seed list of Nifty Total Market stocks. | ″ | — | — | backend/scripts/ (stays) |

#### `backend/alembic/`

| File | Type | Responsibility | Use case | Key internal deps | Entry point | Suggested category |
|---|---|---|---|---|---|---|
| env.py | Python | Alembic environment: loads app config and `models.Base.metadata` so migrations run against the configured Postgres. | ″ | config, infrastructure.database.models | Supporting module | backend/alembic/ (stays) |

#### `backend/alembic/versions/`

| File | Type | Responsibility | Use case | Key internal deps | Entry point | Suggested category |
|---|---|---|---|---|---|---|
| 0001_fundamental_schema.py | Python | Migration 0001: fundamental analysis schema Revision ID: 0001 Revises: Create Date: 2026-08-29 | ″ | — | Alembic migration | backend/alembic/ (stays) |
| 0002_agent_runs_and_improvements.py | Python | Migration 0002: agent_runs table, sequence-based IDs, composite index, model_version column Revision ID: 0002 Revises: 0001 Create Date: 2026-08-29 | ″ | — | Alembic migration | backend/alembic/ (stays) |
| 0003_metric_data_points.py | Python | Migration 0003: fa_metric_data_points: provenance ledger for non-yfinance sector metrics (banking pilot) Revision ID: 0003 Revises: 0002 Create Date: 2026-09-06 | ″ | — | Alembic migration | backend/alembic/ (stays) |
| 0004_document_chunks.py | Python | Migration 0004: fa_document_chunks: embedded text chunks for semantic retrieval over annual reports (qwen3-embedding via local Ollama, 4096-dim vectors, pgvector) Revision ID: 0004 Revises: 0003 Create Date: 2026-09-06 | ″ | — | Alembic migration | backend/alembic/ (stays) |
| 0005_statement_type.py | Python | Migration 0005: fa_metric_data_points: add statement_type (STANDALONE/CONSOLIDATED) so both can be stored and resolved separately instead of one silently overwriting/competing with the other Revision ID: 0005 Revises: 0004 Create Date: 2026-09-07 | ″ | — | Alembic migration | backend/alembic/ (stays) |
| 0006_stock_classification.py | Python | Migration 0006: fa_stock_classification: 4-level sector classification (macro_sector / sector / industry / basic_industry) sourced from Screener.in per-company pages, for stocks not covered — or only partially covered — by the shared read-only `stocks` tab… | ″ | — | Alembic migration | backend/alembic/ (stays) |
| 0007_industry_taxonomy.py | Python | Migration 0007: fa_industry_taxonomy: NSE's official Industry Classification Structure reference data (Macro-economic Sector / Sector / Industry / Basic Industry, with each basic industry's definition) — the taxonomy itself, not any company's placement wit… | ″ | — | Alembic migration | backend/alembic/ (stays) |
| 0008_drop_document_chunks.py | Python | Migration 0008: Drop fa_document_chunks: the qwen3-embedding/Ollama/pgvector RAG system it backed was removed (see annual_report_ingestion.py's module docstring) — Screener.in scraping now covers most of what semantic retrieval over annual reports was buil… | ″ | — | Alembic migration | backend/alembic/ (stays) |
| 0009_bulk_metrics.py | Python | Migration 0009: fa_bulk_metrics: Architecture v2 Stage 2 — a lightweight, whole-universe cache of compute_metrics() output (deterministic, yfinance-derived, no LLM) per stock, refreshed by a bounded/resumable batch job (app/screening/bulk_metrics.py). | ″ | — | Alembic migration | backend/alembic/ (stays) |
| 0010_governance.py | Python | Migration 0010: shareholding + governance_events: Architecture v2 Stage 3 — the integrity/governance layer. | ″ | — | Alembic migration | backend/alembic/ (stays) |
| 0011_valuation_history.py | Python | Migration 0011: valuation_history: Architecture v2 Stage 4 — historical P/E and P/B per fiscal year, computed from real historical prices (not the "current price / historical EPS" proxy app/calculations/engine.py's implied_pe_series() already had). | ″ | — | Alembic migration | backend/alembic/ (stays) |
| 0012_analyst_consensus.py | Python | Migration 0012: analyst_consensus: third-party analyst sentiment/target-price snapshots (e.g. | ″ | — | Alembic migration | backend/alembic/ (stays) |
| 0013_documents.py | Python | Migration 0013: documents: metadata for raw source files stored durably in MinIO — Architecture v2 Stage 7. The actual bytes live in object storage (app/infrastructure/storage/minio_client.py); this table is queryable provenance — which document backs a gi… | ″ | — | Alembic migration | backend/alembic/ (stays) |
| 0014_company_summary.py | Python | Migration 0014: company_summary: Screener.in's summary()['about'] and ['key_points'] per stock — free-text company description and (for many companies, e.g. | ″ | — | Alembic migration | backend/alembic/ (stays) |
| 0015_yfinance_extended.py | Python | Migration 0015: Yahoo Finance extended fundamental data — every "available, unused" item from the 2026-09-13 audit of yfinance's Ticker API surface, all sourced from the same yfinance object so they share one ingestion module (app/ingestion/yfinance_extend… | ″ | — | Alembic migration | backend/alembic/ (stays) |
| 0016_screener_shareholding.py | Python | Migration 0016: Screener.in shareholding pattern — supplementary source alongside Stage 3's NSE-sourced `shareholding` table (migration 0011), never merged into it. | ″ | — | Alembic migration | backend/alembic/ (stays) |
| 0017_report_blueprint.py | Python | Migration 0017: Report Blueprint column — Stage L1 of the Llama Report Interpretation Architecture (`Sector md files/Summary.md`). | ″ | — | Alembic migration | backend/alembic/ (stays) |
| 0018_concall_transcripts.py | Python | Migration 0018: Concall Intelligence System, Stage C0 — transcript filing metadata. | ″ | — | Alembic migration | backend/alembic/ (stays) |
| 0019_concall_utterances.py | Python | Migration 0019: Concall Intelligence System, Stage C1 — parsed speaker turns. | ″ | — | Alembic migration | backend/alembic/ (stays) |
| 0020_concall_chunks.py | Python | Migration 0020: Concall Intelligence System, Stage C2 — embedded chunks + vector index. pgvector was already installed and enabled in this Postgres instance before this migration (docker-compose's postgres image is `pgvector/ pgvector:pg16`, extension conf… | ″ | — | Alembic migration | backend/alembic/ (stays) |
| 0021_management_guidance.py | Python | Migration 0021: Concall Intelligence System, Stage C3 — extracted guidance statements. | ″ | — | Alembic migration | backend/alembic/ (stays) |
| 0022_management_credibility_promises.py | Python | Migration 0022: Concall Intelligence System, Stage C4 — guidance consistency tracking and promise tracking. management_credibility is a deterministic Python aggregation of ManagementGuidance.status history (never LLM-scored); management_promises is populat… | ″ | — | Alembic migration | backend/alembic/ (stays) |
| 0023_business_segments.py | Python | Migration 0023: Deep Research System, Stage R1 — per-segment revenue history, one row per company+segment+fiscal_year. | ″ | — | Alembic migration | backend/alembic/ (stays) |
| 0024_broker_research_reports.py | Python | Migration 0024: Dated individual broker research-report history (Trendlyne, free metadata table only — the underlying PDF text is login-gated and not scraped). | ″ | — | Alembic migration | backend/alembic/ (stays) |
| 0025_brands_topic_sentiment.py | Python | Migration 0025: Premium PDF System, Stages B1-B2 — structured brand facts (extracted from Screener.in's full Key Points text) and per-topic concall management tone (a controlled vocabulary, distinct from ManagementGuidance's freeform metrics). | ″ | — | Alembic migration | backend/alembic/ (stays) |
| 0026_concall_highlights.py | Python | Migration 0026: Results & Concall Highlights — arthneeti.com scrape (primary) with a deterministic Python fallback (secondary) synthesized from our own ConcallTopicSentiment/ManagementGuidance rows when arthneeti has no page for a given company+quarter. | ″ | — | Alembic migration | backend/alembic/ (stays) |
| 0027_pl_intelligence.py | Python | Migration 0027: P&L Analysis Engine — P&L Intelligence, Milestone 3. Persists the M1-M5 Master Score, rule-based diagnostics, margin trends, standalone-vs- consolidated structural analysis, and earnings-quality results computed by `app/calculations/pl_intelligence/`. | ″ | — | Alembic migration | backend/alembic/ (stays) |
| 0028_drop_stock_classification.py | Python | Migration 0028: Drop fa_stock_classification — retired 2026-09-17. It was a separate, manually-synced ~1610-row shadow copy of the sector/industry/basic_industry/ macro_sector data `stocks` now carries directly (stocks was expanded to the same ~1610-compan… | ″ | — | Alembic migration | backend/alembic/ (stays) |
| 0029_company_scores.py | Python | Migration 0029: Company score snapshot table — one row per stock holding its six category scores + overall, upserted after every completed analysis, so the analysed universe can be filtered/sorted by any score without re-running or re-reading each analysis's JSON. | ″ | — | Alembic migration | backend/alembic/ (stays) |
| 0030_quick_scores.py | Python | Migration 0030: Quick-analysis (Yahoo-only) score table — separate from fa_company_scores (full-pipeline scores) on purpose; the two methods are never merged. | ″ | — | Alembic migration | backend/alembic/ (stays) |
| 0031_stock_business_profile.py | Python | Migration 0031: Yahoo business profile per stock (peer selection by business similarity). | ″ | — | Alembic migration | backend/alembic/ (stays) |
| 0032_market_cap_rank.py | Python | Migration 0032: stocks.market_cap_rank — rank by market cap (1 = largest); tiers are rank-based: 1-100 LARGE, 101-250 MID, 251+ SMALL. | ″ | — | Alembic migration | backend/alembic/ (stays) |
| 0033_quick_score_growth_split.py | Python | Migration 0033: fa_quick_scores.growth_annual / growth_quarterly — the two components blended into `growth` (see scoring.py::_growth_score()), stored so the Quick Screener can filter/sort on either one, not just the blend. | ″ | — | Alembic migration | backend/alembic/ (stays) |
| 0034_ipo_issues.py | Python | Migration 0034: Recent IPO tracking — `fa_ipo_issues` (raw NSE past/upcoming-issue data, every security type) + `stocks.ipo_listing_date` (set only for the mainboard EQ/BE issues actually promoted into the stocks universe — see app/ingestion/nse_ipo_client.py). | ″ | — | Alembic migration | backend/alembic/ (stays) |
| 0035_bie_facts.py | Python | Migration 0035: Business Intelligence Engine, phase 1 — `bie_facts` (sourced facts with a document, direct URL and page/data-file locator) and citation columns on `documents` (title, period, publication date, readable URL, link check). | ″ | — | Alembic migration | backend/alembic/ (stays) |
| 0036_bie_assumption_overrides.py | Python | Migration 0036: Business Intelligence Engine, phase 4.5 — analyst overrides of model assumptions, kept as an append-only history. | ″ | — | Alembic migration | backend/alembic/ (stays) |
| 0037_technical_screener_tables.py | Python | Migration 0037: Technical screener tables — the Stock screener app merged into this one. | ″ | infrastructure.database.models | Alembic migration | backend/alembic/ (stays) |
| 0038_price_store.py | Python | Migration 0038: Price store — daily bars for every stock and every NSE index. | ″ | — | Alembic migration | backend/alembic/ (stays) |
| 0039_framework_scores.py | Python | Migration 0039: Stock Quality framework scores — one row per stock per day per basis. | ″ | — | Alembic migration | backend/alembic/ (stays) |
| 0040_quality_momentum.py | Python | Migration 0040: Quality Momentum columns on fw_scores. | ″ | — | Alembic migration | backend/alembic/ (stays) |
| 0041_portfolio.py | Python | Migration 0041: Portfolio holdings and settings (framework sections 12-14). | ″ | — | Alembic migration | backend/alembic/ (stays) |
| 0042_nse_corporate_actions.py | Python | Migration 0042: NSE corporate actions (from NSE's MCP server). | ″ | — | Alembic migration | backend/alembic/ (stays) |
| 0043_risk_records.py | Python | Migration 0043: SEBI orders, their company matches, and credit ratings (app/risk/). | ″ | — | Alembic migration | backend/alembic/ (stays) |
| 0044_amfi_navs.py | Python | Migration 0044: AMFI scheme NAVs by ISIN (app/portfolio/amfi.py). | ″ | — | Alembic migration | backend/alembic/ (stays) |
| 0045_sebi_order_penalty.py | Python | Migration 0045: Largest penalty named in a SEBI order's operative part. | ″ | — | Alembic migration | backend/alembic/ (stays) |
| 0046_macro_and_flows.py | Python | Migration 0046: Macro and market series; FPI flows by sector (app/macro/). | ″ | — | Alembic migration | backend/alembic/ (stays) |
| 0047_estimates_and_news.py | Python | Migration 0047: Earnings estimate snapshots; market news from publisher feeds. | ″ | — | Alembic migration | backend/alembic/ (stays) |
| 0048_canslim_scores.py | Python | Migration 0048: CANSLIM scores, one row a stock (app/canslim/). | ″ | — | Alembic migration | backend/alembic/ (stays) |
| 0049_results_calendar.py | Python | Migration 0049: NSE results calendar, driving re-reads the day after results (app/results/). | ″ | — | Alembic migration | backend/alembic/ (stays) |
| 0050_analysis_started_by.py | Python | Migration 0050: Who started an analysis: the app or the scheduled job. | ″ | — | Alembic migration | backend/alembic/ (stays) |
| 0051_results_expected_earnings.py | Python | Migration 0051: Expected earnings on the results calendar. | ″ | — | Alembic migration | backend/alembic/ (stays) |
| 0052_stage_screener.py | Python | Migration 0052: Weinstein stage screener: latest read, weekly history, threshold overrides, watchlist. | ″ | — | Alembic migration | backend/alembic/ (stays) |
| 0053_investment_convergence.py | Python | Migration 0053: Investment convergence on the Combined Score page: latest read, daily history, settings. | ″ | — | Alembic migration | backend/alembic/ (stays) |
| 0054_company_kpis.py | Python | Migration 0054: Company KPIs read from quarterly filings: the filing, its numbers and its stated plans. | ″ | — | Alembic migration | backend/alembic/ (stays) |
| 0055_trendline_pressure.py | Python | Migration 0055: Trendline Pressure scanner: each stock's best falling line per timeframe. | ″ | — | Alembic migration | backend/alembic/ (stays) |
| 0056_trendline_phase_2.py | Python | Migration 0056: Trendline Pressure phase 2: backtest signals, manual lines, editable settings, VCP. | ″ | — | Alembic migration | backend/alembic/ (stays) |
| 0057_trendline_baseline.py | Python | Migration 0057: What an ordinary stock did over the backtest's dates, for comparing setups against. | ″ | — | Alembic migration | backend/alembic/ (stays) |
| 0058_trendline_lines.py | Python | Migration 0058: Every trendline's lifecycle: when it formed, how it ended, and which line came next. | ″ | — | Alembic migration | backend/alembic/ (stays) |
| 0059_market_structure.py | Python | Migration 0059: Market structure and breadth: the index list, daily readings, breadth and market condition. | ″ | — | Alembic migration | backend/alembic/ (stays) |
| 0060_results_yahoo_actual.py | Python | Migration 0060: Results calendar: Yahoo's own actual EPS, to tell a real surprise from a different basis. | ″ | — | Alembic migration | backend/alembic/ (stays) |
| 0061_accounts.py | Python | Migration 0061: Accounts: users, sessions, an audit log and the app-wide access switches; chats get an owner. | ″ | — | Alembic migration | backend/alembic/ (stays) |
| 0062_portfolio_per_person.py | Python | Migration 0062: Portfolio per person: holdings and settings get an owner; broker connections, tradebook, positions; time each person actively uses the app. | ″ | — | Alembic migration | backend/alembic/ (stays) |
| 0063_kite_days.py | Python | Migration 0063: Days Kite covered: each trading day on which a person was logged in to Kite and the day's trades were read. | ″ | — | Alembic migration | backend/alembic/ (stays) |
| 0064_nse_bhavcopy.py | Python | Migration 0064: NSE's full daily bhavcopy (sec_bhavdata_full): official close, previous close, traded quantity, turnover, number of trades, and delivery quantity and percentage, per symbol and series, for the Daily Market Intelligence page (app/daily/). | ″ | — | Alembic migration | backend/alembic/ (stays) |
| 0065_nse_etfs.py | Python | Migration 0065: NSE's list of exchange-traded funds (eq_etfseclist.csv), so the Daily Market Intelligence page can tell an ETF from a share: an ETF's volume is market makers and fund flows, not accumulation. | ″ | — | Alembic migration | backend/alembic/ (stays) |
| 0066_trade_imports.py | Python | Migration 0066: Tradebook imports: a history of every Kite tradebook upload, each trade linked to the import that brought it (so an import can be undone), the auction flag Kite's tradebook carries, and the conflicts found when a known trade ID arrives with… | ″ | — | Alembic migration | backend/alembic/ (stays) |
| 0067_opening_lots_fifo_ledger.py | Python | Migration 0067: Opening lots, the FIFO matching ledger, and their audit. pf_opening_lots shares acquired outside the imported tradebook (IPO allotment, older holding, transfer from another broker, corporate action, other). | ″ | — | Alembic migration | backend/alembic/ (stays) |
| 0068_transfers_out.py | Python | Migration 0068: Transfers out: shares that left the demat by off-market transfer (to another demat of yours, or a gift), entered on the Reconciliation page as a TRANSFER_OUT lot in pf_opening_lots. | ″ | — | Alembic migration | backend/alembic/ (stays) |
| 0069_stock_shares.py | Python | Migration 0069: NSE's issued share count on each stock, so market cap is NSE's close × NSE's shares (the user's NSE-first rule, 15 Nov 2026). | ″ | — | Alembic migration | backend/alembic/ (stays) |
| 0070_intraday_bars.py | Python | Migration 0070: Intraday candles for the Bollinger screener (Important md files/Bollinger band.md, 19 Nov 2026). | ″ | — | Alembic migration | backend/alembic/ (stays) |
| 0071_bb_scan.py | Python | Migration 0071: Bollinger screener scan results (app/bollinger/scan.py): one row per stock and timeframe, replaced each scan. | ″ | — | Alembic migration | backend/alembic/ (stays) |
| 0072_bb_confluence.py | Python | Migration 0072: Bollinger screener confluence score and entry readiness per stock (app/bollinger/confluence.py), replaced each scan. | ″ | — | Alembic migration | backend/alembic/ (stays) |
| 0073_mtf_scan.py | Python | Migration 0073: Multi-timeframe RSI and MACD screeners (app/mtf): per stock, timeframe and indicator readings, and the score. | ″ | — | Alembic migration | backend/alembic/ (stays) |
| 0074_opportunity_snapshot.py | Python | Migration 0074: Daily Technical Opportunity Dashboard (app/opportunities): one snapshot of each category's list per market day, so the next day can tell which refined entry setups were invalidated. | ″ | — | Alembic migration | backend/alembic/ (stays) |
| 0075_daily_structure.py | Python | Migration 0075: Daily price structure per stock (app/opportunities/structure.py): averages, ATR compression, 52-week highs, returns against benchmarks, horizontal resistance, volume, pullback and a structural reward:risk, for the opportunity dashboard. | ″ | — | Alembic migration | backend/alembic/ (stays) |
| 0076_verification_results.py | Python | Migration 0076: Deterministic validation results (app/validation/, Claude migration plan Phase 2), recorded in shadow mode. | ″ | — | Alembic migration | backend/alembic/ (stays) |

#### `backend/`

| File | Type | Responsibility | Use case | Key internal deps | Entry point | Suggested category |
|---|---|---|---|---|---|---|
| .env | — | Backend secrets and switches (not to be printed; gitignored). | ″ | — | — | backend/ (stays) |
| .env.example | EXAMPLE | Template of backend environment variables. | ″ | — | — | backend/ (stays) |
| alembic.ini | INI | Alembic configuration. | ″ | — | — | backend/alembic/ (stays) |
| banking_stock_analysis_report.md | Markdown | Spec of the banking HTML/PDF report (used by the reporting/data_builder path). | ″ | — | — | backend/ (stays) |
| pyproject.toml | TOML | Backend Python project and dependencies (uv). Note: openscreener is not declared here; it is an editable install. | ″ | — | — | backend/ (stays) |
| uv.lock | Lock | uv lock file for the backend environment. | ″ | — | — | backend/ (stays) |

#### `backend/sector_frameworks/`

| File | Type | Responsibility | Use case | Key internal deps | Entry point | Suggested category |
|---|---|---|---|---|---|---|
| banking.md | Markdown | Banking sector framework doc read at runtime by sectors/framework_loader.py for the AI analysis. | ″ | — | — | backend/sector_frameworks/ (stays: read at runtime) |

#### `frontend/src/`

| File | Type | Responsibility | Use case | Key internal deps | Entry point | Suggested category |
|---|---|---|---|---|---|---|
| App.tsx | TSX | Application shell: holds the current section, switches the 14 pages, opens a full analysis (progress -> dashboard), glance drawer. | ″ | ./api, ./components/AdminPage, ./components/AnalysisDashboard, ./components/AnalysisProgress, ./components/AssistantPage, ./components/AssumptionCenter +16 | Supporting module | src/App.tsx (stays) |
| api.ts | TypeScript | Main API client: `req()` fetch wrapper over /api plus ~150 typed calls for fundamental, screens, BIE, markets, stages, trendlines, portfolio, voice. | ″ | — | Supporting module | src/api/ (split by area) |
| auth.tsx | TSX | Who is signed in (backend app/auth). | ″ | ./components/SignIn | Supporting module | src/app/ |
| index.css | CSS | Global styles and the dark/light colour tokens used by every page. | ″ | — | — | src/index.css (stays) |
| main.tsx | TSX | Entry point: renders App behind AuthGate, or (export build) the dashboard / Editorial Report alone for HTML and PDF export. | ″ | ./App, ./auth, ./components/AnalysisDashboard, ./components/EditorialReport, ./types | Frontend entry point | src/main.tsx (stays) |
| peBenchmark.ts | TypeScript | Formats the peer P/E benchmark cell and note (aggregate first, median second). | ″ | ./types | Supporting module | src/pages/full-analysis/ |
| sectorTaxonomy.ts | TypeScript | Maps the ~35 sector-framework buckets the backend already resolves (`app/sectors/registry.py`, one per `.py` file there) onto NSE's own published two-tier "Macro-economic Sector -> Sector" classification — the same taxonomy documented per-f… | ″ | — | Supporting module | src/pages/full-analysis/ |
| stockSearch.ts | TypeScript | Finding a stock from typed or spoken text. | ″ | ./types | Supporting module | src/app/ |
| theme.ts | TypeScript | Dark or light, for every page. The choice lives on <html data-theme>, and index.css holds both sets of colours. | ″ | — | Supporting module | src/app/ |
| types.ts | TypeScript | Shared TypeScript types (1,336 lines): stocks, screening, analysis stages, metrics, scores, every analysis tab's payload. | ″ | — | Supporting module | src/types/ (split by area) |
| usage.ts | TypeScript | Active time for the admin's usage report (backend app/auth/usage.py). | ″ | — | Supporting module | src/app/ |
| useLive.ts | TypeScript | Today's live candle (backend app/prices/live.py): one shared poll for every page. | ″ | — | Supporting module | src/shared/hooks/ |
| useVoiceInput.ts | TypeScript | Records from the microphone until you pause, then turns it into text on the backend. | ″ | ./api | Supporting module | src/pages/assistant/ |
| vite-env.d.ts | TypeScript | Vite client types and the `window.__EXPORT_ANALYSIS__` declaration for the export build. | ″ | — | Supporting module | src/ (stays) |

#### `frontend/src/components/`

| File | Type | Responsibility | Use case | Key internal deps | Entry point | Suggested category |
|---|---|---|---|---|---|---|
| AdminPage.tsx | TSX | Admin: the kill switches, who is waiting for approval, every account and what it may do, and the audit log. | ″ | ../auth | Page: Admin | src/pages/admin/ |
| AnalysisDashboard.tsx | TSX | Full-analysis dashboard: header KPIs and 20 tabs (Overview ... AI Analysis) each rendering a section component. | ″ | ../api, ../types, ./CombinedScore, ./CompanyKpis, ./DeepReportButton, ./EditorialReport +21 | Page: Full Analysis (dashboard) | src/pages/full-analysis/ |
| AnalysisProgress.tsx | TSX | Polls a running analysis' stage status and shows progress until it completes. | ″ | ../api, ../types | Supporting module | src/pages/full-analysis/ |
| AssistantPage.tsx | TSX | The assistant's own screen. It answers from the app's scores, runs scans and full analyses, and opens pages, by typing or speaking. | ″ | ../technical/api, ../technical/types, ../useVoiceInput, ./TopBar | Page: AI Assistant | src/pages/assistant/ |
| AssumptionCenter.tsx | TSX | Assumptions page: deep-report (BIE) valuation lenses, assumption overrides, what-if, ranking and override history. | ″ | ../api, ./DeepReportButton | Page: Assumptions | src/pages/assumptions/ |
| CanslimGuide.tsx | TSX | Full-screen explanation of the CANSLIM page. | ″ | ./GuideBook | Supporting module | src/pages/canslim/ |
| CanslimPage.tsx | TSX | CANSLIM screen for every stock. A separate read: nothing here feeds the framework's scores. | ″ | ../api, ../useLive, ./CanslimGuide, ./StockGlance | Page: CANSLIM | src/pages/canslim/ |
| CombinedScore.tsx | TSX | Combined Score page: framework scores table, filters, export, one stock's framework detail; also exports framework types used elsewhere. | ″ | ../api, ../useLive, ./CompanyKpis, ./ConvergencePanel, ./StockGlance, ./marketStatus +1 | Page: Combined Score | src/pages/combined-score/ |
| CompanyKpis.tsx | TSX | What the company itself published in its quarterly filing. | ″ | ../api | Supporting module | src/shared/components/ |
| ConvergencePanel.tsx | TSX | The convergence read on the Combined Score page. | ″ | ../api | Supporting module | src/pages/combined-score/ |
| DeepReportButton.tsx | TSX | Builds/polls/downloads a company's Deep Report (BIE) PDF and workbook. | ″ | ../api | Supporting module | src/shared/components/ |
| EditorialReport.tsx | TSX | Editorial Report — a long-form, cover-page narrative view of a completed analysis, styled as an institutional research note (forest-green/gold editorial palette). | ″ | ../api, ../peBenchmark, ../types, ./CombinedScore, ./TrendChart, ./charts/ComboTrendChart +6 | Supporting module | src/pages/full-analysis/ (split later) |
| ExploreView.tsx | TSX | Full Analysis landing page: sector taxonomy filters, screened stock list, sector counts, start an analysis. | ″ | ../api, ../types, ./ScoreScreener, ./SectorCounts, ./charts/ChartCard, ./charts/IndustryTreemap +1 | Page: Full Analysis (list) | src/pages/full-analysis/ |
| GuideBook.tsx | TSX | The book popup behind each screen's Explain button: two facing pages over the blurred page. | ″ | — | Supporting module | src/shared/components/ |
| MacroPage.tsx | TSX | Market & Macro: the economy, rates, currency, risk appetite and FPI money, each with its source and date. | ″ | ../api, ./ResultsCalendar | Page: Market & Macro | src/pages/markets/macro/ |
| MarketGuide.tsx | TSX | Explanation of the Market Structure page. | ″ | ./GuideBook | Supporting module | src/pages/markets/structure/ |
| MarketIndexDetail.tsx | TSX | One index or sector: its chart, relative strength, breadth, rotation history and member stocks. | ″ | ../api, ../useLive, ./MarketStructurePage, ./marketStatus | Supporting module | src/pages/markets/structure/ |
| MarketStructurePage.tsx | TSX | The market before the stock: overall condition, sector rotation, breadth and how leadership has behaved. | ″ | ../api, ../useLive, ./MarketGuide, ./MarketIndexDetail, ./RotationChart, ./SettingsPanel +1 | Page: Market Structure & Breadth | src/pages/markets/structure/ |
| QuickScreener.tsx | TSX | Quick Screener page: ScoreScreener over /api/quick-scores with Excel export. | ″ | ../api, ./ScoreScreener | Page: Quick Screener | src/pages/quick-screener/ |
| ResultsCalendar.tsx | TSX | Month view of results dates from NSE. | ″ | ../api | Supporting module | src/pages/markets/macro/ |
| RotationChart.tsx | TSX | Relative rotation graph: RS-Ratio across, RS-Momentum up, with each index's recent path. | ″ | ./marketStatus | Supporting module | src/pages/markets/structure/ |
| RunningAnalyses.tsx | TSX | A strip under the top bar, on every page, for full analyses running on the server. | ″ | ../api | Supporting module | src/app/ |
| ScoreScreener.tsx | TSX | Score table with category filters and sorting; shared by the Full Analysis list and the Quick Screener. | ″ | ../api, ../types, ./StockGlance | Supporting module | src/shared/components/ |
| SectorCounts.tsx | TSX | Sector/industry counts grid on the Full Analysis landing page (uses sectorTaxonomy). | ″ | ../api, ../sectorTaxonomy, ../types | Supporting module | src/pages/full-analysis/ |
| SettingsPanel.tsx | TSX | Editable numbers for a screen, grouped, with what each may be. | ″ | — | Supporting module | src/shared/components/ |
| SignIn.tsx | TSX | The door: sign in, ask for an account, choose a new password, or see why the app is closed. | ″ | ../auth | Page: Sign-in screen | src/app/ |
| StageChart.tsx | TSX | Weekly candles with the stage periods behind them, on one time axis over three panes: price, volume, relative strength. | ″ | ./StageScreener | Supporting module | src/pages/stage-screener/ |
| StageDetail.tsx | TSX | One stock's stage: chart, history, the conditions for and against, what comes next. | ″ | ../api, ../useLive, ./StageChart, ./StageScreener, ./StockGlance | Supporting module | src/pages/stage-screener/ |
| StageGuide.tsx | TSX | Explanation of the Stage Screener. | ″ | ./GuideBook | Supporting module | src/pages/stage-screener/ |
| StageScreener.tsx | TSX | Weinstein stage screener for every stock with prices. | ″ | ../api, ../useLive, ./SettingsPanel, ./StageDetail, ./StageGuide, ./marketStatus +1 | Page: Stage Screener | src/pages/stage-screener/ |
| StatementTypeToggle.tsx | TSX | Standalone/consolidated toggle used by the P&L, balance-sheet, cash-flow and quarterly tabs. | ″ | — | Supporting module | src/pages/full-analysis/ |
| StockGlance.tsx | TSX | One stock across every page: Combined Score, Quick Screener, CANSLIM, Stage, Trendline, the technical indicators, sector rotation and the full analysis, side by side (GET /api/stocks/glance). | ″ | ../api | Supporting module | src/shared/components/ |
| TopBar.tsx | TSX | Top navigation: section buttons, Markets menu, stock search, live status, theme switch, account menu. | ″ | ../auth, ../stockSearch, ../theme, ../types, ../useLive | Supporting module | src/app/ |
| TrendChart.tsx | TSX | Small Recharts line chart for a metric's yearly trend (Financials/Overview tabs, Editorial Report). | ″ | — | Supporting module | src/pages/full-analysis/ |
| TrendlineChart.tsx | TSX | A stock's candles with its falling resistance line, numbered touches and EMAs, over volume, OBV, RSI and MACD on one time axis. | ″ | ../api | Supporting module | src/pages/trendlines/ |
| TrendlineEvidence.tsx | TSX | What past setups did. Shown in full, because the score must not read as a promise. | ″ | ../api | Supporting module | src/pages/trendlines/ |
| TrendlineGuide.tsx | TSX | Explanation of the Trendline Pressure page. | ″ | ./GuideBook | Supporting module | src/pages/trendlines/ |
| TrendlinePage.tsx | TSX | Stocks under a falling resistance line, before the breakout. | ″ | ../api, ../useLive, ./SettingsPanel, ./StockGlance, ./TrendlineChart, ./TrendlineEvidence +3 | Page: Trendline Pressure | src/pages/trendlines/ |
| marketStatus.ts | TypeScript | Sector rotation labels, shared by every page that shows them. | ″ | — | Supporting module | src/shared/lib/ |
| trendlineStatus.ts | TypeScript | Trendline statuses, shared by every page that shows one. | ″ | — | Supporting module | src/shared/lib/ |

#### `frontend/src/components/charts/`

| File | Type | Responsibility | Use case | Key internal deps | Entry point | Suggested category |
|---|---|---|---|---|---|---|
| ChartCard.tsx | TSX | Chart frame and shared Recharts styling (tooltip, axis, grid, legend dot, empty state). | ″ | — | Supporting module | src/shared/charts/ |
| ComboTrendChart.tsx | TSX | Bar + line combo chart (values and margins over years). | ″ | ./ChartCard | Supporting module | src/shared/charts/ |
| DonutChart.tsx | TSX | Donut chart for composition data (segments, score parts). | ″ | ./ChartCard | Supporting module | src/shared/charts/ |
| IndustryTreemap.tsx | TSX | Treemap of stocks by industry on the Full Analysis landing page. | ″ | ../../types, ./ChartCard | Supporting module | src/shared/charts/ |
| KpiCard.tsx | TSX | Headline number tile used on dashboards. | ″ | — | Supporting module | src/shared/charts/ |
| PeerScatterChart.tsx | TSX | Peer scatter (two metrics, company highlighted) on the Peers tab and Editorial Report. | ″ | ../../types, ./ChartCard | Supporting module | src/shared/charts/ |
| PercentileBar.tsx | TSX | Extracted from PeerSection.tsx's inline component (P&L Analysis Engine plan, Milestone 6) — first reused by PlIntelligenceSection.tsx's peer benchmark subsection, so it moved here instead of being duplicated. | ″ | — | Supporting module | src/shared/charts/ |
| PriceHistoryChart.tsx | TSX | 1Y/5Y price history chart (Overview tab). | ″ | ../../types, ./ChartCard | Supporting module | src/shared/charts/ |
| RadarScoreChart.tsx | TSX | Radar of the six category scores. | ″ | ../../types, ./ChartCard | Supporting module | src/shared/charts/ |
| RebasedPerformanceChart.tsx | TSX | Rebased price performance vs peers. | ″ | ../../types, ./ChartCard | Supporting module | src/shared/charts/ |
| ScoreGauge.tsx | TSX | Semi-circular score gauge (dashboard header). | ″ | — | Supporting module | src/shared/charts/ |
| SegmentRevenueChart.tsx | TSX | Business-segment revenue chart (Summary tab). | ″ | ../../types, ./ChartCard | Supporting module | src/shared/charts/ |
| WaterfallChart.tsx | TSX | Waterfall chart (P&L bridge). | ″ | ./ChartCard | Supporting module | src/shared/charts/ |

#### `frontend/src/components/daily/`

| File | Type | Responsibility | Use case | Key internal deps | Entry point | Suggested category |
|---|---|---|---|---|---|---|
| DailyPage.tsx | TSX | Daily Market Intelligence (Markets menu): a daily discovery layer. | ″ | ../../api, ../StockGlance, ./MoverTable, ./columns, ./sections, ./types | Page: Daily Market Intelligence | src/pages/markets/daily/ |
| MoverTable.tsx | TSX | One ranked table of the Daily Market Intelligence page: sortable on any number column, top 10 / 20 / 50 / 100, search, CSV export, watchlist star, and the stock name opens the "across the app" drawer. | ″ | ../../portfolio/shared, ../StockGlance, ./types | Supporting module | src/pages/markets/daily/ |
| columns.tsx | TSX | Columns shared by every table of the Daily Market Intelligence page. | ″ | ./MoverTable, ./types | Supporting module | src/pages/markets/daily/ |
| sections.tsx | TSX | Phase 2 of the Daily Market Intelligence page: unusual volume, price and volume expansion, new highs and lows, and closing strength. | ″ | ./MoverTable, ./columns, ./types | Supporting module | src/pages/markets/daily/ |
| types.ts | TypeScript | The Daily Market Intelligence session table (backend app/daily/session.py, GET /api/daily/session). | ″ | — | Supporting module | src/pages/markets/daily/ |

#### `frontend/src/components/research/`

| File | Type | Responsibility | Use case | Key internal deps | Entry point | Suggested category |
|---|---|---|---|---|---|---|
| ResearchCards.tsx | TSX | Research cards shared by the Editorial Report and the analysis tabs (Mindful gaps, 15 Nov 2026). | ″ | ../../api, ../../types | Supporting module | src/pages/full-analysis/research/ |

#### `frontend/src/components/sections/`

| File | Type | Responsibility | Use case | Key internal deps | Entry point | Suggested category |
|---|---|---|---|---|---|---|
| AiSection.tsx | TSX | AI Analysis tab: rating, thesis, bull/bear, risks, catalysts, removed-sentence checks. | ″ | ../../types | Supporting module | src/pages/full-analysis/tabs/ |
| BalanceSheetIntelligenceSection.tsx | TSX | Balance Sheet tab: /api/balance-sheet-intelligence (archetype, leverage, ROCE, working capital, red flags, coverage). | ″ | ../../api, ../../types, ../StatementTypeToggle, ../charts/ChartCard | Supporting module | src/pages/full-analysis/tabs/ |
| BankRoeSection.tsx | TSX | ROE & Valuation tab for lenders: /api/bank-roe scenarios and the client-side ROE -> P/B simulator. | ″ | ../../api, ../../types, ../charts/ChartCard | Supporting module | src/pages/full-analysis/tabs/ |
| CalendarSection.tsx | TSX | Calendar tab: results/dividend calendar, forward estimates, corporate actions, insider activity (/api/yfinance). | ″ | ../../api, ../../types, ../charts/ChartCard, ../charts/KpiCard | Supporting module | src/pages/full-analysis/tabs/ |
| CashFlowIntelligenceSection.tsx | TSX | Cash Flow tab: /api/cash-flow-intelligence (conversion, FCF, reconciliation, forensic patterns, red flags). | ″ | ../../api, ../../types, ../StatementTypeToggle, ../charts/ChartCard | Supporting module | src/pages/full-analysis/tabs/ |
| ConcallSection.tsx | TSX | Concall tab: /api/concall guidance, credibility, promises, topic sentiment. | ″ | ../../api, ../../types | Supporting module | src/pages/full-analysis/tabs/ |
| DeepReportSection.tsx | TSX | Deep Report tab: BIE summary (valuation lenses, segments, risks) and the build/download button. | ″ | ../../api, ../../types, ../DeepReportButton | Supporting module | src/pages/full-analysis/tabs/ |
| DeepResearchSection.tsx | TSX | Deep-research panel (segments, brands, broker reports, consensus). No importer found in src: candidate unused. | ″ | ../../api, ../../types, ../charts/ChartCard, ../charts/DonutChart | Supporting module | remove after approval (no importer) |
| FinancialsSection.tsx | TSX | Financials tab: ratio table (current vs 3Y/5Y averages and sector) and trend charts. | ″ | ../../types, ../TrendChart, ../charts/ChartCard, ../charts/ComboTrendChart | Supporting module | src/pages/full-analysis/tabs/ |
| NewsSection.tsx | TSX | News tab: company headlines (/api/yfinance news). | ″ | ../../api, ../../types | Supporting module | src/pages/full-analysis/tabs/ |
| OverviewSection.tsx | TSX | Overview tab: price history, P&L bridge, key trends, history charts. | ″ | ../../api, ../../types, ../TrendChart, ../charts/ChartCard, ../charts/ComboTrendChart, ../charts/PriceHistoryChart +1 | Supporting module | src/pages/full-analysis/tabs/ |
| PeerSection.tsx | TSX | Peers tab: peer table, percentile view, P/E benchmark, scatter and rebased performance. | ″ | ../../api, ../../peBenchmark, ../../types, ../charts/ChartCard, ../charts/PeerScatterChart, ../charts/PercentileBar +1 | Supporting module | src/pages/full-analysis/tabs/ |
| PlIntelligenceSection.tsx | TSX | P&L Intelligence tab: /api/pl-intelligence cascade, earnings quality, doubling, peer percentiles, rules. | ″ | ../../api, ../../types, ../StatementTypeToggle, ../charts/ChartCard, ../charts/DonutChart, ../charts/PercentileBar +1 | Supporting module | src/pages/full-analysis/tabs/ |
| QuarterlySection.tsx | TSX | Quarterly tab: /api/quarterly-intelligence QoQ/YoY growth, margins, flags, sector KPIs. | ″ | ../../api, ../../types, ../StatementTypeToggle, ../charts/ChartCard, ../charts/ComboTrendChart | Supporting module | src/pages/full-analysis/tabs/ |
| RisksSection.tsx | TSX | Risks & Catalysts tab: rule-based risks and catalysts of the analysis. | ″ | ../../types | Supporting module | src/pages/full-analysis/tabs/ |
| ScoresSection.tsx | TSX | Scores tab: six category scores, radar and breakdowns, analyst consensus. | ″ | ../../api, ../../types, ../charts/ChartCard, ../charts/DonutChart, ../charts/RadarScoreChart | Supporting module | src/pages/full-analysis/tabs/ |
| SectorSection.tsx | TSX | Sector tab: sector framework metrics vs sector medians/percentiles and red flags. | ″ | ../../peBenchmark, ../../types | Supporting module | src/pages/full-analysis/tabs/ |
| SummarySection.tsx | TSX | Summary tab: company summary, segments, brands, key points. | ″ | ../../api, ../../types, ../charts/ChartCard, ../charts/SegmentRevenueChart | Supporting module | src/pages/full-analysis/tabs/ |

#### `frontend/src/portfolio/`

| File | Type | Responsibility | Use case | Key internal deps | Entry point | Suggested category |
|---|---|---|---|---|---|---|
| PortfolioApp.tsx | TSX | The portfolio area: the earlier Zerodha dashboard's sidebar, top bar and pages, each person's own data, merged with this app's review of what is owned (Review, Allocation). | ″ | ../useLive, ./pages/Allocation, ./pages/Alpha, ./pages/Anomalies, ./pages/Behaviour, ./pages/Benchmarks +21 | Page: Portfolio | src/pages/portfolio/ (internal layout stays) |
| pf.css | CSS | Portfolio area styles. | ″ | — | — | src/pages/portfolio/ (internal layout stays) |
| shared.tsx | TSX | What every portfolio page shares: the earlier dashboard's colours (as theme tokens), number formats, the privacy mask, the date range and symbol filters, and one cached data hook. | ″ | — | Supporting module | src/pages/portfolio/ (internal layout stays) |
| types.ts | TypeScript | Shapes of /api/portfolio/analytics/* (backend app/portfolio/trade_reports.py). | ″ | — | Supporting module | src/pages/portfolio/ (internal layout stays) |

#### `frontend/src/portfolio/pages/`

| File | Type | Responsibility | Use case | Key internal deps | Entry point | Suggested category |
|---|---|---|---|---|---|---|
| Allocation.tsx | TSX | Allocation (framework section 14): everything owned across asset classes against your own targets, sector exposure against your limit, risk against your drawdown tolerance; your limits and targets; and the holdings no broker reports (gold, … | ″ | ../shared, ../types, ./Review | Supporting module | src/pages/portfolio/ (internal layout stays) |
| Alpha.tsx | TSX | Alpha analysis: where the realised profit came from, by sector, market cap and holding period; the biggest winners; and multibaggers (sales and holdings more than doubled). | ″ | ../shared, ../types | Supporting module | src/pages/portfolio/ (internal layout stays) |
| Anomalies.tsx | TSX | Anomalies: problems in the trades themselves (sells with no buy behind them, price jumps no split or bonus explains). | ″ | ../shared, ../types | Supporting module | src/pages/portfolio/ (internal layout stays) |
| Behaviour.tsx | TSX | Behaviour: when your closed trades made money, by day of the week the sale happened, by month and by how long the position was held; the best and worst of each. | ″ | ../shared, ../types | Supporting module | src/pages/portfolio/ (internal layout stays) |
| Benchmarks.tsx | TSX | Benchmarks: your XIRR against the XIRR the same cash, on the same dates, would have earned in each Nifty index (from the stored index closes), and what that cash would be worth today. | ″ | ../shared, ../types | Supporting module | src/pages/portfolio/ (internal layout stays) |
| Brokers.tsx | TSX | Broker settings: each person's own Kite Connect app (key, secret, the day's session), their Dhan / Upstox / Groww token, and their tradebook (Zerodha console CSV or a Google Sheet). | ″ | ../../api, ../shared | Supporting module | src/pages/portfolio/ (internal layout stays) |
| DailyLog.tsx | TSX | Daily log: the portfolio's value at every close since the first trade, rebuilt from the trades and the stored prices (nothing to capture), against Nifty 50 day by day, and by week, month and year. | ″ | ../shared, ../types | Supporting module | src/pages/portfolio/ (internal layout stays) |
| DayCurve.tsx | TSX | The holdings through one trading day, every five minutes (GET /api/portfolio/analytics/day-curve): the day's profit in ₹ or %, against the previous close or against the morning's first prices, with Nifty 50 beside it in % view. | ″ | ../shared | Supporting module | src/pages/portfolio/ (internal layout stays) |
| Global.tsx | TSX | US shares and crypto: the earlier dashboard's US Investments and Crypto pages. | ″ | ../shared, ../types | Supporting module | src/pages/portfolio/ (internal layout stays) |
| Heatmap.tsx | TSX | Holdings heatmap: block size is what was invested, colour is the P&L (overall or today's). | ″ | ../shared, ../types | Supporting module | src/pages/portfolio/ (internal layout stays) |
| HoldingAnalytics.tsx | TSX | Holding Analytics: holdings grouped by how much of the book each is, by sector, and by profit or loss; any group opens its list of stocks. | ″ | ../shared, ../types | Supporting module | src/pages/portfolio/ (internal layout stays) |
| Holdings.tsx | TSX | Holdings: every stock and ETF held, its cost (the tradebook's average), value at today's price, day and overall P&L, weights, and the industry and market-cap split. | ″ | ../../useLive, ../shared, ../types | Supporting module | src/pages/portfolio/ (internal layout stays) |
| Intraday.tsx | TSX | Intraday: a symbol bought and sold on the same day is one session; P&L, win rate and turnover by month and session by session. | ″ | ../shared, ../types | Supporting module | src/pages/portfolio/ (internal layout stays) |
| Journal.tsx | TSX | Trade journal: every sale matched to the position it closed (weighted average cost), the open positions, and a weekly summary against Nifty 50. | ″ | ../shared, ../types | Supporting module | src/pages/portfolio/ (internal layout stays) |
| Overview.tsx | TSX | Overview: value, today's and overall P&L, XIRR, today against Nifty, top and worst performers, the holdings through the day (DayCurve), sector allocation, market cap, mutual funds, and what the closed trades show (the old Insights page). | ″ | ../shared, ../types, ./DayCurve | Supporting module | src/pages/portfolio/ (internal layout stays) |
| Performance.tsx | TSX | Performance: P&L, XIRR, CAGR and the risk measures for the period, the equity curve of realised P&L, monthly P&L, and the detailed breakdown. | ″ | ../shared, ../types | Supporting module | src/pages/portfolio/ (internal layout stays) |
| PnlReport.tsx | TSX | P&L report: realised P&L after Zerodha's charges, as a calendar of daily net P&L and as a list of closed trades, with the charges and taxes component by component. | ″ | ../shared, ../types | Supporting module | src/pages/portfolio/ (internal layout stays) |
| Positions.tsx | TSX | Positions: today's and carried positions as Kite last reported them, with P&L by position. | ″ | ../shared | Supporting module | src/pages/portfolio/ (internal layout stays) |
| Projections.tsx | TSX | Projections: a wealth simulator from today's holdings, a monthly SIP and planned lump sums, at your own XIRR or a return you choose. | ″ | ../shared, ../types | Supporting module | src/pages/portfolio/ (internal layout stays) |
| Reconciliation.tsx | TSX | Trade reconciliation: sales with no purchase behind them, shares held but never bought in the tradebook, and opening lots of unknown cost; each resolved with an opening lot (IPO allotment, pre-existing holding, transfer, corporate action, other). | ″ | ../shared | Supporting module | src/pages/portfolio/ (internal layout stays) |
| Review.tsx | TSX | Review: every stock held against the best stock in its basic industry that passes the quality gate (framework sections 12-13): classification, quality, size after the checks, the final action and why; and, for new money, stocks that pass th… | ″ | ../../components/StockGlance, ../shared, ../types, ./Overview | Supporting module | src/pages/portfolio/ (internal layout stays) |
| StockAnalytics.tsx | TSX | Stock analytics: every symbol traded with its P&L (realised plus unrealised), return, trades and win rate; a row opens that stock's realised P&L curve and monthly P&L. | ″ | ../shared, ../types | Supporting module | src/pages/portfolio/ (internal layout stays) |
| Strategy.tsx | TSX | Strategy lab: the risk and reward of your closed trades, which holding style has worked, sectors, your best stocks by return, and the biggest single winners and losers. | ″ | ../shared, ../types | Supporting module | src/pages/portfolio/ (internal layout stays) |
| Tax.tsx | TSX | Tax center: capital gains on listed shares by financial year. | ″ | ../shared, ../types | Supporting module | src/pages/portfolio/ (internal layout stays) |
| Tradebook.tsx | TSX | Tradebook → Import CSV: Kite's tradebook CSV exactly as it downloads. | ″ | ../shared | Supporting module | src/pages/portfolio/ (internal layout stays) |

#### `frontend/src/technical/`

| File | Type | Responsibility | Use case | Key internal deps | Entry point | Suggested category |
|---|---|---|---|---|---|---|
| TechnicalScreener.tsx | TSX | Technical Screener page: tab switch between Opportunities, Bollinger, RSI, MACD and TradingView screener. | ″ | ./components/BollingerPage, ./components/MtfPage, ./components/OpportunityDashboard, ./components/TVScreenerPage, ./mtfConfigs | Page: Technical Screener | src/pages/technical/ (internal layout stays) |
| api.ts | TypeScript | Technical API client: assistant chat sessions (/api/technical/chat) and TradingView screener (/api/technical/tv). | ″ | ./types | Supporting module | src/pages/technical/ (internal layout stays) |
| bollingerApi.ts | TypeScript | Multi-timeframe Bollinger Bands screener (backend app/bollinger, routes under /api/technical/bollinger). | ″ | — | Supporting module | src/pages/technical/ (internal layout stays) |
| mtfApi.ts | TypeScript | Multi-timeframe RSI and MACD screeners (backend app/mtf, routes /api/technical/mtf/{rsi/macd}/...). | ″ | ./bollingerApi | Supporting module | src/pages/technical/ (internal layout stays) |
| mtfConfigs.ts | TypeScript | What makes each multi-timeframe page its own: signal colours, the matrix cell's fields, views, cards and columns. | ″ | ./mtfApi | Supporting module | src/pages/technical/ (internal layout stays) |
| opportunitiesApi.ts | TypeScript | Daily Technical Opportunity Dashboard (backend app/opportunities, /api/technical/opportunities). | ″ | — | Supporting module | src/pages/technical/ (internal layout stays) |
| technical.css | CSS | Technical screener styles. | ″ | — | — | src/pages/technical/ (internal layout stays) |
| types.ts | TypeScript | Assistant chat types (ChatSession, ChatMessage, AssistantAction). | ″ | — | Supporting module | src/pages/technical/ (internal layout stays) |

#### `frontend/src/technical/components/`

| File | Type | Responsibility | Use case | Key internal deps | Entry point | Suggested category |
|---|---|---|---|---|---|---|
| BollingerChart.tsx | TSX | Candles with Bollinger Bands (20, SMA, 2σ) and volume, for one timeframe. | ″ | ../bollingerApi | Supporting module | src/pages/technical/ (internal layout stays) |
| BollingerDetail.tsx | TSX | One stock's ten-timeframe Bollinger reading, signal chips and chart. | ″ | ../bollingerApi, ./BollingerChart | Supporting module | src/pages/technical/ (internal layout stays) |
| BollingerPage.tsx | TSX | Multi-timeframe Bollinger Bands screener (brief: Important md files/Bollinger band.md §9, §11). | ″ | ../bollingerApi, ./BollingerDetail | Supporting module | src/pages/technical/ (internal layout stays) |
| MtfChart.tsx | TSX | Candles with an indicator pane below, for the RSI and MACD pages. | ″ | ../mtfApi | Supporting module | src/pages/technical/ (internal layout stays) |
| MtfDetail.tsx | TSX | One stock across all ten timeframes for one indicator (RSI or MACD): the score and readiness with their reasons, the matrix, the chosen timeframe's reasons, and the chart. | ″ | ../mtfApi, ../mtfConfigs, ./MtfChart | Supporting module | src/pages/technical/ (internal layout stays) |
| MtfPage.tsx | TSX | Multi-timeframe screener page shared by RSI and MACD (backend app/mtf, stored scan). | ″ | ../mtfApi, ../mtfConfigs, ./MtfDetail | Supporting module | src/pages/technical/ (internal layout stays) |
| OpportunityDashboard.tsx | TSX | Daily Technical Opportunity Dashboard: the Technical Screener's landing page. | ″ | ../bollingerApi, ../opportunitiesApi, ./BollingerDetail, ./OpportunityDetail | Supporting module | src/pages/technical/ (internal layout stays) |
| OpportunityDetail.tsx | TSX | One stock from the opportunity dashboard: which lists it is on and why (the exact conditions with their values), what is still pending, what would invalidate it, setup quality apart from entry timing, every timeframe at a glance, and the Bo… | ″ | ../../api, ../../components/TrendlineChart, ../bollingerApi, ../mtfApi, ../mtfConfigs, ../opportunitiesApi +4 | Supporting module | src/pages/technical/ (internal layout stays) |
| TVScreenerPage.tsx | TSX | TradingView screener builder: market, fields, filter tree, results. | ″ | ../api | Supporting module | src/pages/technical/ (internal layout stays) |

#### `frontend/`

| File | Type | Responsibility | Use case | Key internal deps | Entry point | Suggested category |
|---|---|---|---|---|---|---|
| export.html | HTML | Vite HTML entry of the single-file export build. | ″ | — | — | frontend/ (stays) |
| index.html | HTML | Vite HTML entry of the app (theme bootstrap, #root). | ″ | — | — | frontend/ (stays) |
| package-lock.json | JSON | npm lock file. | ″ | — | — | frontend/ (stays) |
| package.json | JSON | Frontend dependencies and scripts (dev, build, build:export). | ″ | — | — | frontend/ (stays) |
| postcss.config.js | JavaScript | PostCSS config (Tailwind, autoprefixer). | ″ | — | — | frontend/ (stays) |
| tailwind.config.js | JavaScript | Tailwind config. | ″ | — | — | frontend/ (stays) |
| tsconfig.json | JSON | TypeScript config of the app. | ″ | — | — | frontend/ (stays) |
| tsconfig.node.json | JSON | TypeScript config for Vite config files. | ″ | — | — | frontend/ (stays) |
| vite.config.ts | TypeScript | Vite dev server on 5174 (strict) with /api proxy to :3002; vendor chunk split. | ″ | — | Supporting module | frontend/ (stays) |
| vite.export.config.ts | TypeScript | Vite single-file build of export.html into dist-export/. | ″ | — | Supporting module | frontend/ (stays) |

#### `.claude/`

| File | Type | Responsibility | Use case | Key internal deps | Entry point | Suggested category |
|---|---|---|---|---|---|---|
| settings.json | JSON | Claude Code project settings: hooks (MCP pacing, handoff) and permissions. | ″ | — | — | .claude/ (stays: Claude Code) |
| settings.local.json | JSON | Local Claude Code overrides (gitignored). | ″ | — | — | .claude/ (stays: Claude Code) |

#### `.claude/agents/`

| File | Type | Responsibility | Use case | Key internal deps | Entry point | Suggested category |
|---|---|---|---|---|---|---|
| data-retriever.md | Markdown | Claude Code subagent definition: data-retriever | ″ | — | — | .claude/ (stays: Claude Code) |
| research-orchestrator.md | Markdown | Claude Code subagent definition: research-orchestrator | ″ | — | — | .claude/ (stays: Claude Code) |
| retrieval-verifier.md | Markdown | Claude Code subagent definition: retrieval-verifier | ″ | — | — | .claude/ (stays: Claude Code) |

#### `.claude/hooks/`

| File | Type | Responsibility | Use case | Key internal deps | Entry point | Suggested category |
|---|---|---|---|---|---|---|
| handoff.py | Python | Session handoff hooks (template: docs/development/session-handoff-template.md). | ″ | — | Supporting module | .claude/ (stays: Claude Code) |
| mcp_pretool.py | Python | PreToolUse hook for every MCP tool (settings.json matcher "mcp__.*"). | ″ | — | Supporting module | .claude/ (stays: Claude Code) |

#### `.claude/hooks/tests/`

| File | Type | Responsibility | Use case | Key internal deps | Entry point | Suggested category |
|---|---|---|---|---|---|---|
| test_hooks.py | Python | The project's Claude Code hooks (.claude/hooks/). | ″ | — | Supporting module | .claude/ (stays: Claude Code) |

#### `.claude/runs/.pace/`

| File | Type | Responsibility | Use case | Key internal deps | Entry point | Suggested category |
|---|---|---|---|---|---|---|
| cm-market | — | MCP pacing state written by the pre-tool hook (gitignored). | ″ | — | — | .claude/ (stays: Claude Code) |
| nse-bhavcopy | — | MCP pacing state written by the pre-tool hook (gitignored). | ″ | — | — | .claude/ (stays: Claude Code) |

#### `.claude/skills/full-analysis-pipeline/`

| File | Type | Responsibility | Use case | Key internal deps | Entry point | Suggested category |
|---|---|---|---|---|---|---|
| SKILL.md | Markdown | Claude Code skill: Full analysis pipeline | ″ | — | — | .claude/ (stays: Claude Code) |

#### `.claude/skills/mcp-retrieval/`

| File | Type | Responsibility | Use case | Key internal deps | Entry point | Suggested category |
|---|---|---|---|---|---|---|
| SKILL.md | Markdown | Claude Code skill: NSE MCP retrieval | ″ | — | — | .claude/ (stays: Claude Code) |

#### `docs/architecture/`

| File | Type | Responsibility | Use case | Key internal deps | Entry point | Suggested category |
|---|---|---|---|---|---|---|
| agent-orchestration.md | Markdown | Doc: Agent orchestration (Claude Code, Phase 3 of the Claude migration) | ″ | — | — | docs/ (stays) |

#### `docs/claude-migration/`

| File | Type | Responsibility | Use case | Key internal deps | Entry point | Suggested category |
|---|---|---|---|---|---|---|
| FINDINGS.md | Markdown | Doc: Findings (2026-12-05) | ″ | — | — | docs/ (stays) |
| METRICS.md | Markdown | Doc: Metrics (2026-12-05) | ″ | — | — | docs/ (stays) |
| README.md | Markdown | Doc: Claude migration: working record | ″ | — | — | docs/ (stays) |
| STATUS.md | Markdown | Doc: Status (2026-12-06) | ″ | — | — | docs/ (stays) |

#### `docs/development/`

| File | Type | Responsibility | Use case | Key internal deps | Entry point | Suggested category |
|---|---|---|---|---|---|---|
| rollback-runbook.md | Markdown | Doc: Rollback runbook (Claude migration) | ″ | — | — | docs/ (stays) |
| session-handoff-template.md | Markdown | Doc: Session handoff template | ″ | — | — | docs/ (stays) |

#### `containers/`

| File | Type | Responsibility | Use case | Key internal deps | Entry point | Suggested category |
|---|---|---|---|---|---|---|
| docker-compose.yml | YAML | Postgres (pgvector pg16), Redis 7 and MinIO containers with host ports 5434/6380/9092. | ″ | — | — | containers/ (stays) |

#### `Important md files/`

| File | Type | Responsibility | Use case | Key internal deps | Entry point | Suggested category |
|---|---|---|---|---|---|---|
| AGENTS.md | Markdown | Spec/brief: Agents — AI Fundamental Analysis Platform | ″ | — | — | docs/specs/ (move with link updates) |
| ARCHITECTURE.md | Markdown | Spec/brief: Architecture — AI Fundamental Analysis Platform | ″ | — | — | docs/specs/ (move with link updates) |
| Annual_Report_Fetching_Extraction_Engine.md | Markdown | Spec/brief: Fundamental Screener — Annual Report Fetching & Extraction Engine | ″ | — | — | docs/specs/ (move with link updates) |
| Architecture v2 chatgpt.md | Markdown | Spec/brief: 2. Don't build one giant MCP server internally | ″ | — | — | docs/specs/ (move with link updates) |
| Banking.md | Markdown | Spec/brief: 2. Banking-specific data that Screener does NOT adequately provide | ″ | — | — | docs/specs/ (move with link updates) |
| Bollinger band.md | Markdown | Spec/brief: Implement a Multi-Timeframe Bollinger Bands Screener in My Existing Technical Screener | ″ | — | — | docs/specs/ (move with link updates) |
| Deep business analysis.md | Markdown | Spec/brief: What the new system needs to extract | ″ | — | — | docs/specs/ (move with link updates) |
| IT.md | Markdown | Spec/brief: IT Sector Fundamental Screener Specification | ″ | — | — | docs/specs/ (move with link updates) |
| Jyothylabs report analysis.md | Markdown | Spec/brief: Verification of Jyothy Labs Equity Research Report – Analytical Review | ″ | — | — | docs/specs/ (move with link updates) |
| LLM_Usage_Reference.md | Markdown | Spec/brief: LLM Usage Reference | ″ | — | — | docs/specs/ (move with link updates) |
| PROMPT.md | Markdown | Spec/brief: MASTER IMPLEMENTATION PROMPT | ″ | — | — | docs/specs/ (move with link updates) |
| Pdf comparison.md | Markdown | Spec/brief: Exactly. We shouldn't turn this into a complete redevelopment project. | ″ | — | — | docs/specs/ (move with link updates) |
| Pdf upgrade.md | Markdown | Spec/brief: Lenskart Fundamental Analysis PDF — Upgrade Plan | ″ | — | — | docs/specs/ (move with link updates) |
| Quarterly_Report_Fetching_Extraction_Engine.md | Markdown | Spec/brief: Fundamental Screener — Recent Quarterly Report Fetching & Extraction Engine | ″ | — | — | docs/specs/ (move with link updates) |
| Summary.md | Markdown | Spec/brief: Llama Report Interpretation & Rendering Architecture | ″ | — | — | docs/specs/ (move with link updates) |
| account_change.md | Markdown | Spec/brief: Account Change — Session Handoff Notes | ″ | — | — | docs/specs/ (move with link updates) |
| balance_sheet_analysis_engine_consolidated.md | Markdown | Spec/brief: Fundamental Screener — Balance Sheet Analysis Engine | ″ | — | — | docs/specs/ (move with link updates) |
| cash_flow_analysis_engine_standalone.md | Markdown | Spec/brief: Fundamental Screener — Cash Flow Analysis Engine | ″ | — | — | docs/specs/ (move with link updates) |
| concall_intelligence_analysis_system.md | Markdown | Spec/brief: Concall Intelligence & Management Guidance Analysis System | ″ | — | — | docs/specs/ (move with link updates) |
| daily_market_intelligence.md | Markdown | Spec/brief: Daily Market Intelligence | ″ | — | — | docs/specs/ (move with link updates) |
| data_sources_research_and_plan.md | Markdown | Spec/brief: Data sources for Kishore Stock Screener — research and plan | ″ | — | — | docs/specs/ (move with link updates) |
| editorial_report_audit_and_plan.md | Markdown | Spec/brief: Editorial report: audit and enhancement plan (ADANIPORTS reference) | ″ | — | — | docs/specs/ (move with link updates) |
| fundamental_pl_analysis_engine_spec.md | Markdown | Spec/brief: Fundamental P&L Analysis Engine --- Implementation Specification | ″ | — | — | docs/specs/ (move with link updates) |
| indianapi.md | Markdown | Spec/brief: Indian Stock Exchange API Documentation | ″ | — | — | docs/specs/ (move with link updates) |
| investment_convergence_audit_and_plan.md | Markdown | Spec/brief: Investment Convergence: audit and plan | ″ | — | — | docs/specs/ (move with link updates) |
| market_structure_audit_and_plan.md | Markdown | Spec/brief: Market Structure & Breadth: audit and plan | ″ | — | — | docs/specs/ (move with link updates) |
| pdf generation upgrade.md | Markdown | Spec/brief: FUNDAMENTAL SCREENER — PDF DESIGN SYSTEM UPGRADE | ″ | — | — | docs/specs/ (move with link updates) |
| pdf generation.md | Markdown | Spec/brief: Fundamental Screener — Premium Equity Research Report & PDF Engine | ″ | — | — | docs/specs/ (move with link updates) |
| profit_loss_analysis_system.md | Markdown | Spec/brief: Profit & Loss Analysis System | ″ | — | — | docs/specs/ (move with link updates) |
| stage_screener_methodology.md | Markdown | Spec/brief: Stage Screener: method, data and test results | ″ | — | — | docs/specs/ (move with link updates) |
| stock_quality_framework_implementation.md | Markdown | Spec/brief: Stock Quality framework — how it is implemented | ″ | — | — | docs/specs/ (move with link updates) |
| stock_quality_portfolio_replacement_agent_framework.md | Markdown | Spec/brief: Stock Quality & Portfolio Replacement Agent Framework | ″ | — | — | docs/specs/ (move with link updates) |
| trendline_pressure_design.md | Markdown | Spec/brief: Trendline Pressure: technical design | ″ | — | — | docs/specs/ (move with link updates) |

#### `Important md files/Sector analysis framework/`

| File | Type | Responsibility | Use case | Key internal deps | Entry point | Suggested category |
|---|---|---|---|---|---|---|
| Commodities_Chemicals_Analysis_Framework.md | Markdown | Spec/brief: Chemicals — Fundamental Analysis Framework | ″ | — | — | docs/specs/ (move with link updates) |
| Commodities_Construction_Materials_Analysis.md | Markdown | Spec/brief: Construction Materials — Fundamental Analysis Framework | ″ | — | — | docs/specs/ (move with link updates) |
| Commodities_Forest_Materials_Analysis.md | Markdown | Spec/brief: Forest Materials — Fundamental Analysis Framework | ″ | — | — | docs/specs/ (move with link updates) |
| Commodities_Metals_and_Mining_Analysis_Framework.md | Markdown | Spec/brief: Metals & Mining — Fundamental Analysis Framework | ″ | — | — | docs/specs/ (move with link updates) |
| Consumer_Discretionary_Automobile_and_Auto_Components_Analysis.md | Markdown | Spec/brief: Consumer Discretionary → Automobile and Auto Components — Fundamental Analysis Framework | ″ | — | — | docs/specs/ (move with link updates) |
| Consumer_Discretionary_Consumer_Durables_Analysis.md | Markdown | Spec/brief: Consumer Discretionary → Consumer Durables — Fundamental Analysis Framework | ″ | — | — | docs/specs/ (move with link updates) |
| Consumer_Discretionary_Consumer_Services_Analysis.md | Markdown | Spec/brief: Consumer Discretionary — Consumer Services — Fundamental Analysis Framework | ″ | — | — | docs/specs/ (move with link updates) |
| Consumer_Discretionary_Media_Entertainment_and_Publication_Analysis.md | Markdown | Spec/brief: Consumer Discretionary → Media, Entertainment & Publication — Fundamental Analysis Framework | ″ | — | — | docs/specs/ (move with link updates) |
| Consumer_Discretionary_Realty_Analysis.md | Markdown | Spec/brief: Consumer Discretionary → Realty — Fundamental Analysis Framework | ″ | — | — | docs/specs/ (move with link updates) |
| Consumer_Discretionary_Textiles_Analysis.md | Markdown | Spec/brief: Consumer Discretionary — Textiles — Fundamental Analysis Framework | ″ | — | — | docs/specs/ (move with link updates) |
| Diversified_Diversified_Analysis.md | Markdown | Spec/brief: Diversified → Diversified — Fundamental Analysis Framework | ″ | — | — | docs/specs/ (move with link updates) |
| Energy_Oil_Gas_and_Consumable_Fuels_Analysis.md | Markdown | Spec/brief: Energy → Oil, Gas & Consumable Fuels — Fundamental Analysis Framework | ″ | — | — | docs/specs/ (move with link updates) |
| FMCG_Fast_Moving_Consumer_Goods_Analysis.md | Markdown | Spec/brief: FMCG → Fast Moving Consumer Goods — Fundamental Analysis Framework | ″ | — | — | docs/specs/ (move with link updates) |
| Financial_Services_Analysis_Framework.md | Markdown | Spec/brief: Financial Services — Fundamental Analysis Framework | ″ | — | — | docs/specs/ (move with link updates) |
| Healthcare_Healthcare_Analysis.md | Markdown | Spec/brief: Healthcare → Healthcare — Fundamental Analysis Framework | ″ | — | — | docs/specs/ (move with link updates) |
| Industrials_Capital_Goods_Analysis.md | Markdown | Spec/brief: Industrials → Capital Goods — Fundamental Analysis Framework | ″ | — | — | docs/specs/ (move with link updates) |
| Industrials_Construction_Analysis.md | Markdown | Spec/brief: Industrials → Construction — Fundamental Analysis Framework | ″ | — | — | docs/specs/ (move with link updates) |
| Information_Technology_Information_Technology_Analysis.md | Markdown | Spec/brief: Information Technology → Information Technology — Fundamental Analysis Framework | ″ | — | — | docs/specs/ (move with link updates) |
| Services_Services_Analysis.md | Markdown | Spec/brief: Services → Services — Fundamental Analysis Framework | ″ | — | — | docs/specs/ (move with link updates) |
| Telecommunication_Telecommunication_Analysis.md | Markdown | Spec/brief: Telecommunication → Telecommunication — Fundamental Analysis Framework | ″ | — | — | docs/specs/ (move with link updates) |
| Utilities_Power_Analysis.md | Markdown | Spec/brief: Utilities → Power — Fundamental Analysis Framework | ″ | — | — | docs/specs/ (move with link updates) |
| Utilities_Utilities_Analysis.md | Markdown | Spec/brief: Utilities → Utilities — Fundamental Analysis Framework | ″ | — | — | docs/specs/ (move with link updates) |

#### `Important md files/Technical screener/`

| File | Type | Responsibility | Use case | Key internal deps | Entry point | Suggested category |
|---|---|---|---|---|---|---|
| ARCHITECTURE.md | Markdown | Spec/brief: Architecture — Stock Screener | ″ | — | — | docs/specs/ (move with link updates) |
| CLAUDE (original Stock screener).md | Markdown | Spec/brief: Stock Screener — Claude Instructions | ″ | — | — | docs/specs/ (move with link updates) |
| DECISIONS.md | Markdown | Spec/brief: Architectural Decisions | ″ | — | — | docs/specs/ (move with link updates) |
| DEVELOPMENT_STATUS.md | Markdown | Spec/brief: Development Status | ″ | — | — | docs/specs/ (move with link updates) |
| IMPLEMENTATION_PLAN.md | Markdown | Spec/brief: Implementation Plan — Indian Stock Screener | ″ | — | — | docs/specs/ (move with link updates) |
| Instructions.md | Markdown | Spec/brief: IMPORTANT DEVELOPMENT INSTRUCTION | ″ | — | — | docs/specs/ (move with link updates) |
| MACD indicator.md | Markdown | Spec/brief: Build a Dedicated MACD Analysis Page | ″ | — | — | docs/specs/ (move with link updates) |
| MCP_INTEGRATIONS.md | Markdown | Spec/brief: MCP Integrations | ″ | — | — | docs/specs/ (move with link updates) |
| MERGED_INTO_FUNDAMENTAL_SCREENER.md | Markdown | Spec/brief: Technical screener — where everything lives after the merge | ″ | — | — | docs/specs/ (move with link updates) |
| Nifty index data agent.md | Markdown | Spec/brief: Nifty Index Data Agent — Production Implementation Specification | ″ | — | — | docs/specs/ (move with link updates) |
| Readme.md | Markdown | Spec/brief: Indian Stock Screener — Agentic Architecture & Claude Code Specification | ″ | — | — | docs/specs/ (move with link updates) |
| Sundar anna sites & leaders.md | Markdown | Spec/brief: Gate on pure quality, then trim 101 stocks | ″ | — | — | docs/specs/ (move with link updates) |

#### `Important md files/Technical screener/explained/`

| File | Type | Responsibility | Use case | Key internal deps | Entry point | Suggested category |
|---|---|---|---|---|---|---|
| App.tsx.explained.md | Markdown | Explainer from the former standalone technical screener: frontend/src/App.tsx — Beginner Explanation | ″ | — | — | docs/specs/ (move with link updates) |
| Makefile.explained.md | Markdown | Explainer from the former standalone technical screener: backend/Makefile — Beginner Explanation | ″ | — | — | docs/specs/ (move with link updates) |
| TVScreenerPage.tsx.explained.md | Markdown | Explainer from the former standalone technical screener: frontend/src/components/TVScreenerPage.tsx — Beginner Explanation | ″ | — | — | docs/specs/ (move with link updates) |
| WHERE_TO_START.md | Markdown | Explainer from the former standalone technical screener: Where to Start Reading the Code | ″ | — | — | docs/specs/ (move with link updates) |
| agents.message_bus.py.explained.md | Markdown | Explainer from the former standalone technical screener: backend/app/agents/message_bus.py — Beginner Explanation | ″ | — | — | docs/specs/ (move with link updates) |
| agents.registry.py.explained.md | Markdown | Explainer from the former standalone technical screener: backend/app/agents/registry.py — Beginner Explanation | ″ | — | — | docs/specs/ (move with link updates) |
| alembic.migration.py.explained.md | Markdown | Explainer from the former standalone technical screener: backend/alembic/versions/0001_initial_schema.py — Beginner Explanation | ″ | — | — | docs/specs/ (move with link updates) |
| chat_agent.py.explained.md | Markdown | Explainer from the former standalone technical screener: backend/app/agents/chat_agent.py — Beginner Explanation | ″ | — | — | docs/specs/ (move with link updates) |
| chat_service.py.explained.md | Markdown | Explainer from the former standalone technical screener: backend/app/services/chat_service.py — Beginner Explanation | ″ | — | — | docs/specs/ (move with link updates) |
| classification_agent.py.explained.md | Markdown | Explainer from the former standalone technical screener: backend/app/agents/classification_agent.py — Beginner Explanation | ″ | — | — | docs/specs/ (move with link updates) |
| classification_service.py.explained.md | Markdown | Explainer from the former standalone technical screener: backend/app/services/classification_service.py — Beginner Explanation | ″ | — | — | docs/specs/ (move with link updates) |
| config.py.explained.md | Markdown | Explainer from the former standalone technical screener: backend/app/config.py — Beginner Explanation | ″ | — | — | docs/specs/ (move with link updates) |
| correlation.py.explained.md | Markdown | Explainer from the former standalone technical screener: backend/app/middleware/correlation.py — Beginner Explanation | ″ | — | — | docs/specs/ (move with link updates) |
| database.client.py.explained.md | Markdown | Explainer from the former standalone technical screener: backend/app/infrastructure/database/client.py — Beginner Explanation | ″ | — | — | docs/specs/ (move with link updates) |
| database.models.py.explained.md | Markdown | Explainer from the former standalone technical screener: backend/app/infrastructure/database/models.py — Beginner Explanation | ″ | — | — | docs/specs/ (move with link updates) |
| divergence.engine.py.explained.md | Markdown | Explainer from the former standalone technical screener: backend/app/divergence/engine.py — Beginner Explanation | ″ | — | — | docs/specs/ (move with link updates) |
| docker-compose.yml.explained.md | Markdown | Explainer from the former standalone technical screener: docker-compose.yml — Beginner Explanation | ″ | — | — | docs/specs/ (move with link updates) |
| env.example.explained.md | Markdown | Explainer from the former standalone technical screener: .env.example — Beginner Explanation | ″ | — | — | docs/specs/ (move with link updates) |
| errors.py.explained.md | Markdown | Explainer from the former standalone technical screener: backend/app/shared/errors.py — Beginner Explanation | ″ | — | — | docs/specs/ (move with link updates) |
| explanation_agent.py.explained.md | Markdown | Explainer from the former standalone technical screener: backend/app/agents/explanation_agent.py — Beginner Explanation | ″ | — | — | docs/specs/ (move with link updates) |
| frontend.package.json.explained.md | Markdown | Explainer from the former standalone technical screener: frontend/package.json — Beginner Explanation | ″ | — | — | docs/specs/ (move with link updates) |
| frontend.tsconfig.json.explained.md | Markdown | Explainer from the former standalone technical screener: frontend/tsconfig.json — Beginner Explanation | ″ | — | — | docs/specs/ (move with link updates) |
| fundamental_agent.py.explained.md | Markdown | Explainer from the former standalone technical screener: backend/app/agents/fundamental_agent.py — Beginner Explanation | ″ | — | — | docs/specs/ (move with link updates) |
| generate_tv_fields.py.explained.md | Markdown | Explainer from the former standalone technical screener: backend/scripts/generate_tv_fields.py — Beginner Explanation | ″ | — | — | docs/specs/ (move with link updates) |
| health.py.explained.md | Markdown | Explainer from the former standalone technical screener: backend/app/routes/health.py — Beginner Explanation | ″ | — | — | docs/specs/ (move with link updates) |
| index.css.explained.md | Markdown | Explainer from the former standalone technical screener: frontend/src/index.css — Beginner Explanation | ″ | — | — | docs/specs/ (move with link updates) |
| index.html.explained.md | Markdown | Explainer from the former standalone technical screener: frontend/index.html — Beginner Explanation | ″ | — | — | docs/specs/ (move with link updates) |
| indicators.py.explained.md | Markdown | Explainer from the former standalone technical screener: backend/app/indicators/ — Beginner Explanation | ″ | — | — | docs/specs/ (move with link updates) |
| indicators.registry.py.explained.md | Markdown | Explainer from the former standalone technical screener: backend/app/indicators/registry.py — Beginner Explanation | ″ | — | — | docs/specs/ (move with link updates) |
| llm.factory.py.explained.md | Markdown | Explainer from the former standalone technical screener: backend/app/llm/factory.py — Beginner Explanation | ″ | — | — | docs/specs/ (move with link updates) |
| llm.gpt_oss.py.explained.md | Markdown | Explainer from the former standalone technical screener: backend/app/llm/providers/gpt_oss.py — Beginner Explanation | ″ | — | — | docs/specs/ (move with link updates) |
| llm.types.py.explained.md | Markdown | Explainer from the former standalone technical screener: backend/app/llm/types.py — Beginner Explanation | ″ | — | — | docs/specs/ (move with link updates) |
| logger.py.explained.md | Markdown | Explainer from the former standalone technical screener: backend/app/logger.py — Beginner Explanation | ″ | — | — | docs/specs/ (move with link updates) |
| macd.engine.py.explained.md | Markdown | Explainer from the former standalone technical screener: backend/app/macd/engine.py — Beginner Explanation | ″ | — | — | docs/specs/ (move with link updates) |
| macd.py.explained.md | Markdown | Explainer from the former standalone technical screener: backend/app/indicators/plugins/macd.py — Beginner Explanation | ″ | — | — | docs/specs/ (move with link updates) |
| macd_service.py.explained.md | Markdown | Explainer from the former standalone technical screener: backend/app/services/macd_service.py — Beginner Explanation | ″ | — | — | docs/specs/ (move with link updates) |
| main.py.explained.md | Markdown | Explainer from the former standalone technical screener: backend/app/main.py — Beginner Explanation | ″ | — | — | docs/specs/ (move with link updates) |
| main.tsx.explained.md | Markdown | Explainer from the former standalone technical screener: frontend/src/main.tsx — Beginner Explanation | ″ | — | — | docs/specs/ (move with link updates) |
| market_data.py.explained.md | Markdown | Explainer from the former standalone technical screener: backend/app/data/market_data.py — Beginner Explanation | ″ | — | — | docs/specs/ (move with link updates) |
| market_data_agent.py.explained.md | Markdown | Explainer from the former standalone technical screener: backend/app/agents/market_data_agent.py — Beginner Explanation | ″ | — | — | docs/specs/ (move with link updates) |
| mcp.kite.py.explained.md | Markdown | Explainer from the former standalone technical screener: backend/app/mcp/adapters/kite.py — Beginner Explanation | ″ | — | — | docs/specs/ (move with link updates) |
| mcp.registry.py.explained.md | Markdown | Explainer from the former standalone technical screener: backend/app/mcp/registry.py — Beginner Explanation | ″ | — | — | docs/specs/ (move with link updates) |
| mcp.types.py.explained.md | Markdown | Explainer from the former standalone technical screener: backend/app/mcp/types.py — Beginner Explanation | ″ | — | — | docs/specs/ (move with link updates) |
| models.py.explained.md | Markdown | Explainer from the former standalone technical screener: backend/app/infrastructure/database/models.py — Beginner Explanation | ″ | — | — | docs/specs/ (move with link updates) |
| nifty_index_agent.py.explained.md | Markdown | Explainer from the former standalone technical screener: backend/app/agents/nifty_index_agent.py — Beginner Explanation | ″ | — | — | docs/specs/ (move with link updates) |
| nifty_index_ingestion_service.py.explained.md | Markdown | Explainer from the former standalone technical screener: backend/app/services/nifty_index_ingestion_service.py — Beginner Explanation | ″ | — | — | docs/specs/ (move with link updates) |
| nifty_refresh_service.py.explained.md | Markdown | Explainer from the former standalone technical screener: backend/app/services/nifty_refresh_service.py — Beginner Explanation | ″ | — | — | docs/specs/ (move with link updates) |
| pyproject.toml.explained.md | Markdown | Explainer from the former standalone technical screener: backend/pyproject.toml — Beginner Explanation | ″ | — | — | docs/specs/ (move with link updates) |
| redis.client.py.explained.md | Markdown | Explainer from the former standalone technical screener: backend/app/infrastructure/redis/client.py — Beginner Explanation | ″ | — | — | docs/specs/ (move with link updates) |
| research_agent.py.explained.md | Markdown | Explainer from the former standalone technical screener: backend/app/agents/research_agent.py — Beginner Explanation | ″ | — | — | docs/specs/ (move with link updates) |
| routes.admin.py.explained.md | Markdown | Explainer from the former standalone technical screener: backend/app/routes/admin.py — Beginner Explanation | ″ | — | — | docs/specs/ (move with link updates) |
| routes.chat.py.explained.md | Markdown | Explainer from the former standalone technical screener: backend/app/routes/chat.py — Beginner Explanation | ″ | — | — | docs/specs/ (move with link updates) |
| routes.explain.py.explained.md | Markdown | Explainer from the former standalone technical screener: backend/app/routes/explain.py — Beginner Explanation | ″ | — | — | docs/specs/ (move with link updates) |
| routes.fundamentals.py.explained.md | Markdown | Explainer from the former standalone technical screener: backend/app/routes/fundamentals.py — Beginner Explanation | ″ | — | — | docs/specs/ (move with link updates) |
| routes.macd.py.explained.md | Markdown | Explainer from the former standalone technical screener: backend/app/routes/macd.py — Beginner Explanation | ″ | — | — | docs/specs/ (move with link updates) |
| routes.nifty_index.py.explained.md | Markdown | Explainer from the former standalone technical screener: backend/app/routes/nifty_index.py — Beginner Explanation | ″ | — | — | docs/specs/ (move with link updates) |
| routes.quotes.py.explained.md | Markdown | Explainer from the former standalone technical screener: backend/app/routes/quotes.py — Beginner Explanation | ″ | — | — | docs/specs/ (move with link updates) |
| routes.rsi_divergence.py.explained.md | Markdown | Explainer from the former standalone technical screener: backend/app/routes/rsi_divergence.py — Beginner Explanation | ″ | — | — | docs/specs/ (move with link updates) |
| routes.rsi_momentum.py.explained.md | Markdown | Explainer from the former standalone technical screener: backend/app/routes/rsi_momentum.py — Beginner Explanation | ″ | — | — | docs/specs/ (move with link updates) |
| routes.stocks.py.explained.md | Markdown | Explainer from the former standalone technical screener: backend/app/routes/stocks.py — Beginner Explanation | ″ | — | — | docs/specs/ (move with link updates) |
| routes.tv_screener.py.explained.md | Markdown | Explainer from the former standalone technical screener: backend/app/routes/tv_screener.py — Beginner Explanation | ″ | — | — | docs/specs/ (move with link updates) |
| routes.universes.py.explained.md | Markdown | Explainer from the former standalone technical screener: backend/app/routes/universes.py — Beginner Explanation | ″ | — | — | docs/specs/ (move with link updates) |
| rsi_divergence_service.py.explained.md | Markdown | Explainer from the former standalone technical screener: backend/app/services/rsi_divergence_service.py — Beginner Explanation | ″ | — | — | docs/specs/ (move with link updates) |
| rsi_momentum.py.explained.md | Markdown | Explainer from the former standalone technical screener: backend/app/indicators/plugins/rsi_momentum.py — Beginner Explanation | ″ | — | — | docs/specs/ (move with link updates) |
| rsi_momentum_service.py.explained.md | Markdown | Explainer from the former standalone technical screener: backend/app/services/rsi_momentum_service.py — Beginner Explanation | ″ | — | — | docs/specs/ (move with link updates) |
| schemas.py.explained.md | Markdown | Explainer from the former standalone technical screener: backend/app/shared/schemas.py — Beginner Explanation | ″ | — | — | docs/specs/ (move with link updates) |
| scoring.engine.py.explained.md | Markdown | Explainer from the former standalone technical screener: backend/app/scoring/engine.py — Beginner Explanation | ″ | — | — | docs/specs/ (move with link updates) |
| scoring_agent.py.explained.md | Markdown | Explainer from the former standalone technical screener: backend/app/agents/scoring_agent.py — Beginner Explanation | ″ | — | — | docs/specs/ (move with link updates) |
| screening.dsl.py.explained.md | Markdown | Explainer from the former standalone technical screener: backend/app/screening/dsl.py — Beginner Explanation | ″ | — | — | docs/specs/ (move with link updates) |
| screening_service.py.explained.md | Markdown | Explainer from the former standalone technical screener: backend/app/services/screening_service.py — Beginner Explanation | ″ | — | — | docs/specs/ (move with link updates) |
| seed_stocks.py.explained.md | Markdown | Explainer from the former standalone technical screener: backend/scripts/seed_stocks.py — Beginner Explanation | ″ | — | — | docs/specs/ (move with link updates) |
| shared.types.py.explained.md | Markdown | Explainer from the former standalone technical screener: backend/app/shared/types.py — Beginner Explanation | ″ | — | — | docs/specs/ (move with link updates) |
| shared.utils.py.explained.md | Markdown | Explainer from the former standalone technical screener: backend/app/shared/utils.py — Beginner Explanation | ″ | — | — | docs/specs/ (move with link updates) |
| stock_index_classification_service.py.explained.md | Markdown | Explainer from the former standalone technical screener: backend/app/services/stock_index_classification_service.py — Beginner Explanation | ″ | — | — | docs/specs/ (move with link updates) |
| stock_seed_loader.py.explained.md | Markdown | Explainer from the former standalone technical screener: backend/app/services/stock_seed_loader.py — Beginner Explanation | ″ | — | — | docs/specs/ (move with link updates) |
| tailwind.config.js.explained.md | Markdown | Explainer from the former standalone technical screener: frontend/tailwind.config.js — Beginner Explanation | ″ | — | — | docs/specs/ (move with link updates) |
| tradingview_screener.__init__.py.explained.md | Markdown | Explainer from the former standalone technical screener: backend/app/tradingview_screener/__init__.py — Beginner Explanation | ″ | — | — | docs/specs/ (move with link updates) |
| tradingview_screener.column.py.explained.md | Markdown | Explainer from the former standalone technical screener: backend/app/tradingview_screener/column.py — Beginner Explanation | ″ | — | — | docs/specs/ (move with link updates) |
| tradingview_screener.models.py.explained.md | Markdown | Explainer from the former standalone technical screener: backend/app/tradingview_screener/models.py — Beginner Explanation | ″ | — | — | docs/specs/ (move with link updates) |
| tradingview_screener.query.py.explained.md | Markdown | Explainer from the former standalone technical screener: backend/app/tradingview_screener/query.py — Beginner Explanation | ″ | — | — | docs/specs/ (move with link updates) |
| tradingview_screener.screeners.py.explained.md | Markdown | Explainer from the former standalone technical screener: backend/app/tradingview_screener/screeners.py — Beginner Explanation | ″ | — | — | docs/specs/ (move with link updates) |
| tradingview_screener.util.py.explained.md | Markdown | Explainer from the former standalone technical screener: backend/app/tradingview_screener/util.py — Beginner Explanation | ″ | — | — | docs/specs/ (move with link updates) |
| tv_screener_service.py.explained.md | Markdown | Explainer from the former standalone technical screener: backend/app/services/tv_screener_service.py — Beginner Explanation | ″ | — | — | docs/specs/ (move with link updates) |
| universe_agent.py.explained.md | Markdown | Explainer from the former standalone technical screener: backend/app/agents/universe_agent.py — Beginner Explanation | ″ | — | — | docs/specs/ (move with link updates) |
| vite.config.ts.explained.md | Markdown | Explainer from the former standalone technical screener: frontend/vite.config.ts — Beginner Explanation | ″ | — | — | docs/specs/ (move with link updates) |
| volume_strength.py.explained.md | Markdown | Explainer from the former standalone technical screener: backend/app/indicators/plugins/volume_strength.py — Beginner Explanation | ″ | — | — | docs/specs/ (move with link updates) |

#### `Important md files/Technical screener/tradingview_fields/`

| File | Type | Responsibility | Use case | Key internal deps | Entry point | Suggested category |
|---|---|---|---|---|---|---|
| README.md | Markdown | TradingView field reference (source of the field catalogs). | ″ | — | — | docs/specs/ (move with link updates) |
| bond.md | Markdown | TradingView field reference (source of the field catalogs). | ″ | — | — | docs/specs/ (move with link updates) |
| bonds.md | Markdown | TradingView field reference (source of the field catalogs). | ″ | — | — | docs/specs/ (move with link updates) |
| cfd.md | Markdown | TradingView field reference (source of the field catalogs). | ″ | — | — | docs/specs/ (move with link updates) |
| coin.md | Markdown | TradingView field reference (source of the field catalogs). | ″ | — | — | docs/specs/ (move with link updates) |
| crypto.md | Markdown | TradingView field reference (source of the field catalogs). | ″ | — | — | docs/specs/ (move with link updates) |
| economics2.md | Markdown | TradingView field reference (source of the field catalogs). | ″ | — | — | docs/specs/ (move with link updates) |
| forex.md | Markdown | TradingView field reference (source of the field catalogs). | ″ | — | — | docs/specs/ (move with link updates) |
| futures.md | Markdown | TradingView field reference (source of the field catalogs). | ″ | — | — | docs/specs/ (move with link updates) |
| options.md | Markdown | TradingView field reference (source of the field catalogs). | ″ | — | — | docs/specs/ (move with link updates) |
| stocks.md | Markdown | TradingView field reference (source of the field catalogs). | ″ | — | — | docs/specs/ (move with link updates) |

#### `Screener website/openscreener/`

| File | Type | Responsibility | Use case | Key internal deps | Entry point | Suggested category |
|---|---|---|---|---|---|---|
| .gitignore | — | openscreener (Screener.in scraper) source/test: .gitignore | ″ | — | — | stays until openscreener is a declared dependency (editable install points here) |
| LICENSE | — | openscreener (Screener.in scraper) source/test: LICENSE | ″ | — | — | stays until openscreener is a declared dependency (editable install points here) |
| README.md | Markdown | openscreener (Screener.in scraper) source/test: openscreener | ″ | — | — | stays until openscreener is a declared dependency (editable install points here) |
| pyproject.toml | TOML | openscreener (Screener.in scraper) source/test: pyproject.toml | ″ | — | — | stays until openscreener is a declared dependency (editable install points here) |

#### `Screener website/openscreener/src/openscreener/`

| File | Type | Responsibility | Use case | Key internal deps | Entry point | Suggested category |
|---|---|---|---|---|---|---|
| __init__.py | Python | openscreener (Screener.in scraper) source/test: Public package interface for openscreener. | ″ | .batch_stock, .index, .scraper, .stock | Supporting module | stays until openscreener is a declared dependency (editable install points here) |
| batch_stock.py | Python | openscreener (Screener.in scraper) source/test: Batch stock fetching API. | ″ | .scraper, .stock | Supporting module | stays until openscreener is a declared dependency (editable install points here) |
| exceptions.py | Python | openscreener (Screener.in scraper) source/test: Project-specific exceptions. | ″ | — | Supporting module | stays until openscreener is a declared dependency (editable install points here) |
| index.py | Python | openscreener (Screener.in scraper) source/test: Public index API. | ″ | .stock | Supporting module | stays until openscreener is a declared dependency (editable install points here) |
| scraper.py | Python | openscreener (Screener.in scraper) source/test: HTML loaders for live usage. | ″ | .exceptions | Supporting module | stays until openscreener is a declared dependency (editable install points here) |
| screener.py | Python | openscreener (Screener.in scraper) source/test: Compatibility exports for the public API. | ″ | .batch_stock, .index, .stock | Supporting module | stays until openscreener is a declared dependency (editable install points here) |
| stock.py | Python | openscreener (Screener.in scraper) source/test: Public stock API. | ″ | .batch_stock, .exceptions, .parsers, .scraper | Supporting module | stays until openscreener is a declared dependency (editable install points here) |

#### `Screener website/openscreener/src/openscreener/parsers/`

| File | Type | Responsibility | Use case | Key internal deps | Entry point | Suggested category |
|---|---|---|---|---|---|---|
| __init__.py | Python | openscreener (Screener.in scraper) source/test: Parser entrypoints for Screener sections. | ″ | .balance_sheet_parser, .cash_flow_parser, .index_parser, .peers_parser, .profit_loss_parser, .pros_cons_parser +4 | Supporting module | stays until openscreener is a declared dependency (editable install points here) |
| _helpers.py | Python | openscreener (Screener.in scraper) source/test: Shared parsing helpers for Screener sections. | ″ | ._html | Supporting module | stays until openscreener is a declared dependency (editable install points here) |
| _html.py | Python | openscreener (Screener.in scraper) source/test: Minimal HTML tree helpers built on the standard library. | ″ | — | Supporting module | stays until openscreener is a declared dependency (editable install points here) |
| balance_sheet_parser.py | Python | openscreener (Screener.in scraper) source/test: Parser for balance sheet statements. | ″ | ._helpers | Supporting module | stays until openscreener is a declared dependency (editable install points here) |
| cash_flow_parser.py | Python | openscreener (Screener.in scraper) source/test: Parser for cash flow statements. | ″ | ._helpers | Supporting module | stays until openscreener is a declared dependency (editable install points here) |
| index_parser.py | Python | openscreener (Screener.in scraper) source/test: Parsers for Screener index pages. | ″ | ._helpers | Supporting module | stays until openscreener is a declared dependency (editable install points here) |
| peers_parser.py | Python | openscreener (Screener.in scraper) source/test: Parser for the Screener peers section. | ″ | ._helpers | Supporting module | stays until openscreener is a declared dependency (editable install points here) |
| profit_loss_parser.py | Python | openscreener (Screener.in scraper) source/test: Parser for profit and loss statements. | ″ | ._helpers | Supporting module | stays until openscreener is a declared dependency (editable install points here) |
| pros_cons_parser.py | Python | openscreener (Screener.in scraper) source/test: Parser for the Screener analysis section. | ″ | ._helpers | Supporting module | stays until openscreener is a declared dependency (editable install points here) |
| quarterly_parser.py | Python | openscreener (Screener.in scraper) source/test: Parser for quarterly results. | ″ | ._helpers | Supporting module | stays until openscreener is a declared dependency (editable install points here) |
| ratios_parser.py | Python | openscreener (Screener.in scraper) source/test: Parser for ratios. | ″ | ._helpers | Supporting module | stays until openscreener is a declared dependency (editable install points here) |
| shareholding_parser.py | Python | openscreener (Screener.in scraper) source/test: Parser for shareholding data. | ″ | ._helpers | Supporting module | stays until openscreener is a declared dependency (editable install points here) |
| summary_parser.py | Python | openscreener (Screener.in scraper) source/test: Parser for the Screener summary block. | ″ | ._helpers | Supporting module | stays until openscreener is a declared dependency (editable install points here) |

#### `Screener website/openscreener/tests/`

| File | Type | Responsibility | Use case | Key internal deps | Entry point | Suggested category |
|---|---|---|---|---|---|---|
| __init__.py | Python | Package marker (empty). | ″ | — | Supporting module | stays until openscreener is a declared dependency (editable install points here) |
| _support.py | Python | openscreener (Screener.in scraper) source/test: _support.py | ″ | — | Supporting module | stays until openscreener is a declared dependency (editable install points here) |
| test_batch_stock.py | Python | openscreener (Screener.in scraper) source/test: test_batch_stock.py | ″ | — | Supporting module | stays until openscreener is a declared dependency (editable install points here) |
| test_html_tree.py | Python | openscreener (Screener.in scraper) source/test: test_html_tree.py | ″ | — | Supporting module | stays until openscreener is a declared dependency (editable install points here) |
| test_index_class.py | Python | openscreener (Screener.in scraper) source/test: test_index_class.py | ″ | — | Supporting module | stays until openscreener is a declared dependency (editable install points here) |
| test_openscreener.py | Python | openscreener (Screener.in scraper) source/test: test_openscreener.py | ″ | — | Supporting module | stays until openscreener is a declared dependency (editable install points here) |
| test_parser_helpers.py | Python | openscreener (Screener.in scraper) source/test: test_parser_helpers.py | ″ | — | Supporting module | stays until openscreener is a declared dependency (editable install points here) |
| test_parsers.py | Python | openscreener (Screener.in scraper) source/test: test_parsers.py | ″ | — | Supporting module | stays until openscreener is a declared dependency (editable install points here) |
| test_scraper.py | Python | openscreener (Screener.in scraper) source/test: test_scraper.py | ″ | — | Supporting module | stays until openscreener is a declared dependency (editable install points here) |
| test_stock_methods.py | Python | openscreener (Screener.in scraper) source/test: test_stock_methods.py | ″ | — | Supporting module | stays until openscreener is a declared dependency (editable install points here) |

#### `pdf-renderer/`

| File | Type | Responsibility | Use case | Key internal deps | Entry point | Suggested category |
|---|---|---|---|---|---|---|
| .gitignore | — | Node/PDFKit equity report renderer: .gitignore. | ″ | — | — | remove with the Node PDF path, or keep outside (gitignored) |
| README.md | Markdown | Node/PDFKit equity report renderer: README.md. | ″ | — | — | remove with the Node PDF path, or keep outside (gitignored) |
| cli.ts | TypeScript | Node/PDFKit equity report renderer: CLI entry. | ″ | ./src/index, ./src/types | Supporting module | remove with the Node PDF path, or keep outside (gitignored) |
| package-lock.json | JSON | Node/PDFKit equity report renderer: package-lock.json. | ″ | — | — | remove with the Node PDF path, or keep outside (gitignored) |
| package.json | JSON | Node/PDFKit equity report renderer: package.json. | ″ | — | — | remove with the Node PDF path, or keep outside (gitignored) |
| tsconfig.json | JSON | Node/PDFKit equity report renderer: tsconfig.json. | ″ | — | — | remove with the Node PDF path, or keep outside (gitignored) |

#### `pdf-renderer/examples/`

| File | Type | Responsibility | Use case | Key internal deps | Entry point | Suggested category |
|---|---|---|---|---|---|---|
| lenskart-premium-report.pdf | PDF | Node/PDFKit equity report renderer: lenskart-premium-report.pdf. | ″ | — | — | remove with the Node PDF path, or keep outside (gitignored) |
| render-demo.ts | TypeScript | Node/PDFKit equity report renderer: render-demo.ts. | ″ | ../src/index, ../src/types | Supporting module | remove with the Node PDF path, or keep outside (gitignored) |

#### `pdf-renderer/src/`

| File | Type | Responsibility | Use case | Key internal deps | Entry point | Suggested category |
|---|---|---|---|---|---|---|
| draw.ts | TypeScript | Node/PDFKit equity report renderer: drawing primitives. | ″ | ./format, ./layout, ./types | Supporting module | remove with the Node PDF path, or keep outside (gitignored) |
| format.ts | TypeScript | Node/PDFKit equity report renderer: number formatting. | ″ | ./types | Supporting module | remove with the Node PDF path, or keep outside (gitignored) |
| index.ts | TypeScript | Node/PDFKit equity report renderer: render entry. | ″ | ./draw, ./format, ./layout, ./types | Supporting module | remove with the Node PDF path, or keep outside (gitignored) |
| layout.ts | TypeScript | Node/PDFKit equity report renderer: page layout. | ″ | — | Supporting module | remove with the Node PDF path, or keep outside (gitignored) |
| types.ts | TypeScript | Node/PDFKit equity report renderer: EquityReport JSON contract. | ″ | — | Supporting module | remove with the Node PDF path, or keep outside (gitignored) |

#### `Replit Equity-PDF-Renderer/`

| File | Type | Responsibility | Use case | Key internal deps | Entry point | Suggested category |
|---|---|---|---|---|---|---|
| .gitignore | — | Replit workspace config/file. | ″ | — | — | outside the repo (gitignored side project, unused) |
| .npmrc | — | Replit workspace config/file. | ″ | — | — | outside the repo (gitignored side project, unused) |
| .replit | — | Replit workspace config/file. | ″ | — | — | outside the repo (gitignored side project, unused) |
| .replitignore | — | Replit workspace config/file. | ″ | — | — | outside the repo (gitignored side project, unused) |
| main.py | Python | Replit workspace config/file. | ″ | — | Supporting module | outside the repo (gitignored side project, unused) |
| package.json | JSON | Replit workspace config/file. | ″ | — | — | outside the repo (gitignored side project, unused) |
| pnpm-lock.yaml | YAML | Replit workspace config/file. | ″ | — | — | outside the repo (gitignored side project, unused) |
| pnpm-workspace.yaml | YAML | Replit workspace config/file. | ″ | — | — | outside the repo (gitignored side project, unused) |
| pyproject.toml | TOML | Replit workspace config/file. | ″ | — | — | outside the repo (gitignored side project, unused) |
| replit.md | Markdown | Replit workspace config/file. | ″ | — | — | outside the repo (gitignored side project, unused) |
| tsconfig.base.json | JSON | Replit workspace config/file. | ″ | — | — | outside the repo (gitignored side project, unused) |
| tsconfig.json | JSON | Replit workspace config/file. | ″ | — | — | outside the repo (gitignored side project, unused) |
| uv.lock | Lock | Replit workspace config/file. | ″ | — | — | outside the repo (gitignored side project, unused) |

#### `Replit Equity-PDF-Renderer/.agents/`

| File | Type | Responsibility | Use case | Key internal deps | Entry point | Suggested category |
|---|---|---|---|---|---|---|
| agent_assets_metadata.toml | TOML | Replit agent memory/outputs. | ″ | — | — | outside the repo (gitignored side project, unused) |

#### `Replit Equity-PDF-Renderer/.agents/memory/`

| File | Type | Responsibility | Use case | Key internal deps | Entry point | Suggested category |
|---|---|---|---|---|---|---|
| MEMORY.md | Markdown | Replit agent memory/outputs. | ″ | — | — | outside the repo (gitignored side project, unused) |
| pdf-layout-margin-safety.md | Markdown | Replit agent memory/outputs. | ″ | — | — | outside the repo (gitignored side project, unused) |

#### `Replit Equity-PDF-Renderer/.agents/outputs/`

| File | Type | Responsibility | Use case | Key internal deps | Entry point | Suggested category |
|---|---|---|---|---|---|---|
| equity-demo-contact.png | PNG | Replit agent memory/outputs. | ″ | — | — | outside the repo (gitignored side project, unused) |

#### `Replit Equity-PDF-Renderer/.agents/outputs/equity-demo/`

| File | Type | Responsibility | Use case | Key internal deps | Entry point | Suggested category |
|---|---|---|---|---|---|---|
| page-01.png | PNG | Replit agent memory/outputs. | ″ | — | — | outside the repo (gitignored side project, unused) |
| page-02.png | PNG | Replit agent memory/outputs. | ″ | — | — | outside the repo (gitignored side project, unused) |
| page-03.png | PNG | Replit agent memory/outputs. | ″ | — | — | outside the repo (gitignored side project, unused) |
| page-04.png | PNG | Replit agent memory/outputs. | ″ | — | — | outside the repo (gitignored side project, unused) |
| page-05.png | PNG | Replit agent memory/outputs. | ″ | — | — | outside the repo (gitignored side project, unused) |
| page-06.png | PNG | Replit agent memory/outputs. | ″ | — | — | outside the repo (gitignored side project, unused) |

#### `Replit Equity-PDF-Renderer/.agents/outputs/equity-final/`

| File | Type | Responsibility | Use case | Key internal deps | Entry point | Suggested category |
|---|---|---|---|---|---|---|
| page-01.png | PNG | Replit agent memory/outputs. | ″ | — | — | outside the repo (gitignored side project, unused) |
| page-02.png | PNG | Replit agent memory/outputs. | ″ | — | — | outside the repo (gitignored side project, unused) |
| page-03.png | PNG | Replit agent memory/outputs. | ″ | — | — | outside the repo (gitignored side project, unused) |
| page-04.png | PNG | Replit agent memory/outputs. | ″ | — | — | outside the repo (gitignored side project, unused) |
| page-05.png | PNG | Replit agent memory/outputs. | ″ | — | — | outside the repo (gitignored side project, unused) |
| page-06.png | PNG | Replit agent memory/outputs. | ″ | — | — | outside the repo (gitignored side project, unused) |

#### `Replit Equity-PDF-Renderer/artifacts/api-server/`

| File | Type | Responsibility | Use case | Key internal deps | Entry point | Suggested category |
|---|---|---|---|---|---|---|
| .tsbuildinfo | — | Replit app artifact (api-server/.tsbuildinfo). | ″ | — | — | outside the repo (gitignored side project, unused) |
| build.mjs | MJS | Replit app artifact (api-server/build.mjs). | ″ | — | — | outside the repo (gitignored side project, unused) |
| package.json | JSON | Replit app artifact (api-server/package.json). | ″ | — | — | outside the repo (gitignored side project, unused) |
| tsconfig.json | JSON | Replit app artifact (api-server/tsconfig.json). | ″ | — | — | outside the repo (gitignored side project, unused) |

#### `Replit Equity-PDF-Renderer/artifacts/api-server/.replit-artifact/`

| File | Type | Responsibility | Use case | Key internal deps | Entry point | Suggested category |
|---|---|---|---|---|---|---|
| artifact.toml | TOML | Replit app artifact (api-server/.replit-artifact). | ″ | — | — | outside the repo (gitignored side project, unused) |

#### `Replit Equity-PDF-Renderer/artifacts/api-server/src/`

| File | Type | Responsibility | Use case | Key internal deps | Entry point | Suggested category |
|---|---|---|---|---|---|---|
| app.ts | TypeScript | Replit app artifact (api-server/src). | ″ | ./lib/logger, ./routes | Supporting module | outside the repo (gitignored side project, unused) |
| index.ts | TypeScript | Replit app artifact (api-server/src). | ″ | ./app, ./lib/logger | Supporting module | outside the repo (gitignored side project, unused) |

#### `Replit Equity-PDF-Renderer/artifacts/api-server/src/lib/`

| File | Type | Responsibility | Use case | Key internal deps | Entry point | Suggested category |
|---|---|---|---|---|---|---|
| .gitkeep | — | Replit app artifact (api-server/src). | ″ | — | — | outside the repo (gitignored side project, unused) |
| logger.ts | TypeScript | Replit app artifact (api-server/src). | ″ | — | Supporting module | outside the repo (gitignored side project, unused) |

#### `Replit Equity-PDF-Renderer/artifacts/api-server/src/middlewares/`

| File | Type | Responsibility | Use case | Key internal deps | Entry point | Suggested category |
|---|---|---|---|---|---|---|
| .gitkeep | — | Replit app artifact (api-server/src). | ″ | — | — | outside the repo (gitignored side project, unused) |

#### `Replit Equity-PDF-Renderer/artifacts/api-server/src/routes/`

| File | Type | Responsibility | Use case | Key internal deps | Entry point | Suggested category |
|---|---|---|---|---|---|---|
| health.ts | TypeScript | Replit app artifact (api-server/src). | ″ | — | Supporting module | outside the repo (gitignored side project, unused) |
| index.ts | TypeScript | Replit app artifact (api-server/src). | ″ | ./health | Supporting module | outside the repo (gitignored side project, unused) |

#### `Replit Equity-PDF-Renderer/artifacts/mockup-sandbox/`

| File | Type | Responsibility | Use case | Key internal deps | Entry point | Suggested category |
|---|---|---|---|---|---|---|
| .tsbuildinfo | — | Replit app artifact (mockup-sandbox/.tsbuildinfo). | ″ | — | — | outside the repo (gitignored side project, unused) |
| components.json | JSON | Replit app artifact (mockup-sandbox/components.json). | ″ | — | — | outside the repo (gitignored side project, unused) |
| index.html | HTML | Replit app artifact (mockup-sandbox/index.html). | ″ | — | — | outside the repo (gitignored side project, unused) |
| mockupPreviewPlugin.ts | TypeScript | Replit app artifact (mockup-sandbox/mockupPreviewPlugin.ts). | ″ | — | Supporting module | outside the repo (gitignored side project, unused) |
| package.json | JSON | Replit app artifact (mockup-sandbox/package.json). | ″ | — | — | outside the repo (gitignored side project, unused) |
| tsconfig.json | JSON | Replit app artifact (mockup-sandbox/tsconfig.json). | ″ | — | — | outside the repo (gitignored side project, unused) |
| vite.config.ts | TypeScript | Replit app artifact (mockup-sandbox/vite.config.ts). | ″ | ./mockupPreviewPlugin | Supporting module | outside the repo (gitignored side project, unused) |

#### `Replit Equity-PDF-Renderer/artifacts/mockup-sandbox/.replit-artifact/`

| File | Type | Responsibility | Use case | Key internal deps | Entry point | Suggested category |
|---|---|---|---|---|---|---|
| artifact.toml | TOML | Replit app artifact (mockup-sandbox/.replit-artifact). | ″ | — | — | outside the repo (gitignored side project, unused) |

#### `Replit Equity-PDF-Renderer/artifacts/mockup-sandbox/src/`

| File | Type | Responsibility | Use case | Key internal deps | Entry point | Suggested category |
|---|---|---|---|---|---|---|
| App.tsx | TSX | Replit app artifact (mockup-sandbox/src). | ″ | ./.generated/mockup-components | Supporting module | outside the repo (gitignored side project, unused) |
| index.css | CSS | Replit app artifact (mockup-sandbox/src). | ″ | — | — | outside the repo (gitignored side project, unused) |
| main.tsx | TSX | Replit app artifact (mockup-sandbox/src). | ″ | ./App | Supporting module | outside the repo (gitignored side project, unused) |

#### `Replit Equity-PDF-Renderer/artifacts/mockup-sandbox/src/.generated/`

| File | Type | Responsibility | Use case | Key internal deps | Entry point | Suggested category |
|---|---|---|---|---|---|---|
| mockup-components.ts | TypeScript | Replit app artifact (mockup-sandbox/src). | ″ | — | Supporting module | outside the repo (gitignored side project, unused) |

#### `Replit Equity-PDF-Renderer/artifacts/mockup-sandbox/src/components/ui/`

| File | Type | Responsibility | Use case | Key internal deps | Entry point | Suggested category |
|---|---|---|---|---|---|---|
| accordion.tsx | TSX | Replit app artifact (mockup-sandbox/src). | ″ | @/lib/utils | Supporting module | outside the repo (gitignored side project, unused) |
| alert-dialog.tsx | TSX | Replit app artifact (mockup-sandbox/src). | ″ | @/components/ui/button, @/lib/utils | Supporting module | outside the repo (gitignored side project, unused) |
| alert.tsx | TSX | Replit app artifact (mockup-sandbox/src). | ″ | @/lib/utils | Supporting module | outside the repo (gitignored side project, unused) |
| aspect-ratio.tsx | TSX | Replit app artifact (mockup-sandbox/src). | ″ | — | Supporting module | outside the repo (gitignored side project, unused) |
| avatar.tsx | TSX | Replit app artifact (mockup-sandbox/src). | ″ | @/lib/utils | Supporting module | outside the repo (gitignored side project, unused) |
| badge.tsx | TSX | Replit app artifact (mockup-sandbox/src). | ″ | @/lib/utils | Supporting module | outside the repo (gitignored side project, unused) |
| breadcrumb.tsx | TSX | Replit app artifact (mockup-sandbox/src). | ″ | @/lib/utils | Supporting module | outside the repo (gitignored side project, unused) |
| button-group.tsx | TSX | Replit app artifact (mockup-sandbox/src). | ″ | @/components/ui/separator, @/lib/utils | Supporting module | outside the repo (gitignored side project, unused) |
| button.tsx | TSX | Replit app artifact (mockup-sandbox/src). | ″ | @/lib/utils | Supporting module | outside the repo (gitignored side project, unused) |
| calendar.tsx | TSX | Replit app artifact (mockup-sandbox/src). | ″ | @/components/ui/button, @/lib/utils | Supporting module | outside the repo (gitignored side project, unused) |
| card.tsx | TSX | Replit app artifact (mockup-sandbox/src). | ″ | @/lib/utils | Supporting module | outside the repo (gitignored side project, unused) |
| carousel.tsx | TSX | Replit app artifact (mockup-sandbox/src). | ″ | @/components/ui/button, @/lib/utils | Supporting module | outside the repo (gitignored side project, unused) |
| chart.tsx | TSX | Replit app artifact (mockup-sandbox/src). | ″ | @/lib/utils | Supporting module | outside the repo (gitignored side project, unused) |
| checkbox.tsx | TSX | Replit app artifact (mockup-sandbox/src). | ″ | @/lib/utils | Supporting module | outside the repo (gitignored side project, unused) |
| collapsible.tsx | TSX | Replit app artifact (mockup-sandbox/src). | ″ | — | Supporting module | outside the repo (gitignored side project, unused) |
| command.tsx | TSX | Replit app artifact (mockup-sandbox/src). | ″ | @/components/ui/dialog, @/lib/utils | Supporting module | outside the repo (gitignored side project, unused) |
| context-menu.tsx | TSX | Replit app artifact (mockup-sandbox/src). | ″ | @/lib/utils | Supporting module | outside the repo (gitignored side project, unused) |
| dialog.tsx | TSX | Replit app artifact (mockup-sandbox/src). | ″ | @/lib/utils | Supporting module | outside the repo (gitignored side project, unused) |
| drawer.tsx | TSX | Replit app artifact (mockup-sandbox/src). | ″ | @/lib/utils | Supporting module | outside the repo (gitignored side project, unused) |
| dropdown-menu.tsx | TSX | Replit app artifact (mockup-sandbox/src). | ″ | @/lib/utils | Supporting module | outside the repo (gitignored side project, unused) |
| empty.tsx | TSX | Replit app artifact (mockup-sandbox/src). | ″ | @/lib/utils | Supporting module | outside the repo (gitignored side project, unused) |
| field.tsx | TSX | Replit app artifact (mockup-sandbox/src). | ″ | @/components/ui/label, @/components/ui/separator, @/lib/utils | Supporting module | outside the repo (gitignored side project, unused) |
| form.tsx | TSX | Replit app artifact (mockup-sandbox/src). | ″ | @/components/ui/label, @/lib/utils | Supporting module | outside the repo (gitignored side project, unused) |
| hover-card.tsx | TSX | Replit app artifact (mockup-sandbox/src). | ″ | @/lib/utils | Supporting module | outside the repo (gitignored side project, unused) |
| input-group.tsx | TSX | Replit app artifact (mockup-sandbox/src). | ″ | @/components/ui/button, @/components/ui/input, @/components/ui/textarea, @/lib/utils | Supporting module | outside the repo (gitignored side project, unused) |
| input-otp.tsx | TSX | Replit app artifact (mockup-sandbox/src). | ″ | @/lib/utils | Supporting module | outside the repo (gitignored side project, unused) |
| input.tsx | TSX | Replit app artifact (mockup-sandbox/src). | ″ | @/lib/utils | Supporting module | outside the repo (gitignored side project, unused) |
| item.tsx | TSX | Replit app artifact (mockup-sandbox/src). | ″ | @/components/ui/separator, @/lib/utils | Supporting module | outside the repo (gitignored side project, unused) |
| kbd.tsx | TSX | Replit app artifact (mockup-sandbox/src). | ″ | @/lib/utils | Supporting module | outside the repo (gitignored side project, unused) |
| label.tsx | TSX | Replit app artifact (mockup-sandbox/src). | ″ | @/lib/utils | Supporting module | outside the repo (gitignored side project, unused) |
| menubar.tsx | TSX | Replit app artifact (mockup-sandbox/src). | ″ | @/lib/utils | Supporting module | outside the repo (gitignored side project, unused) |
| navigation-menu.tsx | TSX | Replit app artifact (mockup-sandbox/src). | ″ | @/lib/utils | Supporting module | outside the repo (gitignored side project, unused) |
| pagination.tsx | TSX | Replit app artifact (mockup-sandbox/src). | ″ | @/components/ui/button, @/lib/utils | Supporting module | outside the repo (gitignored side project, unused) |
| popover.tsx | TSX | Replit app artifact (mockup-sandbox/src). | ″ | @/lib/utils | Supporting module | outside the repo (gitignored side project, unused) |
| progress.tsx | TSX | Replit app artifact (mockup-sandbox/src). | ″ | @/lib/utils | Supporting module | outside the repo (gitignored side project, unused) |
| radio-group.tsx | TSX | Replit app artifact (mockup-sandbox/src). | ″ | @/lib/utils | Supporting module | outside the repo (gitignored side project, unused) |
| resizable.tsx | TSX | Replit app artifact (mockup-sandbox/src). | ″ | @/lib/utils | Supporting module | outside the repo (gitignored side project, unused) |
| scroll-area.tsx | TSX | Replit app artifact (mockup-sandbox/src). | ″ | @/lib/utils | Supporting module | outside the repo (gitignored side project, unused) |
| select.tsx | TSX | Replit app artifact (mockup-sandbox/src). | ″ | @/lib/utils | Supporting module | outside the repo (gitignored side project, unused) |
| separator.tsx | TSX | Replit app artifact (mockup-sandbox/src). | ″ | @/lib/utils | Supporting module | outside the repo (gitignored side project, unused) |
| sheet.tsx | TSX | Replit app artifact (mockup-sandbox/src). | ″ | @/lib/utils | Supporting module | outside the repo (gitignored side project, unused) |
| sidebar.tsx | TSX | Replit app artifact (mockup-sandbox/src). | ″ | @/components/ui/button, @/components/ui/input, @/components/ui/separator, @/components/ui/sheet, @/components/ui/skeleton, @/components/ui/tooltip +2 | Supporting module | outside the repo (gitignored side project, unused) |
| skeleton.tsx | TSX | Replit app artifact (mockup-sandbox/src). | ″ | @/lib/utils | Supporting module | outside the repo (gitignored side project, unused) |
| slider.tsx | TSX | Replit app artifact (mockup-sandbox/src). | ″ | @/lib/utils | Supporting module | outside the repo (gitignored side project, unused) |
| sonner.tsx | TSX | Replit app artifact (mockup-sandbox/src). | ″ | — | Supporting module | outside the repo (gitignored side project, unused) |
| spinner.tsx | TSX | Replit app artifact (mockup-sandbox/src). | ″ | @/lib/utils | Supporting module | outside the repo (gitignored side project, unused) |
| switch.tsx | TSX | Replit app artifact (mockup-sandbox/src). | ″ | @/lib/utils | Supporting module | outside the repo (gitignored side project, unused) |
| table.tsx | TSX | Replit app artifact (mockup-sandbox/src). | ″ | @/lib/utils | Supporting module | outside the repo (gitignored side project, unused) |
| tabs.tsx | TSX | Replit app artifact (mockup-sandbox/src). | ″ | @/lib/utils | Supporting module | outside the repo (gitignored side project, unused) |
| textarea.tsx | TSX | Replit app artifact (mockup-sandbox/src). | ″ | @/lib/utils | Supporting module | outside the repo (gitignored side project, unused) |
| toast.tsx | TSX | Replit app artifact (mockup-sandbox/src). | ″ | @/lib/utils | Supporting module | outside the repo (gitignored side project, unused) |
| toaster.tsx | TSX | Replit app artifact (mockup-sandbox/src). | ″ | @/components/ui/toast, @/hooks/use-toast | Supporting module | outside the repo (gitignored side project, unused) |
| toggle-group.tsx | TSX | Replit app artifact (mockup-sandbox/src). | ″ | @/components/ui/toggle, @/lib/utils | Supporting module | outside the repo (gitignored side project, unused) |
| toggle.tsx | TSX | Replit app artifact (mockup-sandbox/src). | ″ | @/lib/utils | Supporting module | outside the repo (gitignored side project, unused) |
| tooltip.tsx | TSX | Replit app artifact (mockup-sandbox/src). | ″ | @/lib/utils | Supporting module | outside the repo (gitignored side project, unused) |

#### `Replit Equity-PDF-Renderer/artifacts/mockup-sandbox/src/hooks/`

| File | Type | Responsibility | Use case | Key internal deps | Entry point | Suggested category |
|---|---|---|---|---|---|---|
| use-mobile.tsx | TSX | Replit app artifact (mockup-sandbox/src). | ″ | — | Supporting module | outside the repo (gitignored side project, unused) |
| use-toast.ts | TypeScript | Replit app artifact (mockup-sandbox/src). | ″ | @/components/ui/toast | Supporting module | outside the repo (gitignored side project, unused) |

#### `Replit Equity-PDF-Renderer/artifacts/mockup-sandbox/src/lib/`

| File | Type | Responsibility | Use case | Key internal deps | Entry point | Suggested category |
|---|---|---|---|---|---|---|
| utils.ts | TypeScript | Replit app artifact (mockup-sandbox/src). | ″ | — | Supporting module | outside the repo (gitignored side project, unused) |

#### `Replit Equity-PDF-Renderer/lib/api-client-react/`

| File | Type | Responsibility | Use case | Key internal deps | Entry point | Suggested category |
|---|---|---|---|---|---|---|
| package.json | JSON | Replit workspace library (api-client-react). | ″ | — | — | outside the repo (gitignored side project, unused) |
| tsconfig.json | JSON | Replit workspace library (api-client-react). | ″ | — | — | outside the repo (gitignored side project, unused) |
| tsconfig.tsbuildinfo | TS build info | Replit workspace library (api-client-react). | ″ | — | — | outside the repo (gitignored side project, unused) |

#### `Replit Equity-PDF-Renderer/lib/api-client-react/src/`

| File | Type | Responsibility | Use case | Key internal deps | Entry point | Suggested category |
|---|---|---|---|---|---|---|
| custom-fetch.ts | TypeScript | Replit workspace library (api-client-react). | ″ | — | Supporting module | outside the repo (gitignored side project, unused) |
| index.ts | TypeScript | Replit workspace library (api-client-react). | ″ | ./custom-fetch, ./generated/api, ./generated/api.schemas | Supporting module | outside the repo (gitignored side project, unused) |

#### `Replit Equity-PDF-Renderer/lib/api-client-react/src/generated/`

| File | Type | Responsibility | Use case | Key internal deps | Entry point | Suggested category |
|---|---|---|---|---|---|---|
| api.schemas.ts | TypeScript | Replit workspace library (api-client-react). | ″ | — | Supporting module | outside the repo (gitignored side project, unused) |
| api.ts | TypeScript | Replit workspace library (api-client-react). | ″ | ../custom-fetch, ./api.schemas | Supporting module | outside the repo (gitignored side project, unused) |

#### `Replit Equity-PDF-Renderer/lib/api-spec/`

| File | Type | Responsibility | Use case | Key internal deps | Entry point | Suggested category |
|---|---|---|---|---|---|---|
| openapi.yaml | YAML | Replit workspace library (api-spec). | ″ | — | — | outside the repo (gitignored side project, unused) |
| orval.config.ts | TypeScript | Replit workspace library (api-spec). | ″ | — | Supporting module | outside the repo (gitignored side project, unused) |
| package.json | JSON | Replit workspace library (api-spec). | ″ | — | — | outside the repo (gitignored side project, unused) |

#### `Replit Equity-PDF-Renderer/lib/api-zod/`

| File | Type | Responsibility | Use case | Key internal deps | Entry point | Suggested category |
|---|---|---|---|---|---|---|
| package.json | JSON | Replit workspace library (api-zod). | ″ | — | — | outside the repo (gitignored side project, unused) |
| tsconfig.json | JSON | Replit workspace library (api-zod). | ″ | — | — | outside the repo (gitignored side project, unused) |
| tsconfig.tsbuildinfo | TS build info | Replit workspace library (api-zod). | ″ | — | — | outside the repo (gitignored side project, unused) |

#### `Replit Equity-PDF-Renderer/lib/api-zod/src/`

| File | Type | Responsibility | Use case | Key internal deps | Entry point | Suggested category |
|---|---|---|---|---|---|---|
| index.ts | TypeScript | Replit workspace library (api-zod). | ″ | ./generated/api, ./generated/types | Supporting module | outside the repo (gitignored side project, unused) |

#### `Replit Equity-PDF-Renderer/lib/api-zod/src/generated/`

| File | Type | Responsibility | Use case | Key internal deps | Entry point | Suggested category |
|---|---|---|---|---|---|---|
| api.ts | TypeScript | Replit workspace library (api-zod). | ″ | — | Supporting module | outside the repo (gitignored side project, unused) |

#### `Replit Equity-PDF-Renderer/lib/api-zod/src/generated/types/`

| File | Type | Responsibility | Use case | Key internal deps | Entry point | Suggested category |
|---|---|---|---|---|---|---|
| healthStatus.ts | TypeScript | Replit workspace library (api-zod). | ″ | — | Supporting module | outside the repo (gitignored side project, unused) |
| index.ts | TypeScript | Replit workspace library (api-zod). | ″ | ./healthStatus | Supporting module | outside the repo (gitignored side project, unused) |

#### `Replit Equity-PDF-Renderer/lib/db/`

| File | Type | Responsibility | Use case | Key internal deps | Entry point | Suggested category |
|---|---|---|---|---|---|---|
| drizzle.config.ts | TypeScript | Replit workspace library (db). | ″ | — | Supporting module | outside the repo (gitignored side project, unused) |
| package.json | JSON | Replit workspace library (db). | ″ | — | — | outside the repo (gitignored side project, unused) |
| tsconfig.json | JSON | Replit workspace library (db). | ″ | — | — | outside the repo (gitignored side project, unused) |
| tsconfig.tsbuildinfo | TS build info | Replit workspace library (db). | ″ | — | — | outside the repo (gitignored side project, unused) |

#### `Replit Equity-PDF-Renderer/lib/db/src/`

| File | Type | Responsibility | Use case | Key internal deps | Entry point | Suggested category |
|---|---|---|---|---|---|---|
| index.ts | TypeScript | Replit workspace library (db). | ″ | ./schema | Supporting module | outside the repo (gitignored side project, unused) |

#### `Replit Equity-PDF-Renderer/lib/db/src/schema/`

| File | Type | Responsibility | Use case | Key internal deps | Entry point | Suggested category |
|---|---|---|---|---|---|---|
| index.ts | TypeScript | Replit workspace library (db). | ″ | ./posts | Supporting module | outside the repo (gitignored side project, unused) |

#### `Replit Equity-PDF-Renderer/lib/equity-pdf-renderer/`

| File | Type | Responsibility | Use case | Key internal deps | Entry point | Suggested category |
|---|---|---|---|---|---|---|
| README.md | Markdown | Replit workspace library (equity-pdf-renderer). | ″ | — | — | outside the repo (gitignored side project, unused) |
| package.json | JSON | Replit workspace library (equity-pdf-renderer). | ″ | — | — | outside the repo (gitignored side project, unused) |
| tsconfig.json | JSON | Replit workspace library (equity-pdf-renderer). | ″ | — | — | outside the repo (gitignored side project, unused) |

#### `Replit Equity-PDF-Renderer/lib/equity-pdf-renderer/examples/`

| File | Type | Responsibility | Use case | Key internal deps | Entry point | Suggested category |
|---|---|---|---|---|---|---|
| lenskart-premium-report.pdf | PDF | Replit workspace library (equity-pdf-renderer). | ″ | — | — | outside the repo (gitignored side project, unused) |
| render-demo.ts | TypeScript | Replit workspace library (equity-pdf-renderer). | ″ | ../src/index, ../src/types | Supporting module | outside the repo (gitignored side project, unused) |

#### `Replit Equity-PDF-Renderer/lib/equity-pdf-renderer/src/`

| File | Type | Responsibility | Use case | Key internal deps | Entry point | Suggested category |
|---|---|---|---|---|---|---|
| draw.ts | TypeScript | Replit workspace library (equity-pdf-renderer). | ″ | ./format, ./layout, ./types | Supporting module | outside the repo (gitignored side project, unused) |
| format.ts | TypeScript | Replit workspace library (equity-pdf-renderer). | ″ | ./types | Supporting module | outside the repo (gitignored side project, unused) |
| index.ts | TypeScript | Replit workspace library (equity-pdf-renderer). | ″ | ./draw, ./format, ./layout, ./types | Supporting module | outside the repo (gitignored side project, unused) |
| layout.ts | TypeScript | Replit workspace library (equity-pdf-renderer). | ″ | — | Supporting module | outside the repo (gitignored side project, unused) |
| types.ts | TypeScript | Replit workspace library (equity-pdf-renderer). | ″ | — | Supporting module | outside the repo (gitignored side project, unused) |

#### `Replit Equity-PDF-Renderer/scripts/`

| File | Type | Responsibility | Use case | Key internal deps | Entry point | Suggested category |
|---|---|---|---|---|---|---|
| package.json | JSON | Replit workspace config/file. | ″ | — | — | outside the repo (gitignored side project, unused) |
| post-merge.sh | Shell | Replit workspace config/file. | ″ | — | — | outside the repo (gitignored side project, unused) |
| tsconfig.json | JSON | Replit workspace config/file. | ″ | — | — | outside the repo (gitignored side project, unused) |
| tsconfig.tsbuildinfo | TS build info | Replit workspace config/file. | ″ | — | — | outside the repo (gitignored side project, unused) |

#### `Replit Equity-PDF-Renderer/scripts/src/`

| File | Type | Responsibility | Use case | Key internal deps | Entry point | Suggested category |
|---|---|---|---|---|---|---|
| hello.ts | TypeScript | Replit workspace config/file. | ″ | — | Supporting module | outside the repo (gitignored side project, unused) |

#### (project root)

| File | Type | Responsibility | Use case | Key internal deps | Entry point | Suggested category |
|---|---|---|---|---|---|---|
| .gitignore | — | Git ignore rules (env files, venv, caches, reports, root sample PDFs/HTML, side projects). | ″ | — | — | root (stays) |
| .mcp.json | JSON | Project MCP servers for Claude Code: nse-bhavcopy and cm-market. | ″ | — | — | root (stays) |
| APOLLOHOSP_analysis.pdf | PDF | Sample generated report (PDF output, gitignored). | ″ | — | — | samples/ (gitignored outputs/references) |
| CLAUDE.md | Markdown | Project instructions for Claude Code: services and ports, migration status, standing rules, switches, commands. | ″ | — | — | root (stays) |
| FA_TANLA_FA-2026-000140 new today.pdf | PDF | Sample generated report: TANLA GPT-OSS run (gitignored). | ″ | — | — | samples/ (gitignored outputs/references) |
| FA_TANLA_FA-2026-000141 claude.pdf | PDF | Sample generated report: TANLA Claude run (gitignored). | ″ | — | — | samples/ (gitignored outputs/references) |
| GPTHEALTH_analysis.html | HTML | Sample HTML export (gitignored). | ″ | — | — | samples/ (gitignored outputs/references) |
| GPTOSS_vs_Claude_Analysis_Review.md | Markdown | Review comparing the GPT-OSS and Claude TANLA analyses (6 Dec 2026). | ″ | — | — | docs/reviews/ |
| HOW_TO_RUN.md | Markdown | How to start Postgres/Redis/MinIO, backend and frontend; jobs and their launchd install; troubleshooting. | ″ | — | — | root (stays) |
| IMPLEMENTATION_PLAN.md | Markdown | Original implementation plan of the AI fundamental analysis platform (Sep 2026). | ″ | — | — | docs/reviews/ |
| ITC_Financial_Model.xlsx | Excel | Reference financial model (target output for the deep report's workbook). | ″ | — | — | samples/ (gitignored outputs/references) |
| ITC_Initiation_Report.docx | Word | Reference initiation report (target output for the deep report). | ″ | — | — | samples/ (gitignored outputs/references) |
| Kross_Ltd_FA-2026-000043.pdf | PDF | Sample generated report (gitignored). | ″ | — | — | samples/ (gitignored outputs/references) |
| Macro analysis.html | HTML | Standalone macro analysis page (reference; gitignored). | ″ | — | — | samples/ (gitignored outputs/references) |
| README.md | Markdown | Project readme (Kishore Stock Screener). | ″ | — | — | root (stays) |
| SCREENER_REMEDIATION_ROADMAP.md | Markdown | Seven-phase remediation roadmap from the TANLA review (6 Dec 2026). | ″ | — | — | docs/reviews/ |
| Tanla_Platforms_FA-2026-000044.pdf | PDF | Sample generated report (gitignored). | ″ | — | — | samples/ (gitignored outputs/references) |
| idfc-first-roe-simulator.html | HTML | Mentor's IDFC FIRST ROE simulator: reference the bank ROE engine ports (gitignored). | ″ | — | — | samples/ (gitignored outputs/references) |

### Generated and external folders (folder level)
| Folder | Contents | Used by |
|---|---|---|
| `backend/reports/` | Generated HTML/PDF/xlsx reports per analysis, `baseline/` copies for remediation and migration phases, `benchmark/`, `bench/`, `.narratives/`, `.pending-model-steps/` (gitignored) | written by reporting, BIE workbook, bench and gate scripts |
| `backend/cache/` | `screener_profile/` (1,404 cached Screener pages), `annual_reports/` (64 PDFs), scan caches | ingestion, `mtf/scan.py`, `bollinger/scan.py` |
| `backend/.locks/` | price-jobs lock files (created on first use; absent today) | `jobs/lock.py`, `prices/live.py` |
| `frontend/dist`, `frontend/dist-export` | build output | `npm run build`, `npm run build:export` |
