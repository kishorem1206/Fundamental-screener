# What the data can and cannot support

Every reading is in one of the brief's five groups. Counts and dates are from the live database on 24 December 2026 (read only).

| Group | Meaning | Rules |
|---|---|---|
| 1 | Already supported by existing calculations | 119 |
| 2 | Can be calculated from stored data | 13 |
| 3 | Needs new deterministic logic | 35 |
| 4 | Needs data the app does not collect | none: 14 readings listed below |
| 5 | Cannot be known from the data | none: 13 readings listed below |

The group of each rule is in the index of [DETERMINISTIC_RULE_CATALOGUE.md](DETERMINISTIC_RULE_CATALOGUE.md).

## What is stored

| Data | Coverage | To |
|---|---|---|
| Daily prices | 2,624 active stocks | 24 Dec |
| Quick scores | 2,624 | 21 Dec |
| Framework scores | all scored stocks; prices refreshed later | 21 Dec |
| Research classes, with history since 31 Oct | 2,624 | 24 Dec |
| Stages | 2,618 | 24 Dec |
| Trendlines, daily and weekly | 4,532 | 24 Dec |
| Bollinger scans | all stocks daily and longer; 1,445 within the day | 24 Dec |
| RSI and MACD scans within the day | 1,462 | 24 Dec |
| Full analyses | 129, of 51 stocks | varies |
| Call transcripts | 71 | varies |
| Analyst estimates | 110 companies | varies |
| Market breadth | 806 sessions, 36 groups of stocks | 24 Dec |
| Macro series | 29 | 21 Dec, varies |
| Option chains at the close | since May 2025 for the measured table | 23 Dec |
| Option prices by the minute | NIFTY and BANKNIFTY | from 24 Dec, 12:54 |
| Participant positions | about 367 days | each evening |

**The nightly job is paused until 23 January 2027.** Prices still refresh while the app runs. Framework scores, macro series and results dates age. `SH_FRESHNESS_001` says so in each summary.

## Group 2: calculated from stored data

| Reading | Rule | Stored source |
|---|---|---|
| How concentrated total OI is | `OI_TOTAL_CONCENTRATION_001` | Daily option chains |
| PCR against its past | `OI_PCR_LEVEL_001` | Daily option chains |
| Price against its averages | `TA_MA_POSITION_001` | Daily closes |
| Slope of a line; weekly against daily line | `TL_SLOPE_001`, `TL_MTF_001` | Trendline store |
| Change in who holds the shares | `FA_OWNERSHIP_001` | Quarterly holdings |
| Change of class | `CS_CHANGE_001` | Class history since 31 Oct 2026 |
| Contents of the industry table | `EX_UNIVERSE_001` | Stock table |
| Weights and contribution | `PF_CONCENTRATION_001`, `PF_CONTRIBUTION_001` | Broker holdings |
| Rates; foreign flows and the rupee | `MC_RATES_001`, `MC_FLOWS_001` | Macro series |
| Quality of the quotes | `DV_CHAIN_QUALITY_001` | Option chain |

## Group 3: where the new logic is

| Area | Rules | Why new |
|---|---|---|
| Open interest | most `OI_` rules | The page shows charts and totals. Nothing classifies them |
| Lists | `SH_LIST_MIX_001`, `SH_LIST_SECTOR_001`, `DV_LIST_COUNTS_001` | Filters live in the browser |
| Frame | `SH_FRESHNESS_001`, `SH_COVERAGE_001`, `SH_CONFLICT_001`, `SH_PRICE_WINDOW_001` | No shared layer |
| Guard | `QS_NEUTRAL_FILL_001` | Neutral 50 can mean "no data" |
| Single pages | time near a line, participants on opposite sides, near against far volatility, results by group, projection | Never put in words |

## Group 4: more data needed

| Reading wanted | Missing data | Source | Suggestion |
|---|---|---|---|
| Usual size of an OI change within a day | 60 sessions of saved minutes | The app's own recorder | Wait: about the end of March 2027 |
| OI within the day for other symbols | Minute snapshots of their chains | NSE or Kite | Only if you want it: each symbol adds storage |
| Whether an OI change came from buyers or sellers | Trades marked by side | NSE tick data, paid | Do not buy for this feature |
| Position in the industry (thirds) | Approved business models | Your approval on the Assumptions page | Approve the largest industries first |
| Gross margin direction | Cost of goods sold | Annual report notes | Skip |
| Liquidity pressure | Current assets and current debt, split | Annual report balance sheet | Later: the flag exists and waits for it |
| Related parties and contingent liabilities | Annual report notes | Annual reports | Later |
| Debt due by year | Maturity table | Annual report notes | Later |
| One-off items for every company | Exceptional items | NSE results filings | Later; known today only with a deep report |
| Whether guidance was met | Guidance paired with later results | The app's own guidance records | New work, not planned here |
| Estimates for more companies | Consensus beyond 110 | Paid providers | Skip |
| Dividends in the benchmark comparison | Total return index history | NSE Indices | Small job, before A6 if wanted |
| Success rate of chart patterns | A stored test | The app's own candles | New work, not planned here |
| Charges as billed | Contract notes | Broker | Only by your upload |

## Group 5: cannot be known

The summary never says these, however the data looks.

| Wish | Why not |
|---|---|
| Who opened or closed an option position | Every contract has a buyer and a seller. OI counts contracts |
| That a strike is support or resistance | Our own closes show no edge. The strikes are "often watched" |
| Where price goes next | No reading in the app has shown reliable forecasting power |
| Why a price moved | Timing is not cause |
| Which way a squeeze breaks | Width has no direction |
| Who is accumulating | Delivery and volume have no names |
| Why a promoter or insider sold | Filings give the act, not the reason |
| Manipulated accounts | Patterns are reasons to look, not proof |
| Fair value | Method outputs depend on assumptions |
| Skill in portfolio results | Too few independent trades |
| What participants intend | Positions may be hedges |
| Whether a trade suits you | It depends on facts the app does not hold |
| Whether low reported risk is low risk | "Not flagged" covers only what was tested |

## Readings held back until something is settled

| Reading | Waits for |
|---|---|
| `CH_VOLATILITY_GAP_001` | Nothing since 24 Dec 2026: the screen now uses √252. The rule is not built, as that screen has no Explain button |
| Size words within the day for OI | 60 recorded sessions |
| Position in thirds in `FA_PEER_POSITION_001` | Approved business models |
| `MS_CONDITION_001` with its reason | One new field: the rule that decided |
| Slope words in `TL_SLOPE_001` | Measured spread of slopes |
| BANKNIFTY sizes 5 to 7 days before expiry | 60 readings (52 today) |
