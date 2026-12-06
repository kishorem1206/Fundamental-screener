# TradingView-style workspace — current state audit

Audit of 6 Dec 2026, read only. Brief: `BRIEF.md`. Scope agreed: the workspace starts under the **Technical Screener
page**; opening it from every page's stock click comes later.

**Evidence labels used in all six documents**

| Label | Meaning |
|---|---|
| **[R]** | Repository fact, read in the code (file:line) |
| **[M]** | Measured today with a read-only query |
| **[T]** | Result of an actual API call today |
| **[D]** | Official provider documentation (URL in the provider document) |
| **[S]** | Search result or third-party page; needs confirmation |
| **[Rec]** | Recommendation |
| **[A]** | Assumption that needs your approval |

Paths: `frontend/src/…` and `backend/app/…` unless written in full.

---

## 1. Summary
- **[R] No real chart workspace exists yet.** Every price chart in the Technical Screener is hand-drawn SVG, built for
  one purpose. The only chart library installed is `recharts` (`frontend/package.json`), which has no candlestick
  mark; `BollingerChart.tsx:1-2` says so in its header comment.
- **[R] The charts are good single-purpose views.** They have candles, volume panes, indicator panes, a crosshair with
  an OHLC readout, timeframe buttons, candle-count selectors, divergence lines and one draggable manual trendline. None
  supports zoom or pan, chart types, adding or removing indicators, drawing tools (apart from that one line), saved
  layouts or measurement.
- **[R] The backend already has the hard parts of a candle service.**
  - Daily bars come from NSE and are split- and bonus-adjusted.
  - 5-minute bars are recorded from NSE minute readings.
  - Session-aligned aggregation produces 10M–4H.
  - Indicator engines exist for RSI, MACD, Bollinger, divergence, Stage, Trendline and relative-strength rotation.
- **[R] There is no 1-minute OHLCV anywhere.** **[T]** Neither NSE MCP server offers intraday candles (see the provider
  document).

## 2. Chart components (frontend)

| Component | What it draws | Interaction | Data (API → route) |
|---|---|---|---|
| `pages/technical/components/BollingerChart.tsx` | Candles, Bollinger bands (upper, mid, lower, fill), volume pane; the forming candle drawn hollow | Vertical crosshair with OHLC readout (L72-100); redraws on resize | `getBollingerChart` (`pages/technical/bollingerApi.ts:70`) → `GET /api/technical/bollinger/chart/{sym}?tf=&bars=` (`backend/app/routes/technical/bollinger.py` L152) |
| `pages/technical/components/MtfChart.tsx` | Candles plus an RSI pane (70/60/50/30) or a MACD pane (line, signal, histogram); divergence lines on price and RSI (L103-111) | Crosshair (L69-112) | `getMtfChart` (`mtfApi.ts:55`) → `GET /api/technical/mtf/{rsi\|macd}/chart/{sym}` (`routes/technical/mtf.py` L121) |
| `BollingerDetail.tsx`, `MtfDetail.tsx` | Full-screen panel: chart plus the signal and confluence tables | Timeframe buttons (Bollinger L184-186, MTF L137-138); candle count 60/100/150/250/400 | as above, plus `/stock/{sym}` |
| `OpportunityDetail.tsx` | Chart switcher (L288): Bollinger, RSI, MACD or Trendline | Timeframe buttons L291; Trendline mode 1D/1W only (L111, L297) | `/api/technical/opportunities/stock/{sym}` plus the chart calls above |
| `pages/stage-screener/StageChart.tsx` | Weekly candles, stage bands, SMA 30/10, breakout and breakdown markers, support and resistance, volume and RS panes | Crosshair and tooltip; 1Y/2Y/All (L12, L85) | `api.stageStock` → `GET /api/stages/stock` (`routes/technical/stages.py` L166) |
| `pages/trendlines/TrendlineChart.tsx` | Candles, EMAs, detected falling resistance lines (lifecycle, touches, projection), support, volume, OBV, RSI 14, MACD 12/26/9 | Crosshair; ranges; line views; **manual line with two draggable handles, saved to the server** (L99-112, L160-161, L200-202) | `api.trendlineStock` → `GET /api/trendlines/stock` (`routes/technical/trendlines.py` L253); `PUT/DELETE /api/trendlines/manual` |
| `pages/markets/structure/RotationChart.tsx` | Relative rotation graph (index trails in 4 quadrants) | Hover; click to pick | `/api/market/rotation` |
| `shared/charts/PriceHistoryChart.tsx` | recharts area chart of closes, 1y/5y | Toggle only | Full Analysis Overview tab |
| `pages/technical/components/TVScreenerPage.tsx` | Table only (TradingView scanner fields, not a TradingView chart) | Rows open nothing | `POST /api/technical/tv/scan` |

**[R] Technical Screener structure.**
- `TechnicalScreener.tsx` holds the tab in state (L25): Opportunities, RSI, MACD, Bollinger, TradingView (L46-50).
- A row click opens `BollingerDetail` (`BollingerPage` L342, L389), `MtfDetail` (`MtfPage` L278, L324) or
  `OpportunityDetail` (`OpportunityDashboard` L286, L484-510).
- **The Technical Screener does not use the app-wide stock panel.** `StockGlance` and its drawer (`App.tsx:132`,
  `openGlance` in `StockGlance.tsx:145`, `openOnPage` L151/L183, `useOpenOnPage` in `App.tsx:97-99`) are used by other
  pages. That is the route for opening the chart from any page later.

**[R] Chart state.**
- No chart settings are saved. Timeframe, candle count, range and view reset on reopen.
- localStorage holds only screener settings: `opportunity_settings_v1`, `tv_screener_settings_v1`.
- Timeframe buttons are rebuilt inline in five places. `TIMEFRAMES` = 1M, 1W, 1D, 4H, 2H, 1H, 30M, 15M, 10M, 5M
  (`bollingerApi.ts:4`).
- **No indicator is computed in the frontend.** Every series arrives computed from the backend.

## 3. Data flow (verified end to end)

**Bollinger and MTF charts (all ten timeframes):**
```
BollingerChart / MtfChart
  → pages/technical/{bollingerApi,mtfApi}.ts
  → routes/technical/{bollinger,mtf}.py
  → app/technical/bollinger/candles.py::candles(db, stock_id, tf)        (L213)
       ├─ 1D/1W/1M: price_bars_daily                                       (weeks start Monday)
       ├─ 5M: intraday_bars interval=5m                                    (NSE-recorded; Yahoo before that)
       ├─ 10/15/30M, 1H: aggregate() from 5M                               (L98; session rules in bollinger/sessions.py)
       ├─ 1H before the 5M history: intraday_bars interval=60m (Yahoo)
       ├─ 2H/4H: from 1H
       └─ _adjust() (L140): split/bonus factors from nse_corporate_actions, applied at read time
  → engine (bands / RSI / MACD + divergence) → JSON candles with done/partial/src → SVG
```

**Stage chart:** `StageChart` → `/api/stages/stock` → `stage_history` plus weekly bars from `price_bars_daily`,
benchmark Nifty 500 from `index_bars_daily`.

**Trendline chart:** `TrendlineChart` → `/api/trendlines/stock` → `price_bars_daily` (1D/1W) → `trendlines/engine.py`,
plus EMAs, OBV, RSI and MACD computed in the route (`routes/technical/trendlines.py` L28, L273) and `trendline_manual`.

**[R] A second, inconsistent path** serves `/api/technical/macd/chart` (POST) and the agent-bus indicator endpoint:
`technical/data/market_data.py::get_ohlcv`.
- It gets intraday bars from Yahoo (`auto_adjust=True`, L100).
- Its 4H is "every 4 consecutive 1H bars", not session-aligned (L80-81).
- Intraday timestamps are cut down to the date (L25, L70).
- Stored NSE bars are used only for 1D/1W/1M.

The workspace must not build on this path.

## 4. Market data in the database
Measured **[M]** on 6 Dec 2026 with read-only queries:

| Table (`infrastructure/database/models.py`) | Interval | Source | Coverage | Rows / size |
|---|---|---|---|---|
| `price_bars_daily` (L1618) | 1D | NSE bhavcopy (`markets/daily/bhavcopy.py`, `prices/nse_stocks.py`); NSE MCP fill (`ingestion/nse_mcp/history.py`); provisional `live_nse`/`live_kite` rows (`prices/live.py`); legacy `YAHOO` | 2,618 of 2,624 stocks; 2021-11-08 → 2026-12-04 | 2,494,401 rows, 544 MB (≈218 B/row with indexes) |
| `intraday_bars` (L1582, migration 0070) | 5m, 60m | 5m: NSE minute readings (`technical/bollinger/recorder.py`) and Yahoo (`backfill.py`); 60m: Yahoo and NSE 5m rolled up (`maintain.py`) | 1,276 stocks (Nifty 500 + watched); 5m 2026-08-24 →; 60m 2023-12-06 → | 5m NSE 38,415 · 5m Yahoo 4,871,937 · 60m Yahoo 5,069,677; 1.9 GB (≈191 B/row) |
| `index_bars_daily` (L1641) | 1D | NSE index file (`prices/nse_indices.py`), live rows | 175 indices, sectoral included | 106,117 rows, 29 MB |
| `nse_bhavcopy_daily` (L1803) | 1D, unadjusted | NSE full bhavcopy, with delivery | all symbols | — |
| `nse_corporate_actions` (L1985) | — | NSE website feed first, MCP as fallback | — | — |

**Adjustment rules:**
- **[R] Daily:** splits and bonuses use NSE factors (`prices/nse_stocks.py`), demergers a special-session ratio,
  unexplained >25% moves trigger re-checks. Dividends are not adjusted (`adj_close` = `close`, L21, L158).
- **[R] Inconsistency (latent):** the MCP fill (`ingestion/nse_mcp/history.py::adjust`) does put dividends into
  `adj_close`.
  - `adj_close` is read by Stage (`stages/runner.py`, `indicators.py`), opportunity structure
    (`opportunities/structure_job.py`), `technical/data/stored_bars.py`, breadth and structure
    (`markets/structure/breadth.py`, `view.py`), portfolio analysis and `fundamental/framework/price_stats.py`.
  - The Bollinger and MTF candles read `close`.
  - **[M] Today 0 of 2,494,401 rows have `adj_close ≠ close`** (only `NSE` and `live_nse` rows exist), so every reader
    sees the same prices.
  - The chart rule and guard tests are in `TRADINGVIEW_CHARTING_ARCHITECTURE.md` §3.5.
- **[R] Intraday:** rows are stored unadjusted and adjusted at read time (`candles.py::_adjust`).

**[M] 5-minute bars by source:**
- **NSE-recorded:** 2 trading days (2026-11-20 and 2026-12-02), 38,415 bars (2,620 partial), 1,092 stocks.
- **Yahoo:** 70 trading days (2026-08-24 → 2026-12-04), 4,871,937 bars, 1,259 stocks.

**[R] How NSE bars are written:**
- The recorder upserts the forming 5-minute bar every minute (`technical/bollinger/recorder.py` L91-97).
- An NSE bar replaces a Yahoo bar for the same slot.
- NSE bars only accrue while the backend's live feed runs during market hours (`prices/live.py` L338-340).

**[R] Session handling** (`technical/bollinger/sessions.py`):
- IST, 09:15–15:30. Candles are anchored at 09:15, and the last candle of the day may be short (4H = 09:15–13:15 and
  13:15–15:30).
- No candle crosses days.
- NSE 5m bars older than 80 days are rolled into 60m; 5m bars older than 90 days are deleted (`maintain.py`).

**[R] Live** (`prices/live.py`):
- Every 60 s: NSE website `marketStatus`, `live-analysis-stocksTraded` and `allIndices`.
- Every 300 s: day high/low from NSE MCP `cm_get_equity_stocks`.
- Kite quotes when an admin has a valid token (`portfolio/kite_connect.py`, read-only; "/quote" allowed, L24).
- These are **snapshots, not 1-minute candles**.

## 5. Indicator and analysis engines (backend)

| Area | Where | What |
|---|---|---|
| Indicator plugins | `technical/indicators/plugins/` | RSI 14 (Wilder, SMA seed), Bollinger 20/2 (population SD), MACD 12/26/9, RSI momentum, volume strength |
| Multi-timeframe | `technical/mtf/{rsi,macd,confluence}.py`, `technical/divergence/engine.py`, `technical/macd/engine.py` | RSI and MACD on 10 timeframes, divergences, confluence score |
| Bollinger | `technical/bollinger/engine.py` | Bands, bandwidth percentile (120), mid slope, relative volume (same time of day over 20 sessions), touches |
| Stage analysis | `technical/stages/indicators.py`, `classify.py` | Weekly bars, SMA 30/10 and slope, RS vs Nifty 500, RSI, MACD, volume ratio, pivots, base width, contraction |
| Trendlines | `technical/trendlines/engine.py` | Falling-resistance pivots, ATR, line lifecycle, breakouts, VCP, dry-up, accumulation, pressure (1W, 1D) |
| Opportunity structure | `technical/opportunities/structure.py` | Its **own** `sma`, `ema`, `atr`, `pivots` (L60-81), resistance, breaks, reward/risk |
| Market structure | `markets/structure/{rs,breadth,runner}.py` | RS-Ratio and RS-Momentum, quadrants, breadth (advances/declines, above 20/50/150/200) |

**[R] SMA, EMA, ATR and pivots exist in several separate places** (opportunities, trendlines, stages, the trendline
route). A chart indicator library must pick one definition per indicator, so chart values equal screener values.

**[R] Not implemented anywhere:**
- Supertrend, ADX, Stochastic, Ichimoku, Keltner, CMF.
- Candlestick patterns (doji, engulfing and so on).
- Chart patterns (head and shoulders, double top, cup and handle).

VWAP, Donchian and MFI appear only as TradingView scanner field names (`technical/tradingview_screener/*`,
`tv_screener_service.py`), not as calculations.

## 6. Saved state, drawings, users
- **[R] Drawings:** the only one is `trendline_manual` (`models.py` L2516): one line per (stock_id, timeframe) with start
  and end date and price, **no user column**, so it's shared by everyone.
- **[R] Settings:** other technical settings tables (`trendline_settings`, `stage_thresholds`, `market_settings`,
  `convergence_settings`) are also global.
- **[R] Per-user data:** only `chat_sessions`, `pf_*` and `auth_*` have a user_id. Nothing stores chart layouts,
  indicator templates or chart preferences.

## 7. Sector and index data
- **[R] Stock classification:** `stocks.macro_sector, sector, industry, basic_industry` come from Screener's
  breadcrumb (`scripts/classify_stocks_screener.py`), with Yahoo filling gaps. NSE quotes also give `basicIndustry`
  (`prices/nse_market.py` L69).
- **[R] Index constituents:** `index_constituents` (dated, niftyindices.com CSVs,
  `technical/services/nifty_index_ingestion_service.py`).
- **[R] Sector-to-index map:** `prices/benchmarks.py`.
- **[R] Sector index history:** NSE's official index levels in `index_bars_daily`, daily only. No intraday index bars
  are stored.

## 8. Tests that cover chart data today
`backend/tests/technical/`:
- `test_bollinger_{engine,classify,confluence,refine,phase6}.py`
- `test_mtf_rsi_macd.py`, `test_stages.py`, `test_trendlines.py`
- `test_stored_bars.py`, `test_volume_strength.py`
- `test_opportunities.py`, `test_opportunity_screens.py`, `test_tv_screener_service.py`

`backend/tests/markets/`: `test_market.py`, `test_daily.py`. `backend/tests/ingestion/`: `test_prices.py`,
`test_live_prices.py`.

**[R] No frontend chart tests exist** (`tsc` only).

## 9. Gaps against the brief (detail in `TRADINGVIEW_FEATURE_GAP_ANALYSIS.md`)
1. A real chart engine: zoom, pan, a price-scale drag, chart types, and indicator panes added on demand.
2. One candle API for the workspace. Reuse `bollinger/candles.py`, and retire `market_data.py`'s Yahoo intraday path
   for charts.
3. A 45M timeframe (no bucket rule yet). 1M, 2M and 3M are out of scope (decision 6 Dec: 5M is the finest).
4. An indicator library with add/remove/configure and one formula per indicator.
5. Drawing tools, measurement tools and per-user persistence.
6. A multi-timeframe dashboard beyond RSI/MACD confluence: Supertrend, ADX and trend state per timeframe.
7. Candlestick and chart-pattern recognition (none exists).
8. Sector charts with intraday data; stock-versus-sector comparison on a chart.
9. Multi-chart layouts, saved layouts, replay.
