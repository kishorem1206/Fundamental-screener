# Setups: method, data and test results

Named swing-trading setups on their own page, "Setups", in the left menu of the Trading side, with a sub-page for each: Qullamaggie breakout, Minervini VCP, Livermore pivot, Zanger momentum, Kell price cycle, Harris pullback and Blueprint swing. (Until 25 Dec 2026 a tab of the Technical Screener; the old address still works.) Asked for by the user on 24 Dec 2026. Rules only, no model. It reads no other score and feeds none.

Code: `backend/app/technical/setups/` (`common.py`, `settings.py`, one file a method, `around.py`, `rs.py`, `scan.py`, `history.py`, `history_methods.py`), `backend/app/routes/technical/setups.py`, `backend/app/prices/breaks.py`. Tests: `backend/tests/technical/test_setups_*.py` (one a method, and the scan), `test_price_breaks.py`.

| Phase | What | State |
|---|---|---|
| 1 | Rules, tests, historical check | built 24 Dec 2026, approved |
| 2 | Daily scan, one table shared by all setups (migration 0091), API; unexplained price breaks left out across the app | built 24 Dec 2026, approved, committed |
| 3 | The page: Today, Full table, How it works | built 24 Dec 2026, approved, committed (80dcf37) |
| 4 | Explain button, Opportunities lists, stock view | built 24 Dec 2026, approved, committed (80dcf37) |
| 5 | Minervini VCP in all of the above; Setups and Opportunities each a page of their own; every stock considered; why a breakout failed | built 25 Dec 2026, approved, committed |
| 6 | Livermore pivot: 6.1 rules and tests, 6.2 past results, 6.3 page, stock view and guide, 6.4 Explain, Opportunities and "Across the app", 6.5 checked against charts and the reference page | built 25 Dec 2026, committed |
| 7 | Zanger momentum, the same five steps, with quarterly profit and sales growth | built 25 Dec 2026, committed |
| 8 | Kell price cycle, the same five steps, with the phase of the cycle for every stock | built 25 Dec 2026, committed |
| 9 | Harris pullback, the same five steps; a method can now name a price below the level that its breakout has to hold | built 25 Dec 2026, committed |
| 10 | Blueprint swing, the same five steps; after a failed breakout a new candle counts again, here and for Harris | built 25 Dec 2026, committed |

Phases 6 to 10 were asked for by the user on 25 Dec 2026, to be built one after another without stopping. Every choice made on the way is listed under "Assumptions to confirm".

## Every stock is considered (user, 25 Dec 2026)
"Take each and every stock into consideration." No method leaves a stock out for its price, daily range or traded value: those limits are 0 and can be raised on the page. Before, 589 and 842 stocks passed them. A stock that cannot be read is still counted, with its reason, so the page's figures add up to every active NSE stock. On 24 Dec 2026: 2,523 of 2,624 read, 45 listed too recently (under 81 sessions), 48 not traded in the last five sessions, 8 without prices.

- A stock that skipped the last day or two is read at its own last close, up to five sessions back, and shows that date.
- A recent listing is judged on the averages it has. It has no RS Rating in its first year, and that check is not counted.
- Cards show the traded value, because the list can now hold stocks that trade a few lakh rupees a day.

## Why a breakout failed (user, 25 Dec 2026)
FAILED means the close is back at or under the level (for Harris and Blueprint: under the low of the candle) within the sessions a breakout is listed, whatever the other checks say. The stock's page opens with "Why it failed", and Explain has a section of that name (`SU_FAIL_001` to `003`): the day it fell back, volume on the breakout day against what the method asks, how far above the level it closed against an average day's range, the Nifty 50 that day, whether the reference stop was reached, and how many past breakouts did the same (about half within five sessions). A close above the level by less than half an average daily range counts as a small margin (ours). It says what prices show. The app does not know who sold or why.

Two checks were added for every method: enough volume on the breakout day, and still above the level. They are not counted before a breakout.

## Where else it shows (phase 4)
- **Explain** on the list and on an opened stock: rules `SU_*` in `backend/app/insights/registry_setups.py` and `rules/setups.py`, with what only one of the later methods says in `rules/setups_own.py`, gathered by `backend/app/technical/explain_setups.py`. Fixed sentences, no model. The browser sends only its choices; every figure is worked out again by the server.
- **Opportunities** (its own page in the left menu since 25 Dec 2026, `frontend/src/pages/opportunities/`), group "Named setups": Ready and Breaking out, from the stored scan with the standard limits (`backend/app/technical/opportunities/screens_setups.py`). That page keeps its own least traded value for every list, Rs 1 crore a day, which can be changed under Rules. They do not count toward the Top list or the reward:risk list, because this scan feeds no score.
- **Stock view** ("Across the app"): a Setups tile (`_setups` in `backend/app/glance.py`), and the whole panel under an opened setup.
- Tests: `backend/tests/insights/test_setups.py`, `backend/tests/technical/test_opportunity_setups.py`.

## Sources
- The user's saved reference pages (Mindful Finance, 24 Dec 2026).
- financialwisdomtv.com, "Qullamaggie breakout setup: case study". Only its rules are used. Its results come from the year's 100 best stocks, chosen afterwards.
- Every number's source is noted beside it in `settings.py`. User's choice on 24 Dec 2026: a 30% rise. The 3% daily range and Rs 5 crore a day chosen with it were dropped on 25 Dec 2026.

## Qullamaggie: rules
The base is read up to the evening before the day judged, so a level is known before the day that may break it.

1. **Every stock** with 81 sessions of prices.
2. **Strong rise:** 30% or more from the lowest low of the three months before the rest.
3. **Trend:** above the 10- and 20-day exponential and 50-day simple averages, and above a rising 200-day one. A recent listing is judged on the shorter averages.
4. **Rest:** two weeks to two months (10 to 45 sessions), keeping at least half of the rise. A shorter one of 5 to 9 sessions counts only when very tight, meaning all three signs in rule 5 (user, 24 Dec 2026; the minimum was 5 sessions for every rest before). It starts when the price first comes within one average daily range of its top, so a small new high does not restart it.
5. **Tightness, two of three:** higher lows; later daily ranges at most 85% of the earlier ones; later volume at most 80% of the 50-day average when the rest began.
6. **Level:** the highest high of the rest. Within 4% below it is READY. The first close above it is BREAKOUT, listed for 5 sessions. More than 5% above is EXTENDED. Back under is FAILED.

**Score (0 to 100), which orders the list:** 70 points for the share of checks passed, 30 for the length of the rest. Length earns nothing at 5 sessions and all 30 at 44 (a 45-session window with the top itself), rising evenly. The user asked for a longer wait to score more; the 70 to 30 split is ours. It is not a forecast: see below.

The stop shown is a reference: the breakout day's low, or before a breakout the last three sessions' low. A stop wider than 1.5 average daily ranges fails its check, which is shown but does not change the status.

## Qullamaggie: checked against the reference page (24 Dec 2026)
For 5 of its 6 cards the distance to the level agrees to about 0.1 point. For the sixth we use an older, lower level and read it as already broken the day before. We list one of the five as still rising, because its rest was only 3 sessions long.

## Qullamaggie: how past breakouts went
`python -m app.technical.setups.history qullamaggie` (about 20 seconds, read-only). June 2020 to 24 Dec 2026, every stock. Bought at the breakout day's close, stopped at that day's low, sold at the first close under the 20-day average (10-day when the daily range is 10% or more), 0.5% taken off for costs.

| 5,949 breakouts | |
|---|---|
| Made money | 29% |
| Middle result | -3.0% |
| Average result | +3.9% |
| Average without the best 5% | -0.6% |
| Average win / average loss | +24.8% / -4.7% |
| Closed back under the level within 5 sessions | 50% |
| 20 sessions later, against all other stocks | average +2.1 points, middle -1.1 |

| Traded a day | Breakouts | Made money | Average |
|---|---|---|---|
| under Rs 1 crore | 1,484 | 36% | +11.9% |
| Rs 1 to 5 crore | 1,208 | 29% | +1.7% |
| Rs 5 crore or more | 3,257 | 26% | +1.1% |

By year, average result: 2020 +7.6, 2021 +7.5, 2022 +4.3, 2023 +4.2, 2024 +0.9, 2025 -0.4, 2026 +1.4.

What it says:
- **The higher average comes from thinly traded stocks, and much of it could not have been had:** a real order there would have moved the price. At Rs 5 crore a day or more the average is +1.1%, close to the +1.3% found with the old limits.
- The method lives on a few big winners. Most breakouts lose a little.
- The tightness signs did not separate winners from losers (30% won with none of them, 29% with all three).
- **A longer rest did not clearly do better:** 5 to 9 very tight sessions averaged +4.7%, 10 to 20 averaged +3.1%, over 20 averaged +4.6%.
- **Nor did a higher score:** 80 or more averaged +4.3% (27% won), 70 to 80 +4.3%, under 70 +3.6% (30% won). The score orders the list the way the user wants to read it; it does not pick winners.

No rule was tuned to these figures, and none should be.

Limits: delisted stocks are missing, so results are somewhat flattering. A stop is assumed to fill at its price unless the day opens below it. Lower-circuit days are not modelled. Our index history begins in September 2023, so market direction is read from the stocks themselves.

## Minervini VCP: sources
- The user's saved reference pages (Mindful Finance, "Minervini VCP", 24 Dec 2026).
- finermarketpoints.com, "What is a VCP pattern". Its success rates are not backed by anything shown and are not used.
- tradingview.com, "Minervini VCP Pattern - Indian Context" by kingshukghosh71. Its trend rules only: the code is not public.

## Minervini VCP: rules
As above, the rest is read up to the evening before the day judged.

1. **Every stock** with 81 sessions of prices. A recent listing is judged on the averages it has.
2. **Uptrend:** price above the 50-day average, that above the 150-day, that above the 200-day; all three rising (over 5, 10 and 20 sessions); within 25% of the year's high and at least 30% above its low.
3. **Leader:** RS Rating 70 or more. It is the CANSLIM page's own figure (`rs.py` works it out for any past day); a test holds the two equal for every stock. Without a year of prices there is none, and the check is not counted.
4. **Strong rise:** 30% or more from the lowest low of the six months before the rest.
5. **Rest:** 10 to 65 sessions (two to thirteen weeks). The article says four weeks; the user asked for two on 25 Dec 2026, as in the first method.
6. **Pullbacks:** at least two, each smaller than the one before, each low higher than the last. The first is 35% or less, the last 10% or less.
7. **Level:** the high the last pullback began from. Within 5% below it is READY. The first close above it is BREAKOUT, listed for 5 sessions; more than 5% above is EXTENDED; back under is FAILED.
8. **Shown, not needed:** volume since the last pullback began at most 80% of the 50-day average when the rest began, the last low within 8% of the level, and volume on the breakout day at least 1.4 times the average.

**How a pullback is measured (ours, the sources give no rule).** A fall counts from 1.25 average daily ranges, and at least 3%. It is over once the price has won back half of it, so a small bounce on the way down does not split one fall in two. This was settled on 25 Dec 2026 by looking at charts and at how many stocks a day pass, never at results.

**Score:** as in the first method (user, 25 Dec 2026: "the longer the rest, the best it gets"): 70 points for the checks passed, 30 for the length of the rest, all of them at 64 sessions.

**The stop shown** is the last pullback's low, or 8% down if that is nearer.

**Unlike the reference page,** whose five cards had all made a new high on 23 or 24 Dec: its "pivot" is the latest high of a stock still rising. Here the stock must have rested for two weeks. So those stocks read as Building or Rising here. The RS Ratings agree within one point.

## Minervini VCP: how past breakouts went
June 2020 to 24 Dec 2026. Bought at the breakout day's close, stopped at the last pullback's low (8% down at most), sold at the first close under the 50-day average (our rule; the sources name none), 0.5% taken off for costs.

| 1,605 breakouts | |
|---|---|
| Made money | 32% |
| Middle result | -5.6% |
| Average result | +6.4% |
| Average without the best 5% | 0.0% |
| Average win / average loss | +34.9% / -6.9% |
| Closed back under the level within 5 sessions | 52% |
| 20 sessions later, against all other stocks | average +1.3 points, middle -1.3 |

| Traded a day | Breakouts | Made money | Average |
|---|---|---|---|
| under Rs 1 crore | 314 | 40% | +15.7% |
| Rs 1 to 5 crore | 326 | 29% | +7.6% |
| Rs 5 crore or more | 965 | 30% | +3.0% |

By year, average result: 2020 +6.1, 2021 +15.6, 2022 -1.1, 2023 +13.2, 2024 +2.5, 2025 -1.2, 2026 +1.4.

What it says:
- A few big winners carry it, mostly from 2021 and 2023, and the thinly traded stocks lift the average here too.
- **The shrinking itself did not help.** Breakouts whose pullbacks did not shrink made money 33% of the time and averaged +6.6%, against 32% and +6.4%.
- **A longer rest did not clearly do better:** 10 to 19 sessions +6.3%, 20 to 30 +5.3%, 31 to 45 +11.5% (163 of them), over 45 +1.8% (58). **Nor a higher score:** 80 or more +3.7%, 70 to 80 +8.8%, under 70 +4.8%.
- An RS Rating of 90 or more averaged +8.1%, 80 to 89 +3.5%, 70 to 79 +3.0%; the share that made money hardly differs (32%, 29%, 31%).
- More volume on the day did not help the average (+5.0% against +8.2%).

No rule was tuned to these figures, and none should be. The limits named above for the first method apply here as well.

## Livermore pivot: sources
- The user's saved reference pages (Mindful Finance, "Livermore pivot", 25 Dec 2026). Its full table was not in the saved file; the cards and counts were.
- The user's file "Jesse Livermore breakout strategy" (PDF, read in full).

## Livermore pivot: rules
Code: `livermore.py`. The rest is read up to the evening before the day judged, as in every method.

1. **Every stock** with 81 sessions of prices.
2. **Longer rise:** above a 200-day average that is higher than 20 sessions ago.
3. **Stronger than the market:** ahead of the Nifty 500 over the last three months, or already over the last month (the reference's "or starting to").
4. **Rest:** 10 to 64 sessions, in one of five shapes: pullbacks that shrink, a cup with a handle, a flat box, a flag after a fast rise, a triangle. The sources name the shapes and give no measures.
5. **Quiet, narrow area:** the last 3 to 15 sessions within two average daily ranges, its top in the upper half of the rest, and either rising lows in the rest or volume in the area at most 80% of the 50-day average when the rest began.
6. **No warning candle** in the last five sessions, on 1.5 times the usual volume or more: a new 20-day high that closed in the bottom quarter of the day, a close under the previous day's low after a gap down, or a fall of an average daily range or more.
7. **Level (the pivotal point):** the top of the narrow area, not of the rest. Within 5% below it is READY, and the area's low must be within 10%.
8. **Shown, not needed:** half or more of the industry's stocks above their 50-day average, volume on the breakout day of 1.5 times the average, and the Nifty 500 against its 200-day average beside the list.

**Checked against the reference page (24 Dec 2026).** Where both list a stock the distance to the level agrees: NGLFINE 0.5 / 0.5, AKUMS 0.7 / 0.7, NAVINFLUOR 0.7 / 0.7, DIVISLAB 0.9 / 0.8, AEGISVOPAK 2.2 / 2.2, DATAPATTNS 1.8 / 1.8, AEQUS 5.6 / 5.3. Many of its names read as Rising here, because their rest is shorter than the user's two weeks, and a few read as no setup because they lag the Nifty 500 over both periods.

## Livermore pivot: how past breakouts went
June 2020 to 24 Dec 2026. Bought at the breakout day's close, stopped at the narrow area's low (10% down at most), sold at the first close under the 21-day average, 0.5% taken off for costs. Before September 2023 our index history does not exist, so the average daily change of all stocks stands in for the Nifty 500.

| 13,981 breakouts | |
|---|---|
| Made money | 34% |
| Middle result | -3.1% |
| Average result | +2.8% |
| Average without the best 5% | -0.8% |
| Average win / average loss | +18.5% / -5.4% |
| Closed back under the level within 5 sessions | 53% |
| 20 sessions later, against all other stocks | average +1.1 points, middle -1.2 |

| Traded a day | Breakouts | Made money | Average |
|---|---|---|---|
| under Rs 1 crore | 2,796 | 38% | +7.3% |
| Rs 1 to 5 crore | 2,886 | 36% | +3.1% |
| Rs 5 crore or more | 8,299 | 32% | +1.1% |

By year, average result: 2020 +6.2, 2021 +7.7, 2022 +2.5, 2023 +4.7, 2024 0.0, 2025 -0.4, 2026 +0.9.

What it says:
- **The warning candle and the quiet signs did not help.** Breakouts after a warning candle averaged +2.5% against +2.3% without one (both counted loosely). With none of the quiet signs the average was +3.3%, with both +3.0%.
- An RS Rating of 90 or more did better (+4.7%, 38% won) than under 70 (+1.8%, 33% won). The method itself does not ask for a rating.
- A stock whose industry was rising too averaged +3.1%, the others +2.2%.
- **A longer rest and a higher score did not do better:** 10 to 19 sessions +3.2%, over 45 +2.5%; score 80 or more +2.5%, under 70 +3.0%.

No rule was tuned to these figures.

## Zanger momentum: sources
- The user's saved reference pages (Mindful Finance, "Zanger momentum", 25 Dec 2026). Its full table was not in the saved file; the cards and counts were.
- The user's file "Dan Zanger momentum strategy blueprint" (PDF, read in full).

## Zanger momentum: rules
Code: `zanger.py`; the growth of a quarter comes from the stored quarterly results (`around.py`). It is the only method here that reads the business.

1. **Every stock** with 81 sessions of prices.
2. **Growth:** profit per share and sales both up 50% or more in the newest quarter against the same one a year before. A profit after a loss has no rate and counts as grown. A quarter counts from the day it was public, for 200 days after it ended. When the growth is not known the stock is never READY.
3. **Rising trend:** 50-day average above the 150-day, that one above the 200-day, price above the 50-day.
4. **Leader:** RS Rating 90 or more. Without a year of prices there is none, and the check is left out.
5. **Rest:** 10 to 64 sessions, or 5 to 9 as a flag: after a rise of 25% within a month, and at most 15% deep.
6. **Tight, with rising lows:** the whole rest or its last pullback at most 15% deep; the lows of the later half above those of the earlier half.
7. **Level:** the top of the rest, or the high of its handle when the last pullback began in the upper third of the rest. Within 5% below it is READY.
8. **Failed:** the first close back at or under the level. The method leaves at once.
9. **Shown, not needed:** quieter volume in the rest, twice the 50-day average on the breakout day, and the Nifty 500 against its 50-day average.

**Checked against the reference page (24 Dec 2026).** Growth and the RS Rating agree for its four stocks (ratings 95/96, 98/99, 92/90, 91/91). All four are earlier in our reading: ONEPOINT, ETERNAL and MOTILALOFS are Building (rests of 7 to 10 sessions whose lows are not rising yet) and ATHERENERG is Rising (3 sessions since its top). The user's two weeks of rest explain the difference.

## Zanger momentum: how past breakouts went
Bought at the breakout day's close, stopped at the low of the rest or handle (8% down at most), sold at the first close back under the level or the 50-day average, 0.5% taken off for costs. Most quarterly results in the app begin in 2024, so there are only 236 cases, nearly all since August 2024. That is too few to lean on.

| 236 breakouts | |
|---|---|
| Made money | 22% |
| Middle result | -3.3% |
| Average result | +0.1% |
| Average without the best 5% | -2.4% |
| Average win / average loss | +17.1% / -4.5% |
| Closed back under the level within 5 sessions | 48% |
| 20 sessions later, against all other stocks | average +1.6 points, middle +0.5 |

| Traded a day | Breakouts | Average |
|---|---|---|
| under Rs 1 crore | 37 | +1.2% |
| Rs 1 to 5 crore | 36 | +3.2% |
| Rs 5 crore or more | 163 | -0.8% |

What it says:
- **Growth and volume together did best**, as the method says: 73 breakouts, 27% won, average +1.8%. Growth without the volume averaged -0.4%.
- The same chart without fast growth averaged +0.5% (1,010 breakouts, 16% won), so growth alone added little in this short test.
- Before results are known (1,993 breakouts, mostly 2020 to 2024) the chart part alone averaged +11.1%. Do not read that as the method's result: a few thinly traded runs of 2020 and 2021 carry it, and the best 1% made half of the gain. Those prices were checked and are real.

No rule was tuned to these figures.

## Kell price cycle: sources
- TraderLion, "Cycle of Price Action" by Oliver Kell (the page the user saved, 25 Dec 2026): all text and 7 pictures. Six of its example charts (TOL, WING, AFRM, KBH, PHM, TSLA) were not in the file. It gives the averages and the order of the cycle, and no other numbers.
- The user's saved reference pages (Mindful Finance, "Kell price cycle"). No table was in the saved file.

## Kell price cycle: rules
Code: `kell.py`. `walk` goes through a stock's sessions once and reads nothing ahead. The way down is the same code with the prices turned over.

| Point | When it is reached |
|---|---|
| Wedge pop | first close above both the 10- and 20-day exponential averages and above the highs of the last 5 sessions. Five closes in a row above both also turn the phase, without being an entry point |
| EMA crossback | first return to those averages (within a quarter of a daily range) after a close one daily range above them. It has 10 sessions to turn up |
| Base n' break | 10 or more sessions since the top of the rise, or a close above that top in the last 5 sessions |
| Exhaustion extension | 15% or 3 average daily ranges above the 10-day average, at the highest price of 20 sessions, not in the first two weeks of a rise |
| Wedge drop, crossback, base, all downwards | the same, turned over |
| Reversal extension | 15% or 2.25 daily ranges below the 10-day average, at the lowest price of 20 sessions |

A stock between two points is in an uptrend or a downtrend. Every stock has a phase; the page counts them and marks them on the chart.

**Ready** needs an RS Rating of 70 or more, and one of the three points on the way up:
- *before a wedge pop:* the low is 3 or more sessions old, and the last 5 sessions span at most 2 daily ranges. Level: the highs of the week or the higher average.
- *at the crossback:* the pullback is under way. Level: the high of its lowest day.
- *in a base:* 10 or more sessions, the same tight week, above the lower average. Level: the top of the base.

At all three the price is within one daily range of its 10-day average and within 5% below the level. Shown, not needed: the 50- and 200-day averages, growing profit and sales, 1.5 times the usual volume, the Nifty 500 against its 20-day average. Points for length run from 3 to 30 sessions here, because these rests are short.

**Checked against the source's own charts.** US prices of its examples were read with the same code. NVDA: reversal extension 27 Dec 2022 and wedge pop 9 Jan 2023. ELF: reversal extension 31 Oct 2023 and wedge pop 14 Nov 2023. Both as marked on the page. The limit for a reversal extension was set from those two lows (2.4 and 2.9 daily ranges away), not from later returns. The reference page counts 507 leaders and 166 at an entry point on 24 Dec; the app counts 661 leaders among more stocks, 146 Ready and 25 breaking out. Without its table the names could not be compared.

## Kell price cycle: how past breakouts went
June 2020 to 24 Dec 2026. Bought at the breakout day's close, stopped at the low of the last week or of the pullback (8% down at most), sold at the first close under both averages, 0.5% taken off for costs.

| 18,302 breakouts | |
|---|---|
| Made money | 30% |
| Middle result | -3.2% |
| Average result | +2.2% |
| Average without the best 5% | -1.2% |
| Average win / average loss | +18.3% / -4.9% |
| Closed back under the level within 5 sessions | 54% |
| 20 sessions later, against all other stocks | average +0.8 points, middle -1.8 |

| Point | Breakouts | Made money | Average |
|---|---|---|---|
| Wedge pop | 8,493 | 30% | +1.8% |
| EMA crossback | 7,634 | 30% | +2.6% |
| Base n' break | 2,175 | 36% | +2.3% |

| Traded a day | Breakouts | Average |
|---|---|---|
| under Rs 1 crore | 5,103 | +5.1% |
| Rs 1 to 5 crore | 4,109 | +1.6% |
| Rs 5 crore or more | 9,090 | +0.8% |

By year, average result: 2020 +7.3, 2021 +7.6, 2022 +1.3, 2023 +3.6, 2024 +0.8, 2025 -0.8, 2026 0.0.

What it says:
- **Leaders did better:** RS Rating 90 or more +3.5%, 70 to 89 +1.5%, under 70 (left out) +1.1%.
- **A tight week before did not help:** +1.1% with it, +2.1% without. The rule stays because the source asks for it.
- **The phase by itself says almost nothing about the next month.** After each of the ten phases, stocks did within half a point of the average stock over the next 20 sessions (526,000 cases). The cycle describes a chart; it has not told what comes next.

No rule was tuned to these figures.

## Harris pullback: sources
- The user's file "Charles Harris swing trading pullback strategy" (25 Dec 2026), all 4 pages: the market and trend rules, the averages, the upside reversal and its two variants, the stop, the 12 to 20% depth.
- The user's saved reference pages (Mindful Finance, "Harris pullback"): RS 70, within 3% of a level, a fall of 3% or more, the 1.5 tail, twice the risk. Only its cards were in the saved file, not its full table.
- The two sizes neither gives (how big a gap down, how narrow a tight day) are those of the Blueprint guide, which describes the same candles.

## Harris pullback: rules
Code: `harris.py`. The numbers are those of one candle, not of a rest.

1. **Leader:** RS Rating 70 or more. **Uptrend:** above a 50-day average that is higher than 20 sessions ago.
2. **Pullback:** 3% or more from the high it began at, within 60 sessions. Once half of a fall is won back, that pullback is over and the next is read from the high after it.
3. **At a level it held before:** the day's low is within 3% of the 10- or 21-day exponential, the 50-, 100- or 200-day average, or an earlier high that was closed above since, and the day closes at or above it.
4. **A candle**, on the last day or the two before it:

| Candle | What it is |
|---|---|
| Demand tail | went under the level and closed back above it, lower tail 1.5 times the body or more, close in the top third |
| Gap-down reversal | opened lower by 0.5% and by 0.3 daily ranges, went under the level, closed above its open in the top third |
| Upside reversal | went under the low of the day before, closed in the top third, above its open and above the day before |
| Inside day | stayed within the day before |
| Tight day | the narrowest of ten, two thirds of an average day or less |

5. **Not too wide:** 8% or less from high to low.

**Level:** the candle's high. **Reference stop:** its low. A breakout is a close above the high; it **fails at a close under the low**, not under the level, because that is where the method gives up. Shown, not needed: depth of 12 to 20%, little volume on the falling days, volume on the candle (much on a turn, little on a pause), twice as much room up to the highest price of 60 sessions as down to the stop, growing profit and sales, the Nifty 500 against its 21-day average. The points for length run to 30 sessions since the high.

**Checked against the reference page (24 Dec 2026).** Its reward figures come out exactly when the old high is the highest of 60 sessions and the way is measured from the candle's high (JASH, MBAPL, AHCL, FOSECOIND). Of the 30 stocks it names that the app follows, most are Ready, Breaking out or Failed here too. The rest differ for a reason that can be read on the page: JASH, AHCL, FOSECOIND, SHRIPISTON and SHILPAMED have a 50-day average that is not rising, which the PDF asks for and the reference does not check; QPOWER, CIPLA and AGARWALEYE have already won back their fall.

## Harris pullback: how past breakouts went
June 2020 to 24 Dec 2026. Bought at the close of the day that closed above the candle, stopped at the candle's low (8% down at most), sold at the first close under the 21-day average (the 50-day one when it was already under the 21-day), 0.5% taken off for costs.

| 21,224 breakouts | |
|---|---|
| Made money | 27% |
| Middle result | -3.1% |
| Average result | +2.1% |
| Average without the best 5% | -1.4% |
| Closed under the candle's low within 5 sessions | 22% |
| 20 sessions later, against all other stocks | average +0.7 points |

| Candle | Breakouts | Made money | Average |
|---|---|---|---|
| Gap-down reversal | 1,864 | 34% | +4.9% |
| Demand tail | 4,879 | 28% | +2.7% |
| Inside day | 8,276 | 26% | +1.6% |
| Upside reversal | 4,132 | 27% | +1.6% |
| Tight day | 2,073 | 24% | +0.8% |

By traded value a day: under Rs 1 crore +4.9%, Rs 1 to 5 crore +1.6%, Rs 5 crore or more +0.9%. By year: 2020 +6.1, 2021 +6.8, 2022 +0.9, 2023 +4.4, 2024 +0.4, 2025 -0.6, 2026 -0.2.

What it says:
- **Leaders did better:** RS Rating 90 or more +3.1%, 70 to 89 +1.4%, under 70 (left out) +1.0%.
- **The depth made little difference** up to 20%; deeper falls won less often (23%).
- **More room back to the high did worse** (+1.3% against +2.5%): the room is large mostly when the stop is very close, and close stops are hit more often.
- **Acting at the candle's own close, as the PDF recommends, did worse:** 14% of 54,396 made money, average +0.6%. Waiting for a close above the candle is the app's reading.
- **The market above its 21-day average made no difference** since September 2023, when the app's index history begins: 24% won above it, 25% below.

No rule was tuned to these figures. The change from the highest high to the pullback under way was made because stocks that had long recovered led the list; it did not improve the results.

## Blueprint swing: sources
- The user's saved reference pages (Mindful Finance, "Blueprint swing" and "Blueprint guide", 25 Dec 2026). The guide lists every rule with its number and says they come from the transcript of the Blueprint Trading Course. The list page shows 50 of its 1,574 rows, among them all 37 with a candle that day. No PDF came with this one, and the course itself was not read.
- The guide's own past results (30 large companies) are not used here.

## Blueprint swing: rules
Code: `blueprint.py`. Like Harris it acts at one candle, but inside a rest and only on that candle's own day.

1. **The part of the cycle**, from the price, the 50- and the 200-day average. Only 1L, 2E and 2 count:

| Phase | What it is here |
|---|---|
| 1 | around a 200-day average that fell less than 1% in 20 sessions, or above it but far from the high of the year |
| 1L, late 1 | above a 200-day average that is not rising yet, the 50-day average rising, within 25% of the high of the year |
| 2E, early 2 | phase 2, and the 50-day average crossed the 200-day one within 63 sessions |
| 2 | price and 50-day average above a rising 200-day average |
| 3 | the 50-day average above the 200-day one, but price under it, or the 200-day one no longer rising |
| 4 | under a falling 200-day average |

2. **Leader:** RS Rating 70 or more.
3. **Rest:** 10 sessions or more since the highest high of 66, and 35% deep at most.
4. **At a key average:** the 21-day exponential or the 50-day; for a stock that moves 4% a day or more the 10-day exponential comes first. The low is at most half an average day above it, the close at most half an average day below it. The close is no more than one average day above the 10-day average.
5. **A candle on the last day:**

| Candle | What it is |
|---|---|
| Shakeout tail | went under the lows of the week before, or under a key average and back; lower tail half of the day or more, body 45% at most, close in the top third |
| Gap-down reversal | opened lower by 0.5% and by 0.3 average days, in the bottom quarter of the day; closed above its open in the top 40% |
| Trigger bar | two thirds of an average day or less, and the narrowest of ten or inside the day before |

6. **Stop:** high to low one average day at most for a trigger bar, one and a half for the others, never over 6%.

**Level:** the candle's high. **Reference stop:** its low. (The method puts its orders 0.1% beyond each.) A breakout is a close above the high on the next day, unless that day opened more than 0.5% above it, when the method cancels its order. It fails at a close under the candle's low. Shown, not needed: volume of the candle under its 30-day average, a close in the top third, a stop within two thirds of an average day (one for the other two), a high of the year against the Nifty 500 during the rest, a gap up on twice the usual volume in 90 sessions that held.

**Checked against the reference page (24 Dec 2026).** Of its 50 rows the app follows 45. The phase agrees for all 45, the average for 44, the length of the rest for 42, the line against the market for 42, the candle for 40. The other candles: LENSKART, PRESTIGE, SBIN and ALICON closed above an earlier candle a day before, which the app shows as Breaking out, and KAMDHENU stayed under its average all day, so here it is a trigger bar and not a shakeout. BHEL, SHRIPISTON and SUDARSCHEM are Breaking out for the same reason.

## Blueprint swing: how past breakouts went
June 2020 to 24 Dec 2026. Bought at the close of the day after the candle when it closed above it, stopped at the candle's low (6% down at most), sold at the first close under the 21-day average (the 50-day one when it was already under the 21-day), 0.5% taken off for costs.

| 9,029 breakouts | |
|---|---|
| Made money | 25% |
| Middle result | -2.6% |
| Average result | +1.3% |
| Average without the best 5% | -1.4% |
| Closed under the candle's low within 5 sessions | 28% |
| 20 sessions later, against all other stocks | average +0.8 points |

| Candle | Breakouts | Made money | Average |
|---|---|---|---|
| Gap-down reversal | 583 | 31% | +3.3% |
| Shakeout tail | 2,637 | 24% | +1.2% |
| Trigger bar | 5,809 | 25% | +1.1% |

By traded value a day: under Rs 1 crore +2.6%, Rs 1 to 5 crore +1.5%, Rs 5 crore or more +0.8%. By year: 2020 +4.1, 2021 +3.6, 2022 +1.0, 2023 +2.5, 2024 +0.8, 2025 -0.3, 2026 -0.1.

What it says:
- **Leaders did better:** RS Rating 90 or more +2.5%, 70 to 89 +0.8%, under 70 (left out) +0.8%.
- **The phase mattered less than the course says.** Phase 3 was the one that lost (-1.1%). Phases 1 and 4, also left out, made +1.6% and +1.2%, about as much as phase 2 (+1.3%) and more than early phase 2 (+0.7%). Over the 20 sessions after the breakout, though, phases 1, 3 and 4 all fell behind other stocks and the three right ones did not.
- **Little volume on the candle did worse** (+1.1% against +3.2%), and so did the closest stops (+0.7% within half an average day, +1.9% beyond one).
- **Days that opened far past the level, left out as the method asks, did better** (+2.6%).
- **The line against the market** at its high did not help (+0.9% against +1.4%). A rest of over 45 sessions did a little better (+1.8%) than a short one (+1.2%).

**The method's own orders** were tried as well: an order just above the candle for the next day only, a third sold at twice the risk with the stop moved to the entry, the rest sold under the 21-day average. 24,564 cases. On 8,239 of them the first day touched both the order and the stop, and daily prices cannot say which came first. Counted as losses, 27% made money and the average was -0.4%; left out, which flatters, 40% and +0.9%.

No rule was tuned to these figures.

## The daily scan and the API
`python -m app.technical.setups.scan` reads every stock at the last completed close (about 6 seconds a method) and stores one row per stock and method in `setup_scan`. A method added since the last scan is worked out on the spot when its page is opened, and not stored. It runs after the Elliott scan in the nightly job, and with `--live` in the backend's own recalculation, where it does nothing once the last completed day is stored.

- `GET /api/technical/setups/qullamaggie` (or `minervini`, `livermore`, `zanger`, `kell`, `harris`, `blueprint`): every stock with a status other than NONE, the counts, the limits used and how many could not be read, by reason. Any limit can be changed in the address (`?min_move_pct=25&min_value_cr=10`); the list is then worked out again in about 6 seconds and kept. A value out of range is refused.
- `GET /api/technical/setups/qullamaggie/HAL`: one stock's reading, eligible or not, with 130 sessions of bars and averages, or why it cannot be read.
- `GET /api/prices/breaks`: the stocks whose earlier prices are not used, with the reason.

## The page (Trading side, Setups)
Code: `frontend/src/pages/setups/`: `SetupsPage.tsx`, `SetupDetail.tsx`, `SetupChart.tsx`, `SetupsGuide.tsx`, `CycleMap.tsx` (Kell), with `setupsApi.ts`, `setupsView.ts` and `methods.ts`, where each method has its words, columns and limits. Tests: `frontend/tests/ui/setups.test.ts`.

- **Sub-pages:** one a method, in the tabs row. The method and the view are in the address (`?section=setups&setup=minervini&setup_view=table`), so a reload comes back to them. Own limits belong to the method they were set for.
- **Today:** a small chart for each Ready stock and each one Breaking out. Not called "Best today": the app never recommends stocks.
- **Full table:** every stock the method follows (for Kell every stock at all), by status and then by score.
- **How it works:** the rules with the limits in use, what each status means, past results in several splits, and the stocks with a price break.
- **One stock:** the chart with the rest, its level and the reference stop, every check with its own number, and for a failed breakout why it failed.
- **Limits** on the right (three main ones, three more) ask the server for a new list. The filters work in the browser.

Past results come from `python -m app.technical.setups.history --save`, which the weekly job runs for every method; it writes `backend/cache/setups/history_<method>.json`.

## Unexplained price breaks (`app/prices/breaks.py`)
NSE's widest price band is 20%, so a stock cannot normally open much further than that from its last close. A session that both opens and closes more than 25% away, in the same direction, is a split, bonus, demerger or special dividend the stored prices were not adjusted for. A crash is different: PB Fintech closed 36% down on 24 Sep 2026 but opened only 10% down. Left out of the rule: a last close under Rs 2, a gap of more than 15 days between the sessions, and rights entitlements.

A stock is read from its last break on. It then counts as listed too recently and is left out until it has enough sessions again. This holds for: Setups, Stages, Trendline Pressure, Bollinger, RSI and MACD, Elliott, the Opportunities structure job, CANSLIM, relative strength and 12-1 momentum, Market Structure breadth and members, Daily Market Intelligence, results odds, the fundamental framework's technical and price statistics, and the chart's side panels. Not changed: price charts (they show the whole history), the portfolio's own figures and past P/E bands.

The daily price update asks NSE again about breaks of the last 120 days and rebuilds a stock's prices once an action that closes the gap is listed.

What was behind the first two cases:
- **VMARCIND**, 7 Jul 2026: a 5:1 bonus. NSE lists it, but on the small-company (SME) board's own list, and our reader only asked for the main board's. The reader now asks for both when a stock has ever traded on the SME board.
- **HEG**, 7 Sep 2026: NSE lists nothing. A new company, HEG Advanced Materials, appeared in September, so this was a demerger. The share has traded as HEGAM since 22 Sep 2026.

**Stored prices corrected (24 Dec 2026, approved by the user).** NSE's action lists were read again for the 181 active stocks that have ever traded on the SME board, and 59 of them were rebuilt with bonuses, rights and splits that had been missing. Each action was first checked against its overnight gap; no latest price changed and no day was lost. Stocks with a break since 2006 fell from 60 to 28. Those left are demergers, special dividends or gaps NSE lists nothing for. The rows as they were: `backups/prices-sme-20261224/` (not in git).


## Assumptions to confirm (made on 25 Dec 2026 while the user slept)
**All five new methods**
- The user's earlier choices were kept for each: every stock considered, a rest of two weeks where the method has one, 70 points for checks and 30 for length, seven statuses with the same names, breakouts listed for five sessions.
- Numbers the sources do not give are ours and are marked HOUSE in `settings.py`. None was set from past results.
- Nothing was written to production: the new methods are worked out when their page is opened. Their Opportunities lists and the tile in "Across the app" fill once the daily scan stores them, and "How past breakouts went" once the weekly job or a run with `--save` does.

**Livermore**
- "Starting to beat the market" means ahead over the last month.
- The five shapes, the size of the narrow area and the warning candles are measured in our own way.
- The exit in the past-results test is the 21-day average; the PDF allows the 10- or the 21-day one.

**Zanger**
- A profit after a loss counts as fast growth, because a rate cannot be worked out.
- A rest shorter than two weeks counts only as a flag after a rise of 25% within a month.
- Twice the usual volume on the breakout day is shown, not required, as in the other methods. The past results show both.

**Kell**
- All numbers but the averages, the RS Rating and the 15% are ours, because the source gives none.
- A stock still under its averages can be Ready for a wedge pop. The reference page lists it only after the pop.
- "Rest" for a wedge pop counts from the low of the fall, not from the last top.
- US prices of the source's examples were fetched once from Yahoo to check the walk. Nothing of them is stored in the app.

**Harris**
- The 50-day average has to be rising, as the PDF asks. The reference page does not check it, so it lists a few more stocks.
- The depth of 12 to 20% is shown, not required, because the reference lists smaller falls too.
- The candle counts for three sessions. A breakout is a close above it; the PDF buys at the candle's own close, which did worse in the test.
- It fails under the candle's low, not under the level.
- Points for length are full at 30 sessions since the high: a pullback is shorter than a rest.

**Blueprint**
- The course names its phases and gives no numbers. Ours agree with the reference for all 45 stocks compared.
- "Touches, and closes around or above" is half an average day.
- The candle counts on its own day only, as in the reference. This can be raised to five under Limits.
- The high against the market counts only when it came after the high of the price. The guide also names the time before the rest, but its own list does not count that.
- No market rule is shown, because the guide gives none.
