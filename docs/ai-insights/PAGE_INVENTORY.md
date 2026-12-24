# Page inventory

Every page, tab, sub-tab and panel of the app, read from the code on 24 December 2026, not only from the menu. Each has the 12 points of the brief. “Possible summary” names what the button would cover. The rules behind it are in [PAGE_INTERPRETATION_FRAMEWORK.md](PAGE_INTERPRETATION_FRAMEWORK.md).

**Count:** 129 pages, tabs and panels in 7 groups.

**How the figures were taken:** row counts, dates and class counts come from read-only queries on the live database on 24 December 2026. They will change. Faults mentioned here are listed with file and line in [EXISTING_ANALYSIS_AND_RULE_AUDIT.md](EXISTING_ANALYSIS_AND_RULE_AUDIT.md).

## Three facts that shape the design

1. **Most choices are not in the address.** Filters, sorting, windows and open rows live in the browser. The button must send them, or the summary would describe something else.
2. **Some addresses do more than read.** `/api/technical/chart/{symbol}/candles`, `/api/portfolio/global` and `/api/portfolio/reconciliation` can fetch or save data as they answer. `/api/bie/{symbol}/research-context` can start a build. The summaries must read the stored results instead.
3. **Freshness differs inside one page.** A Combined Score row can carry a class of 24 December and fundamentals scored on 21 December. Each finding needs its own date.

## Index

| Group | Pages |
|---|---|
| [Scores and screeners](#scores-and-screeners) | Combined Score · list, Combined Score · one stock, Quick Screener, CANSLIM, Stage Screener · list, Stage Screener · one stock, Trendline Pressure · list, Trendline Pressure · one stock, Stock drawer, Assumptions · Report estimates, Assumptions · Ratios by industry, Assumptions · Business models |
| [Full analysis](#full-analysis) | Explore (landing page), Overview, Stock Quality, Editorial Report, Deep Report, Summary, Financials, Quarterly, Company KPIs, ROE & Valuation (lenders only), P&L Intelligence, Balance Sheet, Cash Flow, Scores, Sector, Peers, Risks & Catalysts, News, Calendar, Concall, AI Analysis |
| [Technical Screener](#technical-screener) | Opportunities, RSI, MACD, Bollinger, Elliott Wave, TradingView |
| [Chart workspace](#chart-workspace) | Chart, Chart panel · Timeframes, Chart panel · Sector and peers, Chart panel · Patterns, Chart panel · Elliott Wave, Chart panel · AI range, Chart panel · Research, Chart panel · Plan a trade, Chart panel · Details, Hotlists, Watchlist, Calendar, News, Chart panel · Alerts, Chart panel · Object tree, Data window, Notifications, Help, Chart · Strategy tester, Stock screen · Financials, Stock screen · Business, Stock screen · Quality, Stock screen · Technicals, Stock screen · Seasonals, Stock screen · News, Stock screen · Filings, Stock screen · Options, Stock screen · Volatility, Stock screen · Bonds, Stock screen · ETFs, Stock screen · Forecast, Stock screen · Community |
| [Markets and platform](#markets-and-platform) | Markets · Daily, Markets · Structure, Markets · Structure · Breadth, Markets · Structure · History, Markets · Macro, Markets · Macro · Results calendar, AI Assistant, Accounts and access |
| [Portfolio](#portfolio) | Overview, Holdings, Holding Analytics, Heatmap, Review, Allocation, US & Crypto, Positions, Performance, Trade Journal, P&L Report, Intraday, Tradebook, Reconciliation, Stock Analytics, Alpha Analysis, Benchmarks, Projections, Daily Log, Tax Center, Anomalies, Behaviour, Strategy Lab, Broker settings |
| [F&O](#fo) | F&O · Overview, F&O · Market analysis, F&O · Screener, F&O · Stock data, F&O · Technical signals, F&O · Open interest · OI change, F&O · Open interest · Open interest, F&O · Open interest · Multi-strike OI, F&O · Open interest · Option OI over time, F&O · Open interest · Futures OI over time, F&O · Volatility, F&O · IV chart, F&O · Live charts, F&O · Straddles, F&O · FII / DII · Summary, F&O · FII / DII · Futures and options, F&O · FII / DII · Cash market, F&O · FII / DII · FII history, F&O · Calendar · Economic, F&O · Calendar · Stock results, F&O · Calendar · Holidays, F&O · Big moves, F&O · Chain, F&O · Strategy wizard, F&O · Strategy, F&O · Expiry trades, F&O · Backtest, F&O · Watchlist, F&O · Positions, F&O · Orders, F&O · Drafts, F&O · Option strategies (Learn), F&O · Broker settings |

## Scores and screeners

Investing side. Files under `frontend/src/pages/`. Every filter, sort and open row on these pages lives in the browser only, so the button must send it. While the app runs in market hours, prices, CANSLIM, stages, trendlines, structure and the Combined Score are recalculated at most every five minutes from unfinished candles (`backend/app/prices/live.py`).

### Combined Score · list

| | |
|---|---|
| Purpose | Ranks every stock on one weighted number and sorts them separately into research classes |
| Data | `convergence_scores`, `fw_scores`, stages, trendlines, sector rotation; 2,624 stocks |
| Main metrics | Combined number, quality, technical, strength, valuation, reward to risk, confidence |
| Charts | None; a table and a strip of class counts |
| Filters and choices | Search, sector, business trend, decision, class, stage, rotation, trendline, quality momentum, sort, page, columns |
| Timeframes | Latest day only |
| Existing calculations | `backend/app/convergence/score.py` |
| Endpoints | GET `/api/framework/scores`, `/api/framework/export` |
| Freshness | 24 Dec for the class; the framework row's date is when it was scored (21 Dec), although its technical part is refreshed later |
| Labels and readings today | Seven research classes, seven decision words, valuation view, confidence |
| Missing context | The class counts at the top ignore the filters; nothing describes the filtered list |
| Possible summary | What the list holds; class mix; weak data; sectors that stand out |

### Combined Score · one stock

| | |
|---|---|
| Purpose | Shows why one stock got its number and class |
| Data | As the list, plus a year of quality history and the class history since 31 Oct 2026 |
| Main metrics | Five part scores, ten gates, levels above and below |
| Charts | Quality history |
| Filters and choices | Open row |
| Timeframes | Latest; 6 and 12 months for quality |
| Existing calculations | `backend/app/convergence/score.py`, `risk_reward.py`, `backend/app/fundamental/framework/` |
| Endpoints | GET `/api/framework/{symbol}`; POST `/api/framework/{symbol}/explain` (calls the model today) |
| Freshness | As the list |
| Labels and readings today | `why`, warnings, gates, confidence notes, all as sentences |
| Missing context | What moved the class since the last day; the decision words read like advice |
| Possible summary | Class and reason; gates not passed; what lifts and lowers the number; data gaps; change of class |

### Quick Screener

| | |
|---|---|
| Purpose | Fast approximate fundamental scores for the whole market |
| Data | `fa_quick_scores`, 2,624 rows |
| Main metrics | Overall and nine part scores, rating, valuation view, red flags |
| Charts | None |
| Filters and choices | Ranges on nine scores, search, sector, new listings, "only my picks", sort |
| Timeframes | Latest financial year, differs by stock |
| Existing calculations | `backend/app/fundamental/quick_analysis/`, `calculations/scoring.py` |
| Endpoints | GET `/api/quick-scores`, `/api/quick-scores/agreement` |
| Freshness | Scored 21 Dec |
| Labels and readings today | Five ratings, five valuation words, ready-made red-flag sentences (not shown in the table) |
| Missing context | A score of 50 or FAIR can mean "no data"; no history |
| Possible summary | What the list holds; common red flags; rows with no data; for one stock, strongest and weakest part |

### CANSLIM

| | |
|---|---|
| Purpose | Seven letter scores in William O'Neil's method |
| Data | `canslim_scores` |
| Main metrics | Seven letters, their mean, a blend with peer quality |
| Charts | None |
| Filters and choices | Search, sector, letters that must pass, sort, open row |
| Timeframes | Latest quarter, 3 years, 52 weeks |
| Existing calculations | `backend/app/canslim/score.py` |
| Endpoints | GET `/api/canslim/scores` |
| Freshness | 24 Dec |
| Labels and readings today | A sentence for each letter, a market view |
| Missing context | Its "Combined" is not the Combined Score; no test of results was found |
| Possible summary | Letters passed and not; missing letters; the market letter |

### Stage Screener · list

| | |
|---|---|
| Purpose | Places each stock in one of four price stages, from weekly candles |
| Data | `stage_scores`, 2,618 rows |
| Main metrics | Stage, sub-stage, weeks, confidence, distance from the 30-week average, relative strength |
| Charts | None |
| Filters and choices | Search, sector, stage, sub-stage, rotation, minimum confidence and strength, preset, sort |
| Timeframes | Weekly |
| Existing calculations | `backend/app/technical/stages/` |
| Endpoints | GET `/api/stages/overview`, `/api/stages/scores` |
| Freshness | 24 Dec, week still open |
| Labels and readings today | Four stages, four sub-stages, "opportunity" |
| Missing context | Tiles ignore the filters; past stages are replayed, so "last week it was" is unsafe |
| Possible summary | Stage mix; how many are near a change; sectors that stand out |

### Stage Screener · one stock

| | |
|---|---|
| Purpose | The stage of one stock with its evidence |
| Data | Weekly candles and indicators |
| Main metrics | Conditions met, unmet and not read; next-stage checks |
| Charts | Weekly price with averages and stage bands |
| Filters and choices | Selected stock |
| Timeframes | About two years of weeks |
| Existing calculations | `backend/app/technical/stages/classify.py` |
| Endpoints | GET `/api/stages/stock` |
| Freshness | 24 Dec, week still open |
| Labels and readings today | A stored explanation in sentences |
| Missing context | "confidence" is the share of conditions met, not a chance |
| Possible summary | Stage and reason; conditions not met; strength; signs of the next stage |

### Trendline Pressure · list

| | |
|---|---|
| Purpose | Stocks below or crossing a falling resistance line |
| Data | `trendline_scores`, 4,532 rows (weekly and daily) |
| Main metrics | Status, distance, touches, quality, pressure, volume traits |
| Charts | None |
| Filters and choices | Timeframe, Nifty 500, status, search, sector, stages, rotation, minimum quality and touches, traits, sort |
| Timeframes | Weekly (130 bars) or daily (300 bars) |
| Existing calculations | `backend/app/technical/trendlines/` |
| Endpoints | GET `/api/trendlines/overview`, `/api/trendlines/scores`, `/api/trendlines/evidence` |
| Freshness | 24 Dec |
| Labels and readings today | Eight statuses, five distance words |
| Missing context | Two tiles set a filter that does not match their count; test results sit on another tab |
| Possible summary | Status mix; how near; traits; what the app's test found |

### Trendline Pressure · one stock

| | |
|---|---|
| Purpose | The line itself, its touches and what happened to earlier lines |
| Data | Candles, active and past lines |
| Main metrics | Line value, slope, touches, pokes, volume, pressure parts |
| Charts | Price with lines |
| Filters and choices | Selected stock, timeframe |
| Timeframes | Weekly or daily |
| Existing calculations | `backend/app/technical/trendlines/engine.py`, `runner.py` |
| Endpoints | GET `/api/trendlines/stock` |
| Freshness | 24 Dec |
| Labels and readings today | `detail.why`, reasons a line ended |
| Missing context | Time spent near the line; next line above; weekly and daily together |
| Possible summary | Status and reason; distance and touches; volume; breaks and dropped lines; weekly against daily |

### Stock drawer

| | |
|---|---|
| Purpose | One stock's reading from each page, side by side |
| Data | Stored rows of eight pages |
| Main metrics | One line per page |
| Charts | None |
| Filters and choices | The stock |
| Timeframes | Latest of each |
| Existing calculations | `backend/app/glance.py` |
| Endpoints | GET `/api/stocks/glance/{key}` |
| Freshness | Each section has its own date; two show a wrong or missing one |
| Labels and readings today | Each page's own words, including the decision word |
| Missing context | Which readings disagree |
| Possible summary | Readings that disagree; dates that differ |

### Assumptions · Report estimates

| | |
|---|---|
| Purpose | See and change the estimates behind the deep report |
| Data | Deep report models, your changes with reasons |
| Main metrics | Value per share by three methods, growth, margins, discount rate |
| Charts | Ranking of what matters most |
| Filters and choices | Company, scenario, trial values |
| Timeframes | Forecast years |
| Existing calculations | `backend/app/fundamental/bie/` |
| Endpoints | GET `/api/bie/{symbol}/assumptions`, `/api/bie/{symbol}/assumption-ranking` |
| Freshness | Date of the report build |
| Labels and readings today | Reason when a method was skipped |
| Missing context | How far all changes together move the value |
| Possible summary | Assumptions changed; spread between methods; what matters most |

### Assumptions · Ratios by industry

| | |
|---|---|
| Purpose | Which ratios fit which business |
| Data | Ratio frameworks and a company's ratios beside its peers |
| Main metrics | Ratio, peer median, quartiles |
| Charts | None |
| Filters and choices | Filters, company |
| Timeframes | Latest financial year |
| Existing calculations | `backend/app/fundamental/ratios/` |
| Endpoints | GET `/api/ratios/frameworks`, `/api/ratios/context/{stock}` |
| Freshness | Latest statements |
| Labels and readings today | Core, context, not used |
| Missing context | Position among peers waits for an approved business model |
| Possible summary | Ratio against median; ratios with too few peers |

### Assumptions · Business models

| | |
|---|---|
| Purpose | Approve which business model a company belongs to |
| Data | Suggested models with evidence |
| Main metrics | Counts by state |
| Charts | None |
| Filters and choices | Filters, decision |
| Timeframes | None |
| Existing calculations | `backend/app/fundamental/ratios/classification.py` |
| Endpoints | GET `/api/ratios/business-models` |
| Freshness | Last classification |
| Labels and readings today | Suggested, approved, rejected |
| Missing context | Nothing |
| Possible summary | No summary: a work list. Button left out |


## Full analysis

`frontend/src/pages/full-analysis/`. The open tab is browser state. Two clocks run here. Overview, Financials, Scores, Sector, Peers, Risks and AI Analysis show the stored analysis (`GET /api/fundamental/analyses/{id}`). P&L, Balance Sheet, Cash Flow, Quarterly and ROE are recalculated on each request, so they can be newer than the page's date. 129 completed analyses of 51 stocks are stored.

### Explore (landing page)

| | |
|---|---|
| Purpose | Browse the market by industry and open a company |
| Data | Stocks with NSE industry and market cap; stored full scores |
| Main metrics | Counts, market cap, scores of analysed companies |
| Charts | Treemap by market cap |
| Filters and choices | Four industry levels, search, sort, score ranges |
| Timeframes | None |
| Existing calculations | Counts in the browser (`ExploreView.tsx`) |
| Endpoints | GET `/api/screening/taxonomy`, `/api/screening/stocks`, `/api/company-scores` |
| Freshness | Market cap has no date on the page |
| Labels and readings today | Size classes, rating |
| Missing context | Average market cap counts missing values as zero |
| Possible summary | What the selection holds; size of the largest company; how many are analysed |

### Overview

| | |
|---|---|
| Purpose | The company at a glance |
| Data | Stored metrics, history charts, change log |
| Main metrics | Growth, margins, ROCE, ROE, cash conversion, debt, P/E |
| Charts | Price, revenue and margin, profit bridge, sales, EPS and P/E |
| Filters and choices | Ranges of two charts (3, 5, 10 years, all) |
| Timeframes | Up to 10 years |
| Existing calculations | `backend/app/fundamental/calculations/engine.py`, `capital_quality.py`, `backend/app/reporting/change_log.py` |
| Endpoints | GET `/api/fundamental/analyses/{id}` |
| Freshness | The analysis date; the price has its own |
| Labels and readings today | Trend badges, moat label, change-log sentences |
| Missing context | Which figures pull against each other |
| Possible summary | Performance; cash and balance sheet; valuation; what changed; what disagrees |

### Stock Quality

| | |
|---|---|
| Purpose | The Combined Score reading inside the analysis |
| Data | Framework row |
| Main metrics | Quality and its parts, gates |
| Charts | Quality history |
| Filters and choices | None |
| Timeframes | Latest, 6 and 12 months |
| Existing calculations | `backend/app/fundamental/framework/` |
| Endpoints | GET `/api/framework/{symbol}` |
| Freshness | Scored 21 Dec |
| Labels and readings today | Classification and action words |
| Missing context | Action words read as advice |
| Possible summary | As Combined Score, one stock |

### Editorial Report

| | |
|---|---|
| Purpose | The whole analysis as one printable report |
| Data | About 16 endpoints put together |
| Main metrics | Those of the other tabs |
| Charts | Many, repeated from the tabs |
| Filters and choices | None |
| Timeframes | Mixed |
| Existing calculations | None of its own |
| Endpoints | GET `/api/bie/{symbol}/research-context` (starts a deep-report build unless `start=false`) |
| Freshness | Mixes stored and live figures |
| Labels and readings today | From each source |
| Missing context | One short reading of the whole |
| Possible summary | Reuse the findings of the other tabs, at most eight |

### Deep Report

| | |
|---|---|
| Purpose | Segments, sourced facts, three valuations, risk register |
| Data | `bie_facts` and models |
| Main metrics | Segment sales and margin, value per share, risks |
| Charts | Exhibits |
| Filters and choices | Show PDF |
| Timeframes | History and forecast years |
| Existing calculations | `backend/app/fundamental/bie/` |
| Endpoints | GET `/api/bie/{symbol}/summary` (may call the model for its narrative) |
| Freshness | Build date |
| Labels and readings today | Risk sentences with severity |
| Missing context | Spread between the valuation methods in plain words |
| Possible summary | Main risks; segments; spread between methods |

### Summary

| | |
|---|---|
| Purpose | What the company does |
| Data | Screener text, segments, brands, insider trades |
| Main metrics | Segment share |
| Charts | Segment split |
| Filters and choices | None |
| Timeframes | Last 8 insider trades |
| Existing calculations | None |
| Endpoints | GET `/api/fundamental/analyses/{id}` |
| Freshness | Last Screener read |
| Labels and readings today | None |
| Missing context | The text is from outside and must not go to the AI |
| Possible summary | Largest segment; count of insider trades |

### Financials

| | |
|---|---|
| Purpose | Ratio table and growth |
| Data | Stored metrics, own formulas |
| Main metrics | 3-, 5- and 10-year growth, returns, debt, days, multiples |
| Charts | Cash flow, profit and return bars |
| Filters and choices | Own ratio formulas |
| Timeframes | 10 years |
| Existing calculations | `backend/app/fundamental/calculations/engine.py` |
| Endpoints | GET `/api/fundamental/analyses/{id}` |
| Freshness | Analysis date |
| Labels and readings today | Trend arrows |
| Missing context | Arrows on gross margin, net debt and interest cover belong to other ratios |
| Possible summary | Growth; returns; cash; debt |

### Quarterly

| | |
|---|---|
| Purpose | The last eight quarters |
| Data | Screener quarters, sector measures from filings |
| Main metrics | Sales, profit, margins, year on year and quarter on quarter |
| Charts | Bars and lines |
| Filters and choices | Consolidated or standalone |
| Timeframes | 8 quarters |
| Existing calculations | `backend/app/fundamental/calculations/quarterly_intelligence/` |
| Endpoints | GET `/api/quarterly-intelligence/{company_id}` |
| Freshness | Read live from the ledger |
| Labels and readings today | Four flags with sentences |
| Missing context | Quarter against the multi-year trend |
| Possible summary | Latest quarter; flags; against the longer trend |

### Company KPIs

| | |
|---|---|
| Purpose | Measures the company itself reports |
| Data | Filings read once a quarter |
| Main metrics | Company's own (orders, volumes, users) |
| Charts | Small trend lines |
| Filters and choices | None |
| Timeframes | Quarters |
| Existing calculations | None, values as printed |
| Endpoints | GET `/api/company-kpis/{stock}` |
| Freshness | Date of the filing |
| Labels and readings today | None |
| Missing context | None |
| Possible summary | What changed since the earlier period |

### ROE & Valuation (lenders only)

| | |
|---|---|
| Purpose | Growth a lender can fund by itself, and a 10-year scenario |
| Data | Latest quarter, equity, price |
| Main metrics | Run-rate ROE, P/B, implied ROE, payout, DuPont parts |
| Charts | 10-year simulation |
| Filters and choices | Six sliders and a preset, browser only |
| Timeframes | One quarter; 10 years ahead |
| Existing calculations | `backend/app/fundamental/calculations/bank_roe_engine.py`, and again in the browser |
| Endpoints | GET `/api/bank-roe/{company_id}` |
| Freshness | Live |
| Labels and readings today | Three insight sentences; verdict words such as "Multibagger territory" |
| Missing context | The page does not say that its scenario is not an expectation |
| Possible summary | Returns; growth against self-funded growth; asset quality |

### P&L Intelligence

| | |
|---|---|
| Purpose | Where profit comes from and how margins move |
| Data | Annual statements |
| Main metrics | Margins, growth, core share, group share |
| Charts | Margin lines, bridge |
| Filters and choices | Consolidated or standalone |
| Timeframes | 4 to 10 years |
| Existing calculations | `backend/app/fundamental/calculations/pl_intelligence/` |
| Endpoints | GET `/api/pl-intelligence/{company_id}` |
| Freshness | Live |
| Labels and readings today | Margin direction, eight flags without evidence |
| Missing context | Evidence behind the flags; no gross margin |
| Possible summary | Margins; profit against sales; other income |

### Balance Sheet

| | |
|---|---|
| Purpose | Debt, working capital and warnings |
| Data | Balance sheets, often a half-year |
| Main metrics | Debt to equity, net debt, days, ROCE, common size |
| Charts | Composition, sources and uses |
| Filters and choices | Basis, show gaps |
| Timeframes | Latest, 1 and 3 years |
| Existing calculations | `backend/app/fundamental/calculations/balance_sheet_intelligence/` |
| Endpoints | GET `/api/balance-sheet-intelligence/{company_id}` |
| Freshness | Live; ROCE is Screener's |
| Labels and readings today | 12 flags with evidence, archetype |
| Missing context | Five flags can never speak, so silence misleads |
| Possible summary | Debt; working capital; flags; what was not tested |

### Cash Flow

| | |
|---|---|
| Purpose | How profit turns into cash and where it goes |
| Data | Annual cash flows |
| Main metrics | Conversion, free cash flow, capital spending, borrowing |
| Charts | Bridge, history |
| Filters and choices | Basis, show gaps |
| Timeframes | 3 to 10 years |
| Existing calculations | `backend/app/fundamental/calculations/cash_flow_intelligence/` |
| Endpoints | GET `/api/cash-flow-intelligence/{company_id}` |
| Freshness | Live |
| Labels and readings today | Bands, five flags, seven patterns, archetype |
| Missing context | Six cash-conversion ratios in the app under similar names |
| Possible summary | Conversion; free cash flow; patterns |

### Scores

| | |
|---|---|
| Purpose | Six part scores and the overall rating |
| Data | Stored scores, history |
| Main metrics | Parts, weights, deductions, Piotroski |
| Charts | Score and valuation history |
| Filters and choices | Range, P/E or P/B |
| Timeframes | 3 years by default |
| Existing calculations | `backend/app/fundamental/calculations/scoring.py` |
| Endpoints | GET `/api/fundamental/analyses/{id}`, `/api/technical/chart/screen/history` |
| Freshness | Analysis date |
| Labels and readings today | Rating, valuation view, red-flag sentences |
| Missing context | 50 can mean "no data" |
| Possible summary | What lifts and lowers the score; deductions; P/E against its past |

### Sector

| | |
|---|---|
| Purpose | The company on its industry's own ratios |
| Data | One of 32 industry frameworks, peers |
| Main metrics | The industry's ratios |
| Charts | None |
| Filters and choices | None |
| Timeframes | Latest year or quarter |
| Existing calculations | `backend/app/fundamental/sectors/`, `backend/app/fundamental/ratios/context.py` |
| Endpoints | GET `/api/ratios/context/{stock}` |
| Freshness | Analysis date |
| Labels and readings today | Four status words, rule titles without the figure |
| Missing context | The page says "sector avg" but shows a peer median; missing ratios look fine |
| Possible summary | Rules triggered; best and worst ratio; not tested |

### Peers

| | |
|---|---|
| Purpose | Side by side with up to six companies |
| Data | Stored peer rows, prices |
| Main metrics | Growth, returns, multiples |
| Charts | One-year return lines |
| Filters and choices | Table or percentile |
| Timeframes | One year of prices |
| Existing calculations | `backend/app/fundamental/pipeline/orchestrator.py` |
| Endpoints | GET `/api/fundamental/analyses/{id}`, `/api/technical/chart/screen/industry` |
| Freshness | Analysis date |
| Labels and readings today | None |
| Missing context | Gaps to the median in words |
| Possible summary | Rank; valuation against peers; growth against peers |

### Risks & Catalysts

| | |
|---|---|
| Purpose | Risks and recent improvements |
| Data | Stored rule results |
| Main metrics | Count by severity |
| Charts | None |
| Filters and choices | None |
| Timeframes | Latest |
| Existing calculations | `backend/app/fundamental/pipeline/risks_catalysts.py` |
| Endpoints | GET `/api/fundamental/analyses/{id}` |
| Freshness | Analysis date |
| Labels and readings today | Sentences with severity |
| Missing context | "catalyst" means a past improvement |
| Possible summary | Main risks; new since last time; what was not tested |

### News

| | |
|---|---|
| Purpose | Headlines on the company |
| Data | Yahoo headlines |
| Main metrics | None |
| Charts | None |
| Filters and choices | None |
| Timeframes | Recent |
| Existing calculations | None |
| Endpoints | GET `/api/fundamental/analyses/{id}` |
| Freshness | Analysis date |
| Labels and readings today | None |
| Missing context | No link to price is known |
| Possible summary | Fixed text: count and latest date |

### Calendar

| | |
|---|---|
| Purpose | Results dates, past reactions, estimates |
| Data | Results dates, prices, consensus (110 companies) |
| Main metrics | Median move, count ahead |
| Charts | Moves per results day |
| Filters and choices | None |
| Timeframes | Last 12 results days |
| Existing calculations | `backend/app/fundamental/results/` |
| Endpoints | GET `/api/technical/chart/screen/results` |
| Freshness | Daily |
| Labels and readings today | Confirmed or estimated |
| Missing context | None |
| Possible summary | Next date; past results days; estimate range |

### Concall

| | |
|---|---|
| Purpose | What management said |
| Data | 71 transcripts, 622 guidance items |
| Main metrics | Guidance, tone, consistency |
| Charts | None |
| Filters and choices | None |
| Timeframes | Last calls |
| Existing calculations | `backend/app/fundamental/interpretation/concall_report_data.py` |
| Endpoints | GET `/api/concall/{company_id}` |
| Freshness | Date of the call |
| Labels and readings today | Ready sentences on what changed |
| Missing context | Whether guidance was met |
| Possible summary | Guidance; what changed since the last call |

### AI Analysis

| | |
|---|---|
| Purpose | Commentary written by the model at analysis time |
| Data | Prepared context |
| Main metrics | None |
| Charts | None |
| Filters and choices | None |
| Timeframes | Analysis date |
| Existing calculations | `backend/app/llm/ai_schema.py` checks the text |
| Endpoints | GET `/api/fundamental/analyses/{id}` |
| Freshness | Analysis date |
| Labels and readings today | Conviction, valuation view |
| Missing context | Numbers in the text are not checked against the input; removed sentences are not shown |
| Possible summary | No button: it is already AI text |


## Technical Screener

Trading side, `frontend/src/pages/technical/`. The address holds only the tab, and the symbol and timeframe on the Chart tab. The lists load every stock and are filtered in the browser. Scans use finished candles. Within the day they cover the Nifty 500 and opened stocks (about 1,450). Some one-stock addresses fetch older candles from Yahoo as they answer, so a summary must read the stored scans instead.

### Opportunities

| | |
|---|---|
| Purpose | 32 lists of technical setups in 7 groups, and a Top list |
| Data | Stored scans, stages, trendlines, delivery |
| Main metrics | List score, families per stock, readiness, extension, reward to risk |
| Charts | None; cards and tables |
| Filters and choices | 20 rule settings (sent to the server), group, list, search, universe, sector, sort |
| Timeframes | Daily, weekly, monthly; entries on shorter candles |
| Existing calculations | `backend/app/technical/opportunities/` |
| Endpoints | GET `/api/technical/opportunities`, `/api/technical/opportunities/stock/{symbol}` |
| Freshness | Rebuilt within 6 hours; marks itself "delayed" |
| Labels and readings today | `why`, `pending`, `invalidation` per stock |
| Missing context | The text still says "five setups"; no list has a success rate except Elliott |
| Possible summary | Fullest lists; stocks in several families; market condition; settings changed |

### RSI

| | |
|---|---|
| Purpose | RSI state on ten timeframes for every stock |
| Data | `mtf_scan`, `mtf_confluence` |
| Main metrics | RSI, zone, direction, divergences, score |
| Charts | Price and RSI in the detail |
| Filters and choices | Timeframe, view, universe, search, sector, price, states, RSI range, sort |
| Timeframes | 1 month to 5 minutes |
| Existing calculations | `backend/app/technical/mtf/rsi.py`, `backend/app/technical/divergence/engine.py` |
| Endpoints | GET `/api/technical/mtf/{indicator}/matrix`, `/api/technical/mtf/{indicator}/chart/{symbol}` |
| Freshness | 24 Dec |
| Labels and readings today | 13 states with reasons, 9 readiness words |
| Missing context | "Approaching 60 again" can be shown while RSI falls; hidden bearish divergence is never found |
| Possible summary | List: mix of states. Stock: level and direction, timeframes that agree, divergence, score parts |

### MACD

| | |
|---|---|
| Purpose | MACD crosses and momentum on ten timeframes |
| Data | As RSI |
| Main metrics | MACD, signal line, histogram, candles since a cross |
| Charts | Price and MACD in the detail |
| Filters and choices | As RSI, plus MACD % of price |
| Timeframes | 1 month to 5 minutes |
| Existing calculations | `backend/app/technical/mtf/macd.py` |
| Endpoints | GET `/api/technical/mtf/{indicator}/matrix` |
| Freshness | 24 Dec |
| Labels and readings today | 10 states with reasons |
| Missing context | "Strong bullish" can appear below zero |
| Possible summary | List: mix of states. Stock: last cross, momentum, timeframes that agree |

### Bollinger

| | |
|---|---|
| Purpose | Band width and position on ten timeframes |
| Data | `bb_scan`, `bb_confluence`; 2,624 stocks daily, weekly and monthly |
| Main metrics | %B, bandwidth percentile, relative volume, score |
| Charts | Price with bands in the detail |
| Filters and choices | Timeframe, 10 views, universe, sector, price, states, score, sort |
| Timeframes | 1 month to 5 minutes |
| Existing calculations | `backend/app/technical/bollinger/` |
| Endpoints | GET `/api/technical/bollinger/matrix`, `/api/technical/bollinger/scan`, `/api/technical/bollinger/chart/{symbol}` |
| Freshness | 24 Dec |
| Labels and readings today | 12 classes with reasons, 12 readiness words, a rule-written summary for one stock |
| Missing context | The 10 views exist only in the browser |
| Possible summary | List: mix of classes. Stock: width, position, breakout and its volume, timeframes, score parts |

### Elliott Wave

| | |
|---|---|
| Purpose | Wave counts with Fibonacci zones and failure prices |
| Data | Stored counts on 1M, 1W, 1D, 4H, 1H |
| Main metrics | Setup, state, zone, relations, invalidation, fit |
| Charts | Price with the count |
| Filters and choices | Timeframe, universe, view, setups, direction, state, minimum relations, sort |
| Timeframes | Five timeframes |
| Existing calculations | `backend/app/technical/elliott/` |
| Endpoints | GET `/api/technical/elliott/matrix`, `/api/technical/elliott/stock/{symbol}`, `/api/technical/elliott/baseline` |
| Freshness | 24 Dec |
| Labels and readings today | 14 setups, 7 states, rules passed |
| Missing context | How far a count is one reading among several |
| Possible summary | First count and failure price; close alternate; how often zones held |

### TradingView

| | |
|---|---|
| Purpose | TradingView's own screener inside the app |
| Data | A live outside call |
| Main metrics | Any TradingView column |
| Charts | None |
| Filters and choices | Filters, columns, presets, sort |
| Timeframes | As chosen |
| Existing calculations | None |
| Endpoints | POST `/api/technical/tv/scan` |
| Freshness | Live, kept 30 seconds |
| Labels and readings today | None |
| Missing context | Rows exist only in the browser |
| Possible summary | Fixed text: rows, filters, sector split |


## Chart workspace

The Chart tab draws its own frame (`frontend/src/pages/technical/chart/ChartTab.tsx`). Letters and digits typed on it open the symbol search. Panels sit on the right, and the stock's other screens open beside the chart.

### Chart

| | |
|---|---|
| Purpose | Candles with indicators, drawings, compare and replay |
| Data | NSE candles, Yahoo for older ones, indicator values, events |
| Main metrics | Move over the visible range, volume, indicator values |
| Charts | The price chart |
| Filters and choices | Symbol, timeframe, range, indicators, drawings, replay, compare |
| Timeframes | 5 minutes to monthly |
| Existing calculations | `backend/app/technical/chart/` |
| Endpoints | GET `/api/technical/chart/{symbol}/candles` (can fetch and store), `/api/technical/chart/{symbol}/signals`, `/api/technical/chart/{symbol}/events` |
| Freshness | Every minute in market hours; the last candle may be unfinished |
| Labels and readings today | None on the chart itself |
| Missing context | One reading of price, indicators and events for the range on screen |
| Possible summary | Move in the range; trend and averages; momentum; volume; events; disagreements |

### Chart panel · Timeframes

| | |
|---|---|
| Purpose | Trend, momentum, breakout and volume on seven timeframes |
| Data | Finished candles |
| Main metrics | Counts of agreement, distance to levels |
| Charts | Matrix |
| Filters and choices | None |
| Timeframes | 1 month to 5 minutes |
| Existing calculations | `backend/app/technical/chart/mtf_matrix.py` |
| Endpoints | GET `/api/technical/chart/{symbol}/mtf` |
| Freshness | Finished candles |
| Labels and readings today | `agreement`, rule text |
| Missing context | Uses exponential averages, the screeners simple ones |
| Possible summary | Part of the chart summary |

### Chart panel · Sector and peers

| | |
|---|---|
| Purpose | The stock against its sector index, the market and peers |
| Data | Closes of peers and indices |
| Main metrics | RS-Ratio, momentum, rank, breadth |
| Charts | Rotation chart |
| Filters and choices | Benchmark, period |
| Timeframes | 3 months for ranks |
| Existing calculations | `backend/app/technical/chart/sector.py` |
| Endpoints | GET `/api/technical/chart/{symbol}/sector` |
| Freshness | Latest close |
| Labels and readings today | Four quadrants |
| Missing context | Some sectors use the closest index |
| Possible summary | Part of the chart summary |

### Chart panel · Patterns

| | |
|---|---|
| Purpose | Candlestick and chart patterns with their rule |
| Data | Candles loaded |
| Main metrics | Status, prior trend, volume |
| Charts | Marks on the chart |
| Filters and choices | Groups shown |
| Timeframes | Chart timeframe |
| Existing calculations | `backend/app/technical/chart/patterns/` |
| Endpoints | GET `/api/technical/chart/{symbol}/patterns` |
| Freshness | Finished candles |
| Labels and readings today | Confirmed, failed, pending, unconfirmed, forming |
| Missing context | No success rates exist |
| Possible summary | Part of the chart summary |

### Chart panel · Elliott Wave

| | |
|---|---|
| Purpose | The count for this chart |
| Data | Stored count, or worked out now |
| Main metrics | As the Elliott page |
| Charts | Lines on the chart |
| Filters and choices | Count shown |
| Timeframes | Chart timeframe |
| Existing calculations | `backend/app/technical/elliott/` |
| Endpoints | GET `/api/technical/chart/{symbol}/elliott` |
| Freshness | Stated by `source` |
| Labels and readings today | As the Elliott page |
| Missing context | None |
| Possible summary | Part of the chart summary |

### Chart panel · AI range

| | |
|---|---|
| Purpose | Facts for a chosen date range, written up by the free model |
| Data | Numbered facts with sources |
| Main metrics | Move, volume, indicators at both ends, events |
| Charts | Marked range |
| Filters and choices | Range, mode, question |
| Timeframes | Chosen range |
| Existing calculations | `backend/app/technical/chart/ai_range.py` |
| Endpoints | POST `/api/technical/chart/range/facts`, `/api/technical/chart/range/explain` |
| Freshness | As the chart |
| Labels and readings today | Problems found in the answer are listed beside it |
| Missing context | A wrong sign passes the check; needs no AI permission |
| Possible summary | Stays as it is. A2 may move it onto the new checks |

### Chart panel · Research

| | |
|---|---|
| Purpose | Key figures, returns against the Nifty, business, quality, financials, history, events |
| Data | Stored figures with source and date |
| Main metrics | 8 tiles, 52-week range, returns |
| Charts | 52-week bar |
| Filters and choices | Six tabs |
| Timeframes | 1 month to 3 years |
| Existing calculations | `backend/app/technical/chart/research.py` |
| Endpoints | GET `/api/technical/chart/screen/research` |
| Freshness | A date per tile |
| Labels and readings today | None |
| Missing context | "3M" here means calendar days and in Sector it means sessions |
| Possible summary | Part of the stock summary |

### Chart panel · Plan a trade

| | |
|---|---|
| Purpose | Quantity from capital, risk, entry and stop |
| Data | Typed by the user |
| Main metrics | Quantity, risk, reward to risk |
| Charts | Lines on the chart |
| Filters and choices | Capital, risk, entry, stop, target |
| Timeframes | None |
| Existing calculations | `frontend/src/pages/technical/chart/panels/plan.ts` |
| Endpoints | GET `/api/technical/chart/screen/plan` |
| Freshness | Live price |
| Labels and readings today | Warning sentences |
| Missing context | None |
| Possible summary | Fixed text only: private figures |

### Chart panel · Details, Hotlists, Watchlist, Calendar, News

| | |
|---|---|
| Purpose | Quick facts and lists beside the chart |
| Data | Quotes, results dates, headlines |
| Main metrics | Day's move, volume against average |
| Charts | None |
| Filters and choices | List, sort |
| Timeframes | Today; −2 to +14 days for the calendar |
| Existing calculations | `backend/app/technical/chart/panels.py` |
| Endpoints | GET `/api/technical/chart/hotlists`, `/api/technical/chart/calendar`, `/api/technical/chart/news`, `/api/technical/chart/quotes` |
| Freshness | Every minute; prices may be provisional |
| Labels and readings today | None |
| Missing context | None |
| Possible summary | Day's move goes into the chart summary; lists need none |

### Chart panel · Alerts

| | |
|---|---|
| Purpose | Price and indicator alerts and their log |
| Data | Your alerts |
| Main metrics | Active, fired |
| Charts | Lines |
| Filters and choices | Conditions |
| Timeframes | Checked each minute |
| Existing calculations | `backend/app/technical/chart/alerts.py` |
| Endpoints | GET `/api/technical/chart/alerts`, `/api/technical/chart/alert-events` |
| Freshness | Live |
| Labels and readings today | State words |
| Missing context | Most fire on unfinished candles |
| Possible summary | No summary: a work list |

### Chart panel · Object tree, Data window, Notifications, Help

| | |
|---|---|
| Purpose | Manage drawings, read values under the pointer, read notices |
| Data | The chart |
| Main metrics | None of their own |
| Charts | None |
| Filters and choices | None |
| Timeframes | None |
| Existing calculations | None |
| Endpoints | GET `/api/technical/chart/drawings` |
| Freshness | Live |
| Labels and readings today | None |
| Missing context | None |
| Possible summary | No summary: nothing to interpret |

### Chart · Strategy tester

| | |
|---|---|
| Purpose | Result of a rule-based strategy on the loaded candles |
| Data | Candles loaded |
| Main metrics | Trades, share profitable, profit factor, drawdown |
| Charts | Equity curve |
| Filters and choices | Strategy, settings |
| Timeframes | Loaded range |
| Existing calculations | `backend/app/technical/chart/studies_w6.py` |
| Endpoints | GET `/api/technical/chart/{symbol}/indicators` |
| Freshness | As the chart |
| Labels and readings today | None |
| Missing context | No costs; no warning for few trades |
| Possible summary | Result against holding; number of trades |

### Stock screen · Financials

| | |
|---|---|
| Purpose | Statements as charts |
| Data | Screener statements |
| Main metrics | Margins, growth, cover, payout |
| Charts | Bars and lines |
| Filters and choices | Yearly or quarterly |
| Timeframes | Up to 12 periods |
| Existing calculations | `backend/app/technical/chart/fundamentals.py` |
| Endpoints | GET `/api/technical/chart/screen/financials` |
| Freshness | Last statement |
| Labels and readings today | None |
| Missing context | As Full analysis |
| Possible summary | Performance; cash and debt |

### Stock screen · Business

| | |
|---|---|
| Purpose | Industry, segments, products and value chain |
| Data | Stored research cards |
| Main metrics | Segment share |
| Charts | Segment split |
| Filters and choices | None |
| Timeframes | Latest |
| Existing calculations | `backend/app/reporting/research_context.py` |
| Endpoints | GET `/api/bie/{symbol}/research-context` |
| Freshness | Cached 6 hours |
| Labels and readings today | Card sentences |
| Missing context | None |
| Possible summary | Largest segments |

### Stock screen · Quality

| | |
|---|---|
| Purpose | Framework scores and parts |
| Data | Framework row |
| Main metrics | Quality, valuation, trend |
| Charts | History |
| Filters and choices | None |
| Timeframes | Latest, 1 year |
| Existing calculations | `backend/app/fundamental/framework/` |
| Endpoints | GET `/api/framework/{symbol}` |
| Freshness | Scored 21 Dec |
| Labels and readings today | As Combined Score |
| Missing context | None |
| Possible summary | As Combined Score, one stock |

### Stock screen · Technicals

| | |
|---|---|
| Purpose | Dials from 15 averages and 11 oscillators |
| Data | Candles |
| Main metrics | Counts up, neutral, down |
| Charts | Dials |
| Filters and choices | Timeframe |
| Timeframes | 15 minutes to 1 month |
| Existing calculations | `backend/app/technical/chart/screens.py`, words in `frontend/src/pages/technical/chart/screens/derive.ts` |
| Endpoints | GET `/api/technical/chart/screen/technicals` |
| Freshness | Includes the unfinished candle without saying so |
| Labels and readings today | Five words, made in the browser |
| Missing context | Many of the 26 readings repeat each other |
| Possible summary | Counts; averages against oscillators |

### Stock screen · Seasonals

| | |
|---|---|
| Purpose | Return by month and year |
| Data | Monthly closes |
| Main metrics | Average, years up |
| Charts | Lines and table |
| Filters and choices | 5 or 10 years |
| Timeframes | Up to 10 years |
| Existing calculations | `backend/app/technical/chart/screens.py` |
| Endpoints | GET `/api/technical/chart/screen/seasonals` |
| Freshness | Includes the unfinished month |
| Labels and readings today | None |
| Missing context | At most ten cases |
| Possible summary | This month in past years, with the count |

### Stock screen · News

| | |
|---|---|
| Purpose | Stories on the stock |
| Data | News feeds |
| Main metrics | Counts by day |
| Charts | Bars |
| Filters and choices | Search |
| Timeframes | Recent weeks |
| Existing calculations | Counts in the browser |
| Endpoints | GET `/api/technical/chart/news` |
| Freshness | Feed time |
| Labels and readings today | None |
| Missing context | Outside text |
| Possible summary | Fixed text: counts and dates |

### Stock screen · Filings

| | |
|---|---|
| Purpose | NSE filings by kind |
| Data | NSE filings |
| Main metrics | Counts, results gap |
| Charts | None |
| Filters and choices | Kind |
| Timeframes | Recent |
| Existing calculations | `backend/app/technical/chart/screens.py` |
| Endpoints | GET `/api/technical/chart/screen/filings` |
| Freshness | Feed time |
| Labels and readings today | Kinds |
| Missing context | Some result periods are guessed from the date |
| Possible summary | Fixed text: counts and dates |

### Stock screen · Options

| | |
|---|---|
| Purpose | Option chain of the stock |
| Data | NSE chain or daily files |
| Main metrics | Put-call ratio, max pain, IV, largest OI |
| Charts | OI by strike, smile |
| Filters and choices | Tab, expiry, strikes, days |
| Timeframes | One expiry |
| Existing calculations | `backend/app/technical/chart/fo_history.py` |
| Endpoints | GET `/api/technical/chart/fo/summary`, `/api/technical/chart/fo/contract`, `/api/technical/chart/fo/participants` |
| Freshness | Live or last close |
| Labels and readings today | None |
| Missing context | Same as the F&O pages |
| Possible summary | As F&O › Overview |

### Stock screen · Volatility

| | |
|---|---|
| Purpose | Actual against implied volatility |
| Data | Closes, chain |
| Main metrics | 20- and 60-day volatility, IV |
| Charts | Lines |
| Filters and choices | None |
| Timeframes | 1 year |
| Existing calculations | `backend/app/technical/chart/screens.py` |
| Endpoints | GET `/api/technical/chart/screen/volatility` |
| Freshness | Last close |
| Labels and readings today | None |
| Missing context | None since 24 Dec 2026: the yearly figure uses √252, as on the F&O pages (it was √365) |
| Possible summary | Held back until that is settled |

### Stock screen · Bonds

| | |
|---|---|
| Purpose | Listed bonds of the company |
| Data | NSE live |
| Main metrics | Coupon, yield, maturity |
| Charts | None |
| Filters and choices | Sort |
| Timeframes | Today |
| Existing calculations | None |
| Endpoints | GET `/api/technical/chart/screen/bonds` |
| Freshness | Live |
| Labels and readings today | None |
| Missing context | None |
| Possible summary | No summary: a plain list |

### Stock screen · ETFs

| | |
|---|---|
| Purpose | NSE's ETFs |
| Data | NSE live |
| Main metrics | Price, one-year return |
| Charts | None |
| Filters and choices | Search, sort |
| Timeframes | 1 year |
| Existing calculations | None |
| Endpoints | GET `/api/technical/chart/screen/etfs` |
| Freshness | Live |
| Labels and readings today | None |
| Missing context | None |
| Possible summary | No summary: a plain list |

### Stock screen · Forecast

| | |
|---|---|
| Purpose | Analysts' estimates |
| Data | Consensus for 110 companies |
| Main metrics | Estimates, revisions, surprises |
| Charts | Range bars |
| Filters and choices | None |
| Timeframes | Next 2 years |
| Existing calculations | `backend/app/technical/chart/fundamentals.py` |
| Endpoints | GET `/api/technical/chart/screen/forecast` |
| Freshness | Date of the estimate |
| Labels and readings today | Rating words of others |
| Missing context | Covers about 4% of stocks |
| Possible summary | Estimate range with number of analysts; ratings of others are not repeated |

### Stock screen · Community

| | |
|---|---|
| Purpose | Your own notes and ideas |
| Data | Your text |
| Main metrics | None |
| Charts | None |
| Filters and choices | None |
| Timeframes | None |
| Existing calculations | None |
| Endpoints | GET `/api/technical/chart/notes` |
| Freshness | As saved |
| Labels and readings today | None |
| Missing context | None |
| Possible summary | No summary: private text |


## Markets and platform

`frontend/src/pages/markets/`, `assistant/`, `admin/`. No choice on Daily, Structure, Macro or the results calendar is in the address. The nightly job is paused until 23 January 2027. The running app still refreshes prices and Structure, but the macro series will age.

### Markets · Daily

| | |
|---|---|
| Purpose | What moved in one session and who took part. Nine sections: Daily movers, Unusual volume, Price & volume expansion, Highs & lows, Closing strength, Accumulation, Delivery activity, Sector rotation, Research shortlist |
| Data | NSE bhavcopy with delivery, sector indices |
| Main metrics | Change, volume ratio, turnover, delivery, closing position, strength against the Nifty 500 |
| Charts | Tiles, tables, rotation table |
| Filters and choices | Session, section, mover tab, top N, universe, sector, size, price, turnover, ETFs, each section's own limits |
| Timeframes | One session; 20 and 252 sessions behind it |
| Existing calculations | `backend/app/markets/daily/` |
| Endpoints | GET `/api/daily/session`, `/api/daily/sessions`, `/api/daily/research` |
| Freshness | Finished session; every minute while open, without delivery |
| Labels and readings today | Reasons for the accumulation score only |
| Missing context | Seven shortlist checks exist only in the browser; sector classes use the Nifty 50 while the page says Nifty 500 |
| Possible summary | Breadth; large against the rest; sectors; volume and delivery; the open section's list |

### Markets · Structure

| | |
|---|---|
| Purpose | Sector rotation and price state of each index |
| Data | Index closes, members |
| Main metrics | RS-Ratio, momentum, rank, price state, condition |
| Charts | Rotation chart or heatmap |
| Filters and choices | Level, benchmark, timeframe, trail, group, quadrants, index |
| Timeframes | Daily, weekly, monthly |
| Existing calculations | `backend/app/markets/structure/` |
| Endpoints | GET `/api/market/overview`, `/api/market/rotation`, `/api/market/index` |
| Freshness | 24 Dec; rebuilt during market hours |
| Labels and readings today | Quadrant, price state with sentence, opportunity with reason, condition with facts |
| Missing context | Which rule decided the condition. The page has an "Explain" button already, which opens a guide |
| Possible summary | Condition; leading and lagging; newly weakening; the picked index |

### Markets · Structure · Breadth

| | |
|---|---|
| Purpose | Share of stocks above their averages |
| Data | `market_breadth_daily`, 806 sessions since 26 Sep 2023, 36 universes |
| Main metrics | Above 20, 50, 150 and 200 days, highs, lows |
| Charts | Lines |
| Filters and choices | Days, universes, metric |
| Timeframes | Up to 560 days |
| Existing calculations | `backend/app/markets/structure/` |
| Endpoints | GET `/api/market/breadth` |
| Freshness | 24 Dec |
| Labels and readings today | None |
| Missing context | Change against the past week in words |
| Possible summary | Level and change; indices that differ from the market |

### Markets · Structure · History

| | |
|---|---|
| Purpose | How long quadrants lasted and what followed |
| Data | Stored readings |
| Main metrics | Later returns, durations |
| Charts | Tables |
| Filters and choices | Benchmark |
| Timeframes | Since 2023 |
| Existing calculations | `backend/app/markets/structure/history.py` |
| Endpoints | GET `/api/market/history` |
| Freshness | 24 Dec |
| Labels and readings today | None |
| Missing context | Cases overlap |
| Possible summary | Median duration; number of cases; condition changes |

### Markets · Macro

| | |
|---|---|
| Purpose | Rates, prices, currency, flows and world markets |
| Data | 29 series from RBI, NSE, NSDL and others; live watch from Yahoo |
| Main metrics | Rates, yields, inflation, flows, P/E of the Nifty, VIX |
| Charts | Small lines, yield curve |
| Filters and choices | None |
| Timeframes | Daily to yearly |
| Existing calculations | `backend/app/markets/macro/overview.py` |
| Endpoints | GET `/api/macro/overview`, `/api/macro/watch` |
| Freshness | Series to 21 Dec, each with its own date and `stale` mark |
| Labels and readings today | None |
| Missing context | No sentence anywhere; headlines are outside text |
| Possible summary | Rates against inflation; yields; foreign flows; old readings |

### Markets · Macro · Results calendar

| | |
|---|---|
| Purpose | Who reports on a day, and how it compared with estimates |
| Data | Results dates, estimates |
| Main metrics | Surprise %, counts |
| Charts | Month grid |
| Filters and choices | Month, day |
| Timeframes | A month |
| Existing calculations | `backend/app/markets/macro/`, `backend/app/fundamental/results/estimates.py` |
| Endpoints | GET `/api/macro/results-calendar`, `/api/macro/results-calendar/day` |
| Freshness | Daily job, paused |
| Labels and readings today | Held, strong, other |
| Missing context | Price reaction; "held" is private |
| Possible summary | Reported; ahead and behind; not comparable |

### AI Assistant

| | |
|---|---|
| Purpose | Questions answered from the app's own readings |
| Data | A fixed list of tools |
| Main metrics | None |
| Charts | Blocks in answers |
| Filters and choices | Question, universe |
| Timeframes | As asked |
| Existing calculations | `backend/app/agents/assistant/` |
| Endpoints | POST `/api/technical/chat/sessions/{session_id}/messages` |
| Freshness | An as-of line written by code |
| Labels and readings today | None |
| Missing context | Earlier answers, including portfolio text, are sent again with later questions |
| Possible summary | No button: it already explains |

### Accounts and access

| | |
|---|---|
| Purpose | Who can sign in and what they can use |
| Data | Accounts, usage, events |
| Main metrics | Counts, minutes per section |
| Charts | Bars |
| Filters and choices | 7, 30 or 90 days |
| Timeframes | Up to 90 days |
| Existing calculations | None |
| Endpoints | GET `/api/admin/users`, `/api/admin/usage`, `/api/admin/events` |
| Freshness | Live |
| Labels and readings today | Account states |
| Missing context | None |
| Possible summary | No button: names, addresses and passwords |


## Portfolio

`frontend/src/pages/portfolio/`, 24 pages. The open page, date range (default: this financial year) and "hide values" are kept in the browser. Shares held come from the broker, trade results from the tradebook, and the two can differ. The app holds four different "portfolio values", so each finding names its own. All of it is private.

### Overview

| | |
|---|---|
| Purpose | Value, today and the largest movers |
| Data | Broker holdings, trades, Nifty |
| Main metrics | Value, day change, gain, XIRR |
| Charts | Day curve, sector and size shares |
| Filters and choices | Range, symbol, all time or today, % or ₹ |
| Timeframes | Today; chosen range for XIRR only |
| Existing calculations | `backend/app/portfolio/trade_analytics.py`, `trade_reports.py` |
| Endpoints | GET `/api/portfolio/analytics/overview`, `/api/portfolio/analytics/holdings`, `/api/portfolio/analytics/insights` |
| Freshness | Live prices when Kite is connected |
| Labels and readings today | Insight sentences |
| Missing context | The range changes one tile only; a picture from an outside site shows whether you beat the Nifty |
| Possible summary | Today against the Nifty; what drives the result; weight of the largest; trade-record gaps |

### Holdings

| | |
|---|---|
| Purpose | Every share and ETF held |
| Data | Broker holdings by account |
| Main metrics | Weight, gain, days held |
| Charts | Sector and size split |
| Filters and choices | Gainers or losers, sector, size, search, sort |
| Timeframes | Now |
| Existing calculations | `backend/app/portfolio/trade_analytics.py` |
| Endpoints | GET `/api/portfolio/analytics/holdings` |
| Freshness | Live or last close |
| Labels and readings today | None |
| Missing context | A stock in two accounts shows as two rows; missing size reads "Small Cap" |
| Possible summary | Weight of the largest; holdings above cost; sectors |

### Holding Analytics

| | |
|---|---|
| Purpose | Holdings grouped by size, sector and profit |
| Data | As Holdings |
| Main metrics | Tiers by cost, sector returns |
| Charts | Bars |
| Filters and choices | Sort |
| Timeframes | Now |
| Existing calculations | In the browser |
| Endpoints | GET `/api/portfolio/analytics/holdings` |
| Freshness | As Holdings |
| Labels and readings today | Seven size tiers |
| Missing context | Contribution misleads near zero |
| Possible summary | Tiers; contribution by sector |

### Heatmap

| | |
|---|---|
| Purpose | Size and gain in one picture |
| Data | As Holdings |
| Main metrics | Cost, gain |
| Charts | Heatmap |
| Filters and choices | Overall or day |
| Timeframes | Now |
| Existing calculations | In the browser |
| Endpoints | GET `/api/portfolio/analytics/holdings` |
| Freshness | As Holdings |
| Labels and readings today | Colour bands |
| Missing context | Holdings of ₹500 or less are hidden |
| Possible summary | Share of cost in losing holdings |

### Review

| | |
|---|---|
| Purpose | Each holding against the best of its industry |
| Data | Scores, correlations, limits |
| Main metrics | Size bands, volatility, correlation |
| Charts | None |
| Filters and choices | Saved limits |
| Timeframes | Latest |
| Existing calculations | `backend/app/portfolio/analysis.py` |
| Endpoints | GET `/api/portfolio` |
| Freshness | Value from the last import or reprice |
| Labels and readings today | Seven action words with reasons |
| Missing context | Tax and cost of switching; rows are checked per account |
| Possible summary | Over a limit; moving together; without a score |

### Allocation

| | |
|---|---|
| Purpose | Asset classes and sectors against targets |
| Data | All assets |
| Main metrics | Shares, volatility, largest fall |
| Charts | Bars |
| Filters and choices | Targets and limits |
| Timeframes | Past prices with today's weights |
| Existing calculations | `backend/app/portfolio/analysis.py` |
| Endpoints | GET `/api/portfolio`, `/api/portfolio/settings` |
| Freshness | As Review |
| Labels and readings today | Over, under |
| Missing context | The fall is hypothetical |
| Possible summary | Sectors over the limit; classes off target; largest fall |

### US & Crypto

| | |
|---|---|
| Purpose | Foreign shares and crypto |
| Data | Typed or imported lines, Yahoo prices |
| Main metrics | Value in rupees and dollars, gain |
| Charts | None |
| Filters and choices | None |
| Timeframes | Today |
| Existing calculations | `backend/app/portfolio/global_assets.py` |
| Endpoints | GET `/api/portfolio/global` (fetches prices and saves them) |
| Freshness | Live |
| Labels and readings today | None |
| Missing context | The currency effect |
| Possible summary | Split; typed values |

### Positions

| | |
|---|---|
| Purpose | The broker's open positions |
| Data | Last import |
| Main metrics | Count, profit |
| Charts | None |
| Filters and choices | Net or day |
| Timeframes | Snapshot |
| Existing calculations | None |
| Endpoints | GET `/api/portfolio/positions` |
| Freshness | Last import |
| Labels and readings today | Open, closed |
| Missing context | F&O and shares are mixed |
| Possible summary | Open and closed; age of the snapshot |

### Performance

| | |
|---|---|
| Purpose | Returns and risk over the range |
| Data | Trades, prices |
| Main metrics | Realised, unrealised, XIRR, drawdown, ratios |
| Charts | Equity curve, months |
| Filters and choices | Range, symbol |
| Timeframes | Chosen range |
| Existing calculations | `backend/app/portfolio/trade_engine.py` |
| Endpoints | GET `/api/portfolio/analytics/performance`, `/api/portfolio/analytics/equity-curve`, `/api/portfolio/analytics/monthly-pnl` |
| Freshness | Last trade imported |
| Labels and readings today | Colours by level |
| Missing context | Two different drawdowns on one page |
| Possible summary | Booked and open results; wins and break-even; largest fall |

### Trade Journal

| | |
|---|---|
| Purpose | Every closed and open trade |
| Data | Trades |
| Main metrics | Win rate, days held |
| Charts | Weekly table |
| Filters and choices | Tab, search |
| Timeframes | Chosen range |
| Existing calculations | `backend/app/portfolio/trade_reports.py`, weekly figures in the browser |
| Endpoints | GET `/api/portfolio/analytics/journal` |
| Freshness | Last trade imported |
| Labels and readings today | None |
| Missing context | "weekly alpha" compares unlike periods |
| Possible summary | Wins and break-even; days held by winners and losers |

### P&L Report

| | |
|---|---|
| Purpose | Booked profit after estimated charges |
| Data | Trades, charge rates |
| Main metrics | Gross, charges, net |
| Charts | Calendar |
| Filters and choices | Range, symbol |
| Timeframes | Chosen range |
| Existing calculations | `backend/app/portfolio/trade_engine.py` |
| Endpoints | GET `/api/portfolio/analytics/journal` |
| Freshness | Last trade imported |
| Labels and readings today | None |
| Missing context | Daily nets do not add up to the headline |
| Possible summary | Charges; best and worst day |

### Intraday

| | |
|---|---|
| Purpose | Trades opened and closed the same day |
| Data | Trades |
| Main metrics | Sessions, win rate, profit |
| Charts | Months |
| Filters and choices | None |
| Timeframes | All |
| Existing calculations | `backend/app/portfolio/trade_engine.py` |
| Endpoints | GET `/api/portfolio/analytics/intraday` |
| Freshness | Last trade imported |
| Labels and readings today | None |
| Missing context | Before charges |
| Possible summary | Wins and break-even; largest session |

### Tradebook

| | |
|---|---|
| Purpose | Import trades from the broker's files |
| Data | Imports |
| Main metrics | Counts by state |
| Charts | None |
| Filters and choices | File |
| Timeframes | All |
| Existing calculations | `backend/app/portfolio/tradebook.py` |
| Endpoints | GET `/api/portfolio/tradebook`, `/api/portfolio/tradebook/imports` |
| Freshness | Last import |
| Labels and readings today | Five states |
| Missing context | None |
| Possible summary | Missing days; items open |

### Reconciliation

| | |
|---|---|
| Purpose | Settle differences between trades and broker |
| Data | Exceptions |
| Main metrics | Counts by kind |
| Charts | None |
| Filters and choices | Decisions |
| Timeframes | All |
| Existing calculations | `backend/app/portfolio/reconcile.py` |
| Endpoints | GET `/api/portfolio/reconciliation`, `/api/portfolio/reconcile/review` |
| Freshness | Last import |
| Labels and readings today | Five kinds |
| Missing context | Cause is a guess |
| Possible summary | Items open by kind |

### Stock Analytics

| | |
|---|---|
| Purpose | Result per stock traded |
| Data | Trades |
| Main metrics | Profit, return on all purchases |
| Charts | Bars |
| Filters and choices | Sort, open row |
| Timeframes | All |
| Existing calculations | `backend/app/portfolio/trade_reports.py` |
| Endpoints | GET `/api/portfolio/analytics/stocks` |
| Freshness | Last trade imported |
| Labels and readings today | Best, worst, most active |
| Missing context | Repeated buying lowers the return shown |
| Possible summary | What drives the result |

### Alpha Analysis

| | |
|---|---|
| Purpose | Booked profit by sector, size and days held |
| Data | Trades |
| Main metrics | Profit and count per group |
| Charts | Bars |
| Filters and choices | None |
| Timeframes | All |
| Existing calculations | `backend/app/portfolio/trade_reports.py` |
| Endpoints | GET `/api/portfolio/analytics/alpha` |
| Freshness | Last trade imported |
| Labels and readings today | Best, worst |
| Missing context | It is not alpha |
| Possible summary | Groups with enough trades |

### Benchmarks

| | |
|---|---|
| Purpose | Your return against the same money in four indices |
| Data | Trades, index closes |
| Main metrics | XIRR difference, beta |
| Charts | Bars |
| Filters and choices | None |
| Timeframes | All |
| Existing calculations | `backend/app/portfolio/trade_analytics.py` |
| Endpoints | GET `/api/portfolio/analytics/market-comparison` |
| Freshness | Last trade imported |
| Labels and readings today | Ahead, behind |
| Missing context | Dividends; an index may start after your first trade |
| Possible summary | Return against each index |

### Projections

| | |
|---|---|
| Purpose | What a yearly rate would give |
| Data | Typed inputs, value held |
| Main metrics | End value |
| Charts | Growth line |
| Filters and choices | Rate, years, monthly amount, lump sums |
| Timeframes | Years ahead |
| Existing calculations | In the browser |
| Endpoints | GET `/api/portfolio/analytics/overview` |
| Freshness | Now |
| Labels and readings today | None |
| Missing context | A missing XIRR becomes 12% under the name "Your XIRR" |
| Possible summary | How much is growth, how much is money put in |

### Daily Log

| | |
|---|---|
| Purpose | Rebuilt value per day against the Nifty |
| Data | Trades, closes |
| Main metrics | Day return, days ahead |
| Charts | Line, table |
| Filters and choices | Range, day, week or month |
| Timeframes | Chosen range |
| Existing calculations | `backend/app/portfolio/trade_analytics.py` |
| Endpoints | GET `/api/portfolio/analytics/daily` |
| Freshness | Last close |
| Labels and readings today | None |
| Missing context | Based on trades, so it can differ from Holdings |
| Possible summary | Return against the Nifty; days ahead |

### Tax Center

| | |
|---|---|
| Purpose | Estimate of capital gains |
| Data | Trades |
| Main metrics | Gains by kind, exemption, set-off |
| Charts | None |
| Filters and choices | Financial year |
| Timeframes | One year |
| Existing calculations | `backend/app/portfolio/trade_engine.py` |
| Endpoints | GET `/api/portfolio/analytics/tax` |
| Freshness | Last trade imported |
| Labels and readings today | A note |
| Missing context | Surcharge, cess, brought-forward losses; intraday counted as short-term |
| Possible summary | Exemption used; gains by kind |

### Anomalies

| | |
|---|---|
| Purpose | Problems in the trade data |
| Data | Trades |
| Main metrics | Counts |
| Charts | None |
| Filters and choices | Severity |
| Timeframes | All |
| Existing calculations | `backend/app/portfolio/trade_engine.py` |
| Endpoints | GET `/api/portfolio/analytics/anomalies` |
| Freshness | Last trade imported |
| Labels and readings today | Critical, warning |
| Missing context | None |
| Possible summary | Counts and stocks affected |

### Behaviour

| | |
|---|---|
| Purpose | Results by weekday, month and days held |
| Data | Trades |
| Main metrics | Profit, win rate per group |
| Charts | Bars |
| Filters and choices | None |
| Timeframes | All |
| Existing calculations | `backend/app/portfolio/trade_reports.py` |
| Endpoints | GET `/api/portfolio/analytics/behaviour` |
| Freshness | Last trade imported |
| Labels and readings today | Best, worst |
| Missing context | No minimum count |
| Possible summary | Groups with enough trades |

### Strategy Lab

| | |
|---|---|
| Purpose | Payoff figures by holding style |
| Data | Trades |
| Main metrics | Average win and loss, profit factor |
| Charts | Scatter, bars |
| Filters and choices | None |
| Timeframes | All |
| Existing calculations | `backend/app/portfolio/trade_reports.py` |
| Endpoints | GET `/api/portfolio/analytics/strategy` |
| Freshness | Last trade imported |
| Labels and readings today | Six style names |
| Missing context | A third definition of "best holding period" |
| Possible summary | Wins and break-even |

### Broker settings

| | |
|---|---|
| Purpose | Connect brokers |
| Data | Account ids and keys |
| Main metrics | None |
| Charts | None |
| Filters and choices | Keys |
| Timeframes | None |
| Existing calculations | None |
| Endpoints | GET `/api/portfolio/connections` |
| Freshness | Live |
| Labels and readings today | Connected or not |
| Missing context | None |
| Possible summary | No button: account details and keys |


## F&O

`frontend/src/pages/fno/`, owner only, 24 pages with its own frame. The address holds the page, symbol, expiry, some tabs and the strategy. Every other choice is in the browser. Prices come from Kite, then Dhan, then NSE, else the last stored close. Option prices of NIFTY and BANKNIFTY are saved every minute since 24 Dec 2026, 12:54.

### F&O · Overview

| | |
|---|---|
| Purpose | Price, implied range, open interest and volatility for one expiry |
| Data | Option chain, history |
| Main metrics | Future, ATM IV, expected move, straddle, PCR, max pain |
| Charts | Price, OI by strike, volatility smile |
| Filters and choices | Symbol, expiry, chart span |
| Timeframes | Now; 3 to 12 months of price |
| Existing calculations | `backend/app/fno/analysis/chain.py`, `history.py` |
| Endpoints | GET `/api/fno/chain`, `/api/fno/history` |
| Freshness | 5 seconds live |
| Labels and readings today | Cheap, Normally priced, Expensive |
| Missing context | These words are made in the browser |
| Possible summary | Implied range; strikes with most OI; volatility against its past |

### F&O · Market analysis

| | |
|---|---|
| Purpose | The last session of NIFTY and BANKNIFTY in sentences |
| Data | Stored closes, flows |
| Main metrics | Move, averages, OI, PCR, flows |
| Charts | Candles, OI profile |
| Filters and choices | Day, index, candle length |
| Timeframes | About 500 sessions |
| Existing calculations | `backend/app/fno/analysis/daybrief.py` |
| Endpoints | GET `/api/fno/market-day` |
| Freshness | Last close |
| Labels and readings today | Fixed sentences already |
| Missing context | Headed with the next session's date |
| Possible summary | The stored lines, shortened; sections that disagree |

### F&O · Screener

| | |
|---|---|
| Purpose | Every F&O name for one month |
| Data | Futures and options of about 200 names |
| Main metrics | Price and OI change, IV percentile, PCR, volume ratio |
| Charts | Heat map |
| Filters and choices | Month, filters, view, sort |
| Timeframes | One monthly expiry |
| Existing calculations | `backend/app/fno/analysis/screener.py` |
| Endpoints | GET `/api/fno/screener` |
| Freshness | 30 seconds with Kite; PCR and max pain stay at the last close |
| Labels and readings today | Build-up words with size limits |
| Missing context | No reading of the filtered list |
| Possible summary | Names up and down; readings by kind; volume spikes |

### F&O · Stock data

| | |
|---|---|
| Purpose | One name at a glance |
| Data | Chain, history, futures, signals |
| Main metrics | OI change, IV percentile, days to results |
| Charts | Small lines |
| Filters and choices | Symbol, open signals |
| Timeframes | Now and 1 year |
| Existing calculations | Several; futures OI word in the browser (`ChainInfo.tsx`) |
| Endpoints | GET `/api/fno/symbol-info`, `/api/fno/futures`, `/api/fno/technical` |
| Freshness | As Overview |
| Labels and readings today | Max-pain "Bullish" or "Bearish", which the page itself calls a weak guide |
| Missing context | Two kinds of IV percentile under one name |
| Possible summary | Price and futures OI; volatility; dates ahead |

### F&O · Technical signals

| | |
|---|---|
| Purpose | Touches of averages and candle patterns across names |
| Data | Daily candles |
| Main metrics | Signals, past record |
| Charts | Small candles |
| Filters and choices | Filters |
| Timeframes | Hourly to monthly |
| Existing calculations | `backend/app/fno/analysis/signals.py` |
| Endpoints | GET `/api/fno/technical`, `/api/fno/technical/record`, `/api/fno/technical/hours` |
| Freshness | Last close |
| Labels and readings today | "said to point up" |
| Missing context | Week and month can be unfinished |
| Possible summary | Counts by kind; record of the chosen signal |

### F&O · Open interest · OI change

| | |
|---|---|
| Purpose | Change of CE and PE open interest per strike between two times |
| Data | Chain now, saved minutes, last close |
| Main metrics | Change per strike, totals, PCR, India VIX |
| Charts | Bars per strike with the price line; time slider |
| Filters and choices | Day or range, start and end, quick windows (5 minutes to full day), expiries, strikes shown, show OI |
| Timeframes | Minutes to days |
| Existing calculations | `by_strike` in `backend/app/fno/analysis/timecharts.py`; totals in the browser |
| Endpoints | POST `/api/fno/live-charts` |
| Freshness | 20 seconds live |
| Labels and readings today | A help text only |
| Missing context | Totals cover the strikes shown while PCR covers all; with no start the base is the previous close |
| Possible summary | Strikes that added and closed most; totals per side; price and VIX in the window; short against long window |

### F&O · Open interest · Open interest

| | |
|---|---|
| Purpose | All open contracts per strike |
| Data | As above |
| Main metrics | OI per strike, PCR, hedging figure |
| Charts | Bars per strike |
| Filters and choices | Date, expiries, strikes, show change |
| Timeframes | One moment |
| Existing calculations | `backend/app/fno/analysis/timecharts.py`, `chain.py` |
| Endpoints | POST `/api/fno/live-charts` |
| Freshness | 20 seconds live |
| Labels and readings today | "far above 1.3 or below 0.7 is unusual", typed in without a calculation |
| Missing context | Lower cards use the page's expiry, not the ticked ones |
| Possible summary | Largest strikes; how concentrated; PCR against its past |

### F&O · Open interest · Multi-strike OI

| | |
|---|---|
| Purpose | OI of chosen strikes over time |
| Data | As above |
| Main metrics | OI per line |
| Charts | Lines with price |
| Filters and choices | Strikes, groups, interval, span |
| Timeframes | Minutes or days |
| Existing calculations | `backend/app/fno/analysis/timecharts.py` |
| Endpoints | POST `/api/fno/live-charts` |
| Freshness | 20 seconds live |
| Labels and readings today | None |
| Missing context | "most active" means traded, not open |
| Possible summary | Which strike grew and shrank most |

### F&O · Open interest · Option OI over time

| | |
|---|---|
| Purpose | Total CE and PE OI by day |
| Data | Stored chains |
| Main metrics | Totals, PCR |
| Charts | Lines |
| Filters and choices | Rolling or fixed expiries, strikes, span, total or change |
| Timeframes | Up to years |
| Existing calculations | `rolling_oi` in `backend/app/fno/analysis/timecharts.py` |
| Endpoints | POST `/api/fno/live-charts` |
| Freshness | Last close |
| Labels and readings today | None |
| Missing context | Totals drop after each expiry |
| Possible summary | Now against the same distance from past expiries |

### F&O · Open interest · Futures OI over time

| | |
|---|---|
| Purpose | Futures OI and price by day |
| Data | Stored futures |
| Main metrics | OI, build-up word |
| Charts | Bars and price |
| Filters and choices | Months, interval, span |
| Timeframes | Up to years |
| Existing calculations | `rolling_futures` in `backend/app/fno/analysis/timecharts.py` |
| Endpoints | POST `/api/fno/live-charts` |
| Freshness | Last close |
| Labels and readings today | Build-up words with no minimum size |
| Missing context | Tiny moves get full labels |
| Possible summary | Count of readable days by kind |

### F&O · Volatility

| | |
|---|---|
| Purpose | Is volatility high for this symbol |
| Data | Chain, history |
| Main metrics | IV, percentile, rank, actual volatility, straddle record |
| Charts | Smile, by expiry, history |
| Filters and choices | 1, 3 or 5 years |
| Timeframes | Up to 5 years |
| Existing calculations | `backend/app/fno/analysis/history.py` |
| Endpoints | GET `/api/fno/history`, `/api/fno/chain` |
| Freshness | Closes for the history |
| Labels and readings today | Straddle sentence; caution under 20 cases |
| Missing context | Near against far expiry, PE against CE |
| Possible summary | IV against its past; against actual; near against far; straddle record |

### F&O · IV chart

| | |
|---|---|
| Purpose | Implied volatility beside price |
| Data | Stored closes |
| Main metrics | IV, price |
| Charts | Line or candles |
| Filters and choices | Dates, style |
| Timeframes | All stored days |
| Existing calculations | `backend/app/fno/analysis/history.py` |
| Endpoints | GET `/api/fno/iv-chart` |
| Freshness | Last close |
| Labels and readings today | None |
| Missing context | Jumps when the expiry rolls |
| Possible summary | IV now against the range; high and low with dates |

### F&O · Live charts

| | |
|---|---|
| Purpose | Eleven charts on one time axis |
| Data | As Open interest |
| Main metrics | Straddle, OI, PCR, max pain, IV, VIX |
| Charts | Eleven |
| Filters and choices | Charts shown, interval, span, expiries, strikes |
| Timeframes | Minutes to years |
| Existing calculations | `backend/app/fno/analysis/timecharts.py` |
| Endpoints | POST `/api/fno/live-charts` |
| Freshness | 20 seconds live |
| Labels and readings today | None |
| Missing context | Each chart has its own scope |
| Possible summary | One line per visible chart |

### F&O · Straddles

| | |
|---|---|
| Purpose | Combined option prices over time |
| Data | As Live charts |
| Main metrics | Price, VWAP, leg prices |
| Charts | Lines |
| Filters and choices | Sets, interval, span |
| Timeframes | Minutes to days |
| Existing calculations | `strategy` in `backend/app/fno/analysis/timecharts.py` |
| Endpoints | POST `/api/fno/live-charts` |
| Freshness | 20 seconds live |
| Labels and readings today | None |
| Missing context | Not a profit or loss |
| Possible summary | Price against the last close and VWAP; which leg moved |

### F&O · FII / DII · Summary

| | |
|---|---|
| Purpose | What each participant group holds |
| Data | NSE participant files, about 367 days |
| Main metrics | Net contracts, change, share |
| Charts | Bars |
| Filters and choices | Day, participants, segments |
| Timeframes | One day, replay |
| Existing calculations | `backend/app/fno/analysis/flows.py` |
| Endpoints | GET `/api/fno/flows` |
| Freshness | Each evening |
| Labels and readings today | Bullish, Bearish, Indecisive with a strength |
| Missing context | Other tabs use a different rule for the same day |
| Possible summary | View per group; groups on opposite sides |

### F&O · FII / DII · Futures and options

| | |
|---|---|
| Purpose | Contracts by group over time |
| Data | As Summary |
| Main metrics | Net and change |
| Charts | Bars and index |
| Filters and choices | Participant, month, day, split |
| Timeframes | Months |
| Existing calculations | Tags in the browser |
| Endpoints | GET `/api/fno/flows` |
| Freshness | Each evening |
| Labels and readings today | Tags by the day's change alone |
| Missing context | As Summary |
| Possible summary | Days in a row one way |

### F&O · FII / DII · Cash market

| | |
|---|---|
| Purpose | Buying and selling of shares in rupees |
| Data | NSE cash figures |
| Main metrics | Buy, sell, net |
| Charts | Bars and NIFTY |
| Filters and choices | Daily or monthly, month |
| Timeframes | About a year |
| Existing calculations | Monthly sums in the browser |
| Endpoints | GET `/api/fno/flows` |
| Freshness | Each evening, provisional |
| Labels and readings today | Strength at ₹1,000 and 5,000 crore |
| Missing context | First and last month are partial |
| Possible summary | Net and run of days for each |

### F&O · FII / DII · FII history

| | |
|---|---|
| Purpose | FII positions day by day |
| Data | As Summary |
| Main metrics | Views per segment |
| Charts | Table |
| Filters and choices | Month |
| Timeframes | A month |
| Existing calculations | Tags in the browser |
| Endpoints | GET `/api/fno/flows` |
| Freshness | Each evening |
| Labels and readings today | Tags by the day's change alone |
| Missing context | As Summary |
| Possible summary | Count of days by view, on the Summary tab's rule |

### F&O · Calendar · Economic

| | |
|---|---|
| Purpose | Releases ahead |
| Data | Calendar file |
| Main metrics | Expected, actual, impact |
| Charts | None |
| Filters and choices | Country, impact, dates |
| Timeframes | Yesterday to +26 days |
| Existing calculations | None |
| Endpoints | GET `/api/fno/calendar` |
| Freshness | 5 minutes |
| Labels and readings today | Impact; what and why texts |
| Missing context | Some dates are estimates |
| Possible summary | Next release; count before the expiry |

### F&O · Calendar · Stock results

| | |
|---|---|
| Purpose | Results and other company events |
| Data | NSE events |
| Main metrics | Counts, prices |
| Charts | None |
| Filters and choices | Kind, liquid only, dates |
| Timeframes | Yesterday to +51 days |
| Existing calculations | None |
| Endpoints | GET `/api/fno/calendar`, `/api/fno/calendar/prices` |
| Freshness | 5 minutes |
| Labels and readings today | Kinds |
| Missing context | Dates move |
| Possible summary | Events before the expiry |

### F&O · Calendar · Holidays

| | |
|---|---|
| Purpose | Days the market is closed |
| Data | NSE holidays |
| Main metrics | Days to next |
| Charts | None |
| Filters and choices | None |
| Timeframes | A year |
| Existing calculations | None |
| Endpoints | GET `/api/fno/calendar` |
| Freshness | Yearly |
| Labels and readings today | None |
| Missing context | None |
| Possible summary | Next closure; expiry moved by it |

### F&O · Big moves

| | |
|---|---|
| Purpose | Six checks for a move out of a squeeze |
| Data | 5-minute candles, a stored test |
| Main metrics | Checks met, stop |
| Charts | Candles |
| Filters and choices | Market, period |
| Timeframes | Two days |
| Existing calculations | `backend/app/fno/analysis/bigmove.py` |
| Endpoints | GET `/api/fno/signals`, `/api/fno/study` |
| Freshness | 20 seconds live |
| Labels and readings today | "No edge found", typed into the page |
| Missing context | The verdict is not read from the test |
| Possible summary | Checks met and missing; what the test found |

### F&O · Chain

| | |
|---|---|
| Purpose | Every strike with prices, OI and Greeks |
| Data | Option chain |
| Main metrics | Price, IV, OI, delta, spread |
| Charts | OI bars |
| Filters and choices | View, strikes, columns, per lot, picked legs |
| Timeframes | Now |
| Existing calculations | `backend/app/fno/analysis/chain.py` |
| Endpoints | GET `/api/fno/chain` |
| Freshness | 5 seconds live |
| Labels and readings today | Build-up per option with no minimum size |
| Missing context | How old each last trade is, in words |
| Possible summary | Quote quality; implied range; largest OI |

### F&O · Strategy wizard

| | |
|---|---|
| Purpose | Trades that fit a view typed by the user |
| Data | Chain |
| Main metrics | Profit at the target, chance, capital |
| Charts | Payoff |
| Filters and choices | View, target, date, filters |
| Timeframes | To the chosen date |
| Existing calculations | `backend/app/fno/analysis/wizard.py` |
| Endpoints | POST `/api/fno/wizard` |
| Freshness | Now |
| Labels and readings today | None |
| Missing context | List order is profit if right, not chance |
| Possible summary | Target against the implied range; how many have unlimited loss |

### F&O · Strategy

| | |
|---|---|
| Purpose | Payoff of a position. Views: payoff chart, payoff table, P&L table, Greeks, strategy chart |
| Data | Legs in the browser |
| Main metrics | Maximum profit and loss, break-evens, chance, Greeks |
| Charts | Payoff, price history |
| Filters and choices | Legs, target, date, volatility shift, charges |
| Timeframes | To expiry |
| Existing calculations | `backend/app/fno/analysis/payoff.py` |
| Endpoints | POST `/api/fno/payoff`, `/api/fno/margin`, `/api/fno/strategy-prices` |
| Freshness | Now |
| Labels and readings today | Warning sentences |
| Missing context | P&L table is before charges, the rest after |
| Possible summary | Where it makes and loses money; largest loss; events before expiry |

### F&O · Expiry trades

| | |
|---|---|
| Purpose | Ready structures for the coming expiry |
| Data | Chains of three indices |
| Main metrics | Distance, profit and loss per lot |
| Charts | Payoff |
| Filters and choices | Index, view, risk level |
| Timeframes | To expiry |
| Existing calculations | `backend/app/fno/analysis/expirytrades.py` |
| Endpoints | GET `/api/fno/expiry-ideas` |
| Freshness | 20 seconds live |
| Labels and readings today | Risk names that describe distance only |
| Missing context | Before charges |
| Possible summary | Distance against the implied range |

### F&O · Backtest

| | |
|---|---|
| Purpose | What fixed rules did on past expiries |
| Data | Stored closes |
| Main metrics | Average, range, win rate, worst year |
| Charts | Equity |
| Filters and choices | Strategy, rules, period |
| Timeframes | Years |
| Existing calculations | `backend/app/fno/analysis/backtest.py`; verdict in the browser |
| Endpoints | POST `/api/fno/backtest`, `/api/fno/backtest/compare` |
| Freshness | Last close |
| Labels and readings today | Made, lost, could be luck, too few |
| Missing context | Comparing many strategies favours a lucky one |
| Possible summary | Verdict; dependence on one trade; estimated exits |

### F&O · Watchlist

| | |
|---|---|
| Purpose | Chosen names and contracts |
| Data | Your lists |
| Main metrics | Change, IV percentile, PCR |
| Charts | Candles |
| Filters and choices | List, sort, item |
| Timeframes | Now |
| Existing calculations | None |
| Endpoints | GET `/api/fno/watch`, `/api/fno/watch/about` |
| Freshness | Live |
| Labels and readings today | None |
| Missing context | None |
| Possible summary | Counts only; names are private |

### F&O · Positions

| | |
|---|---|
| Purpose | Your open option positions |
| Data | Kite |
| Main metrics | Profit, Greeks, margin |
| Charts | Payoff |
| Filters and choices | Ticked rows, columns |
| Timeframes | Now |
| Existing calculations | `backend/app/fno/analysis/payoff.py` |
| Endpoints | GET `/api/fno/open-legs`; POST `/api/fno/payoff` |
| Freshness | 10 seconds |
| Labels and readings today | None |
| Missing context | None |
| Possible summary | Fixed text only: break-even, decay, days to expiry |

### F&O · Orders

| | |
|---|---|
| Purpose | Today's orders, stops and exits |
| Data | Kite |
| Main metrics | Counts by state |
| Charts | None |
| Filters and choices | Tab, search |
| Timeframes | Today |
| Existing calculations | None |
| Endpoints | GET `/api/fno/day-book`, `/api/fno/stops`, `/api/fno/alerts` |
| Freshness | Live |
| Labels and readings today | States, broker's messages |
| Missing context | None |
| Possible summary | Fixed text only: counts by state |

### F&O · Drafts

| | |
|---|---|
| Purpose | Practice positions |
| Data | Your drafts |
| Main metrics | Profit, booked and open |
| Charts | Payoff |
| Filters and choices | Folder, ticks |
| Timeframes | Now |
| Existing calculations | `backend/app/fno/analysis/payoff.py` |
| Endpoints | GET `/api/fno/drafts`; POST `/api/fno/drafts/values` |
| Freshness | Live |
| Labels and readings today | None |
| Missing context | Before charges unless switched |
| Possible summary | Fixed text only: booked and open, break-even |

### F&O · Option strategies (Learn)

| | |
|---|---|
| Purpose | 38 lessons, each with today's prices |
| Data | Chain, lesson text |
| Main metrics | Payoff figures |
| Charts | Payoff, table, Greeks |
| Filters and choices | Lesson, expiry, what-if sliders |
| Timeframes | To expiry |
| Existing calculations | `frontend/src/pages/fno/Learn.tsx`, `backend/app/fno/analysis/payoff.py` |
| Endpoints | GET `/api/fno/chain`; POST `/api/fno/payoff` |
| Freshness | Prices read once per lesson |
| Labels and readings today | `reading()` already explains each view |
| Missing context | None |
| Possible summary | No button: the page is an explanation |

### F&O · Broker settings

| | |
|---|---|
| Purpose | Connect Kite, Dhan and others |
| Data | Keys and tokens |
| Main metrics | None |
| Charts | None |
| Filters and choices | Keys |
| Timeframes | None |
| Existing calculations | None |
| Endpoints | GET `/api/fno/status` |
| Freshness | Live |
| Labels and readings today | Connected or not |
| Missing context | None |
| Possible summary | No button: keys |
