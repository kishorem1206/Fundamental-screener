# Roadmap: A0 to A8

**A0a is built (24 December 2026). Nothing after it is started.** Each phase needs your approval, and each ends with something you can use and a stop. Rule details are in [DETERMINISTIC_RULE_CATALOGUE.md](DETERMINISTIC_RULE_CATALOGUE.md), fault numbers in [EXISTING_ANALYSIS_AND_RULE_AUDIT.md](EXISTING_ANALYSIS_AND_RULE_AUDIT.md).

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
| A0b AI trial | | none | 30 to 60, about 70,000 to 140,000 tokens |
| A1 Open interest (built) | 13 | 5 tabs | 20, about 45,000 |
| A2 Technical and chart | 24 | 4 stock views, chart, panels, stock screens | 30, about 70,000 |
| A3 Trendlines, stages, lists | 18 | 4 pages and the 4 list views | 20, about 45,000 |
| A4 Fundamentals | 30 | 19 tabs as one summary | 30, about 70,000 |
| A5 Scores | 14 | 6 pages | 20, about 45,000 |
| A6 Portfolio | 18 | 23 pages | 0: fixed text only |
| A7a Markets | 14 | 4 pages | 15, about 35,000 |
| A7b Other F&O | 20 | 21 pages | 25, about 55,000 |
| A8 Checks and tuning | | all | 40, about 90,000 |

Tokens assume about 2,300 a call. Each phase's calls fit inside one day's allowance, and you will be asked before each batch.

## A0a: the frame

**Status: built on 24 December 2026.** It differs from the plan below in five ways:

- **More rules.** The OI change page needed its own rules to say anything, so 9 of A1's 22 are done: scope, net change, side balance, both concentrations, top additions, closed positions, short against long window, and India VIX. A1 now has 13.
- **One address so far:** `POST /api/fno/insights/oi-change`. The general `/api/insights/{page}` comes with the first page outside F&O, in A2.
- **No `INSIGHTS_AI` switch yet.** There is no code that could call a model, and a test keeps it so. The switch comes with that code in A0b.
- **`wording.py` only builds the request.** Sending, retry and the daily cap are A0b. The 13 checks and the saved-wording store are written and tested, but nothing uses them before A0b.
- **Findings are not stored.** They are made again on each click, in under a tenth of a second.

Not used by a page yet: `SH_LIST_MIX_001`, `SH_LIST_SECTOR_001` and `SH_REPORT_GATE_001`. They are tested on made-up rows only.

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
- **Your part of the acceptance:** ten states of your choice, read beside the chart.

**Pages:** OI change, Open interest, Multi-strike OI, Option OI over time, Futures OI over time.

**Rules:** the 13 rules with `OI_` in the catalogue that A0a has not built.

**Backend:** `rules/oi.py`, calling `by_strike`, `rolling_oi` and `rolling_futures` in `backend/app/fno/analysis/timecharts.py`. A stored table of usual sizes with its date.

**Frontend:** `frontend/src/pages/fno/OpenInterest.tsx` sends day, window, expiries, strikes and "show OI". Its help text on PCR 1.3 and 0.7 is replaced with measured ranges (fault 22).

**Data:** saved minutes since 24 December 2026; daily chains for usual sizes.

**Tests:** the worked example gives exactly its figures; 15 minutes differ from the full day; expiry day, new strikes, a missing side, several expiries; no output holds "writing", "support" or "resistance".

**Accepted when:** your 10 chosen states on the page read correctly beside the chart.

**Risks:** monthly expiry looks like unwinding (fault 5), so the rule compares the same contracts. Size words within the day stay off until about the end of March 2027.

## A2: Technical analysis and chart

**Pages:** RSI, MACD, Bollinger, Elliott (one stock), the chart with its panels and stock screens.

**Rules:** the `TA_`, `CH_` and `EW_` rules.

**Backend:** `rules/technical.py`, `rules/chart.py`. They read stored scans only, because some one-stock addresses fetch from Yahoo. Words on the dials and plan checks move to the server.

**Frontend:** `MtfPage.tsx`, `BollingerPage.tsx`, `ElliottPage`, `ChartTab.tsx` send their choices and visible indicators.

**Fix first:** faults 11 and 12. Decide fault 13 (√252 or √365).

**Tests:** finished against forming candle; a stock without scans within the day; an indicator hidden on the chart gives no sentence.

**Accepted when:** 10 stocks read correctly, with at least three whose timeframes disagree.

**Risk:** too many findings on one chart. Eight is the limit, and the visible indicators come first.

## A3: Trendline Pressure, stages and technical lists

**Pages:** Trendline Pressure, Stage Screener, Opportunities, TradingView, and the list view of the A2 pages.

**Rules:** the `TL_`, `ST_`, `OPP_` rules and `TV_ROWS_001`.

**Backend:** `rules/trendlines.py`, `rules/stages.py`, `rules/lists.py`. The list views now in the browser move to the server, one copy.

**Fix first:** fault 10.

**Tests:** counts equal the page's for 20 filter sets; lines that were dropped; a daily and weekly line that differ.

**Accepted when:** every count in the text equals the table on screen.

**Risk:** moving list views could change what a list shows. Old and new lists are compared on all stocks before the switch.

## A4: Fundamentals and industry ratios

**Pages:** all Full analysis tabs except AI Analysis, and the stock screens Financials, Business, Quality and Forecast.

**Rules:** the 30 `FA_` rules.

**Backend:** `rules/fundamental.py`, `rules/industry.py`, using the order of authority for limits. Findings are made once per analysis in three parts.

**Frontend:** `frontend/src/pages/full-analysis/AnalysisDashboard.tsx` sends the tab and basis.

**Data:** approved business models unlock position in the industry. Without them, medians only.

**Tests:** one company from each of the 36 industries already validated; lenders never get debt to equity or cash conversion; a loss year; missing inputs read "not tested".

**Accepted when:** the text agrees with the validated reports for those 36.

**Risks:** mixed dates between stored and live tabs, so each finding has its own date. Arrows from fault 8 are not used.

## A5: Combined Score, Quick Screener, CANSLIM, stock drawer

**Rules:** the `CS_`, `QS_`, `CN_`, `GL_`, `EX_` and `AS_` rules.

**Backend:** `rules/scores.py`, reading live settings, since you can change them.

**Frontend:** the four list pages, the stock drawer and Assumptions.

**Tests:** a changed setting changes the text; a neutral 50 without inputs reads "no data"; action words never appear; no "x of y agree" sentence.

**Accepted when:** ten stocks, one or more from each class, read correctly.

**Risk:** a class name such as "High Priority" reads like advice. It is always quoted, with its reason.

## A6: Portfolio

**Decided:** fixed text only, no Groq calls.

**Pages:** all except Broker settings.

**Rules:** the 18 `PF_` rules.

**Backend:** `rules/portfolio.py` under the signed-in user, reading stored data. It must not call `/api/portfolio/global` or `/api/portfolio/reconciliation`, which save data as they answer.

**Fix first:** faults 1, 2 and 20.

**Tests:** gaps in the trade record lower every finding; booked and open results never added; hidden values stay hidden; another user cannot open the record; no request leaves the computer.

**Accepted when:** figures equal the page's on every one of the 23 pages.

**Risk:** the four portfolio values. Each finding names its own.

## A7a: Markets

**Pages:** Daily, Structure, Macro, Results calendar.

**Rules:** the `MK_`, `MS_`, `MC_` and `RC_` rules.

**Backend:** `rules/markets.py`. One new field in Structure: the rule that decided the condition.

**Fix first:** faults 14 and 15.

**Tests:** open session without delivery; stale macro series; "held" never sent.

**Accepted when:** five past sessions read correctly.

**Risk:** the paused nightly job makes macro data old until 23 January 2027.

## A7b: the other F&O pages

**Pages:** Overview, Market analysis, Screener, Stock data, Technical signals, Volatility, IV chart, Live charts, Straddles, FII / DII, Calendar, Big moves, Chain, Strategy with Wizard and Expiry trades, Backtest. Watchlist, Positions, Orders and Drafts get fixed text only.

**Rules:** the `DV_`, `FL_`, `CA_`, `MD_` and `DK_` rules.

**Backend:** `rules/derivatives.py`, `rules/flows.py`. Volatility words and the backtest verdict move to the server.

**Fix first:** faults 18 and 24.

**Tests:** market shut; a leg without a price; expiry day; positions never sent.

**Accepted when:** each page's text agrees with its figures for NIFTY, BANKNIFTY and one stock.

**Risk:** a strategy summary reads like advice. It states payoff and loss only.

## A8: checks across pages, speed and cost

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

**Going back:** `INSIGHTS_AI=off` stops all calls. Hiding the button removes the feature. No score, stored figure or page depends on it.
