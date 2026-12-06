# Market Structure & Breadth: audit and plan

Written before any code changed, as the brief asks. Every figure here was measured on the app's own database on 2 Nov 2026, with prices to 30 Oct 2026.

## 1. Main findings

1. **India can be built from data already stored.** All 17 indices in the brief have prices for the full three years. Nothing needs buying.
2. **No index-level relative strength or breadth exists yet.** There is stock-level relative strength in two places, and those stay as they are. This is a new calculation, not a duplicate.
3. **US has no data at all.** It is a separate piece of work.
4. **The price store has two faults to fix first.** 630 stocks have no 30 Oct bar, and 7 dates in the stock table are not NSE trading days. Breadth would be wrong without these fixes.
5. **The reference site's method can be largely recovered from its own numbers, but the site also contradicts itself in places.** This plan copies its idea and not its faults (section 4).

## 2. Audit

| Area | What exists | What is missing | Plan |
|---|---|---|---|
| Markets navigation | A flat top bar, with a Market & Macro page. There is no Markets menu | Menu and page | Add a Markets dropdown holding Market & Macro and Market Structure. A twelfth top-level item would wrap the bar |
| Index prices | `index_bars_daily`: 173 NSE indices, 762 days from 26 Sep 2023, refreshed nightly by `app.prices.runner` | Nothing for India | Reuse |
| Stock prices | `price_bars_daily`: 2,613 stocks, adjusted closes | The two faults in section 5 | Fix, then reuse |
| Constituents | `index_constituents`: 33 indices | Nifty CPSE and Nifty 200. No history before 5 Oct 2026 | Add the two lists. Membership history starts accumulating now |
| Sector mapping | `benchmarks.py` maps every stock to an index: 1,521 official, 759 closest, 344 with no index | Nothing | Reuse. The 344 show "no sector index", never a stand-in |
| Stock relative strength | `app/technical/stages/indicators.py` (Mansfield, weekly), `app/fundamental/framework/relative_strength.py` (returns against the index) | Index against benchmark, RS-Ratio, RS-Momentum, RRG | New module. The stock calculations stay untouched |
| Breadth | `/api/nse/breadth` asks an external MCP server for one day's advances and declines. That server currently fails to connect | Moving-average breadth, highs and lows, history, per-universe | Calculate from stored prices, so there is no outside dependency |
| Price structure | Moving averages and swing points in the stage and trendline engines | A state for an index | Reuse those functions on index bars |
| Page parts | `SettingsPanel`, `GuideBook`, hand-drawn SVG charts, `brief.py` pattern for sharing a reading between pages | RRG chart | Reuse; the RRG is new SVG |
| Scheduling | `daily.sh`, `weekly.sh` under launchd | One new step in each | Add |

### The 17 indices in the brief

All have 762 days. "Nifty Healthcare" is stored as "Nifty Healthcare Index", and the reference's "Nifty Consumption" is "Nifty India Consumption". Index membership exists for all except Nifty CPSE, and Nifty 200 is also missing if it is shown as in the reference.

Many newer indices are too short to use yet, such as Nifty Capital Goods, Hospitals and Power at 94 days. The list will be configurable, and an index needs enough history before it can appear.

## 3. Validation against published figures

### Breadth

Calculated on 1 Oct 2026 from stored prices, on the NSE calendar, against the figures in the mentor's report.

| Measure | Reference | All stocks here | Nifty 500 here |
|---|---:|---:|---:|
| Advance/decline ratio | 0.29 | **0.29** | 0.29 |
| Above 200-day average | 41.1% | 43.8% | 40.4% |
| New 52-week highs | 32 | 41 | 4 |
| New 52-week lows | 181 | 173 | 58 |

The advance/decline match is exact. The others differ mainly because the two sites count different stocks (2,883 listed there, 2,613 here) and may treat a new high differently. The same comparison for late August gives 54.6% here against "about 50%" there.

### Relative strength

Tested about 1,300 formula combinations against the 16 non-benchmark rows in the screenshots.

| Formula closest to the reference | Error (root mean square) |
|---|---:|
| RS-Ratio = 100 × RS line ÷ its 20-day simple average | 0.59 points |
| RS-Momentum = 100 × RS-Ratio ÷ its 10-day simple average | 0.32 points |

This is close but not proven. The reference's 1M and 3M figures also differ a little from stored prices (Nifty 50 1.32/-5.24 there, 1.48/-5.20 here), which suggests it uses a later close than our last bar of 30 Oct. The test should be repeated once the same close is stored.

## 4. Where the plan differs from the reference

| Reference shows | Why not to copy it | This plan |
|---|---|---|
| 1M/3M columns are absolute returns: the Nifty 50 row reads 1.32/-5.24 against itself | The brief asks for relative performance | Show relative, with absolute beside it |
| Nifty 50 marked Leading at exactly 100.00/100.00 | An index compared with itself cannot lead | Show it as the benchmark, with no quadrant |
| Nifty Fin Service is listed under Emerging at 96.43/99.69 | Both are below 100, which is Lagging by the brief's rule | Quadrants follow the rule exactly |
| Nifty Metal is an "Emerging leader" in a Downtrend | Relative strength and price state are being mixed | Opportunity requires a compatible price state |
| Rank does not follow RS-Ratio: Nifty Bank at 97.91 ranks above Nifty 50 at 100.00 | The rank rule cannot be recovered | Rank by RS-Ratio, documented on the page |

## 5. Data faults to fix first

**630 stocks have no 30 Oct bar.** Normal days have about 2,580 stocks; 30 Oct has 1,946. All 630 are outside the Nifty 500, and they include actively traded names, so this is not just stocks that did not trade. The cause is not yet known. Sunday's run added nothing for them. Any scan using those stocks reads a close one day old, including the MACD and RSI divergence scans of 1 Nov.

**7 stock dates are not NSE trading days:** 1 Feb 2025, 15 Jan, 1 May, 28 May, 26 Jun, 14 Sep and 2 Oct 2026. Some look like holidays carrying stale rows. 1 Feb 2025 needs checking, since NSE had a special session that day and the index file may simply be missing it. Moving averages must run on the NSE calendar, or these dates break them: before this fix only 951 stocks qualified for a 200-day average on 1 Oct, and 2,244 after it.

Whether existing daily screens are affected by these dates has not been measured. It will be checked during Phase 0.

## 6. Limits that cannot be fixed

- **Membership history starts 5 Oct 2026.** Past breadth for Nifty 50, Nifty 500 and sector groups uses today's members, which flatters the past. All-stocks breadth does not use membership. Each chart will say which it is.
- **Delisted stocks are missing** from price history, so past breadth leans slightly high.
- **About 2.2 years of breadth history.** The 200-day average needs 200 days first, so it starts on 23 Jul 2024 and gives 563 days. RS history is about 2.9 years. Any historical result covers one market period.
- **NSE publishes price indices,** so dividends are left out on both sides of the ratio.
- **344 stocks have no sector index,** so they get no sector reading.

## 7. Method

All windows are editable. Starting values are not tuned to returns.

**Relative strength.** Benchmark is Nifty 50, with Nifty 500 selectable. Dates are the trading days both series share. Monthly uses windows of 10 and 5, because three years is only 38 months.

- RS line = index close ÷ benchmark close
- RS-Ratio = 100 × RS line ÷ SMA(RS line, 20)
- RS-Momentum = 100 × RS-Ratio ÷ SMA(RS-Ratio, 10)
- Weekly and monthly use the same sum on weekly and monthly bars
- Relative performance over 1, 3, 6 and 12 months = (1 + index return) ÷ (1 + benchmark return) − 1

A percentage-based ratio is comparable across indices, but a volatile index such as Nifty IT will swing further. A 20-day window also flips quadrant often. Both are visible in the reference. The backtest will report how often flips reverse.

**Quadrants.** As in the brief, with Nifty 50 as the benchmark row.

**Price state,** first match wins:

| State | Rule |
|---|---|
| Breakout | Close above the prior 55-day high within the last 5 days |
| Breakdown | Close below the prior 55-day low within the last 5 days |
| Uptrend | Close above 50-day, above 200-day, 50-day rising, higher swing lows |
| Downtrend | Close below 50-day, below 200-day, 50-day falling, lower swing highs |
| Pullback | 200-day rising, close above it, close below the 50-day |
| Consolidation | Anything else |

**Opportunity,** first match wins, each shown with its reason:

| Label | Rule |
|---|---|
| Emerging Leader | Improving, RS-Ratio rising for 5 days, and Breakout or Uptrend |
| Leading | Leading quadrant, and not Breakdown or Downtrend |
| Weakening Leader | Weakening quadrant |
| Improving | Improving quadrant |
| Avoid / Underperforming | Lagging, and Downtrend or Breakdown |
| Lagging | Lagging quadrant, RS-Ratio below 98 |
| Consolidating | Anything else |

**Weakening types.** Newly: entered Weakening within 10 days. Persistently: in it for more than 10 days. Recovering: returned to Leading from Weakening within 10 days.

**Market condition,** first match wins, read on the Nifty 500:

| Condition | Rule |
|---|---|
| Strong Bullish | Above rising 50 and 200-day averages, at least 60% of stocks above both, and more new highs than lows over 10 days |
| Bearish | Below a falling 200-day average, and under 40% of stocks above it |
| Weakening | Above the 200-day, but under 40% of stocks above their 50-day, or more new lows than highs over 10 days |
| Bullish | Above the 200-day, and at least 50% of stocks above it |
| Consolidation | Anything else |

**Breadth rules.** Dates follow the NSE calendar. A stock counts in advances and declines only on a day it has a bar. Moving averages allow gaps of up to 5 days. Universes: all stocks, Nifty 50, Nifty 500, Midcap 150, Smallcap 250.

## 8. Design

- `backend/app/markets/structure/`: `rs.py`, `structure.py` (price state, opportunity, market condition), `breadth.py`, `runner.py`, `view.py`, `brief.py`, `history.py`, `settings.py`
- Migration 0059: `market_universe` (the configurable index list), `market_index_daily` (index, benchmark, timeframe, date, RS values, relative returns, quadrant, price state, opportunity, rank, reasons), `market_breadth_daily` (universe, date, counts), `market_regime_daily`, `market_settings`
- `backend/app/routes/markets/market.py`: overview, rotation, ranking, breadth, index detail, settings, export
- Frontend: `MarketStructurePage`, `RotationChart` (SVG), `BreadthPanel`, `IndexDetail`, and a guide using `GuideBook`
- `daily.sh`: `app.markets.structure.runner` after the stock screens. History is worked out on request from the stored readings, so it needs no weekly job
- A full rebuild of 30 indices takes about 15 seconds

The reading stays independent. Other pages show it and can filter on it, and it feeds no score, gate or decision, in line with the standing rule for separate screens.

## 9. What was found while fixing the data

**Why 630 stocks were missing.** launchd starts jobs with a limit of 256 open files. Yahoo's threaded download needs far more, and past the limit it fails with unrelated-looking errors: `unable to open database file`, `could not resolve host`, `error adding trust anchors`. The price job then treated a failed batch as a stock with no data. Reproduced: at 256, 59 of 420 stocks came back; at 8,192, 415 of 420. Fixed by raising the limit in `_common.sh`, reading empty results a second time, and reporting what stays empty. A run also warns when the latest day has under 90% of the day before. Prices are no longer stored during market hours.

**The 7 dates.** Six were NSE holidays: all 9,095 rows had no volume and a flat, unchanged price, so they were removed, with a copy kept in `backend/cache/removed_holiday_price_bars_2026-11-02.csv`. The other, 1 Feb 2025, was a real Budget-day session missing from the index table, because the loader skipped weekends. It now tries them, which found 6 special sessions in all. Five of those have no stock bars from Yahoo, so breadth skips them.

**Nifty CPSE and Nifty 200** membership added.

## 10. Validation of the built result

Against the 16 non-benchmark rows in the reference screenshots, on the 30 Oct close:

- 15 of 16 fall in the same quadrant.
- 5 of 16 have both RS values within 0.1 points. Nifty 100, Nifty 200 and Nifty Energy match on RS-Ratio to two decimals.
- Only 2 of 16 (Nifty 100, Nifty 200) match on the 1M and 3M returns. So most gaps come from different underlying prices, not the formula: that site's index series differ from NSE's own file on most rows. The largest gap is Nifty Fin Service, 98.18 here against 96.43.

History, on 23 sectors and themes from Nov 2023:

- Daily quadrant spells last a median of 2 to 3 days, and 68 to 88% end within 5 days.
- Moving into Leading has not beaten an ordinary day: 53% ahead of the benchmark a month later, against 53%. Only 14% were still Leading 10 bars later.
- Market condition has run backwards in this period: Bearish days were followed by a 7.2% average rise over 3 months, Bullish days by a 5.4% fall. That is one recovery and one fall, so it proves little either way.

Thresholds were not changed in response to any of this.

## 11. Sequence

| Phase | Contents |
|---|---|
| **0. Data (done)** | Find and fix the 30 Oct gap, resolve the 7 dates, add Nifty CPSE and Nifty 200 members, then repeat the RS comparison on the same close |
| **1. Engine and page (done)** | Tables and backfill, RS, breadth, price state, opportunity, market condition. Page with overview, RRG with trails, ranking, Weakening Leaders, breadth history, sector rotation, Decision Guide and method panel |
| **2. Drill-down and links (done)** | Index page with charts, breadth and constituents. Sector reading and filters on the Stage, Trendline, Fundamental and Combined pages, plus the four example research filters and an AI Assistant tool |
| **3. History (done)** | Rankings, transitions, breadth expansion, regime changes, and how often each transition held, with no look-ahead. Shown on the page as found, with its limits |
| **4. US (separate)** | S&P 500, sector ETFs and about 500 stocks' history for breadth, a US calendar, and USD handling |

Checks in each phase: a test that a past date reads the same with later bars removed, RS and breadth recomputed separately from raw prices, and the reference comparison repeated.
