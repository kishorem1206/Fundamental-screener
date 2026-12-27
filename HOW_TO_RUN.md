# How to Run — AI Fundamental Analysis Platform

## Prerequisites

| Tool | Version | Install |
|------|---------|---------|
| Docker Desktop | Latest | https://docker.com |
| Python | 3.12+ | via pyenv or homebrew |
| uv | Latest | `brew install uv` |
| Node.js | 18+ | via nvm or homebrew |
| npm | 9+ | comes with Node |

---

## Step 1 — Start Docker (Shared DB + Redis)

The PostgreSQL database and Redis are shared with the Stock Screener app.  
**Do NOT start a separate Postgres** — use the shared one.

```bash
cd "/Users/kishore/Downloads/My personal apps/Stock screener/containers"
docker compose up -d
```

Verify it's running:
```bash
docker ps
# Should see: screener-postgres (port 5434) and screener-redis (port 6380)
```

Check postgres is accepting connections:
```bash
pg_isready -h localhost -p 5434 -U screener
# Should print: localhost:5434 - accepting connections
```

---

## Step 2 — Install Backend Dependencies

```bash
cd "/Users/kishore/Downloads/My personal apps/Fundamental screener/backend"
uv sync
```

This creates `.venv` and installs all packages from `pyproject.toml`.

---

## Step 2b — Install the Browser That Makes the PDFs

**Run only once** (also on a new server). The PDF reports are printed by a browser that the app starts itself:

```bash
cd "/Users/kishore/Downloads/My personal apps/Fundamental screener/backend"
uv run playwright install chromium
```

---

## Step 3 — Run Database Migration

**Run only once** (or when migration files change):

```bash
cd "/Users/kishore/Downloads/My personal apps/Fundamental screener/backend"
uv run alembic upgrade head
```

This creates two tables in the shared database:
- `fa_analyses` — stores each analysis run
- `fa_analysis_stages` — stores stage-by-stage progress

**Verify the tables were created:**
```bash
psql -h localhost -p 5434 -U screener -d screener -c "\dt fa_*"
```
Should show `fa_analyses` and `fa_analysis_stages`.

---

## Step 4 — Start the Backend

```bash
cd "/Users/kishore/Downloads/My personal apps/Fundamental screener/backend"
uv run uvicorn app.main:app --port 3002 --reload --timeout-graceful-shutdown 5
```

Check it's running:
```bash
curl http://localhost:3002/health
# Should return: {"status": "ok", ...}
```

Check the stocks API works:
```bash
curl "http://localhost:3002/api/stocks/sectors"
# Should return a list of sectors from the DB
```

---

## Step 5 — Install Frontend Dependencies

```bash
cd "/Users/kishore/Downloads/My personal apps/Fundamental screener/frontend"
npm install
```

---

## Step 6 — Start the Frontend

```bash
cd "/Users/kishore/Downloads/My personal apps/Fundamental screener/frontend"
npm run dev
```

Open: **http://localhost:5174**

---

## Step 6b — Accounts (sign-in is required)

Every page needs an approved account. Research data (scores, screens, reports) is shared;
each person's chats, holdings, trades, broker keys and settings are private to them.

**First admin** — once, in a terminal (the password is typed at a hidden prompt):

```bash
cd "/Users/kishore/Downloads/My personal apps/Fundamental screener/backend"
uv run python -m app.auth.cli create-admin you@example.com "Your name"
```

**Everyone else** asks for an account on the sign-in page (Google or email and password)
and waits until an admin approves them in **avatar menu → Accounts and access**. There an
admin can also create accounts (with a one-time password to hand over), switch people off,
take away AI features (full analyses, deep reports, explanations, assistant, voice), reset
passwords, sign people out, and delete accounts. Every sign-in and admin action is in the audit log.

**Kill switches** (same page): *Lock the app* stops every non-admin on their next click;
*Sign-ups* can be paused; *Sign out everyone* ends every session but yours.
Locked out of your own admin account? `uv run python -m app.auth.cli reset-password you@example.com`
or `... cli unlock`.

**Google sign-in (optional).** In Google Cloud Console create an OAuth client of type
"Web application" with the redirect URI `http://localhost:5174/api/auth/google/callback`,
then set in `backend/.env`:

```
GOOGLE_CLIENT_ID=...
GOOGLE_CLIENT_SECRET=...
ADMIN_EMAILS=you@gmail.com        # this Google address becomes an admin on first sign-in
```

**Opening the app from another address** (another machine, a Tailscale name): set
`PUBLIC_URL` in `backend/.env` to that address (for example `https://name.tailnet.ts.net`).
Requests that change data are refused when they come from any other site, and Google
redirects back to this address. With `https://`, the session cookie is marked secure.

**Scripts and MCP clients** use `API_TOKEN=<long random string>` in `backend/.env` and send
`Authorization: Bearer <token>`; they act as the first admin. Blank turns this off. The MCP
endpoint `/mcp` and the API docs `/docs` are admin-only.

---

## Step 7 — Run an Analysis

1. Open http://localhost:5174
2. Select a sector (e.g., "Automobile")
3. Select a stock (e.g., "Tata Motors")
4. Click "Analyze Stock"
5. Watch the 13-stage progress screen
6. When complete (3-5 minutes), review the dashboard
7. Click "Generate PDF Report" or "Download HTML" (the latter is a standalone, interactive replica of this dashboard — same tabs, same charts — that works fully offline once downloaded)

---

## Step 7b — Rebuild the HTML export template (only after frontend changes)

The "Download HTML" button serves a pre-built, self-contained copy of the React app (`backend/app/reporting/templates/export_dashboard_template.html`) with each analysis's data injected at request time. This template is **not** rebuilt automatically — there's no CI or git hook here yet — so if you change `AnalysisDashboard.tsx` or any tab/section/chart component, re-run:

```bash
cd "frontend"
npm run build:export
```

Skipping this after a UI change means the downloaded HTML silently keeps serving the *old* UI against fresh data.

The report has two layouts. The redesigned one is the default; `REPORT_LAYOUT=previous` in `backend/.env` brings back the one before it.

**Corrected copies of old reports** are made beside the originals, which stay as they are:

```bash
cd backend
.venv/bin/python -m scripts.report_ui.revise_reports reports/revisions/inputs --ids 149   # some; without --ids, all
.venv/bin/python -m scripts.report_ui.revise_reports reports/revisions/inputs --offline   # asks no model
```

Each goes to `reports/revisions/<report>/r1/` with its PDF and a `manifest.json` of what changed. It asks Groq's free models only, one question a
report, keeps each answer, and goes on where it stopped when run again. Nothing is written to the database.

---

## Recent IPOs

Tracks every NSE IPO (from NSE's own `/api/public-past-issues` + `/api/all-upcoming-issues` endpoints — see `backend/app/ingestion/nse_ipo_client.py`), and promotes mainboard (EQ/BE) listings into the stocks universe with a Yahoo-only quick score. SME-board, debt/NCDs, InvITs and REITs are stored in `fa_ipo_issues` for reference but never promoted — they don't fit this app's equity-scoring model.

**Run it manually:**
```bash
cd backend && .venv/bin/python -m scripts.update_ipo_universe
```

**Automatic run:** once a week, started by the app (see Scheduled runs below).

---

## API Routes — Intelligence Engines

Three additive analysis engines (`docs/specs/ARCHITECTURE.md`'s "Three new
intelligence engines" section) each expose a compute-on-read REST surface, all mounted
in `app/main.py`. Base analysis fields (`overall_score`, `scores`, etc.) already reflect
these engines automatically — the routes below are for reading an engine's full detail
directly, without needing a whole analysis payload:

```bash
# P&L Intelligence
curl "http://localhost:3002/api/pl-intelligence/NSE:MARUTI"

# Balance Sheet Analysis Engine
curl "http://localhost:3002/api/balance-sheet-intelligence/NSE:MARUTI"
curl "http://localhost:3002/api/balance-sheet-intelligence/NSE:MARUTI/coverage"
curl "http://localhost:3002/api/balance-sheet-intelligence/NSE:MARUTI/red-flags"
curl "http://localhost:3002/api/balance-sheet-intelligence/NSE:MARUTI/archetype"

# Cash Flow Analysis Engine
curl "http://localhost:3002/api/cash-flow-intelligence/NSE:MARUTI"
curl "http://localhost:3002/api/cash-flow-intelligence/NSE:MARUTI/coverage"
curl "http://localhost:3002/api/cash-flow-intelligence/NSE:MARUTI/red-flags"
curl "http://localhost:3002/api/cash-flow-intelligence/NSE:MARUTI/archetype"
curl "http://localhost:3002/api/cash-flow-intelligence/NSE:MARUTI/reconciliation"
```

Each returns `period: null` gracefully (not an error) if that company has no data yet
for the relevant source — re-run the company's analysis to trigger ingestion first.

---

## Configuration

### Backend `.env` file

```bash
cat "/Users/kishore/Downloads/My personal apps/Fundamental screener/backend/.env"
```

Key variables:
```env
API_PORT=3002
DATABASE_URL=postgresql://screener:screener@localhost:5434/screener
REDIS_URL=redis://localhost:6380
LLM_MODEL=openai/gpt-oss-20b
LLM_API_KEY=gsk_...           # Groq API key
LLM_API_BASE_URL=https://api.groq.com/openai/v1
REPORTS_DIR=./reports
APP_ENCRYPTION_KEY=...        # seals everyone's broker keys and sessions; back it up (losing it = everyone re-enters keys)
```

---

## Troubleshooting

### "Connection refused" on port 5434
Docker is not running. Start Docker Desktop, then:
```bash
cd "Stock screener/containers" && docker compose up -d
```

### "alembic: command not found"
Run with `uv run`:
```bash
uv run alembic upgrade head
```

### "No module named app"
Make sure you're in the `backend/` directory when running uvicorn.

### yfinance returns no data
- Check internet connection
- The stock might be delisted or use a different symbol suffix
- Try manually: `python3 -c "import yfinance as yf; t = yf.Ticker('TATAMOTORS.NS'); print(t.financials)"`

### AI stage fails / LLM error
- Check the Groq API key in `.env`
- The analysis still completes — AI is non-critical
- Check backend logs for the error message

### Frontend shows "API error" on sectors
- Backend is not running. Start it: `uv run uvicorn app.main:app --port 3002 --reload --timeout-graceful-shutdown 5` (the timeout stops a reload hanging on an open connection)
- Or Vite proxy is misconfigured. Check `vite.config.ts` — proxy should point to `http://localhost:3002`

---

## Running Tests

```bash
cd "/Users/kishore/Downloads/My personal apps/Fundamental screener/backend"
.venv/bin/python3 -m pytest tests/ -v
```

286 tests as of Phase 24 (Session 9) — covering the three intelligence engines
(`pl_intelligence`/`balance_sheet_intelligence`/`cash_flow_intelligence`) and
`score_refinement.py` in depth. The ORIGINAL calculation engine (`engine.py`/
`pnl_engine.py`/`scoring.py`'s pre-existing functions) still has no dedicated test
coverage — see Phase 20 in docs/reviews/IMPLEMENTATION_PLAN.md.

### Chart drawing tools (D1 safety net)

```bash
cd frontend && npm run test:drawings              # unit tests: geometry, values, hit-testing, magnet, drag (under a second)
cd frontend && UPDATE_SNAPSHOTS=1 npm run test:drawings   # accept a geometry change on purpose; review the diff
cd backend && uv run pytest tests/technical/test_chart_drawings_d1.py tests/technical/test_chart_store.py tests/technical/test_chart_w3.py -q
cd backend && scripts/e2e_drawings.sh             # browser tests E1–E10 on the bench (own servers on 3012 and 5184)
cd backend && scripts/e2e_drawings.sh E3 E4       # some cases
```

The browser tests start their own bench backend (port 3012, network guard on) and dev server (port 5184, `e2e`
mode), sign in as `e2e-drawings@example.invalid` on the bench, and remove that user's drawings afterwards. The
everyday servers (5174 and 3002) are not touched. Plan and cases: `docs/development/DRAWING_D0_D1_PLAN.md`.

---

## Useful Database Queries

```sql
-- Connect
psql -h localhost -p 5434 -U screener -d screener

-- See all analyses
SELECT id, stock_id, status, overall_score, created_at FROM fa_analyses ORDER BY created_at DESC;

-- See stages for an analysis
SELECT stage_name, status, progress, message FROM fa_analysis_stages 
WHERE analysis_id = '<id>' ORDER BY id;

-- Count stocks by sector
SELECT sector, COUNT(*) FROM stocks WHERE is_active GROUP BY sector ORDER BY count DESC;

-- See auto stocks
SELECT id, company_name, symbol FROM stocks WHERE sector = 'Automobile' AND is_active LIMIT 10;
```

---

## Ports Reference

| Service | URL |
|---------|-----|
| This app — frontend | http://localhost:5174 |
| This app — backend | http://localhost:3002 |
| This app — API docs | http://localhost:3002/docs |
| Stock Screener — frontend | http://localhost:5173 |
| Stock Screener — backend | http://localhost:3001 |
| PostgreSQL | localhost:5434 |
| Redis | localhost:6380 |

---

## Quick Restart (all services)

```bash
# Terminal 1 — Docker (if not running)
cd "/Users/kishore/Downloads/My personal apps/Stock screener/containers"
docker compose up -d

# Terminal 2 — Backend
cd "/Users/kishore/Downloads/My personal apps/Fundamental screener/backend"
uv run uvicorn app.main:app --port 3002 --reload --timeout-graceful-shutdown 5

# Terminal 3 — Frontend
cd "/Users/kishore/Downloads/My personal apps/Fundamental screener/frontend"
npm run dev
```

---

## Investing, Trading and F&O

The switch at the top middle picks a side of the app. Each has its own left menu and opens where you left it. Portfolio, AI and
Assumptions are in both Investing and Trading. Code: `frontend/src/daylight/WorkspaceSwitch.tsx`.

**F&O** is the options app, copied in on 23 Dec 2026 (`docs/fno/README.md` describes its pages; the commands below replace the ones there).
Only the first admin account can open it, because it shows that person's positions. It cannot place, change or cancel an order.

- **Code:** `backend/app/fno/` (served at `/api/fno`), `frontend/src/pages/fno/`. Tests: `backend/tests/fno/`.
- **Data:** `backend/data/fno/`, about 400 MB, not in git: five years of closing prices, candles, FII/DII figures, calendars, and your
  drafts, watchlists and notes. Back this folder up. While the backend runs it fetches the exchanges' new files every half hour
  (`FNO_UPDATES=false` in `backend/.env` stops that).
- **Live prices**, in this order: Kite (needs Zerodha's paid market-data plan), Dhan (needs a token and its Data API subscription), then NSE's own
  website, which is free and needs nothing. F&O → My desk → **Broker settings** shows which one is in use and holds the Kite login and the Dhan token.
  - NSE gives the option chain and futures of NIFTY, BANKNIFTY and every stock, from 9:15 until the day's closing file is stored. SENSEX trades on BSE, so
    it needs Dhan or Kite. NSE's official MCP servers have no futures or options (checked 23 Dec 2026). Code: `app/fno/marketdata/nse.py`.
  - If NSE stops answering, the page says so; after three minutes closing prices stand in, and NSE is tried again every minute.
  - **Every second** (25 Dec 2026): with Kite's paid plan (Connect, Rs 500 a month, switched on at developers.kite.trade) and the day's login, the option chain,
    Strategy, Positions and Watchlist follow Zerodha's live feed and are read every second. It connects by itself for the contracts on screen (2,900 at
    most), lets go of them a minute after the page is closed, and falls back to ordinary quotes every few seconds if it drops; Broker settings says so.
    Exchanges renew open interest only about every three minutes. Code: `app/fno/marketdata/ticker.py`. Tests: `backend/tests/fno/test_ticker.py`.
- **Prices within the day** (Live charts, Straddles, Open interest and the Strategy chart), in this order: Kite's paid plan, then the minutes saved from
  NSE since 24 Dec 2026, then one closing price a day. A job of its own saves NIFTY (nearest 6 expiries and the next 2 monthly ones) and BANKNIFTY
  (nearest 3) every minute, also with the app closed; see Scheduled runs. NSE keeps no past minutes, so a minute that was not saved stays empty.
  - File: `backend/data/fno/minutes.sqlite`, not in git and not in Postgres. The day is packed after the close, and days older than a year are deleted.
    Expect 0.3 to 0.5 GB for a full year; Broker settings shows the size and warns above 1 GB.
  - Code: `app/fno/marketdata/minutes.py` (the file) and `record.py` (the job). Tests: `backend/tests/fno/test_minutes.py`.
- **Learn → Option strategies:** a lesson for each strategy, with an example made from the latest prices and the builder's five views. The text and
  formulas are in `frontend/src/pages/fno/lessons.ts`, keyed by the ids in `strategies.tsx`; all 38 are written:
  11 Bullish, 11 Bearish, 8 Neutral and 8 Others. Tests: `frontend/tests/ui/learn.test.ts`.
- **Explain button** (24 Dec 2026), on all five Open interest tabs: says in fixed sentences what the page shows for the choices made. No AI is called.
  - Rules, limits and sentences: `backend/app/insights/` (`registry.py` lists every rule); the figures are gathered in `app/fno/web/explain.py`; the panel is `frontend/src/insights/`.
  - Add a page: a gathering step on the server, its address in `store.ts`, and one `useExplain(...)` line in the page. Plan and rules: `docs/ai-insights/`.
  - Tests: `backend/tests/insights/`, `backend/tests/fno/test_explain.py` and `test_explain_tabs.py`, `frontend/tests/ui/explain.test.ts`.
- **Kite:** the same keys and daily login as the Portfolio. A free key gives positions, orders, funds and margin. Charts within the day and hourly
  signals need the paid plan; F&O notices by itself when the key has it.
- **On a new computer:** fetch the data once.
  ```bash
  cd backend
  uv run python -m app.fno.marketdata.eod --sessions 1240   # five years of closing prices
  uv run python -m app.fno.marketdata.ohlc                  # daily candles and India VIX
  uv run python -m app.fno.marketdata.flows --cash-history  # FII and DII
  ```
- **The paper-trading bot and the research code** came along (`app/fno/paper`, `research`, `strategies`) but nothing starts them.
- **Test database:** `scripts/bench_env.sh` uses its own copy of the data: `cp -c -R data/fno data/fno-bench`.
- **Licence:** Backtest uses `optopsy` (AGPL-3.0). Fine for your own use; if the app is ever shared or hosted for others, its terms cover the whole app.

---

## Technical screener (merged from the Stock screener app)

The technical screener now runs inside this backend — there is no second
server to start. Its routes are under `/api/technical`:

```bash
curl -s http://localhost:3002/api/technical/health
curl -s http://localhost:3002/api/technical/universes
curl -s -X POST http://localhost:3002/api/technical/macd/scan -H 'content-type: application/json' -d '{"universe_id":"NIFTY_50"}'
```

Code: `backend/app/technical/`. Tests: `backend/tests/technical/`.
Docker services: `containers/docker-compose.yml` in this repo (same containers and volumes as before).
Old-to-new path map: `docs/specs/Technical screener/MERGED_INTO_FUNDAMENTAL_SCREENER.md`.

---

## Price store (daily prices for stocks and indices)

Relative strength, drawdown, volatility and the technical score read stored
daily history from two tables instead of calling Yahoo on every request.

| Table | What | Source |
|---|---|---|
| `index_bars_daily` | Every NSE index: open, high, low, close, volume, turnover, P/E, P/B, dividend yield | NSE daily index file `nsearchives.nseindia.com/content/indices/ind_close_all_DDMMYYYY.csv` |
| `price_bars_daily` | Every active stock: open, high, low, close, adjusted close (= close), volume | NSE's daily bhavcopy (`sec_bhavdata_full`, kept in `nse_bhavcopy_daily`, 5 years) adjusted for splits and bonuses from NSE's corporate-action list (several on one day multiply), demergers from the special-session open ÷ previous close (NSE's PREV_CLOSE is not adjusted on ex-dates). A move beyond 25% with no listed action: actions re-read from NSE, then a standard split/bonus ratio is applied as INFERRED, a relisting from a token price starts the history (HISTORY_RESET), anything else stays as a genuine move; `rebuild` lists every case. Dividends not adjusted, so returns are price only. Gaps from NSE's MCP. Yahoo until 15 Nov 2026 |

```bash
cd backend
.venv/bin/python -m app.prices.runner              # daily update: only the new days
.venv/bin/python -m app.prices.runner --years 3    # first fill, or a full re-read
.venv/bin/python -m app.prices.runner --check      # compare stored closes with NSE's official bhavcopy
.venv/bin/python -m app.prices.runner --shares     # weekly: issued shares + market cap for every stock from NSE's quote
```

**NSE is the source for every value NSE publishes** (the user's rule, 15 Nov 2026; `app/prices/nse_stocks.py`, `app/prices/nse_market.py`):
- **Daily update:** fetches NSE's new bhavcopy files, appends each stock's new bars, and rebuilds a stock whole when a new session carries an adjustment (an ex-date).
- **Renamed symbols:** joined to the stock through NSE's `symbolchange.csv`.
- **Market cap:** NSE's last close × NSE's issued shares (`stocks.shares_outstanding`, refreshed weekly from NSE's quote; migration 0069).
- **At analysis time:** NSE's quote supplies the price, previous close, 52-week range, market cap and P/E. P/B and EV ratios are restated on NSE's market cap (`apply_to_market`), and NSE's figures outrank the Screener snapshot overrides.
- **Reports and screens:** price charts, peer performance, the valuation band and the Technical Screener's daily, weekly and monthly bars read the stored NSE prices. Yahoo remains only for intraday bars, BSE-only stocks and global markets, which NSE doesn't publish.
- **Beta:** computed from NSE prices against Nifty 50 (one year of daily returns) in the Editorial report's market section; Yahoo's beta is not used.

**Research cards** (Editorial Report sections 10, 12 and 13, and the analysis tabs; `frontend/src/pages/full-analysis/research/ResearchCards.tsx`, data from `GET /api/bie/{symbol}/research-context`, cached 6 hours, cache key carries `research_context.VERSION`):

| Card | Tab | Source |
|---|---|---|
| Industry drivers | Sector | The deep report's driver framework, plus regulator volumes, the MoSPI production index, the company's sector KPIs and management's plans and guidance |
| Market context | Sector | Market & Macro series mapped by sector (`SECTOR_MACRO`), plus NSDL FPI flows |
| Value chain | Overview | BRSR filing on NSE (top 1,000 companies) |
| Segments | Overview | The deep report: NSE results XBRL. A company without a deep report gets one started. |
| Acquisitions, goodwill, organic growth | Overview | NSE results XBRL and acquisition disclosures, which give target turnover; goodwill change is the cross-check |
| Cyclicality and economic sensitivity | Overview | Screener sales and margins; World Bank GDP growth |
| Trend table and screens | Overview | Stored NSE prices (daily, weekly, monthly), plus the stored CANSLIM, Stage, Trendline and Combined scores |
| Management and governance | Risks & Catalysts | NSE integrated governance filing (board and roles), NSE announcements (director and KMP changes), governance events |
| Ownership | Risks & Catalysts | Exchange shareholding filings |
| Valuation lenses and more fair values | Scores | The deep report (DCF, sum of the parts, peer P/E); historical P/E and P/B from NSE month-ends; Earnings Power Value; margin of safety |

None of these feed a score.

**Editorial report checks** (every full analysis):
- **One EBITDA:** Screener's operating profit everywhere (bridge, margins, peer table; peers get the same Screener override from stored data).
- **AI answer:** checked for shape (one retry if malformed) and for sentences that contradict the report's computed margin trends, which are removed and noted in the AI section (`app/llm/ai_schema.py`).
- **Report check stage** (`app/reporting/report_check.py`, before the PDF): figures printed in more than one place are compared. A mismatch fails the stage, is logged as an error and shows a banner at the top of the report.

Run the daily update after the market closes; NSE publishes the day's files in the evening.

API: `/api/prices/status`, `/api/prices/check`, `/api/prices/indices`,
`/api/prices/index/{name}`, `/api/prices/stock/{symbol}`.

Which index each stock is measured against: `backend/app/prices/benchmarks.py`.
Index constituents (33 indices) are loaded by the technical screener's Nifty
ingestion: `curl -X POST "http://localhost:3002/api/technical/admin/nifty/ingest?dry_run=false"`.

**All Stocks** in the Technical Screener scans every active stock with stored prices. It reads the price store, not Yahoo, so a scan takes seconds and includes today's live candle while the market is open (below). It offers daily, weekly and monthly bars; hourly bars are not stored, so use Total Market for those. The other universes still fetch live from Yahoo.

### Live prices during market hours

While the backend runs, `app/prices/live.py` adds today's candle for every stock and index:

- **How often:** every minute while NSE is open, and until 16:15 after the close.
- **Sources:**
  - Kite is used if an admin has logged in to Kite in Portfolio → Broker settings that day and their Kite plan includes quotes.
  - Otherwise NSE's website gives the last price and volume for every stock, NSE's live MCP feed (`cm_get_equity_stocks`) fills in the open, high and low every 5 minutes (Yahoo only for stocks it doesn't return), and NSE gives every index.
- **Storage:** the candle goes into the same two tables, with `source` (or `source_url`) set to `live_nse` or `live_kite`. That is how charts, scans and screens all read it without changes.
- **Recalculation:** after an update, the price-based screens are recalculated in the background, at most every 5 minutes. A full pass takes about 2½ minutes: price scores, CANSLIM, stages, trendlines, market structure and convergence.
- **Nightly replacement:** the candle is provisional. At 20:30 the nightly price job treats live rows as not yet stored and replaces them with the final bars.
- **Stocks held back:** a stock whose previous close at NSE differs from the stored one by more than 2% gets no live candle (a split, bonus or big dividend went ex that day, or its stored prices are stale).

The top bar shows **Live · HH:MM** while the market is open; hover it for the source and the last recalculation. Status: `GET /api/prices/live`. To turn the feed off, set `LIVE_PRICES=false` in `backend/.env`.


---

## Stock Quality framework, portfolio and integrated report

**Pages:** Combined Score (six framework scores, decision, momentum, sector rank —
open a row for every input and its source), Portfolio, and a "Stock Quality" tab
inside every full analysis.

**Scoring the whole universe** (Screener first, about two hours the first time
because each company's Screener page is read once, 1.2 s apart; a company read
within a week is not read again):

```bash
cd backend
.venv/bin/python -m app.prices.runner                               # bring prices up to date first
.venv/bin/python -m app.fundamental.quick_analysis.runner --limit 3000 --force  # quick scores + framework scores + decisions
.venv/bin/python -m scripts.backfill_framework_scores               # FULL rows from completed full analyses
```

The quick runner re-decides every stock at the end of the run so sector ranks
compare whole sectors. A full analysis writes its own framework row when it finishes.

**Portfolio** is per person. Portfolio → **Broker settings**:

- **Kite:** each person uses their own Kite Connect app (developers.kite.trade). Its
  redirect URL must be exactly `{PUBLIC_URL}/api/portfolio/broker/kite/callback`
  (locally `http://localhost:5174/api/portfolio/broker/kite/callback`). Put the app's
  API key and secret in `backend/.env` as `KITE_API_KEY` and `KITE_API_SECRET` and restart the backend: they become the owner's
  for the whole app (`connections.use_env_keys`). Without them, or for another account, save the pair in Broker settings
  (sealed with `APP_ENCRYPTION_KEY`, never sent back to the browser),
  then "Login with Kite & import holdings". That imports holdings, mutual funds, cash,
  open positions and the day's trades. The Kite session is kept, sealed, until Kite ends
  it at 6 am, so "Import again" needs no new login that day. Read only: the client
  (`app/portfolio/kite_connect.py`) has no order calls at all.
- **Dhan, Upstox, Groww:** paste your own access token; read only. Dhan sends holdings and
  the whole trade history, Upstox holdings and three financial years of trades, Groww
  holdings only (its API has no trade history).
- **Trades** (for the trade analytics) come from the broker first. Kite's API keeps only the
  day's trades, so they are read at every import and every night (`app.portfolio.nightly`,
  first step of the daily job) for everyone logged in to Kite that day. Zerodha trades from
  before you connected come once from Console's tradebook CSV (Reports → Tradebook, one file
  per financial year, several at once). A Google Sheet shared as "Anyone with the link can
  view" is the backup. The same exchange trade is stored once, and the broker's own record
  replaces a file's or the sheet's copy.
- **Zerodha secondary demat** (Broker settings → Zerodha secondary demat): it is under the same client
  ID, but Zerodha shows its holdings only on Console, so Kite's API cannot read them. Download Console →
  Portfolio → Holdings (switch to the secondary demat, Excel or CSV) and upload the file. It is stored as
  source `ZERODHA_SECONDARY`, a newer upload replaces the older one, and it counts everywhere with a small
  blue **S** (`POST / GET / DELETE /api/portfolio/secondary`). Upload again after moving shares between
  demats.
- **Quantities:** what you hold is the broker's quantity: Kite plus the secondary demat upload (and any other
  broker). More shares in the tradebook than that means sells the tradebook doesn't have yet. Holdings use
  the broker's own average cost, so they match Kite. The tradebook's average is used only where the broker
  gives none. Realised P&L, the journal and tax still come from the tradebook.
- **Tradebook import** (Portfolio → Tradebook, `backend/app/portfolio/trade_import.py`):
  - **Format:** Kite's tradebook CSV as it downloads, all 13 columns required. Drop several files at once.
  - **Preview first:** shows new, already stored, rejected (with line and reason) and conflicting trades,
    plus a per-stock reconciliation report. Nothing is written until you confirm.
  - **Identity:** each trade is (person, exchange, trade_id), with a unique index in the ledger. Uploading the
    same or overlapping files never duplicates.
  - **Conflicts:** a stored trade ID with different details is flagged (`pf_trade_conflicts`), never overwritten.
  - **Atomic:** one transaction per import. A failure leaves nothing and is recorded as FAILED.
  - **History:** every import is listed in `pf_imports`, and an import can be undone (only its own trades
    are removed).
  - **Unmatched sells:** a sale with no recorded purchase (an IPO allotment, an older holding) shows as
    "Unmatched sells" and adds no profit until it has an opening lot.
- **Reconciliation** (Portfolio → Reconciliation, `reconcile.py`, `fifo_ledger.py`):
  - **Three separate records:** `pf_trades` holds Kite's trades (immutable). `pf_opening_lots` holds
    shares acquired outside the tradebook. `pf_fifo_allocations` is derived from both.
  - **Exceptions listed:** sales with no purchase behind them, holdings the broker has but the trades don't
    explain, and opening lots of unknown cost.
  - **Resolving:** an exception is resolved with an opening lot: IPO allotment, pre-existing holding,
    transfer, corporate action or other. An opening lot is never stored as a trade.
  - **Unknown cost:** a cost can be marked "not known yet". It then stays pending, out of realised P&L and
    tax, and is never taken as zero. A zero cost is allowed only for corporate actions such as bonuses.
  - **Audit:** every create, edit and delete is audited (`pf_opening_lot_audit`). Deletes are soft.
    The same lot cannot be entered twice.
  - **Rebuilds:** the FIFO ledger is rebuilt after every import, undo, Kite read or lot change.
    Each rebuild is logged with the stocks whose matching changed (`pf_fifo_rebuilds`).
    `GET /api/portfolio/fifo/{symbol}` shows a stock's sale-by-sale matching.
  - **Review queue** (top of the page, `review.py`): what the files cannot show is proposed from NSE's
    records and your trades, and changes nothing until you approve it. IPO allotments come with NSE's issue
    price, band and dates; renames (one ISIN under two symbols); demergers (you type the cost share from the
    company's notice); mergers, delistings and buybacks ("did you tender?"). Approved events live in
    `pf_corporate_events` (audit `pf_event_audit`): a demerger splits each lot's cost and keeps its original
    buy date and trade, so tax holding periods run from the purchase; a delisting or buyback is a disposal
    (a buyback from 1 Oct 2024 is a dividend plus a capital loss in the tax view). A rejection is kept so it
    is not proposed again. Renames are never applied without approval.
  - **Starting the tradebook again:** `cd backend && uv run python -m app.portfolio.reset_trades --user N --dry-run`
    (counts), then `--confirm`: a JSON backup in `backend/data/backups/portfolio/` first, then one transaction that
    removes every trade but Kite's own capture, the import records and the IPO and corporate-action lots (soft).
    Then import the Console files and work through the review. Bench browser check: `scripts/e2e_review.sh`.
- **Realised P&L is first in, first out everywhere:** the overview, performance, journal, P&L report and
  tax all use `trade_engine.fifo`. It replaced the earlier weighted-average matching on 13 Nov 2026.
  The figures are gross: brokerage and taxes are shown separately as estimates.
  Shares from an opening lot carry no buy-side charges, and an allotment sold on listing day is not counted as intraday.
- **Matching as Zerodha's P&L does** (checked against the user's FY 2026-27 statement):
  - **Intraday first:** each day, per stock, sales pair first with that day's purchases (intraday), then with the oldest lots.
  - **Transfers out:** a TRANSFER_OUT lot on the Reconciliation page records shares moved off-market to another
    demat or a person. It takes the oldest lots at cost, with no gain or loss and nothing taxed. XIRR still
    counts those shares as owned. The ledger records it with `sale_kind` TRANSFER_OUT (migration 0068).
    Reconciliation lists "Not at broker" when the trades leave more than the broker holds, not counting the last day's buys (T+1).
  - **Renames:** a trade under an old symbol follows the broker's current symbol when the ISIN matches and
    the old symbol isn't held (SETFGOLD → SBIGOLD). A demerger pair sharing an ISIN (TMCV/TMPV) is left alone.
  - **Charges:** period totals are computed per trade in the period the trade happened, like contract notes
    (`te.period_charges`):
    - no STT on ETFs (ISIN INF…);
    - NSE 0.00297% and BSE 0.00375% transaction charges;
    - SEBI fee of ₹10 a crore;
    - DP charge of ₹15.34 per stock per delivery-sale day.
  - **Still outside the app:** "Other credits & debits" such as AMC, smallcase fees and off-market transfer fees.
- **Opening lots in the portfolio:**
  - **Holdings:** a small "O" marks a holding that includes opening-lot shares. It is amber when some have no cost yet.
  - **Per stock:** `opening_qty` is listed apart from `bought_qty`, and trade counts include only real trades.
  - **XIRR, CAGR, benchmarks and the daily value:** an opening lot is one outflow at its cost on its date.
    A sale not covered by a costed purchase or lot (unmatched, or from a lot of unknown cost) is left out,
    not counted as gain. The Overview names those stocks under XIRR.
  - **Converting old entries:** `reconcile.convert_trades` moves hand-entered purchases with no exchange
    trade ID into opening lots, in one transaction. Each one is audited as CONVERT, with the original trade kept in the audit row.
- **Keeping Kite trades every day:** Zerodha asks for a login every day (sessions end at 6 am), and
  Kite's API gives only that day's trades, so log in once on any day you trade. Automating the login
  would mean storing your password and 2FA secret, which Zerodha does not allow. The app makes the rest
  automatic:
  - While the Portfolio area is open and you are logged in, it imports again every 30 minutes
    (`POST /api/portfolio/broker/kite/refresh`). The nightly job also imports for everyone logged in.
  - On a weekday without a Kite login, a blue banner offers "Log in with Kite".
  - Each day Kite was read is recorded (`pf_kite_days`). The amber banner lists the past trading days
    whose trades the app does not have: after the last uploaded tradebook, not read from Kite.
    Upload Console's tradebook for those dates.

**Trade analytics** (`/api/portfolio/analytics/*`, `app/portfolio/trade_engine.py`,
`trade_analytics.py`, `trade_reports.py`): the earlier Zerodha dashboard's numbers on this
app's data. P&L and the journal use weighted average cost (as Kite shows it); the tax centre
matches sales to purchases first in, first out, at the rate in force on the sale date
(15% / 10% before 23 July 2024, 20% / 12.5% after), with set-off and the yearly LTCG
exemption. Trades are restated for every split and bonus NSE recorded. The daily value is
rebuilt from the trades and the stored closes for every trading day; where a stored close is
more than 25% from the price actually paid that day (a rename onto another history, a
demerger's cost split), that stock is valued on the trades' basis and listed. Sharpe,
Sortino, drawdown and the time-weighted return come from those daily values; benchmarks put
the same cash on the same dates into each Nifty index. Charges use Zerodha's published rates;
dividends are estimated from NSE's ex-dates.
- Any other broker: "Upload holdings CSV" on the Allocation page. Gold, debt, cash, property:
  "Holdings no broker reports" on the same page, with your limits and allocation targets.
- INDmoney (US shares and crypto): Broker settings → "Connect INDmoney". It signs in on INDmoney's own
  page through INDmoney's official MCP server (`https://mcp.indmoney.com/mcp`, OAuth with PKCE, scope
  `portfolio:read` only) and reads only `networth_holdings` for US_STOCK and CRYPTO. Indian holdings are
  not read from INDmoney, because they would double the Kite ones. The app registers itself with INDmoney the
  first time anyone connects, and again if `PUBLIC_URL` changes. The refresh token is sealed per person,
  and the nightly job re-reads everyone. "Disconnect" revokes at INDmoney and removes the holdings it brought.
- US shares and crypto: the US & Crypto page. Enter ticker, quantity and average cost (in $ or ₹),
  or upload a CSV (`kind,ticker,quantity,avg_cost,cost_currency,name`; kind is US or CRYPTO).
  Priced from Yahoo Finance in dollars and in rupees at today's USD/INR, repriced when the page
  opens, on "Refresh prices" and nightly. A cost in rupees keeps the currency move in the P&L;
  a cost in dollars is converted at today's rate. They count in Allocation and Review.

Admins see which sources each person has linked (never the keys), can end one person's
Kite session or everyone's ("End all Kite sessions"), and switching off or deleting an
account ends its Kite session too. Deleting an account deletes its portfolio data.

**Portfolio area** (`frontend/src/pages/portfolio/`): the earlier Zerodha dashboard's sidebar, top bar
(date range, symbol filter, hide-values toggle) and pages, with its own navy/emerald look in
`pf.css` (dark exactly as before, plus a light set). Pages: Overview, Holdings, Holding Analytics,
Heatmap, Review and Allocation (this app's quality review of what is owned), US & Crypto, Positions,
Performance, Trade Journal, P&L Report, Intraday, Stock Analytics, Alpha Analysis, Benchmarks,
Projections, Daily Log, Tax Center, Anomalies, Behaviour, Strategy Lab and Broker settings. Values
follow the live prices during market hours. A banner says when the stored trades stop well before
the broker's holdings (the trade-based pages then miss the gap). The old dashboard's Insights
page is the "What your trades show" panel on Overview and the AI Assistant's portfolio tool; its
Market and Market Watch pages are the Market watch section of Market & Macro.

**Through the day** (Portfolio → Overview, `GET /api/portfolio/analytics/day-curve?day=`): the broker
holdings every five minutes from 9:15 to 15:30, on an axis from 9:00 to 16:00. It shows the day's profit
in ₹ or %, against the previous close or against the 9:15 open, with Nifty 50 dashed in % view. Rupees
follow "Hide", and you can pick any of the last 8 sessions. Prices come from Yahoo's five-minute bars
(`app/portfolio/intraday_curve.py`), cached 2 minutes while the market is open. Today's quantities are
used for past days. Mutual funds, cash, US shares and crypto are left out.

**Usage** (Accounts and access → Usage): active time per person today, this week, over
7/30/90 days and all time, active days, and the hours and pages they use. Time counts
only while the app is on screen and the person has moved, typed, clicked or scrolled
in the last two minutes; the server never credits more than the time that has passed.

**Integrated report:** "Integrated report (PDF)" on a full analysis, or in an
opened Combined Score row, or
`GET /api/framework/{SYMBOL}/integrated-report.pdf`. Part A is the framework
section; Part B the editorial report (when a full analysis exists); Part C the
deep report (when built). Takes up to a minute (the editorial PDF is generated
the first time).

**Explanation:** "Explain this decision" asks gpt-oss (Groq). If the model is
unavailable or its answer disagrees with the decision, a rule-based explanation
is shown instead.

**NSE MCP servers** (official corporate actions, price history Yahoo lacks, live quotes, breadth):

```bash
cd backend
.venv/bin/python -m app.ingestion.nse_mcp.runner --actions       # corporate actions, every stock
.venv/bin/python -m app.ingestion.nse_mcp.runner --fill-prices   # history for stocks with none stored
curl -s localhost:3002/api/nse/status                  # both servers and their tools
curl -s localhost:3002/api/nse/quote/ITC               # live quote
```


---

## Regulatory record and credit ratings

SEBI's enforcement orders and the credit rating letters companies file with NSE
(`backend/app/fundamental/risk/`). A serious SEBI order fails the framework's core gate.
Credit ratings affect nothing: they appear only in the Editorial Report.

```bash
cd backend
.venv/bin/python -m app.fundamental.risk.runner --sebi --read-orders   # weekly: new SEBI orders, then read the ones naming a company
.venv/bin/python -m app.fundamental.risk.runner --credit --months 2    # weekly: recent rating letters (all companies, month by month)
.venv/bin/python -m app.fundamental.risk.runner --refresh-decisions    # re-apply classifications with the current flags (seconds)
.venv/bin/python -m app.fundamental.risk.runner --reparse-credit       # only after changing rating_text.py: read every stored letter again
```

First fill (done 2026-10-30): `--sebi --since 2021-10-01 --read-orders` and
`--credit --months 15`, about an hour each.

---

## Market & Macro

The Market & Macro page and FPI flows (`backend/app/markets/macro/`). Context only: nothing
here feeds a score.

```bash
cd backend
.venv/bin/python -m app.markets.macro.runner              # daily, after the market closes
.venv/bin/python -m app.markets.macro.runner --history    # first fill (done 2026-10-30)
```

RBI's page shows only today's rates and the news feeds hold about a day, so run this
daily. It also reads the Economic Times and Mint headlines.

**Market watch** (top of the page, `app/markets/macro/watch.py`, `GET /api/macro/watch`): Nifty 50,
GIFT Nifty, Sensex, Nifty Bank, India VIX; world indices; the rupee against USD, EUR, GBP and
JPY; gold, silver, Brent and WTI; and the ADRs of Indian companies with their rupee value.
Yahoo Finance, plus GIFT Nifty from NSE's market status. Read on demand, kept a minute in
Redis, and refreshed every minute while the page is open; nothing to schedule.

Earnings estimates (weekly, about an hour; shown on the stock, not scored):

```bash
cd backend
.venv/bin/python -m app.ingestion.estimate_revisions_client
```

---

## Dark and light theme

The button at the right of the top bar switches every page, and the browser remembers the choice. Dark is the default. All colours are tokens in `frontend/src/index.css`: `:root` holds dark, `[data-theme="light"]` holds light, so a new colour belongs there rather than in a component. Tailwind colours are tokens too (`frontend/tailwind.config.js`): restart Vite after changing that file. The Editorial Report, the deep report's exhibits and the CANSLIM book are paper documents and look the same in both themes. PDFs and HTML exports stay as they were.

## Fundamentals update once a quarter

The daily job re-reads a company only after its result date on the results calendar, and stops once that quarter is in. Prices, and scores built on them, still update daily. The only other refresh is your own click on **Run full analysis**.

## Company KPIs

The operating numbers, segments and future plans each company publishes, read from its quarterly investor presentation, or its results press release when it has no deck. Found on the Combined Score page's stock rows and in the Full Analysis **Company KPIs** tab. Every number was found printed on the page it links to. Nothing here feeds a score.

```bash
cd backend && .venv/bin/python -m app.fundamental.company_kpis.runner --symbols RAINBOW,TCS   # one company now
cd backend && .venv/bin/python -m app.fundamental.company_kpis.runner                         # what is due, for an hour at most
```

It uses Gemini (`GEMINI_API_KEY`, model `company_kpi_model` in `app/config.py`), which reads the PDF itself. Each quarter is read once, holdings first, then the largest companies. When the day's Gemini allowance runs out, the rest stay due for the next night.

## Market Structure & Breadth

Markets > Market Structure & Breadth shows the market's condition, sector rotation, breadth and how leadership has behaved. Method: `docs/specs/market_structure_audit_and_plan.md`.

```bash
cd backend && .venv/bin/python -m app.markets.structure.runner   # rebuilds every reading from stored prices in about 15 seconds; runs nightly
```

Windows, thresholds and the list of indices can be changed under Method on the page. The readings show on the Stage, Trendline and Combined pages and can be filtered, but feed no score. US is not built: no US data is stored.

## Daily Market Intelligence

Markets → Daily Market Intelligence (`backend/app/markets/daily/`, `GET /api/daily/session`). A daily discovery layer
that ranks and points and feeds no score. It shows the last **completed** session, from NSE's own full
bhavcopy (`sec_bhavdata_full_DDMMYYYY.csv`), which has official prices, volume, turnover, trades, and
delivery quantity and %.

```bash
cd backend
uv run python -m app.markets.daily.runner                 # nightly (daily job): new sessions + missing NSE index closes
uv run python -m app.markets.daily.runner --sessions 300  # how many sessions to keep covered (first run fills ~a year)
```

- **Holidays:** on a holiday NSE's archive serves the previous day's file again. The date inside the file
  decides the session, and weekends are tried for special sessions (Muhurat, a Budget Sunday).
- **Formulas:**
  - change % = close ÷ NSE's previous close − 1.
  - Average volume over 20/50 sessions leaves the session out and is adjusted for splits and bonuses
    (`nse_corporate_actions`).
  - RVOL = volume ÷ the 20-session average.
  - Delivery change is in percentage points against the previous session.
  - RSI 14 is Wilder's, on adjusted closes.
  - RS = 20-session return − Nifty 500's.
- **Reused, not recomputed:** % above the 20/50/200-day averages and the 52-week highs and lows come
  from Market Structure's breadth (simple averages).
- **Display:** delivery is never labelled institutional buying. The session table is cached in Redis
  and sent gzipped (about 450 KB), and filters and sorting run in the browser.
- **Watchlist:** the star uses the Stage watchlist.
- **Phase 2 sections** (Unusual volume, Price & volume expansion, Highs & lows, Closing strength):
  - CLV = ((close − low) − (high − close)) ÷ (high − low), blank when high = low.
  - Volume trend = mean volume of the last 5 sessions ÷ the 20-session average.
  - "Near resistance" = within 3% below the highest high of the 20 sessions before.
  - Consolidating = 10-day range ≤ 8% of the close.
  - 52-week highs and lows use Market Structure's rule (the 251 sessions before, at least 200 traded), on
    the official session. The overview counts them from the same lists, so the overview and the tables agree.
  - The stored-history high is from the app's price store (since Sep 2023), not an all-time high.
  - Weekly and monthly expansion use rolling blocks of 5 and 21 completed sessions.
  - When Market Structure's breadth read too few stocks that day (the nightly job has not run), the
    overview marks it incomplete.
- **Phase 3 sections** (Accumulation, Delivery activity; `backend/app/markets/daily/accumulation.py` holds every formula):
  - OBV and the A/D line change over 20 sessions, in days of average volume. Up/down volume and up- and
    down-day volume trends are also measured, along with delivery trend (last 10 sessions against the
    40 before), delivery against its usual level (60 sessions), support (50-session average and higher
    lows), ATR contraction and volume dry-up.
  - The early-accumulation score (0–100) is given only to *consolidating* shares: 20-session range
    ≤ 15%, net move at most 60% of that range, and a 20-session move between −8% and +15%. It counts
    the signs present, with points per sign, rescaled when delivery data is missing, and each row
    lists which signs are met. It is not a forecast and has not been tested against later returns.
  - ETFs come from NSE's list (`nse_etfs`, refreshed nightly). They are shown only with "Including ETFs"
    and never scored.
- **Phase 4:**
  - **Sector rotation:** a table by sector, with Market Structure's rotation class.
  - **Research shortlist:** seven checks, each reading one engine's own stored number (`GET /api/daily/research`):
    Combined Score quality, sector rotation, RS, accumulation, tightening, trendline and stage. Nothing is
    blended into a score.
  - **Drawer links:** "Open Stage chart / Trendline chart" in the stock drawer jumps to that stock's own page.
- **Full reference:** pages, endpoints, sources, formulas, refresh times and limits are in
  `docs/specs/daily_market_intelligence.md`.

## One stock across every page

Opening a stock anywhere shows an "Across the app" panel with every other page's reading for it: Combined Score,
Quick Screener, CANSLIM, Stage, Trendline Pressure, daily RSI / MACD / Bollinger Bands / volume, sector rotation
and the full analysis. The panel sits inside each page's own opened stock (CANSLIM and Combined Score rows,
Stage and Trendline detail, Portfolio Review, the Full Analysis overview). On pages whose rows open nothing
(Quick Screener, Technical Screener, MACD, RSI Divergence, RSI Momentum), clicking the stock's name opens it
in a side drawer. `GET /api/stocks/glance/{symbol}` (`backend/app/glance.py`). It only displays: every
number is that page's own stored reading, nothing is combined, and no screen feeds another. The technical
readings use the Technical Screener's own indicators on the stored daily closes.

## AI Assistant

AI Assistant in the top bar is a chat that can act: "Try full analysis of HCL Tech", "How does Petronet look?", "Show the top Pre-Breakout stocks", "Show me oversold stocks in Nifty 50", "Open Market & Macro", "What do my trades show?". Type, or click the mic, speak and pause: it sends itself. Conversations are saved and listed on the left.

It runs on Groq (`LLM_MODEL`, then `ASSISTANT_FALLBACK_MODEL` on a rate limit) and the mic uses `whisper-large-v3` (`VOICE_MODEL`), all on `LLM_API_KEY`, so the key never reaches the browser. Audio is not stored. The model can only call the tools listed in `backend/app/agents/assistant/tools.py`: it has no database access, and no tool can place an order. One message can start at most 2 full analyses, and a stock analysed today is not repeated unless you ask. Questions about your own trading go to the portfolio insights tool, which reads only the signed-in person's own closed trades (the person comes from the session, never from the model) and shows the rule-based result word for word.

## Trendline Pressure

Stocks under a falling resistance line, before the breakout. Design: `docs/specs/trendline_pressure_design.md`.

```bash
cd backend && .venv/bin/python -m app.technical.trendlines.runner   # scans every stock's stored prices in under a minute
cd backend && .venv/bin/python -m app.technical.trendlines.backtest # replays past dates for the Does it work? table; also runs on Sundays
```

Phase 1 is built. It has not been backtested: Phase 2 covers that, VCP detection, editable weights, manual line adjustment and links into other pages.

## Stage Screener

A separate page for Stan Weinstein's four stages on every stock with prices, from stored prices. It reads no other score and feeds none. Method, thresholds and test results: `docs/specs/stage_screener_methodology.md`.

```bash
cd backend && .venv/bin/python -m app.technical.stages.runner        # replays every stock's history, about a minute, nothing fetched
cd backend && .venv/bin/python -m scripts.refresh_nifty_lists   # NSE's index lists; the weekly job does this
```

The page's Thresholds panel saves overrides to `stage_thresholds`; saving replays the whole history with the new values.

## Combined Score and convergence

The Combined Score page ranks stocks by a combined number and classes them with gates. The number never sets the class. Audit, formula and results: `docs/specs/investment_convergence_audit_and_plan.md`.

```bash
cd backend && .venv/bin/python -m app.convergence.runner   # rebuilds today's read in seconds, nothing fetched
```

Weights and gates are on the page under Method. Saving rebuilds today's read; earlier days keep the version they were recorded with.

## Scheduled runs

Three `launchd` jobs keep the data current (`backend/scripts/scheduled/`):

- **Daily, 20:30:** prices; results re-reads for stocks that reported (`app.fundamental.results.runner`: Quick Screener, Combined Score, decisions); Relative Strength and Technical for every stock; CANSLIM; stages for every stock; trendlines; convergence; macro, FPI, news; company KPIs from new filings; full analyses for stocks that have one and whose new quarter landed, at most 10 a night. Log: `backend/cache/scheduled_daily.log`
- **Weekly, Sunday 09:00:** SEBI orders, rating letters, decisions, estimates, corporate actions, NSE's index lists. Log: `backend/cache/scheduled_weekly.log`
- **F&O prices, Monday to Friday 9:10 to about 15:36:** saves NSE's option prices of NIFTY and BANKNIFTY every minute (F&O section above). It needs no
  Docker, uses no AI model, and does nothing on holidays. It is not part of the nightly job, so pausing one does not pause the other. If the Mac wakes
  or you log in later in the day, it starts then. It keeps the Mac from idle sleep until the close, but a closed lid still stops it.
  Log: `backend/cache/scheduled_fno_minutes.log`

The first two start Docker if it is off. A Mac that is asleep runs the job when it wakes; one
that is shut down misses it. A missed weekly job starts by itself when the app is open and the market is closed
(`app/jobs/missed.py`); a missed nightly job does not, but the evening update covers its price steps.

**New listings (in the app, once a week):** NSE's IPO list, and the newly listed main-board companies added with their prices. The backend starts it
(`scripts/scheduled/ipo.sh`) once Sunday 9:00 has passed and the market is closed. It ends as failed if NSE's list gives no listing at all. Log:
`backend/cache/scheduled_ipo.log`

**Evening update (in the app, no schedule):** once NSE's daily file is out (about 18:00), the backend stores the final prices, fetches Yahoo's
5-minute prices and runs every price-based screen. A step that fails or is cut off runs again at a later check, at most three times a session
(`app/prices/catch_up_steps.py`).

**Background jobs page (Jobs in the left menu, admin only):** what each job does, how far a running one is, when it should be finished, and
what earlier runs did. Small windows at the bottom right show the evening, weekly, new-listings and nightly jobs on every page. The record is
`backend/cache/jobs.sqlite` (`app/jobs/ledger.py`); the wording and the usual times are in `app/jobs/catalogue.py`, so a new step is described there.
Every step runs at low priority and on the free AI models (`app/jobs/steps.py`).

macOS protects `~/Downloads`, so each job runs through an app in `~/Applications`
(Screener Daily, Screener Weekly, Screener FnO Minutes) that asks once for access to Downloads: click Allow.

```bash
launchctl list | grep fundamentalscreener                                # check they are loaded
launchctl kickstart gui/$(id -u)/com.fundamentalscreener.daily           # run one now
launchctl unload ~/Library/LaunchAgents/com.fundamentalscreener.daily.plist   # stop one
launchctl unload ~/Library/LaunchAgents/com.fundamentalscreener.fno-minutes.plist   # stop saving F&O prices; what is saved stays
```
