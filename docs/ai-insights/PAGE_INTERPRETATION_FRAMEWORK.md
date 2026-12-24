# What each page can say

For every page: the question its summary answers, the rules that answer it, when the answer holds, when it stays open, and what is never said. Rule details are in [DETERMINISTIC_RULE_CATALOGUE.md](DETERMINISTIC_RULE_CATALOGUE.md), page details in [PAGE_INVENTORY.md](PAGE_INVENTORY.md).

## Principles for every page

1. **The summary covers what is on the screen.** The same filters, window, expiries, strikes, timeframe and statement basis. A figure with a wider scope says so. On Open interest, PCR covers all strikes and the totals cover only those shown.
2. **A change is not a level.** OI change and total OI are different facts. So are RSI direction and RSI level, or a day's move and a trend.
3. **Things that happen together are not cause and effect.** The app says "while" or "at the same time", never "because", unless arithmetic makes it certain (PCR fell because PE OI fell).
4. **Overlapping readings are not separate votes.** A weekly candle contains the daily ones. Quality feeds the Combined Score. The app never says "six of seven pages agree".
5. **Usual size comes from the same kind of case.** NIFTY five days before expiry is compared with NIFTY five days before expiry. A company is compared with its own industry.
6. **Industry limits come first.** Order: lender exemption, the industry's own rule, the sentence about a finance arm, then the general rule. There is no universal "good" ROCE or debt level.
7. **Missing is not neutral.** A score of 50 with no inputs reads "no data".
8. **Inconclusive is a valid answer.** It is shown as such and stays so in the AI's wording.
9. **The app's own label is quoted as a label.** "The app classes this as “Watchlist”". Action words (Hold, Reduce, Replace, Avoid) are not repeated.

### Relationships used on more than one page

`SH_CONFLICT_001` holds the list of allowed pairs. Only these can be joined in one sentence.

| Pair | Kind | What may be said |
|---|---|---|
| Profit growth · cash conversion | conflict when profit rises and cash conversion is weak | "Profit grew, while less of it arrived as cash" |
| Revenue growth · receivable days | conflict when both rise | "Sales grew and customers took longer to pay" |
| Margin direction (4 years) · latest quarter | conflict when they differ | Both windows are named |
| P/E against peers · P/E against its own past | conflict when they differ | Both comparisons are named |
| Industry level of P/E · the 50x flag | conflict when they differ | Both yardsticks are named (built 24 December 2026) |
| Debt limit · interest cover | supports or conflicts | "Debt is above the industry limit, and profit covers interest {n} times" |
| Trend · momentum on one timeframe | conflict when they differ | Both are named |
| Short timeframe · long timeframe | conflict when they differ | The longer one is named first |
| Breakout · volume | supports when volume is high, conflicts when low | "The close was above the line on low volume" |
| Trendline status · stage | conflict when a line breaks in Stage 4 | Both labels |
| CE change · PE change | together | Larger side named, no direction for the index |
| Price move · OI change | together | "While", never "because" |
| Day window · last minutes | conflict when reversed | Both windows |
| Index move · breadth | conflict when the index rises and most shares fall | Both counts |
| Booked result · open result | context only | Two facts, never added |

## F&O › Open interest

**The question:** where did open positions change in the window I picked, and how large is that?

| Part | Rules, in order | Holds when | Stays open when |
|---|---|---|---|
| Scope, always first | `OI_SCOPE_001`, `SH_FRESHNESS_001` | Choices are applied by the server | A choice cannot be applied: no summary |
| A. Overall | `OI_NET_CHANGE_001`, `OI_SIDE_BALANCE_001`, `OI_PCR_CHANGE_001` | Both sides have a start and an end count | Under 1% either way: "little changed" |
| B. Strike by strike | `OI_CE_CONCENTRATION_001`, `OI_PE_CONCENTRATION_001`, `OI_TOP_ADDITIONS_001`, `OI_UNWINDING_001`, `OI_ATM_PROXIMITY_001`, `OI_STRIKE_POSITION_001` | At least 10 strikes shown | More closed than added: the shares are not given |
| C. Over time | `OI_WINDOW_COMPARE_001`, `OI_DOMINANT_STRIKE_SHIFT_001`, `OI_STRIKE_LINES_001`, `OI_OVER_TIME_001` | Saved minutes exist for both windows (NIFTY and BANKNIFTY since 24 December 2026) | Other symbols within the day; the two largest strikes within 5% of each other |
| D. Context | `SH_PRICE_WINDOW_001`, `OI_VIX_CONTEXT_001`, `OI_PCR_LEVEL_001`, `OI_LARGEST_TOTAL_001`, `OI_TOTAL_CONCENTRATION_001` | 60 earlier closes at the same distance from expiry | Fewer closes: figure without a size word |
| E. Price and OI together | `OI_PRICE_CONTEXT_001`, `OI_STRIKE_PATTERN_001`, `OI_FUTURES_ACTION_001`, `OI_FUTURES_OVER_TIME_001` | Price moved 1% and OI 3% | Below either: "no clear reading" for futures, nothing for a single option. Futures near a monthly expiry |

**By tab.** OI change leads with A and B. Open interest leads with the largest totals and says “change” only if “show change” is on. Multi-strike OI speaks only of the ticked strikes. Option OI over time compares with the same distance from past expiries, because totals always drop after an expiry. Futures OI over time counts only days on which both changes were large enough.

**On support and resistance.** The brief asks for potential zones with limits. The furthest the evidence allows is: "the most open CE contracts are at 26,000. Traders often watch these strikes." Our own closes show no edge: NIFTY closed on expiry between its two largest strikes on 79.8% of 397 days, against 84.1% for the same distances swapped round. The words support and resistance are therefore not used for OI.

**Never said:** writing, writers, buyers in control, long or short build-up without price evidence, bullish or bearish from OI alone, or that a strike "will hold".

### Worked example with real figures

NIFTY, expiry 29 December 2026, strikes 24,800 to 25,800, "Full day" on 24 December, read at 15:29. The base is the previous close, because no start was chosen. The figures are in shares and come from the built rules.

| Finding | Class | Evidence |
|---|---|---|
| `SH_PRICE_WINDOW_001` | FELL | Start 25,526.00 · End 25,263.65 · Change −1.03% · Usual move for this time 0.82% (this one is 1.2 times that) |
| `OI_NET_CHANGE_001` CE | ROSE_USUAL | Open at the start 6,34,07,165 · Added +4,13,73,475 · Closed −11,59,265 · Net change +4,02,14,210 (+63.4%) · Usual size, up or down 22 to 84% (119 past days, 5 to 7 days before expiry) |
| `OI_TOP_ADDITIONS_001` CE | NAMED_3 | 25,400 +75,99,930 (18.4% of additions, +0.5% from the price) · 25,500 +55,47,165 (13.4% of additions, +0.9% from the price) · 25,300 +53,06,210 (12.8% of additions, +0.1% from the price) |
| `OI_UNWINDING_001` PE | NOTABLE_2 | Closed 99,46,105 (11.9% of the starting count) · 25,500 −34,53,190 (+0.9% from the price) · 25,400 −15,40,370 (+0.5% from the price) · 25,450 −10,31,095 (+0.7% from the price) |
| `OI_CE_CONCENTRATION_001` | USUAL | Top three 44.6% (of all additions) · All CE additions +4,13,73,475 · Usual share 42 to 51% (119 past days, 5 to 7 days before expiry) |
| `OI_TOP_ADDITIONS_001` PE | NAMED_3 | 24,900 +21,57,350 (22.9% of additions, −1.4% from the price) · 24,850 +19,87,700 (21.1% of additions, −1.6% from the price) · 24,800 +17,03,195 (18.1% of additions, −1.8% from the price) |
| `OI_NET_CHANGE_001` PE | LITTLE_CHANGED | Open at the start 8,34,72,755 · Added +94,10,165 · Closed −99,46,105 · Net change −5,35,940 (−0.6%) |
| `OI_VIX_CONTEXT_001` | FELL_USUAL | Start 13.07 · End 12.49 (−0.58 points) · Lower on 28% (of 247 closes in the past year) |
| `OI_WINDOW_COMPARE_001` CE | REVERSED_FELL | Since the previous close +4,02,14,210 (+63.4%) · In the last 15 minutes −61,30,345 (−5.6%) |

`OI_SIDE_BALANCE_001` is silent, because only one side moved. The share of the top PE strikes is not given either, because more PE positions were closed than added.

**If the user picks "Last 15 min" instead,** the summary changes completely:

- NIFTY changed little in the last 15 minutes: 25,269.20 to 25,263.65, −0.02%.
- Open interest, the count of positions still open, fell on both sides, more in CE: 61.3 lakh shares against 25.6 lakh.
- CE positions of 75.6 lakh shares were closed (6.9% of the starting count), most at 25,300 and 25,500, above the price.
- PE positions of 43.9 lakh shares were closed (5.1% of the starting count), most at 25,300 and 25,350, above the price.
- CE open interest fell by 61.3 lakh shares (5.6%) across the strikes shown.
- PE open interest fell by 25.6 lakh shares (3.0%) across the strikes shown.

No size word is given, because usual sizes have been measured for whole days only.

**What stays open:** why PE positions at 25,400 and 25,500 were closed, and which side of the CE additions wanted the trade. The data cannot show either.

## Technical Screener

**The question on a list:** what does this filtered list hold? **On one stock:** what do the readings say, and where do they disagree?

| Page | Rules | Holds when | Stays open when |
|---|---|---|---|
| Every list | `SH_LIST_MIX_001`, `SH_LIST_SECTOR_001` | 20 or more rows | Fewer: counts only |
| Opportunities | `OPP_LISTS_001`, `OPP_STOCK_001` | The stored scan is current | Marked delayed; waiting items are always listed |
| RSI | `TA_RSI_STATE_001`, `TA_RSI_TF_AGREEMENT_001`, `TA_DIVERGENCE_001`, `TA_CONFLUENCE_PARTS_001` | Finished candles; both pivots known | Timeframes split; hidden bearish divergence is never detected, so silence on it means nothing |
| MACD | `TA_MACD_CROSS_001`, `TA_MACD_HISTOGRAM_001` | Cross within the app's own window | Sideways: many crosses. Position against zero is always given |
| Bollinger | `TA_BB_WIDTH_001`, `TA_BB_POSITION_001`, `TA_BB_BREAKOUT_001`, `TA_VOLUME_RATIO_001` | 120 candles for the width | A squeeze has no direction. A first close outside is "developing" |
| Elliott Wave | `EW_COUNT_001`, `EW_ALTERNATE_001`, `EW_BASELINE_001` | A count passed the rules | The second count scores nearly the same and points the other way: both are given |
| TradingView | `TV_ROWS_001` | Rows sent by the browser | Fixed text only |

**Overbought and oversold** are named as the app's zones and never as "due for a fall". **Agreement** needs all but one of the timeframes read, and names those that differ. **Averages** (`TA_MA_POSITION_001`) and **level breaks** (`TA_RANGE_BREAK_001`) speak where the page shows them.

**Never said:** that an indicator confirms another when both come from the same closes, or a success rate the app has not measured.

## Chart workspace

**The question:** what happened in the range on screen, and what do the indicators on the chart show now?

| View | Rules | Holds when | Stays open when |
|---|---|---|---|
| Chart | `CH_RANGE_MOVE_001`, `TA_MA_POSITION_001`, `TA_VOLUME_RATIO_001`, `TA_RANGE_BREAK_001`, plus the rule of each indicator on the chart | The last candle is finished | Still forming: grade drops and it is said |
| Timeframes | `TA_MTF_AGREEMENT_001` | 30 candles per timeframe | Split |
| Sector and peers | `CH_SECTOR_RS_001` | Enough peers | Too few |
| Patterns | `CH_PATTERN_STATUS_001` | A finished pattern | Pending. No success rate exists |
| Technicals | `CH_DIAL_001` | All 26 readings made | Counts only |
| Seasonals | `CH_SEASONAL_001` | 5 or more years | Fewer. Never a forecast |
| Options, Volatility | `DV_EXPECTED_MOVE_001`, `CH_VOLATILITY_GAP_001` | √252 is used on both sides, since 24 Dec 2026 | Not built for the stock's Volatility screen |
| Strategy tester | `CH_STRATEGY_TEST_001` | 20 or more trades | Fewer |
| Plan a trade | `CH_PLAN_CHECK_001` | Fixed text only | |

Only indicators that are on the chart are explained. A stock with RSI hidden gets no RSI sentence. The other stock screens (Financials, Business, Quality, Forecast) use the fundamental rules below. News and Filings give counts (`FA_NEWS_COUNT_001`). Bonds, ETFs, Community, Object tree, Data window, Notifications and Help have nothing to interpret.

## Trendline Pressure and Stage Screener

| Asked in the brief | Rule | Note |
|---|---|---|
| Distance from the active line | `TL_DISTANCE_001` | Sign is easy to misread: positive means the line is above the price |
| Slope | `TL_SLOPE_001` | A figure without a judgement until its spread is measured |
| Confirmed touches | `TL_TOUCH_QUALITY_001` | A high above the line is a poke, not a touch |
| Volume near the line | `TL_VOLUME_001` | Dried up, rising or neither. Not "who is buying" |
| Time near the line | `TL_TIME_NEAR_001` | Counted against today's line |
| Breakout confirmation | `TL_BREAK_001` | Needs the app's close and volume tests on a finished candle |
| Invalidated lines | `TL_INVALIDATED_001` | With the stored reason |
| Next valid line | `TL_NEXT_LINE_001` | Active first, else a candidate, named as one |
| Timeframes | `TL_MTF_001` | Two different lines, so a difference is normal |
| Status and score | `TL_STATUS_001`, `TL_PRESSURE_PARTS_001` | The score is not a chance of a breakout |

**Stages:** `ST_STAGE_001`, `ST_CONDITIONS_001`, `ST_NEXT_001`, `ST_RS_001`. The stage has weak forecasting power in the app's own test, so it is described as a place in a cycle, not a promise.

**Stays open** when no line fits the chart ("no falling line fits this chart now") or the week is unfinished.

## Fundamental analysis

**The question:** how is the business performing, how strong is the balance sheet, and how is it valued against fair comparisons? In that order.

| Tab | Rules |
|---|---|
| Overview, Summary, Editorial Report | The strongest finding of each part below, plus `FA_CHANGE_LOG_001`, `FA_MOAT_001` |
| Financials, P&L | `FA_REVENUE_GROWTH_001`, `FA_PROFIT_VS_REVENUE_001`, `FA_MARGIN_DIRECTION_001`, `FA_RETURNS_001`, `FA_EARNINGS_MIX_001` |
| Quarterly | `FA_QUARTER_001`, `FA_QUARTER_FLAGS_001` |
| Company KPIs, Concall | `FA_COMPANY_KPI_001`, `FA_GUIDANCE_001` |
| Balance Sheet | `FA_LEVERAGE_001`, `FA_INTEREST_COVER_001`, `FA_WORKING_CAPITAL_001`, `FA_BALANCE_FLAGS_001` |
| Cash Flow | `FA_CASH_CONVERSION_001`, `FA_FCF_PATTERN_001`, `FA_CASH_PATTERNS_001` |
| ROE & Valuation (lenders) | `FA_LENDER_QUALITY_001` |
| Scores, Stock Quality | `FA_SCORE_PARTS_001`, `FA_PIOTROSKI_001`, `CS_QUALITY_CHANGE_001` |
| Sector | `FA_INDUSTRY_RULES_001`, `FA_PEER_POSITION_001` |
| Peers | `FA_VALUATION_PEERS_001`, `FA_PE_HISTORY_001` |
| Risks & Catalysts | `FA_RISKS_001`, `FA_OWNERSHIP_001` |
| News, Calendar | `FA_NEWS_COUNT_001`, `FA_RESULTS_HISTORY_001` |
| Deep Report | `FA_DEEP_VALUES_001` |
| AI Analysis | None. It is already model text |

**One summary for the company, not twenty.** The findings are made once per analysis. Each tab puts its own part first. This saves calls and stops two tabs from saying different things.

**Holds when** the years are named, both ends are positive for a growth rate, and the figure passed the report check (`SH_REPORT_GATE_001`).

**Stays open when** a loss sits at either end, there are fewer than four comparable companies for a median or ten for a position, the industry flag's input is missing ("not tested"), or two sources disagree.

**Earnings quality** is shown by three separate facts: cash conversion, share of other income, and one-off items (known only where a deep report exists). There is no single "quality" verdict.

**Never said:** cheap, undervalued, fair value, manipulation, why a margin moved, that no flag means no risk.

## Combined Score, Quick Screener, CANSLIM and the stock drawer

| Page | Rules | Stays open when |
|---|---|---|
| Combined Score, list | `SH_LIST_MIX_001`, `SH_LIST_SECTOR_001`, `SH_COVERAGE_001` | Fewer than 20 rows |
| Combined Score, one stock | `CS_CLASS_001`, `CS_GATES_001`, `CS_DRIVERS_001`, `CS_CONFIDENCE_001`, `CS_REWARD_RISK_001`, `CS_QUALITY_CHANGE_001`, `CS_CHANGE_001` | A part is missing; the method changed since yesterday |
| Quick Screener | `QS_RED_FLAGS_001`, `QS_NEUTRAL_FILL_001`, list rules | A part has no data |
| CANSLIM | `CN_LETTERS_001`, `CN_MARKET_001` | A letter is missing |
| Stock drawer | `GL_SECTIONS_001` | Only one section has a reading |
| Explore, Assumptions | `EX_UNIVERSE_001`, `AS_OVERRIDES_001` | No deep report built |

**Double counting.** Closeness to the 52-week high enters three of the five Combined Score parts. The summary says what the parts are, and never treats them as independent support.

## Portfolio

**The question depends on the page:** what do I hold, what drove the result, and is the record complete enough to say so? `PF_DATA_GAPS_001` always runs first.

| Page | Rules |
|---|---|
| Overview | `PF_TODAY_001`, `PF_CONTRIBUTION_001`, `PF_CONCENTRATION_001`, `PF_REALISED_UNREALISED_001` |
| Holdings, Heatmap, Holding Analytics | `PF_CONCENTRATION_001`, `PF_SECTOR_001`, `PF_BREADTH_001` |
| Review | `PF_REVIEW_COUNTS_001`, `PF_CORRELATION_001` |
| Allocation | `PF_SECTOR_001`, `PF_DRAWDOWN_001` |
| US & Crypto | `PF_GLOBAL_001` |
| Performance, Daily Log | `PF_REALISED_UNREALISED_001`, `PF_PAYOFF_001`, `PF_DRAWDOWN_001` |
| Benchmarks | `PF_BENCHMARK_001` |
| Journal, Intraday, Strategy Lab | `PF_PAYOFF_001` |
| Stock Analytics, Alpha Analysis, Behaviour | `PF_CONTRIBUTION_001`, `PF_BUCKET_001` |
| P&L Report | `PF_CHARGES_001` |
| Tax Center | `PF_TAX_001` |
| Tradebook, Reconciliation, Anomalies | `PF_DATA_GAPS_001` |
| Projections | `PF_PROJECTION_001` |
| Positions | `PF_POSITIONS_001` |

**Four things that must stay apart**

| Figure | What it is |
|---|---|
| Money put in and taken out | Cash flows. Not a gain or a loss |
| Booked profit | Sales less their cost, before charges unless stated |
| Open profit | Value today less cost of what is held. Changes every day |
| XIRR | A yearly rate that uses the dates of all cash flows. Never added to a profit |

**Stays open** with gaps in the record, under 20 closed trades for a win rate, or dates that differ between the portfolio and the index.

**Privacy:** fixed sentences only, no Groq calls (decided 24 December 2026). See [LLM_INPUT_OUTPUT_CONTRACT.md](LLM_INPUT_OUTPUT_CONTRACT.md), section 8.

## Markets

| Page | Rules | Stays open when |
|---|---|---|
| Daily | `MK_BREADTH_001`, `MK_SIZE_GAP_001`, `MK_AVERAGES_001`, `MK_HIGHS_LOWS_001`, `MK_SECTORS_001`, `MK_PARTICIPATION_001`, `MK_SHORTLIST_001` | Session open: no delivery, part-day volume |
| Structure | `MS_CONDITION_001`, `MS_ROTATION_001`, `MS_BREADTH_INDEX_001` | An index has under 10 members |
| Macro | `MC_RATES_001`, `MC_FLOWS_001`, `MC_FRESHNESS_001` | A series is stale: its line is left out |
| Results calendar | `RC_RESULTS_001` | No estimate to compare with |
| AI Assistant, Accounts | None | |

**Usual breadth, measured over 806 sessions:** between 34% and 60% of all shares rise on the middle half of days, so 47% is an ordinary day.

**Never said:** why the market moved, or what a rate change means for shares.

## The other F&O pages

| Page | Rules | Stays open when |
|---|---|---|
| Overview, Stock data | `DV_EXPECTED_MOVE_001`, `DV_IV_STANDING_001`, `OI_LARGEST_TOTAL_001`, `OI_FUTURES_ACTION_001`, `CA_EVENTS_001` | Market shut: closing prices |
| Volatility, IV chart | `DV_IV_STANDING_001`, `DV_IV_GAP_001`, `DV_TERM_SKEW_001`, `DV_STRADDLE_RECORD_001` | Under 60 like-for-like closes or 20 past expiries |
| Live charts | `DV_LIVE_CHARTS_001` with the rule of each visible chart | Hidden charts are not read |
| Straddles | `DV_STRADDLE_PRICE_001` | |
| Chain | `DV_CHAIN_QUALITY_001`, `OI_STRIKE_PATTERN_001` | Old last trade |
| Screener, Watchlist | `DV_LIST_COUNTS_001` | Names without a value |
| Technical signals | `DV_SIGNAL_RECORD_001` | Few past cases |
| Strategy, Wizard, Expiry trades | `DV_STRATEGY_001`, `DV_EXPECTED_MOVE_001` | A leg has no price |
| Big moves | `DV_BIGMOVE_001` | |
| Backtest | `DV_BACKTEST_001` | Too few trades, or the result could be luck |
| FII / DII | `FL_VIEW_001`, `FL_OPPOSITE_001`, `FL_CASH_001` | No earlier day |
| Calendar | `CA_EVENTS_001` | "Nothing listed" |
| Market analysis | `MD_BRIEF_001` | Already fixed sentences |
| Positions, Drafts | `DK_POSITIONS_001` | Fixed text only |
| Orders | `DK_ORDERS_001` | Fixed text only |
| Learn, Broker settings | None | |

**On volatility words.** The pages say "Cheap" and "Expensive". The summary says "low" and "high for itself", because high volatility before results is not a mispricing.
