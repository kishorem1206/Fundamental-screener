# TradingView-style workspace — implementation roadmap

6 Dec 2026, revised the same day to your decisions:
- 5-minute is the finest timeframe;
- no new stored market values; real time is mimicked from the existing live feed;
- intraday is NSE first, Yahoo fills the gaps;
- only your drawings, layouts and templates are saved;
- price adjustment is handled carefully.

Nothing here is implemented. Each phase needs your approval and ends with a report and a stop. Scope: the workspace
lives in the **Technical Screener** first; opening it from any page is the last phase.

**Rules for every phase**
- No screener, scoring or existing-endpoint change; new endpoints only.
- No new market-data tables and no retention changes.
- Package installs and migrations (user-content tables only) only inside the phase that names them, with your
  approval.
- No paid API.
- Tests run without bench_env.
- Each phase is one commit, so it can be reverted.

**Field key, used in every phase block:**
- (1) objective
- (2) existing files
- (3) new files
- (4) backend
- (5) frontend
- (6) database
- (7) external APIs
- (8) data
- (9) steps
- (10) acceptance
- (11) automated tests
- (12) manual checks
- (13) performance
- (14) rollback
- (15) depends on
- (16) complexity
- (17) open decisions

## Dependency order

```mermaid
flowchart LR
  P0[0 Audit - done] --> P1[1 Price-adjustment rule + guards]
  P0 --> P2[2 Library + contracts]
  P1 & P2 --> P4[4 Core chart]
  P4 --> P3[3 Live forming candle]
  P4 --> P5[5 Indicator library]
  P4 --> P6[6 Drawings + measurement]
  P5 --> P7[7 Multi-timeframe]
  P3 --> P7
  P5 --> P8[8 Patterns]
  P4 --> P9[9 Sector + index]
  P6 --> P10[10 Layouts + multi-chart + replay]
  P7 & P8 & P9 & P10 --> P11[11 Screener links, app-wide open, validation]
```

Phase 3 keeps its number but now follows Phase 4: it adds the live refresh to the chart Phase 4 builds.

---

### Phase 0 — Audit and baseline (done)
| | |
|---|---|
| 1–3 | `docs/specs/tradingview/*`. No code |
| 10 | Documents delivered; every cited path exists |
| 14 | Delete the documents |
| 16 | Low |

### Phase 1 — Price-adjustment rule and guards
| | |
|---|---|
| 1 Objective | One written adjustment rule for the chart, locked in by tests, before any chart code |
| 2 Existing | `prices/nse_stocks.py` (split/bonus, `adj_close = close`), `ingestion/nse_mcp/history.py::adjust` (folds dividends into `adj_close`), `prices/live.py` L251, `technical/bollinger/candles.py` (`daily_rows` reads `close`; `_adjust` for intraday), `technical/data/market_data.py` (`auto_adjust=True`). Readers of `adj_close`: `technical/stages/runner.py` and `indicators.py`, `technical/opportunities/structure_job.py`, `technical/data/stored_bars.py`, `markets/structure/breadth.py` and `view.py`, `portfolio/analysis.py`, `fundamental/framework/price_stats.py`, `routes/markets/prices.py` |
| 3 New | `backend/tests/technical/test_price_adjustment_rule.py`; a section in `TRADINGVIEW_CHARTING_ARCHITECTURE.md` (§3.5, already drafted) |
| 4 Backend | None in app code |
| 5 Frontend | None |
| 6 DB | None. Read-only checks only |
| 7 APIs | None |
| 8 Data | `price_bars_daily`: 0 rows with `adj_close ≠ close` today [M] |
| 9 Steps | Re-run the read-only count; write the tests; report the `adj_close` readers and what each would see if a dividend-adjusted row appeared |
| 10 Acceptance | Tests pass today. The `adj_close = close` test fails on a synthetic dividend-adjusted row in a rolled-back transaction, proving the guard works |
| 11 Tests | (a) every `NSE`/`live_*` row has `adj_close = close`; (b) chart code never reads `adj_close` or imports `market_data` (added in Phase 4); (c) chart candles equal `bollinger/candles.candles()` (added in Phase 4) |
| 12 Manual | Spot-check one stock with a recent split: chart close equals the Bollinger chart and the NSE bhavcopy × factor |
| 13 Performance | One count query |
| 14 Rollback | Delete the test file |
| 15 Depends on | 0 |
| 16 Complexity | Low |
| 17 Decisions | Whether to make the MCP gap-fill path write `adj_close = close`. That is a separate change to an existing ingestion module with its own approval; 0 rows are affected today |

### Phase 2 — Library and contracts
| | |
|---|---|
| 1 | Settle the chart engine and the data contracts |
| 2 | `bollinger/candles.py`, `bollinger/sessions.py`, `routes/technical/bollinger.py` (contract precedent), `routes/markets/prices.py` (`/live` state) |
| 3 | `docs/specs/tradingview/CONTRACTS.md`; a throwaway spike branch |
| 4 | Contract for `/api/technical/chart/{symbol}/candles` (with `since`) and `/indicators` (documented, not built) |
| 5 | Spike: Lightweight Charts with 2,000 daily candles plus one trendline primitive (not merged) |
| 6 | None |
| 7 | None |
| 8 | Existing tables |
| 9 | Licence review (attribution placement); spike measures load and pan; contract written |
| 10 | Spike renders 2,000 candles, pans smoothly, a drawn line survives a timeframe change; contract approved |
| 11 | None (spike) |
| 12 | Try the spike |
| 13 | First render under 300 ms for 2,000 candles (to confirm) |
| 14 | Delete the spike branch |
| 15 | 0 |
| 16 | Low–Medium |
| 17 | Where the TradingView attribution shows (library decided: Lightweight Charts) |

### Phase 4 — Core chart in the Technical Screener
| | |
|---|---|
| 1 | A real chart tab on the data already stored |
| 2 | `pages/technical/TechnicalScreener.tsx`, `bollingerApi.ts` (`TIMEFRAMES`), `BollingerDetail.tsx`, `MtfDetail.tsx`, `OpportunityDetail.tsx`, `TVScreenerPage.tsx`, `bollinger/candles.py` |
| 3 | `pages/technical/chart/{ChartWorkspace.tsx, engine/*, chartApi.ts}`, `technical/chart/candles.py`, `routes/technical/chart.py` |
| 4 | `GET /api/technical/chart/{symbol}/candles` (reuses `candles.py`; adds 45M and `since`) |
| 5 | "Chart" tab: symbol search, one shared timeframe selector (5M, 10M, 15M, 30M, 45M, 1H, 2H, 4H, 1D, 1W, 1M), chart types (candles, hollow, Heikin Ashi, OHLC, line, area, baseline), zoom, pan, crosshair, volume pane, a source label per candle (NSE / YAHOO / live), provisional styling for partial and forming candles; "Open in chart" buttons in the three detail panels; TradingView scanner rows open the chart |
| 6 | None |
| 7 | None |
| 8 | `price_bars_daily`, `intraday_bars` (NSE first, Yahoo gaps), `index_bars_daily` |
| 9 | Install the library (approval), build the wrapper, the endpoint, the tab, then the buttons |
| 10 | Any stock opens on every timeframe it has data for; candles equal the Bollinger chart's candles; every NSE stock in `stocks` (2,624) opens on 1D/1W/1M; a stock without intraday bars gets them on first open through the existing backfill-and-watch step (`routes/technical/bollinger.py` L33-39), with a "fetching intraday history" state; existing screens unchanged |
| 11 | Endpoint equals `bollinger/candles.candles()` for 3 stocks × 10 timeframes; 45M bucket tests; the Phase 1 guards (b) and (c); `tsc`; export build |
| 12 | Compare with the Bollinger chart; zoom and pan on 5 years of daily data |
| 13 | Paged windows (`to`, `limit`); target under 300 ms server time for 1,500 candles |
| 14 | Revert the commit (tab and endpoint are new) |
| 15 | 1, 2 |
| 16 | Medium |
| 17 | Default timeframe; D13 (on-demand intraday, recommended, or record all stocks) |

### Phase 3 — Live forming candle (mimicked, nothing stored)
| | |
|---|---|
| 1 | The last candle follows the market while NSE is open, on any timeframe |
| 2 | `prices/live.py` (minute feed, provisional daily row L251, recorder call L338-340), `technical/bollinger/recorder.py` (upserts the forming 5M bar each minute), `bollinger/candles.py` (`complete`, `partial`), `routes/markets/prices.py` `/live` |
| 3 | A refresh hook in `pages/technical/chart/` |
| 4 | None beyond Phase 4's `since` parameter |
| 5 | Poll `…/candles?tf=&since=` every 60 s while `/api/prices/live` says the market is open and the feed is running; replace or append the last candle; show "Closed" or "Live feed off" otherwise |
| 6 | None |
| 7 | None |
| 8 | Only what the existing feed already writes |
| 9 | Hook, states, then tests |
| 10 | During a session the last 5M, 15M, 1H and 1D candles change each minute and match the Bollinger chart; no new rows written by the chart; polling stops when the market closes |
| 11 | Unit test: with a forming bar in fixtures, `since` returns it with `done = false` and the right aggregate on 15M, 1H and 1D |
| 12 | Watch one stock for 10 minutes during a session beside the Bollinger chart |
| 13 | One small query per open chart a minute |
| 14 | Revert |
| 15 | 4 |
| 16 | Low |
| 17 | None |

### Phase 5 — Indicator library
| | |
|---|---|
| 1 | Add, remove and configure indicators, with templates; same numbers as the screeners |
| 2 | `technical/indicators/plugins/*`, `mtf/*`, `bollinger/engine.py`, `stages/indicators.py`, `opportunities/structure.py` (read only) |
| 3 | `technical/chart/indicators.py` (registry); new plugins (SMA, EMA, WMA, ATR, Supertrend, ADX, Stochastic, Stoch RSI, CCI, ROC, Williams %R, Keltner, Donchian, StdDev, OBV, MFI, CMF, A/D, VWAP, Anchored VWAP, Ichimoku, PSAR, pivots); `pages/technical/chart/indicators/*` |
| 4 | `GET /api/technical/chart/{symbol}/indicators`, computed on every request (no cache) |
| 5 | Indicator search, add/remove, inputs, colours, panes, show/hide, templates |
| 6 | `indicator_templates` (per user) |
| 7 | None |
| 8 | Same candles as Phase 4. VWAP, MFI and Volume Profile use 5M volume, which is unknown on `partial` bars (shown as a gap) |
| 9 | Registry first, existing indicators exposed, then new plugins one by one |
| 10 | RSI, MACD and Bollinger values equal the screener values for the same stock and timeframe; each new indicator matches a reference calculation |
| 11 | Golden tests per indicator; equality tests against the screener engines; SMA/EMA/ATR agreement with the existing copies |
| 12 | Visual check against a reference chart for 2 stocks (reading only) |
| 13 | Warm-up bars computed server-side, per request |
| 14 | Revert; templates table unused |
| 15 | 4 |
| 16 | Medium–High (many small pieces) |
| 17 | Default indicator set |

### Phase 6 — Drawing and measurement tools
| | |
|---|---|
| 1 | Manual analysis, saved per user |
| 2 | `pages/trendlines/TrendlineChart.tsx` (drag pattern), `trendline_manual` (left as is) |
| 3 | `pages/technical/chart/drawings/*` (primitives and controller), `technical/chart/store.py` |
| 4 | Drawings CRUD per user, with version |
| 5 | Trendline, ray, horizontal and vertical line, channel, rectangle/zone, Fibonacci retracement and extension, text, arrow, freehand, regression channel; measure (price, %, bars, sessions, dates, drawdown, recovery); select, move, resize, edit, delete; per-timeframe or all-timeframe scope |
| 6 | `chart_drawings` |
| 7 | None |
| 8 | Candle times and prices only, never pixels |
| 9 | Controller, tool families one at a time, then persistence |
| 10 | Drawings reopen exactly after reload and on another timeframe; measure values equal the candle data |
| 11 | Store tests (user isolation, version conflict); measurement maths tests |
| 12 | Draw each tool on 3 stocks, reload, switch timeframes |
| 13 | Hit-testing on visible drawings only |
| 14 | Revert; table unused |
| 15 | 4 |
| 16 | High |
| 17 | Show `trendline_manual` lines read-only in the workspace? Fan and arc tools later? |

### Phase 7 — Multi-timeframe analysis
| | |
|---|---|
| 1 | One panel that shows where timeframes agree or conflict |
| 2 | `technical/mtf/confluence.py`, `pages/technical/components/MtfDetail.tsx` |
| 3 | `technical/chart/mtf_matrix.py`, a matrix component |
| 4 | For each timeframe from 1M (month) down to 5M: price vs MAs, RSI, MACD, Bollinger position, Supertrend, ADX, trend, momentum, volume confirmation, support/resistance, breakout status, each with an as-of time |
| 5 | Matrix beside the chart; clicking a cell switches the chart's timeframe; refreshed with Phase 3's live poll |
| 6 | None |
| 7 | None |
| 8 | Freshness rule: a timeframe is "current" when its last candle is complete or forming in today's session from the live feed; intraday rows are marked "stale" when the feed is off |
| 9 | Reuse the Phase 5 registry; no new formulas |
| 10 | Values equal the indicator panes; stale timeframes visibly marked |
| 11 | Matrix tests on fixtures |
| 12 | Compare with the MTF page for 3 stocks |
| 13 | One request per stock (server computes all timeframes) |
| 14 | Revert |
| 15 | 3, 5 |
| 16 | Medium |
| 17 | Which signals define "trend" per timeframe |

### Phase 8 — Candlestick and chart patterns
| | |
|---|---|
| 1 | Annotate detected patterns, with explanations and limits |
| 2 | `trendlines/engine.py` (pivots, breakouts, VCP), `stages/classify.py`, `opportunities/structure.py::pivots` |
| 3 | `technical/chart/patterns/{candles.py, charts.py}` |
| 4 | Candlestick rules (the 17 in the brief, each with conditions, prior candles, direction, confirmation, volume, timeframe); chart patterns from the existing pivots; computed on request, not stored |
| 5 | Markers with an explanation popover and a "not a guarantee" note |
| 6 | None |
| 7 | None |
| 8 | Candles. Patterns on 5M Yahoo or `partial` bars are flagged lower-confidence (approximate highs and lows) |
| 9 | Candlestick rules first (deterministic), then chart patterns with confidence |
| 10 | Each rule matches hand-labelled fixtures; low-confidence chart patterns flagged "needs manual confirmation" |
| 11 | Fixture tests per pattern |
| 12 | Review 20 detections by eye |
| 13 | Only on the visible window |
| 14 | Revert |
| 15 | 5 |
| 16 | Medium (candles) to High (chart patterns) |
| 17 | Which chart patterns are shown at all |

### Phase 9 — Sector and index analysis
| | |
|---|---|
| 1 | Sector and index charts, comparisons and breadth inside the workspace |
| 2 | `index_bars_daily`, `prices/benchmarks.py`, `markets/structure/{rs,breadth}.py`, `index_constituents` |
| 3 | Sector endpoints under `/api/technical/chart/sector/*` |
| 4 | Official NSE index candles (daily, weekly, monthly; never averaged prices); sector breadth (above 20/50/200, A/D) computed on request per mapped sector |
| 5 | Index as a chart symbol; compare overlay and ratio line (stock vs sector, Nifty 50, Nifty 500); leaders and laggards |
| 6 | None |
| 7 | None |
| 8 | Daily index bars only. There is no intraday index source without a broker (decision 6 Dec). The live index value comes from the existing feed for today's candle |
| 9 | Map sector to index, endpoints, then UI |
| 10 | Ratio and RS values equal `markets/structure/rs.py` for the same inputs |
| 11 | Mapping and ratio tests |
| 12 | Compare with the Market Structure page |
| 13 | Breadth over a sector's members computed on request; measured before considering anything else |
| 14 | Revert |
| 15 | 4 |
| 16 | Medium |
| 17 | Sector mapping source (Screener's or NSE's basic industry) |

### Phase 10 — Layouts, multi-chart, replay
| | |
|---|---|
| 1 | 1/2/4-chart layouts, sync, saved named layouts, replay |
| 3 | A layout manager |
| 4 | Layout CRUD per user |
| 5 | Grid layouts; sync timeframe, crosshair, symbol; replay that steps through stored candles (daily for 5 years; 5M for the roughly 60–90 days kept) |
| 6 | `chart_layouts` |
| 10 | Layouts restore exactly; 4 charts stay responsive |
| 11 | Store tests |
| 13 | Charts on the same symbol share one request |
| 14 | Revert |
| 15 | 6 |
| 16 | High |
| 17 | None |

### Phase 11 — Screener links, app-wide open, final validation
| | |
|---|---|
| 1 | Connect the chart to every screener and open it from any page |
| 2 | `shared/components/StockGlance.tsx` (`openGlance`, `openOnPage`), `App.tsx:97-132`, the Stage, Trendline, CANSLIM and Combined Score pages |
| 4 | None, or a combined context endpoint reusing `/api/stocks/glance` |
| 5 | "Open chart" in the glance drawer; screener signals as chart overlays; a context side panel (fundamental score, Stage, MTF, sector, RS) |
| 10 | The chart opens from every page with the stock and timeframe kept; screener numbers equal chart numbers |
| 11 | Consistency tests across screeners and the chart; full suite; export build |
| 12 | Walk every page |
| 13 | Open 20 stocks in sequence |
| 14 | Revert |
| 15 | 7, 8, 9, 10 |
| 16 | Medium |
| 17 | Which pages get the button first |

## Recommended first implementation steps
1. **Phase 1:** the price-adjustment rule and its guard tests. Small, mostly read-only, and it protects everything
   after it.
2. **Phase 2:** library and contracts.
3. **Phase 4:** the core chart in the Technical Screener, on the data already stored.
4. **Phase 3:** the live forming candle.

None of these needs a paid service or new market-data storage.
