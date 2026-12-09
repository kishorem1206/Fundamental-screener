# Application gap analysis: reference vs our app

**Classifications:**
- **Impl** = already implemented;
- **Partial**;
- **Missing**;
- **Data** = available in data, not shown;
- **Calc** = requires a new calculation;
- **Ext** = requires external data;
- **UI** = needs UI improvement.

Every "Missing" or "Calc" item lists the search that ruled out an existing implementation. Searches covered `backend/app` and `frontend/src`, case-insensitive (method in §0).

Reference IDs ([hh:mm]) are save times; see `REFERENCE_PAGE_INVENTORY.md`.

## 0. How the app was searched
- I searched every `.py`, `.ts` and `.tsx` file under `backend/app` and `frontend/src` with a Python regex pass. Patterns covered:
  - piotroski, sloan/accrual, reverse dcf / implied growth, earnings power / EPV, dcf, dupont, roiic / incremental capital, moat;
  - normalized profit, goodwill, segment / pbit, cyclical, shari'a;
  - residual momentum, rs rating, minervini / vcp, qullamaggie, livermore, zanger, kell, harris, elliott, wilder / rma, z-score / pe band, trajectory / point-in-time;
  - tcv / deal win, attrition / headcount, user / custom ratio, beta, dividend yield, vs nifty, wacc / capm, sensitivity, swot, independent director, reaction;
  - option chain, watchlist, risk per trade / position size, canslim, p25 / quartile / industry median, debtor days, asset turnover, cfo/ebitda, capex/depreciation, doubling, shareholding, macro, estimates.
- Then I read the matching files.
- **Table list:** `backend/app/infrastructure/database/models.py` (117 tables, listed in the session).
- **A known limit:** one read-only query on `fw_scores` failed on database permissions. Its coverage is described from the code (`backend/app/fundamental/framework/store.py`, `momentum.py`), not from row counts.

## 1. Chart screen (shared chrome, all saves)

| Reference item | Status | App evidence | Note |
|---|---|---|---|
| Index strip | Partial (UI) | Markets pages and the chart's market panels; no strip on the chart | `chart/ChartTab.tsx`, `pages/markets` |
| Timeframes 5m/15m/1H/D/W | **Impl** (ours has more) | 11 timeframes, custom intervals (W1) | `chart/shell/Menus.tsx` |
| Data source (Shared/Broker/Kite/Dhan) | Partial | NSE first, with Kite when logged in (live prices); no user switch | `backend/app/prices/live.py` |
| Panes 1–8 | Partial | 1, 2 or 4 charts | `chart/layout/LayoutBar.tsx:58` |
| Saved layouts, draft | **Impl** | `chart_layouts` | `layout/LayoutBar.tsx` |
| Named drawing sets | **Missing** | no "drawing set" in the code (searched `drawing set\|drawingSet`) | drawings are per stock with a timeframe scope (`chart_drawings`) |
| Screen grab with annotate/share | Partial | Screenshot with the Kishore Stock Screener badge; no annotate step; sharing stays local | `chart/layout/snapshot.ts` |
| Light mode | **Impl** | theme tokens | `frontend/src/index.css` |
| Install app (PWA) | Missing | — | Low value for a personal app |
| Drawing rail (87 tools), magnet, undo, object tree | **Impl** (ours deeper) | D0–D7 parity work | `chart/drawings/*` |
| Strategies (markers), Indicators | **Impl** | strategy tester, indicator dialog | `indicators/StrategyTester.tsx`, `IndicatorMenu.tsx` |
| Community chat | Missing, by design | Community screen holds private notes only (W12 decision) | `screens/MarketScreens.tsx` |
| Per-user watermark | Missing | — | Not needed for a personal app |

## 2. [03:26] Snapshot

| Item | Status | App evidence | Note |
|---|---|---|---|
| Key stats tiles (market cap, P/E, P/B, EV/EBITDA, ROE, ROCE, D/E, dividend yield, beta, promoter) | Partial (UI) | chart `DetailsPanel` (price, P/E, market cap, dividend yield, EPS chart, performance); Full Analysis Overview has the rest | `chart/screens/FundamentalScreens.tsx:121`; no single compact tile grid in the chart panel |
| Normalised P/E | Partial | `core_ttm` drops a one-off *quarter*; no other-income normalization | `framework/valuation.py:110` |
| Beta | Data | yfinance beta and our own computations exist | `ingestion/yfinance_client.py`, `research_context.py`; not shown in the chart panel |
| 52-week range bar | Partial | 52-week high/low exist (MCP, price stats) | `framework/price_stats.py`; no range bar in the panel |
| Screener scorecard (every method, n/N checks, open screener) | **Partial** | "Stock across the app" glance: framework, quick, CANSLIM, Stage, Trendline, market, technical, analysis | `backend/app/glance.py:117`; our methods differ. We have no Minervini, Qullamaggie, Livermore, Blueprint, Zanger, Kell or Harris (searched: 0 hits except Minervini/VCP terms inside Trendline/Stage). Not shown as n/N checklists |
| Market percentiles (momentum, fundamentals, technicals, RS) | Partial | framework scores, RS framework (vs market, vs sector, percentile), CANSLIM RS rating | `framework/relative_strength.py`, `canslim/score.py`; no single "rank in the whole market" strip |
| Factor momentum: 12-1, residual, vol-adjusted | **Calc** | none (searched `residual.?momentum`: 0 hits; the 12-1 hits were unrelated) | |
| Price performance vs Nifty (1M–3Y) | **Impl** | `interpretation/peer_price_performance.py`, `price_chart.py`; Seasonals and performance in the Details panel | |
| Sharia screen | **Calc / Ext** | 0 hits for `shari'a` | Needs a stated rule set (debt and interest-income ratios); the rules must be cited |
| Key ratios card by business model | Partial | sector frameworks per industry (`fundamental/sectors/it_services.py` …) | Our sector frameworks score; they are not shown as "peer-relative, not rated" cards |
| Latest results line | **Impl** | Quarterly tab, results calendar | |
| Moat (8/8 tests) | **Missing as a card** | "moat" appears only in the LLM schema and metrics registry | Every input exists: ROCE history (Screener), OPM history, FCF, peers, market cap. A new derived card |
| Competitors with scores | **Impl** | Peers tab and framework scores | `full-analysis/tabs/PeerSection.tsx` |
| Financial snapshot (10-year bars, CAGR, ROCE 3-year average, OPM vs 3y) | **Impl** | Financials tab, `TrendChart.tsx` | |
| Ownership, 12 quarters | **Impl** | `shareholding`, `shareholding_screener`; Risks tab | Not in the chart panel (UI) |

## 3. [03:53] Business

| Item | Status | App evidence |
|---|---|---|
| About, products | **Impl** | `company_summary`, `fa_stock_business_profile`; Overview |
| Industry operating metrics (TCV, constant-currency growth, headcount, attrition) | **Impl** (ours more careful) | `ingestion/quarterly_operating_metrics_ingestion.py`, `company_kpis` (Gemini once a quarter), the Company KPIs tab. Ours avoids the reference's "56 people" error through gold sets and validation |
| Management in its own words | **Impl** | `concall_highlights`, `management_guidance`, the Concall tab |
| Operating events (2 years, classified) | Partial | `governance_events`, NSE filings, News/Calendar | No classified "deal wins / acquisitions" timeline (UI) |
| Segment economics (revenue, PBIT, margin, growth, assets, flags) | Partial | `business_segments`; PBIT in the Deep Report (`bie/derive.py`, `bie/report/builder.py`); segments in the research cards | No three-way share bars (revenue/profit/assets) or margin-trend flags in the app tabs (UI) |
| Acquisitions & exits | **Impl** | `research_more.growth_mix` (organic vs acquired) | |
| Goodwill & intangibles (% of equity, trend) | **Impl** | `research_more.py`, goodwill cross-check (memory: share-swap deals) | |
| Exports / FX / commodities | Partial (ours better) | sector drivers (`research_more.industry`); we do not print a generic commodity mapping | Keep it that way: no generic text (house rule) |
| Brand strength from margins | Calc (small) | OPM median and spread are computable from Screener history | |
| Cycle (down-years, swings, position in range, switch signals) | **Impl / Partial** | `research_more.cycle` | "Position in range" (TTM OPM percentile vs its own history) and trend-switch signals are missing (Calc, small) |
| Value chain (named in filings) | **Impl** (ours better) | BRSR-based value chain (`research_more.value_chain`) | The reference has false matches (EVERESTIND) |
| Strategy & outlook | **Impl** | `management_guidance`, `company_plans` | |
| Moat tests | see §2 | | |
| Management, board, committees, independence | **Impl** | `governance.py` (NSE CG XBRL) | |
| "What these sources can't tell you" | Partial (UI) | our source ledger (`reporting/source_ledger.py`) | No per-section "limits" box |

## 4. [03:58] Fundamentals

| Item | Status | App evidence | Note |
|---|---|---|---|
| Ratio vs industry median with P25–P75 and n comparable | **Partial** | sector medians in Peers (`PeerSection.tsx:128`) | No quartiles: 0 hits for `p25\|quartile` in fundamentals. Calc (cheap: same universe) |
| Matched-basis peer benchmark (fiscal year end, source, consolidated) | Partial | consolidated-first rule (memory); same-source Screener | No explicit "n comparable / excluded" count (UI) |
| Fundamental score with 4 pillars and thresholds | **Impl** (different model) | framework: business quality, quality, valuation, technical, RS, quantitative (`framework/*`), the Scores tab | Methods differ; we **don't** change ours (rule). What's missing: user-adjustable weights (C) and per-metric threshold tooltips (UI) |
| Earnings bridge (reported → normalized; one-off other income > 1.5× the 5-year median) | **Calc** | `core_ttm` handles a one-off quarter only; P&L Intelligence covers income quality (`pl_income_quality`) | |
| Piotroski F-score (9 tests) | **Impl** | `calculations/engine.py:570`, ScoresSection | Check the denominator rule when a test can't run (the reference uses /8) |
| Sloan accruals | **Impl** | `calculations/engine.py` | |
| Two-stage DCF | **Impl** (Deep Report) | `bie/valuation.py`, `framework/valuation.py` (`_deep_report`) | |
| EPV | **Impl** | `research_more.fair_values` | |
| Historical-multiple fair value, margin of safety | **Impl** (ours extra) | `research_more.py:263` | |
| Reverse DCF (implied growth vs delivered) | **Calc** | 0 hits | Uses the DCF inputs we already have |
| Valuation score (absolute + relative) | **Impl** (different) | `framework/valuation.py` (vs history, vs sector, FCF yield) | |
| Standardized statements (income, balance sheet, cash flow, ratios) | **Impl** | the Financials and three Intelligence tabs | |
| Revenue/PAT doubling time | **Impl** | `metrics/registry.py` ("doubling") | |
| CANSLIM letters | **Impl** | `canslim/*`, the CANSLIM page | |
| Industry leader by quality and rank | Partial | `framework/sector_rank.py` | Not shown as "leader · rank n of N" (UI) |

## 5. [04:02] Ratios

| Item | Status | App evidence |
|---|---|---|
| Every ratio with a 10-year trend, formula under the name | Partial (UI) | metric registry definitions (`metrics/registry.py`), `TrendChart.tsx`; formulas are not printed under each ratio |
| Year-on-year growth with the formula written out | **Impl** | Financials |
| **Your ratios** (user formulas over yearly fundamentals, shown on every stock) | **Missing** | 0 hits for `user_ratio\|custom_ratio`; `chart_scripts` (W6) is a **price-series** formula language only (`indicators/ScriptsTab.tsx`) | The checker in `backend/app/technical/chart/script.py` could be reused for yearly fields (Calc) |

## 6. [04:05] Financials

| Item | Status | App evidence |
|---|---|---|
| 12-year P&L, CAGR 3/5/10 | **Impl** | Financials tab; chart `FinancialsScreen` |
| Yearly/Quarterly chart toggle, 13 series | **Impl** | `FinancialsScreen` (annual/quarterly), W13 fundamental panes |
| Quarterly hub with YoY/QoQ | **Impl** | Quarterly tab (`QuarterlySection.tsx`, `quarterly_growth.py`) |
| Quarterly P/E from single-quarter EPS | Do not copy | misleading (reference §15) |

## 7. [04:09] Trajectory

| Item | Status | App evidence | Note |
|---|---|---|---|
| Monthly replay of quality, valuation, fundamental and trend, using only data known then | **Partial / Calc** | `fw_scores` keeps one row per day from when scoring began; `momentum.py` **reconstructs** quality as at today, 6 months and 12 months | A monthly replay needs a point-in-time rebuild: results dated +60/+45 days, as the reference does, or our known filing dates |
| Market-cycle phase per month (B/D/N codes) | **Missing** | no phase taxonomy; nearest are Stage (Weinstein) history (`stage_history`) and convergence history | Stage history is a defensible, documented alternative |
| Macro series (normalized P/E, ROE, ROCE, P/B over time) | Partial | `valuation_history` (P/E, P/B history) and `historical_valuation.py`; Screener ROCE history | Not shown as small multiples (UI) |

## 8. [04:15] Events

| Item | Status | App evidence |
|---|---|---|
| Worth knowing now (results date, price adjustment, notable filing) | Partial | `results_calendar`, `nse_corporate_actions`, `governance_events`; the chart Calendar panel | No single "now" box (UI) |
| Corporate events, filings, news | **Impl** | `company_news`, NSE filings, `market_news`; chart News/Filings screens |
| Our screeners now | Partial | `glance.py` |
| **Results-reaction model** (abnormal return vs Nifty, tilt from pre-event features, out-of-sample table) | **Calc** | 0 hits for `reaction` | We hold `results_calendar` and daily prices from 2006, enough for an event study. The tilt must stay odds-only, never a call |
| "Typical move" (median of the stock's own past reactions) | **Calc** | — | Cheap, and useful on its own |

## 9. [04:20] Research report

| Item | Status | App evidence |
|---|---|---|
| A 27-section report with a navigator | **Impl** (ours deeper) | Editorial Report and Deep Report (BIE): sector-first PDF, real sources, validation (`fa_verification_results`) |
| Macro overview | **Impl** | `macro_points`, Markets & Macro page |
| Board composition and committees | **Impl** | `governance.py` |
| Capex ÷ depreciation, CWIP | **Calc** (small) | no `capex/dep` hit; inputs are in the cash flow and balance sheet |
| Working-capital days, cash conversion cycle | **Impl** | `fundamental/sectors/*` (debtor days and others), Balance Sheet Intelligence |
| DuPont (3-factor, averaged balances) | **Impl** | `calculations/engine.py`, Balance Sheet Intelligence, `bank_roe_engine.py` |
| DCF WACC inputs, sensitivity grid | **Impl** | `research_more.py` (sensitivity), `bie/valuation.py` |
| ROIIC (rolling 3 years) | **Calc** | 0 hits |
| SWOT built from computed facts | **Missing** | 0 hits for `swot`; AI analysis has an executive summary and risks only |
| Mechanical FY+1/FY+2 projection | Partial | `forward_estimates`, `estimate_snapshots` (consensus, kept separate) | Ours uses consensus, labelled; a mechanical projection would duplicate it. Do not add |
| "Not included" list with reasons | Partial (UI) | the source ledger |
| Quality-check badge | **Impl** (ours better) | gold sets, validation gate, report checker (`reporting/report_check.py`) |

## 10. [04:24] Multibagger

| Item | Status | App evidence |
|---|---|---|
| Weekly Wilder RMA(10/30) cross, 26-week breakout on volume, ATR trailing stop | **Calc** | Wilder smoothing exists (`technical/stages/indicators.py`, `mtf/rsi.py`); no 10/30 weekly cross screen |
| Weekly P/E with ±1σ/±2σ bands (prior 156 weeks only) and Z-score | **Partial** | `valuation_history` plus `historical_valuation.py` (percentile vs own median, ±15% band) | Bands and Z need a weekly P/E series: price (2006+) ÷ EPS by filing date (Calc) |
| Gates (quality pass, Stage 2, weekly RSI > 50, cheap within 26 weeks) | Partial | Stage (`stage_scores`), MTF RSI, framework quality | Each part exists; the combination is new |
| Forward returns after past signals (+4/13/26/52 weeks) | Partial | the strategy tester (W6) | Not attached to this signal |

## 11. [04:29] Watchlists

| Item | Status | App evidence |
|---|---|---|
| User lists, + New, filter, click to load into the chart | **Impl** | `WatchlistPanel` (`chart/panels/MarketPanels.tsx:25`), `chart_watchlists` |
| My portfolio (by account) as a list | **Data** | `pf_holdings` and `pf_connections` (read-only portfolio) |
| Every index, and each index's constituents as lists | **Data** | `nifty_indices`, `index_constituents` (`routes/technical/nifty_index.py:39`) |
| Completed close with date | **Impl** | live and stored prices |
| Smallcases | Ext | no source; skip |

## 12. [04:35] Options & OI

| Item | Status | App evidence |
|---|---|---|
| Options chain, IV, OI | **Impl** (ours better: no broker login) | `OptionsScreen`, `VolatilityScreen` (`screens/MarketScreens.tsx`), NSE live pages (`ingestion/nse_live_pages.py`) |
| Futures OI history | **Impl** | `FoHistory.tsx`, `technical/chart/fo_history.py` |
| OI by strike chart | Partial | the option chain table; check whether a by-strike bar chart exists (UI) |

## 13. [04:40] / [04:46] Plan trade and Script editor

| Item | Status | App evidence | Note |
|---|---|---|---|
| Capital, risk %, entry, stop → quantity, value, risk | **Partial** | D7 long/short positions: account size, risk % or amount, whole lots, quantity, target and stop amounts (`chart/drawings/forecast.ts`) | Ours is a drawing; there is no panel form and no saved "plan" record |
| Strategy choice and pre-save checks (stop distance, fits capital, chart not against it, no event in 3 weeks) | **Calc / UI** | results calendar, Stage/trend reads exist | Must stay "a plan, not advice"; no order buttons (house rule) |
| Read / Facts tabs | Unverifiable | — | |
| Script editor | **Impl** (ours deeper) | My scripts: a full expression language with sma/ema/rma/wma/rsi/atr/highest/lowest/stdev/cross…, checked on the server | Theirs: EMA/SMA/RSI/ATR plus simple crossovers |

## 14. Where our app is already better (keep)
- **Verified numbers:**
  - gold sets, the validation gate, and the report checker; the reference's own report fails its check;
  - NSE first, with 20 years of adjusted NSE prices;
  - ROCE from Screener only, on one basis. The reference shows ROE on four different bases.
- **Operating metrics** are extracted with validation, so we avoid errors like the "56 people" headcount.
- **Value chain** comes from BRSR, not from fuzzy name matches.
- **Options** come from NSE with no broker login. The Script language is richer.
- **Drawing tools** and the chart workspace are deeper: 87 tools, D0–D7 parity.

## 15. Summary counts (reference items assessed: 109)

| Status | Count | Examples |
|---|---|---|
| Already implemented | 38 | Piotroski, DCF, EPV, DuPont, statements, governance, value chain, options |
| Partial | 35 | screener scorecard, market percentiles, segment view, P/E bands, trajectory, plan trade |
| Missing | 9 | moat card, Your ratios, SWOT, named drawing sets, market-cycle phases, PWA, community, watermark, Sharia |
| Available in data | 4 | beta, portfolio-as-watchlist, index constituents, macro series over time |
| Requires new calculation | 15 | reverse DCF, ROIIC, normalized-profit bridge, results reaction, factor momentum, P/E Z-bands, RMA weekly cross, capex/dep, P25–P75 |
| Requires external data | 2 | Sharia rule set (if not derivable), smallcases |
| Needs UI improvement | 6 | the chart Fundamentals panel, ratio cards with formula and trend, the "now" box, the limits box, the leader rank, small multiples |

The counts are approximate. Some items fall under two headings (for example Partial + UI); each is counted once, under its main status.
