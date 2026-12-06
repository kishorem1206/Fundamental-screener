# Project structure: proposed target

A target layout for the repository, based on `PROJECT_STRUCTURE_CURRENT.md`. **Nothing here has been implemented.**
The migration order, tests and rollback are in `PROJECT_STRUCTURE_REORGANIZATION_PLAN.md`.

## Contents
1. Principles
2. Target tree
3. Directory explanations
4. Old → new mapping
5. Files that stay where they are
6. Splits and merges
7. Removal candidates (only with approval)
8. Import changes
9. Rationale
10. Risks

---

## 1. Principles
- Backend and frontend stay separate top-level folders. Technology stays the same: FastAPI, SQLAlchemy, Alembic,
  React, Vite, Tailwind. No new frameworks, no dependency-injection layer, no repository pattern.
- **Group by domain, then by feature.** At most one extra level: `app/<domain>/<feature>/`. Features keep their own
  internal pattern (`runner.py`, `settings.py`, engine, `view.py`).
- **Agents in one place, LLM in one place, infrastructure in one place.**
- **Frontend by page**: one folder per page; code used by two or more pages goes in `shared/`; the shell (sign-in, top
  bar, theme) goes in `app/`.
- **Moves before rewrites.** File moves and import updates come first. Code changes (splitting large files, moving
  logic out of routes) are separate, optional, later phases.
- **Names that the database, the API or docs already use are kept** (`bie`, `/api/...` prefixes, table names, Redis
  prefixes). No URL changes at all.
- Nothing is deleted without its own approval; unreferenced code is first quarantined in `app/legacy/`.

## 2. Target tree

```
Fundamental screener/
├── backend/
│   ├── app/
│   │   ├── main.py  config.py  logger.py  glance.py
│   │   ├── infrastructure/
│   │   │   ├── database/        client.py  models.py  metric_store.py
│   │   │   ├── redis/           client.py ("fa:")  technical_client.py ("screener:")
│   │   │   ├── storage/         minio_client.py
│   │   │   └── middleware/      correlation.py
│   │   ├── auth/                (unchanged)
│   │   ├── routes/
│   │   │   ├── __init__.py      empty, as today (main.py keeps its include_router lines; see §6)
│   │   │   ├── analysis/        fundamental, pl/bs/cf/quarterly intelligence, bank_roe, valuation, governance,
│   │   │   │                    company_summary, segments, brands, concall, broker_reports, analyst_consensus,
│   │   │   │                    history_charts, premium, yfinance_extended, company_kpis, bie, banking_data, documents
│   │   │   ├── screens/         framework, company_scores, quick_scores, screening, sectors, canslim
│   │   │   ├── technical/       router.py (was technical/router.py) + 18 modules from technical/routes,
│   │   │   │                    stages, trendlines
│   │   │   ├── markets/         market, macro, daily, prices, nse, market_movers, ipo_issues
│   │   │   ├── portfolio/       portfolio, portfolio_analytics
│   │   │   └── platform/        health, auth, admin, stocks, sources, voice
│   │   ├── agents/
│   │   │   ├── registry.py  message_bus.py
│   │   │   ├── technical/       classification, explanation, filter, fundamental, indicator, market_data,
│   │   │   │                    nifty_index, research, scoring, universe agents
│   │   │   ├── chat_agent.py    LLMChatAgent
│   │   │   └── assistant/       chat.py, tools.py, freshness.py, … (was app/assistant)
│   │   ├── llm/
│   │   │   ├── client.py  ai_schema.py  pricing.py  …  schemas/
│   │   │   └── providers/       factory.py, types.py, gpt_oss.py, claude.py (was technical/llm)
│   │   ├── fundamental/
│   │   │   ├── pipeline/        orchestrator.py, full_analysis_tasks.py, … + company_scores.py,
│   │   │   │                    full_analysis_service.py (from services/)
│   │   │   ├── calculations/    (+ balance_sheet_, cash_flow_, pl_, quarterly_intelligence/)
│   │   │   ├── sectors/  metrics/  screening/  framework/  quick_analysis/
│   │   │   ├── interpretation/  company_kpis/  validation/  results/  risk/
│   │   │   └── bie/             deep report engine (+ report/)
│   │   ├── technical/
│   │   │   ├── indicators/  divergence/  macd/  scoring/  screening/  services/  shared/  data/
│   │   │   ├── tradingview_screener/   (vendored, unchanged)
│   │   │   ├── mcp/             adapter stubs (stay: the technical health route imports them)
│   │   │   └── bollinger/  mtf/  stages/  trendlines/  opportunities/   (were top-level)
│   │   ├── markets/
│   │   │   ├── structure/       (was app/market)
│   │   │   ├── daily/  macro/
│   │   ├── ingestion/           (+ yfinance_client.py from data/, nse_filings.py from bie/, nse_mcp/)
│   │   ├── prices/              shared price store (unchanged)
│   │   ├── portfolio/           (unchanged)
│   │   ├── reporting/           (unchanged apart from legacy files leaving)
│   │   ├── legacy/              quarantine for unreferenced modules until a removal decision
│   │   ├── canslim/  convergence/   cross-domain screens (unchanged)
│   │   ├── orchestration/  jobs/  mcp/  bench/  sources/   (unchanged)
│   ├── alembic/  scripts/  sector_frameworks/       (unchanged)
│   ├── tests/
│   │   ├── conftest.py  gold/
│   │   ├── fundamental/  technical/  markets/  portfolio/  reporting/  agents/  platform/  ingestion/
│   ├── pyproject.toml  uv.lock  alembic.ini  .env.example
├── frontend/
│   ├── src/
│   │   ├── main.tsx  App.tsx  index.css  vite-env.d.ts
│   │   ├── app/                 auth.tsx, SignIn, TopBar, RunningAnalyses, theme.ts, usage.ts, stockSearch.ts
│   │   ├── api/                 client.ts (req), one file per area, index.ts (re-exports everything api.ts has today)
│   │   ├── types/               one file per area, index.ts (re-exports everything types.ts has today)
│   │   ├── shared/
│   │   │   ├── components/      StockGlance, SettingsPanel, GuideBook, ScoreScreener, CompanyKpis, DeepReportButton
│   │   │   ├── charts/          ChartCard + the 12 chart components
│   │   │   ├── hooks/           useLive
│   │   │   └── lib/             marketStatus, trendlineStatus, csv (downloadCsv, from portfolio/shared)
│   │   └── pages/
│   │       ├── combined-score/  CombinedScore, ConvergencePanel, types.ts (framework types now exported by CombinedScore)
│   │       ├── full-analysis/   ExploreView, SectorCounts, sectorTaxonomy, AnalysisProgress, AnalysisDashboard,
│   │       │                    EditorialReport, StatementTypeToggle, TrendChart, peBenchmark,
│   │       │                    tabs/ (17 sections), research/ (ResearchCards)
│   │       ├── quick-screener/  canslim/  stage-screener/  trendlines/  assistant/ (+ useVoiceInput)
│   │       ├── technical/       (was src/technical; internal layout unchanged)
│   │       ├── portfolio/       (was src/portfolio; internal layout unchanged)
│   │       ├── markets/         structure/, macro/, daily/
│   │       ├── assumptions/  admin/
│   ├── index.html  export.html  vite.config.ts  vite.export.config.ts  package.json  …
├── docs/
│   ├── claude-migration/  architecture/  development/      (unchanged)
│   ├── specs/                (was "Important md files/")
│   └── reviews/              GPTOSS_vs_Claude_Analysis_Review.md, SCREENER_REMEDIATION_ROADMAP.md,
│                             IMPLEMENTATION_PLAN.md, PROJECT_STRUCTURE_*.md
├── samples/                  sample PDFs/HTML/xlsx/docx (gitignored, as today)
├── containers/  .claude/
├── CLAUDE.md  README.md  HOW_TO_RUN.md  .gitignore  .mcp.json
└── (outside the app, gitignored, unchanged until decided: Replit Equity-PDF-Renderer/, pdf-renderer/, Screener website/)
```

## 3. Directory explanations

| Directory | Purpose | File types | Existing files moved in |
|---|---|---|---|
| `app/infrastructure/` | Everything that connects to Postgres, Redis, MinIO; request middleware | `.py` | `technical/infrastructure/redis/client.py` → `redis/technical_client.py`; `technical/middleware/correlation.py` → `middleware/` |
| `app/routes/` | HTTP layer only, grouped by area; `/api` URLs unchanged | `.py` | 44 modules into 6 subfolders; `technical/routes/*` and `technical/router.py` → `routes/technical/` |
| `app/agents/` | All in-process agents and the AI Assistant | `.py` | `technical/agents/*`, `assistant/*` |
| `app/llm/` | All model clients, provider wrappers, output schemas and checks, pricing | `.py` | `technical/llm/*` → `providers/` |
| `app/fundamental/` | Company-level analysis: the full-analysis pipeline, calculations, sector frameworks, scores, interpretation, validation, deep report | `.py`, `.yaml`, `.jinja`, `.ttf` stays in reporting | 13 top-level packages (see §4) |
| `app/technical/` | Price-based analysis: indicator engine, screens, and the five price-based features | `.py`, `.json` | `bollinger`, `mtf`, `stages`, `trendlines`, `opportunities` |
| `app/markets/` | Market-wide pages: structure and breadth, daily intelligence, macro | `.py` | `market` → `structure`, `daily`, `macro` |
| `app/ingestion/` | Clients that fetch external data | `.py` | `data/yfinance_client.py`, `bie/nse_filings.py`, `nse_mcp/` |
| `app/reporting/` | Report building and export (live paths only) | `.py`, `.jinja`, `.html`, `.ttf` | none (legacy files leave) |
| `app/legacy/` | Quarantine: modules no import reaches, kept runnable until you decide to delete them | `.py`, `.jinja` | see §7 |
| `backend/tests/<area>/` | Tests grouped like the code | `.py` | the 144 top-level test files, by the module they import |
| `frontend/src/app/` | Shell shown on every page | `.tsx`, `.ts` | `auth.tsx`, `SignIn`, `TopBar`, `RunningAnalyses`, `theme.ts`, `usage.ts`, `stockSearch.ts` |
| `frontend/src/api/`, `types/` | API calls and types by area, with an `index.ts` that keeps today's names | `.ts` | split of `api.ts` and `types.ts` |
| `frontend/src/shared/` | Pieces used by two or more pages | `.tsx`, `.ts` | see §4 |
| `frontend/src/pages/<page>/` | Everything only one page uses | `.tsx`, `.ts`, `.css` | see §4 |
| `docs/specs/`, `docs/reviews/` | Design specs and reviews | `.md`, `.html`, `.json` | `Important md files/`, root review docs |
| `samples/` | Sample outputs and reference files | `.pdf`, `.html`, `.xlsx`, `.docx` | root sample files |

## 4. Old → new mapping

Directory level, with the number of files going to each target. The per-file target is in the "Suggested category"
column of the inventory in `PROJECT_STRUCTURE_CURRENT.md` §10.

| Current | Target (files) |
|---|---|
| `app/` | app/ (stays) (1); backend/app/config.py (stays) (1); backend/app/glance.py (stays: cross-page read) (1); backend/app/logger.py (stays) (1); backend/app/main.py (stays) (1) |
| `app/assistant/` | agents/assistant/ (5) |
| `app/auth/` | auth/ (stays) (8) |
| `app/bench/` | bench/ (stays) (3) |
| `app/bie/` | fundamental/bie/ (25); ingestion/nse_filings.py (1) |
| `app/bie/report/` | fundamental/bie/ (6) |
| `app/bollinger/` | technical/bollinger/ (12) |
| `app/calculations/` | fundamental/calculations/ (13) |
| `app/calculations/balance_sheet_intelligence/` | fundamental/calculations/ (15) |
| `app/calculations/cash_flow_intelligence/` | fundamental/calculations/ (15) |
| `app/calculations/pl_intelligence/` | fundamental/calculations/ (15) |
| `app/calculations/quarterly_intelligence/` | fundamental/calculations/ (6) |
| `app/canslim/` | canslim/ (stays: cross-domain screen) (3) |
| `app/company_kpis/` | fundamental/company_kpis/ (4) |
| `app/convergence/` | convergence/ (stays: cross-domain) (5) |
| `app/daily/` | markets/daily/ (6) |
| `app/data/` | ingestion/ (yfinance_client.py) (2) |
| `app/framework/` | fundamental/framework/ (19) |
| `app/infrastructure/` | infrastructure/ (stays) (1) |
| `app/infrastructure/database/` | infrastructure/ (stays) (4) |
| `app/infrastructure/redis/` | infrastructure/ (stays) (2) |
| `app/infrastructure/storage/` | infrastructure/ (stays) (2) |
| `app/ingestion/` | ingestion/ (stays) (35) |
| `app/interpretation/` | fundamental/interpretation/ (10); legacy/ then remove (unused Llama pipeline) (3); legacy/ then remove (only tests import it) (1) |
| `app/interpretation/prompts/` | legacy/ then remove (unused Llama pipeline) (2) |
| `app/jobs/` | jobs/ (stays) (3) |
| `app/llm/` | llm/ (stays) (4) |
| `app/llm/schemas/` | llm/ (stays) (8) |
| `app/macro/` | markets/macro/ (7) |
| `app/market/` | markets/structure/ (9) |
| `app/mcp/` | mcp/ (stays: MCP server) (2) |
| `app/metrics/` | fundamental/metrics/ (2) |
| `app/mtf/` | technical/mtf/ (5) |
| `app/nse_mcp/` | ingestion/nse_mcp/ (5) |
| `app/opportunities/` | technical/opportunities/ (9) |
| `app/orchestration/` | orchestration/ (stays) (6) |
| `app/pipeline/` | fundamental/pipeline/ (7) |
| `app/portfolio/` | portfolio/ (stays) (18) |
| `app/prices/` | prices/ (stays: shared price store) (10) |
| `app/quick_analysis/` | fundamental/quick_analysis/ (11) |
| `app/reporting/` | reporting/ (stays) (10); legacy/ then remove (3); legacy/ then remove (only the unused Node PDF path) (1); legacy/ then remove (unused banking report) (1) |
| `app/reporting/fonts/` | reporting/ (stays) (1) |
| `app/reporting/integrated/` | reporting/ (stays) (3) |
| `app/reporting/templates/` | legacy/ then remove (1); reporting/ (stays) (1) |
| `app/results/` | fundamental/results/ (5) |
| `app/risk/` | fundamental/risk/ (7) |
| `app/routes/` | routes/analysis/ (20); routes/platform/ (7); routes/markets/ (7); routes/screens/ (6); routes/portfolio/ (2); routes/technical/ (2); routes/ (stays) (1) |
| `app/screening/` | fundamental/screening/ (4) |
| `app/sectors/` | fundamental/sectors/ (38) |
| `app/services/` | fundamental/pipeline/ (3); legacy/ then remove (unused Node PDF path) (1); legacy/ then remove (unused ReportLab PDF) (1) |
| `app/sources/` | sources/ (stays) (2) |
| `app/stages/` | technical/stages/ (5) |
| `app/technical/` | technical/ (stays) (1); routes/technical/router.py (router assembly) (1) |
| `app/technical/agents/` | agents/technical/ (11, research_agent included: it is registered at startup); agents/ (bus) (2); agents/chat/ (1); agents/ (bus) or remove (unused) (1) |
| `app/technical/data/` | technical/ (stays) (3) |
| `app/technical/data/tv_fields/` | technical/ (stays) (10) |
| `app/technical/divergence/` | technical/ (stays) (2) |
| `app/technical/indicators/` | technical/ (stays) (4) |
| `app/technical/indicators/plugins/` | technical/ (stays) (6) |
| `app/technical/infrastructure/` | infrastructure/redis/ (second prefix kept) (1) |
| `app/technical/infrastructure/redis/` | infrastructure/redis/ (second prefix kept) (2) |
| `app/technical/llm/` | llm/providers/ (3) |
| `app/technical/llm/providers/` | llm/providers/ (3) |
| `app/technical/macd/` | technical/ (stays) (2) |
| `app/technical/mcp/` | technical/mcp/ (stays; stubs imported by the health route) (3) |
| `app/technical/mcp/adapters/` | technical/mcp/ (stays; stubs imported by the health route) (4) |
| `app/technical/middleware/` | infrastructure/middleware/ (2) |
| `app/technical/routes/` | routes/technical/ (19) |
| `app/technical/scoring/` | technical/ (stays) (2) |
| `app/technical/screening/` | technical/ (stays) (4) |
| `app/technical/services/` | technical/ (stays) (12) |
| `app/technical/shared/` | technical/ (stays) (5) |
| `app/technical/tradingview_screener/` | technical/ (stays) (9) |
| `app/trendlines/` | technical/trendlines/ (6) |
| `app/validation/` | fundamental/validation/ (7) |
| `app/validation/checks/` | fundamental/validation/ (4) |
| `src/` | src/app/ (4); src/pages/full-analysis/ (2); src/App.tsx (stays) (1); src/api/ (split by area) (1); src/index.css (stays) (1); src/main.tsx (stays) (1); src/types/ (split by area) (1); src/shared/hooks/ (1); src/pages/assistant/ (1); src/ (stays) (1) |
| `src/components/` | src/pages/full-analysis/ (6); src/shared/components/ (6); src/pages/markets/structure/ (4); src/pages/stage-screener/ (4); src/pages/trendlines/ (4); src/app/ (3); src/pages/canslim/ (2); src/pages/combined-score/ (2); src/pages/markets/macro/ (2); src/shared/lib/ (2); src/pages/admin/ (1); src/pages/assistant/ (1); src/pages/assumptions/ (1); src/pages/full-analysis/ (split later) (1); src/pages/quick-screener/ (1) |
| `src/components/charts/` | src/shared/charts/ (13) |
| `src/components/daily/` | src/pages/markets/daily/ (5) |
| `src/components/research/` | src/pages/full-analysis/research/ (1) |
| `src/components/sections/` | src/pages/full-analysis/tabs/ (17); remove after approval (no importer) (1) |
| `src/portfolio/` | src/pages/portfolio/ (internal layout stays) (4) |
| `src/portfolio/pages/` | src/pages/portfolio/ (internal layout stays) (25) |
| `src/technical/` | src/pages/technical/ (internal layout stays) (8) |
| `src/technical/components/` | src/pages/technical/ (internal layout stays) (9) |

Non-code folders:

| Current | Target |
|---|---|
| `Important md files/` | `docs/specs/` (25 files cite the old path; update them in the same phase) |
| root `GPTOSS_vs_Claude_Analysis_Review.md`, `SCREENER_REMEDIATION_ROADMAP.md`, `IMPLEMENTATION_PLAN.md` | `docs/reviews/` |
| root sample `.pdf`, `.html`, `.xlsx`, `.docx` | `samples/` (gitignore rule updated to match) |
| `Replit Equity-PDF-Renderer/`, `pdf-renderer/` | unchanged until you decide (both gitignored; `pdf-renderer` is used only by the unreferenced `equity_pdf_service`) |
| `Screener website/openscreener` | unchanged. It must not move while the editable install points to it. Optional: declare it in `pyproject.toml` as a path dependency |

## 5. Files that stay where they are
- `app/main.py`, `config.py`, `logger.py`, `glance.py`; `alembic/` and every migration; `scripts/` (including
  `scheduled/`); `sector_frameworks/`; `pyproject.toml`, `uv.lock`, `.env*`, `alembic.ini`.
- Packages that already have a clear single purpose: `auth`, `prices`, `portfolio`, `orchestration`, `jobs`, `mcp`,
  `bench`, `sources`, `canslim`, `convergence`, `ingestion` (gains files), `reporting` (gains `legacy/`).
- `app/technical/tradingview_screener/` (vendored, MIT; kept byte-identical).
- Inside `app/technical/`: `indicators`, `divergence`, `macd`, `scoring`, `screening`, `services`, `shared`, `data`.
- `frontend/src/technical/*` and `frontend/src/portfolio/*` keep their internal layout; only the folder moves under
  `pages/`.
- All database tables, Alembic history, API URLs, Redis prefixes, MinIO buckets, environment variables.

## 6. Splits and merges

| Change | Kind | Why | When |
|---|---|---|---|
| Two Redis clients → one package, two modules | merge by location only | one infrastructure place; both prefixes (`fa:`, `screener:`) kept exactly | early, low risk |
| `technical/llm` into `llm/providers` | merge by location | one LLM package | early |
| `technical/agents` + `assistant` into `agents/` | merge by location | one agent package | middle |
| `services/company_scores.py`, `full_analysis_service.py` into `fundamental/pipeline/` | merge | `services/` would otherwise hold only legacy files and is removed | with fundamental |
| ~~`routes/__init__.include_all(app)`~~ | dropped in revision 2 | 5 non-route modules import `app.routes.<x>`, so a non-empty package `__init__` would import every route as a side effect (circular-import risk). `main.py` keeps its 44 `include_router` lines; only import paths change. A single registration module stays an optional later change (plan §6) | — |
| `api.ts` → `api/<area>.ts` + `api/index.ts` | split | 44 importers; the index keeps every current export, so importers change only their path | frontend phase |
| `types.ts` → `types/<area>.ts` + `types/index.ts` | split | as above | frontend phase |
| Framework types out of `CombinedScore.tsx` into `pages/combined-score/types.ts` | split | `api.ts` and `EditorialReport` import types from a page component | frontend phase |
| `downloadCsv` out of `portfolio/shared.tsx` into `shared/lib/csv.ts` | split | `daily/MoverTable` imports from the portfolio area | frontend phase |
| `models.py` (109 tables) → `models/<area>.py` + `models/__init__.py` re-exporting all | optional split | 2,762 lines; `alembic/env.py` keeps importing `Base` from the package | late, optional |
| `pipeline/orchestrator.py`, `EditorialReport.tsx`, `metrics/registry.py` | optional splits | size | late, optional, each its own approval |
| Route read logic → services (`html_export_service`, `assistant/tools`, `results/full_analysis`, `report_check`, `research_context` import routes) | code change, not a move | reports and the assistant should not depend on HTTP handlers | separate project after the reorganisation |

## 7. Removal candidates (only with approval)
Moved to `app/legacy/` first (one folder, so a later deletion is one step), then removed in a separate step after you
confirm. A module qualifies only under the written definition in plan Phase 2 (Q1–Q6: no import, no string or
file-path reference anywhere, no `__main__` entry point, no registration side effect, and your confirmation of no
manual use).

- **Meet Q1–Q5 today** (need your Q6 answer):
  - `services/report_service.py`;
  - `reporting/html_report_service.py`, `pdf_report_service.py`, `data_builder.py`, `charts.py`,
    `templates/banking_report.html.jinja`;
  - `interpretation/master_object.py`, `llama_interpreter.py`, `blueprint_validator.py`, `prompts/`;
  - `calculations/pl_intelligence/confidence.py`;
  - `technical/agents/types.py`, `technical/shared/types.py`;
  - `frontend/src/components/sections/DeepResearchSection.tsx`.
- **Tied to tests** (your decision: update the test, or leave the module in place):
  - `reporting/equity_report_mapper.py` (imported by `test_sector_kpi_surfaces.py`);
  - `interpretation/context_builder.py` (imported by `test_bsi_context_builder.py`);
  - `services/equity_pdf_service.py` (`test_sector_kpi_surfaces.py` reads its source by file path).
- **Not candidates (revision 2):**
  - `technical/agents/research_agent.py`: registered on the bus at startup;
  - `technical/mcp/`: imported by the technical health route.
- **Stay:**
  - `prices/yahoo.py` (its docstring says it is kept on purpose);
  - `technical/tradingview_screener/util.py` (vendored library kept whole).

## 8. Import changes
- Backend: absolute imports `from app.<old> import …` become `from app.<new> import …`. Mechanical, per phase. Counted
  today: every module in the moved packages plus their importers (the import graph is in the audit scratch data and
  is regenerated before each phase).
- Not only imports. Each phase also updates:
  - `python -m app.…` strings in `scripts/scheduled/daily.sh`, `weekly.sh`, `app/jobs/nightly.py`
    (`_PRICE_CHAIN` and step lists), `app/prices/live.py` (`CATCH_UP`, `RECALCULATE`);
  - `importlib` names in `app/bench/replay.py` (`FUNCTION_SOURCES`);
  - `monkeypatch`/`patch` target strings in tests (41 occurrences);
  - `Path(__file__).parents[n]` and relative file paths in the location-sensitive files (current doc §7.3); a move
    one level deeper changes `parents[2]` to `parents[3]`;
  - documentation: `HOW_TO_RUN.md` (53 references), `README.md` (7), `CLAUDE.md` (3), `.claude/skills/*`,
    `docs/*`;
  - tests that read files by path (10 files: `parents[1]`/`parents[2]` paths into `app/`, `scripts/` and
    `frontend/src/`, and `test_macro.py`'s working-directory paths into `app/framework/`), including 3 backend tests
    that read frontend files;
  - the installed `ipo-update` plist (`python -m scripts.update_ipo_universe`). The daily and weekly plists start
    AppleScript apps in `~/Applications` that call `scripts/scheduled/{daily,weekly}.sh` by absolute path and log to
    `backend/cache/`. None of those paths moves.
- Frontend: relative imports change with the move. `api/index.ts` and `types/index.ts` keep every exported name, so
  only paths change, never names. `main.tsx` imports of `AnalysisDashboard` and `EditorialReport` change, which
  affects the export build: the template must be rebuilt and compared after each frontend phase.
- No temporary re-export shims are proposed for the backend: they hide stale imports. Each phase updates every importer
  and is checked by the full test suite and an import of every module.

## 9. Rationale
- **Finding code**: today a price-based feature may live in `app/technical/…` or at the top level, and its route in
  either `app/routes` or `app/technical/routes`. After the move: engine in `app/technical/<feature>`, route in
  `app/routes/technical/<feature>.py`.
- **Ownership of platform pieces**: Redis, middleware and LLM clients currently live partly inside the technical
  screener carried over from a separate app. Putting them in `infrastructure/` and `llm/` makes the two Redis key
  spaces and the provider factory's fixed choice visible.
- **Frontend**: a page folder answers "what does this page use?" without reading imports. Shared pieces become
  visible and are less likely to be copied.
- **Docs and samples**: the root keeps only project-level files.
- **Why not more**: no `core/`, `domain/`, `adapters/` or repository layers. They would add structure without fixing a
  problem found in the audit.

## 10. Risks
| Risk | Mitigation |
|---|---|
| A missed import breaks a module that is only imported lazily (inside a function) or by a job | after each phase: import every module under `app/` in one script; run each `python -m` job with `--dry-run` or `--help` where it has one; `jobs/nightly.py --dry-run` |
| `python -m` strings in shell scripts, `live.py`, `nightly.py`, plists | grep for every old module path before closing a phase; a test that checks each module string resolves (`importlib.util.find_spec`) |
| `parents[n]` paths resolve to the wrong folder after a move | listed per phase; checked by running the job's dry-run and by a test that the resolved path exists |
| Test `monkeypatch` strings point at old paths: the patch silently targets nothing (string patches raise, attribute patches on a moved module object do not) | grep tests for old paths; full suite run |
| The export template built from moved frontend files differs | rebuild and diff the built HTML size and a PDF render against the baseline |
| launchd jobs running during a move | do moves when no job runs (daily 20:30, weekly Sunday 09:00, IPO update Monday 08:00); stop the backend (and with it the live feed and catch-up) during a phase |
| Untracked files: `docs/`, `.claude/`, and 137 files under `backend/app`, `tests` and `scripts`, including whole packages the plan moves (`bollinger`, `mtf`, `opportunities`, `jobs`, `bench`, `orchestration`, `llm/schemas`). `git mv` refuses them and `git revert` cannot undo them | Phase 0: full copy of the project first, classify every path, then commit with your approval. A phase cannot start while a file it moves or edits is untracked |
| Uncommitted work in the tree today (117 modified, 5 deleted, 106 untracked entries in `git status`) | as above. No `git stash -u`, `git clean` or `git reset --hard` at any point |
| Checks that touch data, the network or models | all checks except the test suite run against the bench database with live prices off, a network guard and no script imports (`scripts/reclassify_market_cap.py` writes `stocks` on import); plan §2 |
| `openscreener` editable install | `Screener website/` does not move |
| Claude Code skills and agents cite file paths | updated in the same phase as the code they cite |
