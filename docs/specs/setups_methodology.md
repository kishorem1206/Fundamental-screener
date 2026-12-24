# Setups: method, data and test results

Named swing-trading setups for a new "Setups" tab in the Technical Screener. First the Qullamaggie breakout, then Minervini. Asked for by the user on 24 Dec 2026. Rules only, no model. It reads no other score and feeds none.

Code: `backend/app/technical/setups/` (`common.py`, `settings.py`, `qullamaggie.py`, `scan.py`, `history.py`), `backend/app/routes/technical/setups.py`, `backend/app/prices/breaks.py`. Tests: `backend/tests/technical/test_setups_qullamaggie.py`, `test_setups_scan.py`, `test_price_breaks.py`.

| Phase | What | State |
|---|---|---|
| 1 | Rules, tests, historical check | built 24 Dec 2026, approved |
| 2 | Daily scan, one table shared by all setups (migration 0091), API; unexplained price breaks left out across the app | built 24 Dec 2026, approved, committed |
| 3 | The Setups tab: Today, Full table, How it works | built 24 Dec 2026, waiting for the user's approval |
| 4 | Explain button, Opportunities lists, stock view | built 24 Dec 2026, waiting for the user's approval |
| 5 | Minervini | |

## Where else it shows (phase 4)
- **Explain** on the list and on an opened stock: rules `SU_*` in `backend/app/insights/registry_setups.py` and `rules/setups.py`, gathered by `backend/app/technical/explain_setups.py`. Fixed sentences, no model. The browser sends only its choices; every figure is worked out again by the server.
- **Opportunities**, group "Named setups": Ready and Breaking out, from the stored scan with the standard limits (`backend/app/technical/opportunities/screens_setups.py`). They do not count toward the Top list or the reward:risk list, because this scan feeds no score.
- **Stock view** ("Across the app"): a Setups tile (`_setups` in `backend/app/glance.py`), and the whole panel under an opened setup.
- Tests: `backend/tests/insights/test_setups.py`, `backend/tests/technical/test_opportunity_setups.py`.

## Sources
- The user's saved reference pages (Mindful Finance, 24 Dec 2026).
- financialwisdomtv.com, "Qullamaggie breakout setup: case study". Only its rules are used. Its results come from the year's 100 best stocks, chosen afterwards.
- Every number's source is noted beside it in `settings.py`. User's choice on 24 Dec 2026: a 30% rise, a 3% daily range and Rs 5 crore a day. The article's limits (5% and $10 million) left no stock close to a breakout.

## Rules
The base is read up to the evening before the day judged, so a level is known before the day that may break it.

1. **Liquid and lively:** average daily range 3% or more, median traded value Rs 5 crore or more, both over 20 sessions. A stock that misses this is marked, not dropped.
2. **Strong rise:** 30% or more from the lowest low of the three months before the rest.
3. **Trend:** above the 10- and 20-day exponential and 50-day simple averages, and above a rising 200-day one. A recent listing is judged on the shorter averages.
4. **Rest:** two weeks to two months (10 to 45 sessions), keeping at least half of the rise. A shorter one of 5 to 9 sessions counts only when very tight, meaning all three signs in rule 5 (user, 24 Dec 2026; the minimum was 5 sessions for every rest before). It starts when the price first comes within one average daily range of its top, so a small new high does not restart it.
5. **Tightness, two of three:** higher lows; later daily ranges at most 85% of the earlier ones; later volume at most 80% of the 50-day average when the rest began.
6. **Level:** the highest high of the rest. Within 4% below it is READY. The first close above it is BREAKOUT, listed for 5 sessions. More than 5% above is EXTENDED. Back under is FAILED.

**Score (0 to 100), which orders the list:** 70 points for the share of checks passed, 30 for the length of the rest. Length earns nothing at 5 sessions and all 30 at 44 (a 45-session window with the top itself), rising evenly. The user asked for a longer wait to score more; the 70 to 30 split is ours. It is not a forecast: see below.

The stop shown is a reference: the breakout day's low, or before a breakout the last three sessions' low. A stop wider than 1.5 average daily ranges fails its check, which is shown but does not change the status.

## Checked against the reference page (24 Dec 2026)
For 5 of its 6 cards the distance to the level agrees to about 0.1 point. For the sixth we use an older, lower level and read it as already broken the day before. We list one of the five as still rising, because its rest was only 3 sessions long. Two fall under the 3% daily range.

## How past breakouts went
`python -m app.technical.setups.history` (about 20 seconds, read-only). June 2020 to 24 Dec 2026, about 2,600 stocks. Bought at the breakout day's close, stopped at that day's low, sold at the first close under the 20-day average (10-day when the daily range is 10% or more), 0.5% taken off for costs.

| 2,720 breakouts | |
|---|---|
| Made money | 27% |
| Middle result | -3.4% |
| Average result | +1.3% |
| Average without the best 5% | -1.5% |
| Average win / average loss | +18.0% / -4.8% |
| 20 sessions later, against other liquid stocks | average +1.1 points, middle -1.2 |

By year, average result: 2020 +4.6, 2021 +3.6, 2022 -2.0, 2023 +4.2, 2024 -0.8, 2025 -1.2, 2026 -0.2.

What it says:
- The method lives on a few big winners. Most breakouts lose a little.
- It paid in 2020, 2021 and 2023 and lost in the other four years.
- The tightness signs did not separate winners from losers (28% won with none of them, 27% with all three).
- **A longer rest did not do better:** 5 to 9 very tight sessions averaged +1.5%, 10 to 20 averaged +1.4%, over 20 averaged +1.0%.
- **A higher score did not do better either:** 80 or more averaged +0.6% (24% won), 70 to 80 +1.7%, under 70 +1.2%. The score orders the list the way the user wants to read it; it does not pick winners.
- More volume on the day won more often (29% against 22%) but lost more when it failed, so the averages are close.
- When 60% or more of stocks were above their 200-day average the average was +1.9%, against +0.3% at 40 to 60% and +1.0% under 40%. That is uneven, and mostly the good years again.

No rule was tuned to these figures, and none should be.

Limits: delisted stocks are missing, so results are somewhat flattering. A stop is assumed to fill at its price unless the day opens below it. Lower-circuit days are not modelled. Our index history begins in September 2023, so market direction is read from the stocks themselves.

## The daily scan and the API
`python -m app.technical.setups.scan` reads every stock at the last completed close (about 6 seconds) and stores one row per stock in `setup_scan`. It runs after the Elliott scan in the nightly job, and with `--live` in the backend's own recalculation, where it does nothing once the last completed day is stored. Stocks that did not trade on the last day are not listed.

- `GET /api/technical/setups/qullamaggie`: every eligible stock with a status other than NONE, the counts, the limits used and the stocks left out. Any limit can be changed in the address (`?min_move_pct=25&min_value_cr=10`); the list is then worked out again in about 6 seconds and kept. A value out of range is refused.
- `GET /api/technical/setups/qullamaggie/HAL`: one stock's reading, eligible or not, with 130 sessions of bars and averages, or why it cannot be read.
- `GET /api/prices/breaks`: the stocks whose earlier prices are not used, with the reason.

## The page (Technical Screener, Setups tab)
Code: `frontend/src/pages/technical/components/SetupsPage.tsx`, `SetupDetail.tsx`, `SetupChart.tsx`, `SetupsGuide.tsx`, with `setupsApi.ts` and `setupsView.ts`. Tests: `frontend/tests/ui/setups.test.ts`.

- **Today:** a small chart for each Ready stock and each one Breaking out. Not called "Best today": the app never recommends stocks.
- **Full table:** every stock with a strong rise behind it, by status and then by score.
- **How it works:** the rules with the limits in use, what each status means, past results split nine ways, and the stocks with a price break.
- **One stock:** the chart with the rest, its level and the reference stop, and every check with its own number.
- **Limits** on the right (three main ones, three more) ask the server for a new list. The filters work in the browser.

Past results come from `python -m app.technical.setups.history --save`, which the weekly job runs; it writes `backend/cache/setups/history_qullamaggie.json`.

## Unexplained price breaks (`app/prices/breaks.py`)
NSE's widest price band is 20%, so a stock cannot normally open much further than that from its last close. A session that both opens and closes more than 25% away, in the same direction, is a split, bonus, demerger or special dividend the stored prices were not adjusted for. A crash is different: PB Fintech closed 36% down on 24 Sep 2026 but opened only 10% down. Left out of the rule: a last close under Rs 2, a gap of more than 15 days between the sessions, and rights entitlements.

A stock is read from its last break on. It then counts as listed too recently and is left out until it has enough sessions again. This holds for: Setups, Stages, Trendline Pressure, Bollinger, RSI and MACD, Elliott, the Opportunities structure job, CANSLIM, relative strength and 12-1 momentum, Market Structure breadth and members, Daily Market Intelligence, results odds, the fundamental framework's technical and price statistics, and the chart's side panels. Not changed: price charts (they show the whole history), the portfolio's own figures and past P/E bands.

The daily price update asks NSE again about breaks of the last 120 days and rebuilds a stock's prices once an action that closes the gap is listed.

What was behind the first two cases:
- **VMARCIND**, 7 Jul 2026: a 5:1 bonus. NSE lists it, but on the small-company (SME) board's own list, and our reader only asked for the main board's. The reader now asks for both when a stock has ever traded on the SME board.
- **HEG**, 7 Sep 2026: NSE lists nothing. A new company, HEG Advanced Materials, appeared in September, so this was a demerger. The share has traded as HEGAM since 22 Sep 2026.

**Stored prices corrected (24 Dec 2026, approved by the user).** NSE's action lists were read again for the 181 active stocks that have ever traded on the SME board, and 59 of them were rebuilt with bonuses, rights and splits that had been missing. Each action was first checked against its overnight gap; no latest price changed and no day was lost. Stocks with a break since 2006 fell from 60 to 28. Those left are demergers, special dividends or gaps NSE lists nothing for. The rows as they were: `backups/prices-sme-20261224/` (not in git).
