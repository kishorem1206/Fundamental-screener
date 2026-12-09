# Reference page inventory: the `Trade` folder

Date: 7 Dec 2026.
- **Folder:** `Sundar anna website/Trade/` (13 files, 6.3 MB).
- **Read-only:** nothing in the app, database or reference folder was changed.

## 1. What the folder is
- **13 single-file browser saves** ("SingleFile"-style). Each has its CSS inlined (about 135 KB), its images inlined as `data:` URLs, and two `<script>` tags: one empty and one 1,800-byte save helper.
  - **No application JavaScript, JSON or API responses were saved.** Every number on the pages is in the HTML itself.
  - **Charts** were captured as frozen `<canvas>` bitmaps or inline SVG. Their underlying series can only be read from accessible labels (`aria-label`, `title` tooltips) and the SVG `<text>` nodes.
- **One site, one stock, one screen.** Every save is Mindful Finance's **Chart Studio** (`screener.creativedrops.in`) on **TCS, daily**, with the right-hand side panel showing a different section.
  - So the 13 "pages" are really 13 states of one screen: 9 sub-tabs of the Fundamentals panel, plus Watchlists, Options & OI, Plan trade, and Plan trade with the Script editor open.
  - Filenames are just save times (`Mindful Finance： Your money, mindfully (07_12_2026 HH：MM：SS).html`) and say nothing about content. This document refers to each by its save time.
- **Shared chrome on every page** (identical in all 13):
  - **Index ticker:** Nifty 50, GIFT Nifty, Sensex, Bank Nifty, Next 50, Midcap 150, Smallcap 100, Nifty IT, Fin Nifty, Nifty 500.
  - **"Research, not investment advice"** and a Context toggle.
  - **Top bar:** Chart Studio, market (India), Ticker or F&O search, data source (Shared / Broker / Kite / Dhan), panes 1–8, saved layout, and Draft save.
  - **Utility buttons:** install app, light mode, screen grab, full screen, named drawing set, watchlist toggle, page feedback and a rating.
  - **Chart toolbar:**
    - timeframes 5m, 15m, 1H, D, W;
    - the drawing-set picker;
    - Candles, Strategies, Indicators and More;
    - the left drawing rail (pointer, pen, eraser, then Lines, Fibonacci, Shapes, Channels, Manual patterns, Elliott Wave, Positions, Measure, Notes);
    - quick measure, magnet, undo/redo, chart objects and hide drawings.
  - **The chart:** TCS daily candles, O 2563.00 H 2665.00 L 2555.50 C 2664.60 +118.60 (+4.66%). The chart's accessible label reads "from 3,010.81 to 2,664.6; down 11.5%; high 3,204.28, low 1,971.79, 342 points".
  - **Bottom bar:** Script editor, Script settings & report, Strategy lab, Stock analysis ↗, Plan trade, and "TCS · D · historical/delayed data".
  - **Right icon strip:** Watchlists, Options & OI, Fundamentals, Plan trade, Scripts, Script settings & report.

## 2. The 13 saves

| # | Save | Panel ▸ section | Size | Canvases | SVGs | Tables | Buttons | Outbound hosts | Content (headings) |
|---|---|---|---|---|---|---|---|---|---|
| 1 | 19:03:26 | Fundamentals ▸ **Snapshot** | 462 KB | 8 | 64 | 3 | 63 | screener.in | Key stats, 52-week range, screener scorecard (11 methods), market percentiles, price performance vs Nifty 50, Sharia screen, key ratios card, latest results, business at a glance, moat, competitors, financial snapshot, ownership (12 quarters) |
| 2 | 19:03:53 | Fundamentals ▸ **Business** | 471 KB | 8 | 66 | 3 | 66 | nseindia, nsearchives, bseindia, screener.in, tcs.com | About, products & services, industry lens (TCV, constant-currency growth, headcount, attrition), management quotes, operating events, segment economics, acquisitions & exits, goodwill & intangibles, exports/FX/commodities, brand strength, cycle, value chain, strategy & outlook, moat (7 tests), management, competitors, "what these sources can't tell you" |
| 3 | 19:03:58 | Fundamentals ▸ **Fundamentals** | 543 KB | 8 | 85 | 8 | 70 | screener.in | Key ratios (5 first-level, 2 supporting, valuation), peer candidate table (53), historical financials, score weights, fundamental score (4 pillars, 19 metrics), earnings bridge, Piotroski F-score, valuation models (blend, DCF, EPV, reverse DCF), standardized statements, valuation vs peers, revenue/PAT doubling time, CANSLIM read, quarterly margin trend, peer percentile snapshot |
| 4 | 19:04:02 | Fundamentals ▸ **Ratios** | 448 KB | 8 | 72 | 6 | 62 | — | First-level, supporting and valuation ratios with industry medians and P25–P75, the peer table, year-on-year growth from filings, **Your ratios** (user formulas) |
| 5 | 19:04:05 | Fundamentals ▸ **Financials** | 498 KB | 8 | 78 | 4 | 64 | screener.in | Historical financials (12 years), CAGR table, financial charts (Yearly/Quarterly, 13 series), annual P&L, quarterly hub (key stats, 13 quarters with YoY/QoQ) |
| 6 | 19:04:09 | Fundamentals ▸ **Trajectory** | 695 KB | **40** | 183 | 5 | 156 | — | Score trajectory (Quality, Valuation, Fundamental, Trend, Price; 1Y/3Y/All), monthly market-cycle phase strip (73 months), macro mini-charts (P/E normalized, ROE normalized, ROCE, P/B), each a small chart with its own drawing tools |
| 7 | 19:04:15 | Fundamentals ▸ **Events** | 432 KB | 8 | 58 | 2 | 61 | news.google.com, nsearchives | What is worth knowing now, calendar, corporate events, latest exchange filings, in the news, results-reaction model and its out-of-sample test table |
| 8 | 19:04:20 | Fundamentals ▸ **Research** | 536 KB | 8 | 74 | **28** | 89 | — | 27-section research report (executive summary to financial summary with FY27E/FY28E), a quality-check badge, and a section navigator |
| 9 | 19:04:24 | Fundamentals ▸ **Multibagger** | 665 KB | **24** | 134 | 5 | 126 | — | Weekly RMA(10/30) chart with crosses and breakouts, weekly P/E with ±1σ/±2σ bands, "why this matched", 7 gates, valuation Z-score, quality gate, forward returns after past crosses |
| 10 | 19:04:29 | **Watchlists** | 499 KB | 8 | 59 | 1 | **203** | — | Watchlist groups (my portfolio by account, smallcases, all market indices, each index's constituents), 149 index rows with last close and change |
| 11 | 19:04:35 | **Options & OI** (Derivatives) | 426 KB | 8 | 58 | 1 | 58 | — | Broker sign-in prompt (Zerodha), with views OI by strike, Options chain, Implied volatility and Futures OI history. **No data captured** (not signed in) |
| 12 | 19:04:40 | **Plan trade** | 431 KB | 8 | 69 | 1 | 69 | — | Plan / Read / Facts tabs; capital, risk per trade (0.5/1/2%), entry, stop, buy-qty, worth, you-risk; strategy choice (6); pre-save checks; "Save the plan" |
| 13 | 19:04:46 | **Plan trade + Script editor** | 319 KB | 8 | 69 | 1 | 76 | — | As #12, plus the Script editor overlay (new/save/apply; Pine-style preview: EMA, SMA, RSI, ATR, inputs, plots, simple long-only crossovers) |

**Not captured:**
- The **Strategy lab**, **Script settings & report**, the **Indicators** dialog, **Strategies** markers and the **More** menu were not opened in any save.
- The Trajectory, Multibagger and macro charts are canvases: only their accessible summaries and tooltips are readable.
- Anything those pages load on interaction (other Yearly/Quarterly series, the Balance sheet, Cash flow and Ratios statement tabs, sorting, hovering) is **unverifiable** from the saves.

## 3. Design tokens found in the inlined CSS (identical on every save)
- **Colours:**
  - primary `#6d5de8` (hover `#9185ff`), gold `#f2b632`;
  - ink `#f7f3fb`, muted `#cbc5d4`, subtle `#9e96aa`, tertiary `#827b91`;
  - canvas `#0b0a11`, surfaces `#121018`, `#181520`, `#1f1b29`;
  - hairlines `#2d2739` and `#3d3550`;
  - success `#42b85f`, danger `#f05a61`, warning `#f0913a`, info `#9b92ff`.
- **Type:** Inter for display and text, JetBrains Mono for numbers. Sizes are mostly 10.5–14 px (11 px and 12 px most common), with 18–20 px for section titles.
- **Shape:** radius 12/16/20 px and pill 9999 px; space 16/24 px; a soft card shadow; motion 0.14 s / 0.22 s.
- **Themes:** dark by default, with a light-mode switch. Only the dark tokens were saved.

## 4. The app's corresponding pages
The closest match is our **chart workspace** (Technical Screener ▸ Chart). It has the same idea: a chart with stock screens and right-hand panels. The fundamental depth lives in **Full Analysis**.

| Reference | Closest app page(s) | Paths |
|---|---|---|
| Chart Studio shell (all saves) | Chart workspace | `frontend/src/pages/technical/chart/ChartTab.tsx`, `ChartWorkspace.tsx`, `shell/*`, `layout/*` |
| Fundamentals ▸ Snapshot | Chart **Details** panel; Stock-across-the-app glance; Full Analysis ▸ Overview | `chart/screens/FundamentalScreens.tsx` (`DetailsPanel`), `backend/app/glance.py`, `full-analysis/tabs/OverviewSection.tsx` |
| ▸ Business | Full Analysis ▸ Overview / Sector / Risks research cards; Company KPIs | `full-analysis/research/ResearchCards.tsx`, `backend/app/reporting/research_more.py`, `research_context.py`, `governance.py` |
| ▸ Fundamentals | Full Analysis ▸ Scores, Stock Quality, P&L / Balance Sheet / Cash Flow Intelligence | `full-analysis/tabs/ScoresSection.tsx`, `backend/app/fundamental/framework/*`, `calculations/engine.py` |
| ▸ Ratios | Full Analysis ▸ Peers and Sector | `full-analysis/tabs/PeerSection.tsx`, `SectorSection.tsx` |
| ▸ Financials | Chart **Financials** screen; Full Analysis ▸ Financials, Quarterly | `chart/screens/FundamentalScreens.tsx` (`FinancialsScreen`), `full-analysis/tabs/FinancialsSection.tsx`, `QuarterlySection.tsx` |
| ▸ Trajectory | Quality momentum (6/12-month quality change); no monthly trajectory | `backend/app/fundamental/framework/momentum.py`, `store.py` (`fw_scores`) |
| ▸ Events | Chart **Calendar**, **News** and **Filings**; Full Analysis ▸ News, Calendar | `chart/panels/MarketPanels.tsx`, `chart/screens/StockScreens.tsx`, `full-analysis/tabs/NewsSection.tsx`, `CalendarSection.tsx` |
| ▸ Research | **Editorial Report** and **Deep Report** (BIE) | `full-analysis/EditorialReport.tsx`, `tabs/DeepReportSection.tsx`, `backend/app/fundamental/bie/*` |
| ▸ Multibagger | Stage Screener (weekly stages), CANSLIM; no weekly RMA-cross or P/E-band screen | `pages/stage-screener`, `backend/app/technical/stages/*` |
| Watchlists | Chart **Watchlist** and **Hotlists** panels | `chart/panels/MarketPanels.tsx`, table `chart_watchlists` |
| Options & OI | Chart **Options** and **Volatility** screens (NSE, no login); F&O history | `chart/screens/MarketScreens.tsx`, `FoHistory.tsx`, `backend/app/technical/chart/screens.py`, `fo_history.py` |
| Plan trade | Long/short **position** drawings (D7, theoretical) | `chart/drawings/forecast.ts`, `tools.ts` |
| Script editor | **My scripts** (formula language) and the Strategy tester | `chart/indicators/ScriptsTab.tsx`, `StrategyTester.tsx`, table `chart_scripts` |

**Count:** 13 reference states map to 14 existing app surfaces. All 13 have an app counterpart (Options & OI only partly); none is entirely without one. Details are in `APPLICATION_GAP_ANALYSIS.md`.
