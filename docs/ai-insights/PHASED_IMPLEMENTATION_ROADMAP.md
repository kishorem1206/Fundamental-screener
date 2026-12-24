# Roadmap: A0 to A8

**All phases are built and checked (24 December 2026), with fixed sentences only and no AI.** You asked for A2 to A8 to run straight through. All of it is committed on the branch `fno` (24 December 2026). Each phase's own status is under its heading. Rule details are in [DETERMINISTIC_RULE_CATALOGUE.md](DETERMINISTIC_RULE_CATALOGUE.md), fault numbers in [EXISTING_ANALYSIS_AND_RULE_AUDIT.md](EXISTING_ANALYSIS_AND_RULE_AUDIT.md).

## Order

Your order stays. Three adjustments come from the audit:

1. **A0 is split.** A0a builds the frame with fixed sentences only and makes no AI calls. A0b tests the AI's wording on stored cases, needs your approval for the calls, and decides whether AI wording is used at all.
2. **A7 is split** into Markets (A7a) and the other F&O pages (A7b). Together they have 34 rules, more than any other phase.
3. **Every page gets fixed sentences first.** AI wording is switched on page by page, after its fixed text has been checked.

```text
A0a ─ A0b ─ A1 ─┬─ A2 ─ A3 ─┐
                ├─ A4 ──────┴─ A5 ─┐
                ├─ A6 ─────────────┼─ A8
                └─ A7a ─ A7b ──────┘
```

- A3 uses A2's rules for one stock. A5 uses both A3 (stages, trendlines) and A4 (quality).
- A6 needs only A0a, so it can move earlier if you want it sooner.
- A7b uses A1's OI rules.

| Phase | Rules | Pages | AI calls while building (estimate) |
|---|---|---|---|
| A0a Frame (built) | 7 shared, 9 OI | OI change | 0 |
| A0b AI trial (done) | | none | 10 made, 14,986 tokens |
| A1 Open interest (built) | 13 | 5 tabs | 20, about 45,000 |
| A2 Technical and chart (built) | 24 | 4 stock views, chart, panels, stock screens | 30, about 70,000 |
| A3 Trendlines, stages, lists (built) | 18 | 4 pages and the 4 list views | 20, about 45,000 |
| A4 Fundamentals (built) | 30 | 19 tabs as one summary | 30, about 70,000 |
| A5 Scores (built) | 14 | 6 pages | 20, about 45,000 |
| A6 Portfolio (built) | 18 | 23 pages | 0: fixed text only |
| A7a Markets (built) | 14 | 4 pages | 15, about 35,000 |
| A7b Other F&O (built) | 20 | 21 pages | 25, about 55,000 |
| A8 Checks and tuning (done) | | all | 40, about 90,000 |

The calls in the last column were planned for AI wording and were not made: the trial showed no gain. Tokens assume about 2,300 a call. Each phase's calls fit inside one day's allowance, and you will be asked before each batch.

## A0a: the frame

**Status: built on 24 December 2026.** It differs from the plan below in five ways:

- **More rules.** The OI change page needed its own rules to say anything, so 9 of A1's 22 are done: scope, net change, side balance, both concentrations, top additions, closed positions, short against long window, and India VIX. A1 now has 13.
- **One address so far:** `POST /api/fno/insights/oi-change`. The general `/api/insights/{page}` comes with the first page outside F&O, in A2.
- **No `INSIGHTS_AI` switch yet.** There is no code that could call a model, and a test keeps it so. The switch comes with that code in A0b.
- **`wording.py` only builds the request.** Sending, retry and the daily cap are A0b. The 13 checks and the saved-wording store are written and tested, but nothing uses them before A0b.
- **Findings are not stored.** They are made again on each click, in under a tenth of a second.

Not used by a page at the time: `SH_LIST_MIX_001`, `SH_LIST_SECTOR_001` (in use since A3) and `SH_REPORT_GATE_001`.

**Pages:** OI change only, to prove the path from end to end.

**Rules:** `SH_FRESHNESS_001`, `SH_COVERAGE_001`, `SH_PRICE_WINDOW_001`, `SH_LIST_MIX_001`, `SH_LIST_SECTOR_001`, `SH_CONFLICT_001`, `SH_REPORT_GATE_001`.

**Backend:** a new package, `insights`, in `backend/app/`

| File | Role |
|---|---|
| `contract.py` | Shapes of a finding, the record and the request |
| `registry.py` | Every rule: id, version, page, inputs, thresholds with origin, limits, sentence, tests. Page order of sections |
| `settings.py` | Thresholds with default, range and description, as in `backend/app/convergence/settings.py` |
| `rules/shared.py`, then one file per page group | Call the existing modules |
| `render.py` | Fixed sentences, number and date style |
| `wording.py` | Request, call, retry, cap |
| `check.py` | The 13 checks |
| `store.py` | Saved wording and records in Redis |

- New addresses: `POST /api/insights/{page}` for findings, `POST /api/insights/{page}/words` for wording. Both go through sign-in, and the second is added to the AI permission list in `backend/app/auth/policy.py`.
- F&O pages use the same handlers under `/api/fno/`, which stays owner only.
- A switch in the settings, `INSIGHTS_AI`: `off` by default.

**Frontend:** the four parts in the UI blueprint, and the button in the three frames.

**Data:** no migration. No change to stored data.

**Tests:** every rule field present; a rule without a threshold origin fails; each check has a passing and a failing case; the browser cannot send a figure; no private rule can enter a request; the page works with the endpoint down, Redis off and the switch off.

**Accepted when:** the OI change page shows correct fixed sentences for your chosen filters, the figures match the page, and no call to Groq is possible.

**Risks:** the button crowds the title at medium widths, so it is checked at each width. The app needs a restart to load the package.

## A0b: AI wording trial

**Status: done on 24 December 2026 with 10 calls, as you decided. The AI wording did not earn its place,** so the later phases are planned with fixed sentences and no calls. Results: [A0B_TRIAL.md](A0B_TRIAL.md). What follows is the original plan.

**What:** 30 stored cases from Open interest, technical and fundamentals, worded by GPT-OSS 20B with the final instruction.

**Measures:** share passing the 13 checks on the first and second try; tokens in, out and in reasoning; time; true limits from the headers. You read ten answers beside the fixed text.

**Accepted when:** at least 9 in 10 pass within one retry, and you prefer the AI's text. If not, the feature continues with fixed sentences and the later phases need no calls.

**Risk:** a day's allowance is partly used, so it runs on a day without company analyses.

## A1: Open interest

**Status: built on 24 December 2026, with fixed sentences and no AI.** It differs from the plan below in these ways:

- **Usual levels come from stored closes on each click,** not from a stored table. Only the size of a one-day change still uses the table of A0a.
- **Rollover is left out of the futures readings.** Fault 5 was wider than thought: positions move to the next month from five sessions before a monthly expiry.
- **Futures are read with the price and months the page draws,** not the future's own price, so the panel and the bars agree.
- **Chosen strikes are ranked by shares, as on the chart.** A percentage is left out when a strike began almost empty.
- **A group's typed name is treated like a figure,** so it would never be sent to a model.
- **Still open:** `history.screen`, used by the F&O screener, keeps fault 5 in its stored total. It was not changed here.
- **Ten page states** are listed in [A1_TEN_STATES.md](A1_TEN_STATES.md). Their open interest totals, changes, largest strikes and put-call ratios were worked out again from the stored exchange data and agree. Your reading of the sentences is still open.
- **Found while doing that:** the finding on one option uses NSE's latest option chain, which NSE revises after the close, while the rest of the panel stops at the last saved minute. The panel now says so.

**Pages:** OI change, Open interest, Multi-strike OI, Option OI over time, Futures OI over time.

**Rules:** the 13 rules with `OI_` in the catalogue that A0a has not built.

**Backend:** `rules/oi.py`, calling `by_strike`, `rolling_oi` and `rolling_futures` in `backend/app/fno/analysis/timecharts.py`. A stored table of usual sizes with its date.

**Frontend:** `frontend/src/pages/fno/OpenInterest.tsx` sends day, window, expiries, strikes and "show OI". Its help text on PCR 1.3 and 0.7 is replaced with measured ranges (fault 22).

**Data:** saved minutes since 24 December 2026; daily chains for usual sizes.

**Tests:** the worked example gives exactly its figures; 15 minutes differ from the full day; expiry day, new strikes, a missing side, several expiries; no output holds "writing", "support" or "resistance".

**Accepted when:** your 10 chosen states on the page read correctly beside the chart.

**Risks:** monthly expiry looks like unwinding (fault 5), so the rule compares the same contracts. Size words within the day stay off until about the end of March 2027.

## A2: Technical analysis and chart

**Status: built and checked, 24 December 2026. Committed the same day.** What differs from the plan:

- **The panel opens in a box beside the chart, at the chart's height,** and the chart narrows to make room. Two colours: headings and text. This is now the rule for every page with a chart (`Beside` and `Dock` in `frontend/src/insights/Explain.tsx`). The five Open interest tabs were changed too.
- **Faults 11 and 12 are fixed.** Fault 13 is fixed too: √252, chosen 24 Dec 2026. `CH_VOLATILITY_GAP_001` is not built, as the stock's Volatility screen has no Explain button.
- **`CH_PLAN_CHECK_001` is not built:** the plan panel already words its own checks.
- **`TA_RANGE_BREAK_001` moved to A3,** onto the page of one stock in Opportunities, where the stored level is shown.
- **The chart reads only what is in view,** on completed candles. Technicals and Seasonals have a summary; price-built chart types such as Renko have none.
- **Checked on** five stocks and the Nifty 50 across about 120 combinations of panels and replay, at five widths, in light and dark.

**Pages:** RSI, MACD, Bollinger, Elliott (one stock), the chart with its panels and stock screens.

**Rules:** the `TA_`, `CH_` and `EW_` rules.

**Backend:** `rules/technical.py`, `rules/chart.py`. They read stored scans only, because some one-stock addresses fetch from Yahoo. Words on the dials and plan checks move to the server.

**Frontend:** `MtfPage.tsx`, `BollingerPage.tsx`, `ElliottPage`, `ChartTab.tsx` send their choices and visible indicators.

**Fix first:** faults 11 and 12. Fault 13 (√252 or √365) was decided on 24 Dec 2026: √252.

**Tests:** finished against forming candle; a stock without scans within the day; an indicator hidden on the chart gives no sentence.

**Accepted when:** 10 stocks read correctly, with at least three whose timeframes disagree.

**Risk:** too many findings on one chart. Eight is the limit, and the visible indicators come first.

## A3: Trendline Pressure, stages and technical lists

**Status: built and checked, 24 December 2026. Committed the same day.** What differs from the plan:

- **The list views stay in the browser.** Moving them could have changed what a list shows. Instead the page sends its timeframe and the names of the stocks that pass its filters, and the server looks up their classes and sectors itself. Trendline and stage lists send their filters, and the server applies the page's own query.
- **A list from an index is compared with that index,** not with all stocks. Otherwise every Nifty 500 list would name the same three sectors.
- **TradingView's rows are counted by the browser,** because the app keeps no copy of them. That is the one place where a count comes from the page.
- **Two buttons called "Explain" that open a guide** (Trendline Pressure, Stage Screener) are now "How to read this".
- **Fault 10 is fixed.** Compared on all stocks of the test copy: no stock joined or left a list. In "Fresh breakouts" 6 stocks and in "Stage 2" 2 stocks score higher. The live lists change at their next build.
- **`SH_LIST_MIX_001` and `SH_LIST_SECTOR_001` are now in use** on seven pages.
- **Checked on** 230 stock and timeframe pairs with every status, 200 stocks with every stage, 164 Opportunities readings, and 48 random filter sets whose counts all equal the page's.

**Pages:** Trendline Pressure, Stage Screener, Opportunities, TradingView, and the list view of the A2 pages.

**Rules:** the `TL_`, `ST_`, `OPP_` rules and `TV_ROWS_001`.

**Backend:** `rules/trendlines.py`, `rules/stages.py`, `rules/lists.py`. The list views now in the browser move to the server, one copy.

**Fix first:** fault 10.

**Tests:** counts equal the page's for 20 filter sets; lines that were dropped; a daily and weekly line that differ.

**Accepted when:** every count in the text equals the table on screen.

**Risk:** moving list views could change what a list shows. Old and new lists are compared on all stocks before the switch.

## A4: Fundamentals and industry ratios

**Status: built and checked, 24 December 2026. Committed the same day.** What differs from the plan:

- **One summary per tab,** made when you press Explain, not one per analysis in three parts. No AI is used, so there was nothing to save by joining them.
- **Without a button:** Summary and AI Analysis. Stock Quality comes in A5.
- **The panel stands beside the whole tab,** as high as the window, because a tab holds many charts (`Beside` with `tall`).
- **Each source has its own date,** in one line: "Taken from the stored analysis of 23 Dec 2026, the balance sheet of 30 Sep 2026 and prices of 23 Dec 2026."
- **The deep report is never built by the panel.** It takes about 26 seconds, so the page's own reading is kept for a day and used.
- **Targets from calls are repeated only when their subject is named and the figure stands in the words spoken.** The list was made by a model, and part of it is neither.
- **A P/E history whose last value is old is not told as today's.** IndiGo has no P/E now, but its last one, of May, was still there.
- **ROCE is "close to its average" only within three points and a quarter of that average.** Three points alone made 5.2% "close to" 8.0%.
- **A limit is named after the rule it comes from:** the industry's own or the app's general one.
- **Checked on** 1,494 summaries of 83 companies without an error. For the 36 validated companies, 340 figures were compared with the stored statements: 319 equal, one rounding, and 20 cash cycles, where the tab subtracts payables that Screener leaves out. The panel equals the tab.

**Pages:** all Full analysis tabs except AI Analysis, and the stock screens Financials, Business, Quality and Forecast.

**Rules:** the 30 `FA_` rules.

**Backend:** `rules/fundamental.py`, `rules/industry.py`, using the order of authority for limits. Findings are made once per analysis in three parts.

**Frontend:** `frontend/src/pages/full-analysis/AnalysisDashboard.tsx` sends the tab and basis.

**Data:** approved business models unlock position in the industry. Without them, medians only.

**Tests:** one company from each of the 36 industries already validated; lenders never get debt to equity or cash conversion; a loss year; missing inputs read "not tested".

**Accepted when:** the text agrees with the validated reports for those 36.

**Risks:** mixed dates between stored and live tabs, so each finding has its own date. Arrows from fault 8 are not used.

## A5: Combined Score, Quick Screener, CANSLIM, stock drawer

**Status: built and checked 24 December 2026. Committed the same day.**

- **Buttons:** Combined Score, Quick Screener and CANSLIM (the list, or the stock whose row is open), Full analysis › Stock Quality, the landing page once an industry is chosen, Assumptions, and the stock drawer. While the drawer is open its own button explains the stock in it; the page's panel comes back after.
- **Checked:** 500 readings of single stocks without an error or an empty panel; the count in 23 lists with different filters equals the page's; browser at 1600, 1440 dark, 1920 and 390.
- **Fixed on the way:** fault 26. The CANSLIM guide button is now "How to read this".
- **Said, not changed:** fault 17. The Quick Screener summary says how many stocks have a part scored exactly 50 and that the app puts 50 in when it has no figures.

**Rules:** the `CS_`, `QS_`, `CN_`, `GL_`, `EX_` and `AS_` rules.

**Backend:** `rules/scores.py`, reading live settings, since you can change them.

**Frontend:** the four list pages, the stock drawer and Assumptions.

**Tests:** a changed setting changes the text; a neutral 50 without inputs reads "no data"; action words never appear; no "x of y agree" sentence.

**Accepted when:** ten stocks, one or more from each class, read correctly.

**Risk:** a class name such as "High Priority" reads like advice. It is always quoted, with its reason.

## A6: Portfolio

**Status: built and checked on 24 December 2026.** All 23 pages have the button; Broker settings has none. Faults 1, 2 and 20 are fixed, and the Daily Log no longer fails for a person without trades. "Hide values" also hides every amount in the panel at once. The panel's own code asks for no prices; an ETF's price history can still be fetched by the page's own calculation when it is not in memory.

**Decided:** fixed text only, no Groq calls.

**Pages:** all except Broker settings.

**Rules:** the 18 `PF_` rules.

**Backend:** `rules/portfolio.py` under the signed-in user, reading stored data. It must not call `/api/portfolio/global` or `/api/portfolio/reconciliation`, which save data as they answer.

**Fix first:** faults 1, 2 and 20.

**Tests:** gaps in the trade record lower every finding; booked and open results never added; hidden values stay hidden; another user cannot open the record; no request leaves the computer.

**Accepted when:** figures equal the page's on every one of the 23 pages.

**Risk:** the four portfolio values. Each finding names its own.

## A7a: Markets

**Status: built and checked on 24 December 2026.** Daily, Structure (with Breadth, History and the page of one index) and Macro with its results calendar have the button. Faults 14 and 15 are fixed. The seven checks of the research shortlist are worked out on the server, and the limits of the Daily lists are written there too: 34 lists were compared, and page and panel gave the same count for each. The condition on Structure now says which rule gave it.

**Pages:** Daily, Structure, Macro, Results calendar.

**Rules:** the `MK_`, `MS_`, `MC_` and `RC_` rules.

**Backend:** `rules/markets.py`. One new field in Structure: the rule that decided the condition.

**Fix first:** faults 14 and 15.

**Tests:** open session without delivery; stale macro series; "held" never sent.

**Accepted when:** five past sessions read correctly.

**Risk:** the paused nightly job makes macro data old until 23 January 2027.

## A7b: the other F&O pages

**Status: built and checked on 24 December 2026.** All the pages below have the button. Faults 18 and 24 are fixed: the verdict on Big moves is read from its test, and one day of FII data carries one tag, the Summary tab's. The words for volatility are now Low, Usual and High instead of Cheap and Expensive, and come from the server. The Strategy page sends your own legs, because they exist only there; the server reads the price and the volatility itself. Positions, Orders and Drafts were tested with made-up holdings only, because the test copy has no Kite login. Big moves has no summary for a name without stored 5-minute candles, and says so.

**Pages:** Overview, Market analysis, Screener, Stock data, Technical signals, Volatility, IV chart, Live charts, Straddles, FII / DII, Calendar, Big moves, Chain, Strategy with Wizard and Expiry trades, Backtest. Watchlist, Positions, Orders and Drafts get fixed text only.

**Rules:** the `DV_`, `FL_`, `CA_`, `MD_` and `DK_` rules.

**Backend:** `rules/derivatives.py`, `rules/flows.py`. Volatility words and the backtest verdict move to the server.

**Fix first:** faults 18 and 24.

**Tests:** market shut; a leg without a price; expiry day; positions never sent.

**Accepted when:** each page's text agrees with its figures for NIFTY, BANKNIFTY and one stock.

**Risk:** a strategy summary reads like advice. It states payoff and loss only.

## A8: checks across pages, speed and cost

**Status: done on 24 December 2026.**

| Check | Result |
|---|---|
| Figures | 100 page states picked at random, in two sets of 50, with 1,015 figures: 680 stood on the screen and 297 in the data the page had loaded. The other 38 are sums, differences and medians the summary works out, and holdings the page does not print. They were checked by hand or against the stored data. No sentence had a wrong figure |
| Agreement | 38 companies on up to 38 summaries each. Three faults found and fixed, below. What is left names its date or its method |
| Speed | The largest list, Combined Score with 2,624 stocks, went from 1.5 to 0.4 seconds, and one stock's scores from 0.9 to 0.03. The other lists take under 0.2. Only Review (31 holdings) takes longer than a second, at 1.2. While a page is still loading its own data, a summary can take several seconds |
| Cost | No AI calls since the trial, so there is nothing to compare with the estimates |
| Usual sizes | Not measured again: no full session has been added since they were measured |
| Clean-up of AI range (fault 6) | Left as it is. It needs your approval |

**Found and fixed in A8:**

1. The opened evidence for yearly revenue on the full analysis was ten million times too large ("₹25,47,83,72,000 Cr" for ₹2,548 Cr). The sentences were right. A4 brought it in.
2. Revenue growth mixed two sources in one sentence: Screener's three-year rate and Yahoo's last year. For HDFC Bank that gave 5.2% where Screener has 3.6%. Now both come from Screener's statements, on every page. Where the page's own card differs, the evidence names it.
3. Five stored analyses hold a growth rate that their own years do not give, for example 16.8% against 9.4% for Vadilal Enterprises. The summary uses the years and names the page's figure.
4. The chart's Business and Quality screens gave ROCE rounded (22.0%) beside a tile of 21.5%. They and the Editorial Report's chart now use the app's one ROCE.
5. Stock data gave volume and futures figures of the last close beside today's price without naming the day.
6. **Not caused by this work:** Scores and Editorial Report went blank for at least 8 companies whose stored analysis lists a promoter flag without its points. All 83 analysed companies now open.

- **Agreement:** one stock on every page; no two summaries may contradict each other without naming the difference.
- **Figures:** 50 page states chosen at random, text against screen.
- **Speed:** findings within a second on the largest list.
- **Cost:** real calls, tokens and reuse against the estimates, and the caps adjusted.
- **Clean-up:** AI range moves to the new checks (fault 6), if you approve.
- **Usual sizes** measured again, with a new version.

**Accepted when:** no wrong figure in the 50, and use stays inside the cap for two weeks.

## In every phase

1. Rules and fixed text, with tests.
2. You check the fixed text on real pages.
3. AI wording is switched on for those pages, after you approve the calls.
4. Documents updated, then a stop.

**Going back:** hiding the button removes the feature. There are no AI calls to stop: that code was removed on 24 December 2026. No score, stored figure or page depends on it.
