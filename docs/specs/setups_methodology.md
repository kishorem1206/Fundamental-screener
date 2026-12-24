# Setups: method, data and test results

Named swing-trading setups on their own page, "Setups", in the left menu of the Trading side, with a sub-page for each: Qullamaggie breakout and Minervini VCP. (Until 25 Dec 2026 a tab of the Technical Screener; the old address still works.) Asked for by the user on 24 Dec 2026. Rules only, no model. It reads no other score and feeds none.

Code: `backend/app/technical/setups/` (`common.py`, `settings.py`, `qullamaggie.py`, `minervini.py`, `rs.py`, `scan.py`, `history.py`), `backend/app/routes/technical/setups.py`, `backend/app/prices/breaks.py`. Tests: `backend/tests/technical/test_setups_qullamaggie.py`, `test_setups_minervini.py`, `test_setups_scan.py`, `test_price_breaks.py`.

| Phase | What | State |
|---|---|---|
| 1 | Rules, tests, historical check | built 24 Dec 2026, approved |
| 2 | Daily scan, one table shared by all setups (migration 0091), API; unexplained price breaks left out across the app | built 24 Dec 2026, approved, committed |
| 3 | The page: Today, Full table, How it works | built 24 Dec 2026, approved, committed (80dcf37) |
| 4 | Explain button, Opportunities lists, stock view | built 24 Dec 2026, approved, committed (80dcf37) |
| 5 | Minervini VCP in all of the above; Setups and Opportunities each a page of their own; every stock considered; why a breakout failed | built 25 Dec 2026, approved, committed |

## Every stock is considered (user, 25 Dec 2026)
"Take each and every stock into consideration." Neither method leaves a stock out for its price, daily range or traded value: those limits are 0 and can be raised on the page. Before, 589 and 842 stocks passed them. A stock that cannot be read is still counted, with its reason, so the page's figures add up to every active NSE stock. On 24 Dec 2026: 2,523 of 2,624 read, 45 listed too recently (under 81 sessions), 48 not traded in the last five sessions, 8 without prices.

- A stock that skipped the last day or two is read at its own last close, up to five sessions back, and shows that date.
- A recent listing is judged on the averages it has. It has no RS Rating in its first year, and that check is not counted.
- Cards show the traded value, because the list can now hold stocks that trade a few lakh rupees a day.

## Why a breakout failed (user, 25 Dec 2026)
FAILED means the close is back at or under the level within the sessions a breakout is listed, whatever the other checks say. The stock's page opens with "Why it failed", and Explain has a section of that name (`SU_FAIL_001` to `003`): the day it fell back, volume on the breakout day against what the method asks, how far above the level it closed against an average day's range, the Nifty 50 that day, whether the reference stop was reached, and how many past breakouts did the same (about half within five sessions). A close above the level by less than half an average daily range counts as a small margin (ours). It says what prices show. The app does not know who sold or why.

Two checks were added for both methods: enough volume on the breakout day, and still above the level. They are not counted before a breakout.

## Where else it shows (phase 4)
- **Explain** on the list and on an opened stock: rules `SU_*` in `backend/app/insights/registry_setups.py` and `rules/setups.py`, gathered by `backend/app/technical/explain_setups.py`. Fixed sentences, no model. The browser sends only its choices; every figure is worked out again by the server.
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

## The daily scan and the API
`python -m app.technical.setups.scan` reads every stock at the last completed close (about 10 seconds for both methods) and stores one row per stock and method in `setup_scan`. A method added since the last scan is worked out on the spot when its page is opened, and not stored. It runs after the Elliott scan in the nightly job, and with `--live` in the backend's own recalculation, where it does nothing once the last completed day is stored.

- `GET /api/technical/setups/qullamaggie` (or `minervini`): every stock with a status other than NONE, the counts, the limits used and how many could not be read, by reason. Any limit can be changed in the address (`?min_move_pct=25&min_value_cr=10`); the list is then worked out again in about 6 seconds and kept. A value out of range is refused.
- `GET /api/technical/setups/qullamaggie/HAL`: one stock's reading, eligible or not, with 130 sessions of bars and averages, or why it cannot be read.
- `GET /api/prices/breaks`: the stocks whose earlier prices are not used, with the reason.

## The page (Trading side, Setups)
Code: `frontend/src/pages/setups/`: `SetupsPage.tsx`, `SetupDetail.tsx`, `SetupChart.tsx`, `SetupsGuide.tsx`, with `setupsApi.ts` and `setupsView.ts`. Tests: `frontend/tests/ui/setups.test.ts`.

- **Sub-pages:** one a method, in the tabs row. The method and the view are in the address (`?section=setups&setup=minervini&setup_view=table`), so a reload comes back to them. Own limits belong to the method they were set for.
- **Today:** a small chart for each Ready stock and each one Breaking out. Not called "Best today": the app never recommends stocks.
- **Full table:** every stock with a strong rise behind it, by status and then by score.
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
