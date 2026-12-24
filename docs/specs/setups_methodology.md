# Setups: method, data and test results

Named swing-trading setups for a new "Setups" tab in the Technical Screener. First the Qullamaggie breakout, then Minervini. Asked for by the user on 24 Dec 2026. Rules only, no model. It reads no other score and feeds none.

Code: `backend/app/technical/setups/` (`common.py`, `settings.py`, `qullamaggie.py`, `scan.py`, `history.py`), `backend/app/routes/technical/setups.py`, `backend/app/prices/breaks.py`. Tests: `backend/tests/technical/test_setups_qullamaggie.py`, `test_setups_scan.py`, `test_price_breaks.py`.

| Phase | What | State |
|---|---|---|
| 1 | Rules, tests, historical check | built 24 Dec 2026, approved |
| 2 | Daily scan, one table shared by all setups (migration 0091), API; unexplained price breaks left out across the app | built 24 Dec 2026, live, waiting for the user's approval |
| 3 | The Setups tab: Best today, Full table, How it works | |
| 4 | Explain button, Opportunities lists, stock view | |
| 5 | Minervini | |

## Sources
- The user's saved reference pages (Mindful Finance, 24 Dec 2026).
- financialwisdomtv.com, "Qullamaggie breakout setup: case study". Only its rules are used. Its results come from the year's 100 best stocks, chosen afterwards.
- Every number's source is noted beside it in `settings.py`. User's choice on 24 Dec 2026: a 30% rise, a 3% daily range and Rs 5 crore a day. The article's limits (5% and $10 million) left no stock close to a breakout.

## Rules
The base is read up to the evening before the day judged, so a level is known before the day that may break it.

1. **Liquid and lively:** average daily range 3% or more, median traded value Rs 5 crore or more, both over 20 sessions. A stock that misses this is marked, not dropped.
2. **Strong rise:** 30% or more from the lowest low of the three months before the rest.
3. **Trend:** above the 10- and 20-day exponential and 50-day simple averages, and above a rising 200-day one. A recent listing is judged on the shorter averages.
4. **Rest:** 5 to 45 sessions, keeping at least half of the rise. It starts when the price first comes within one average daily range of its top, so a small new high does not restart it.
5. **Tightness, two of three:** higher lows; later daily ranges at most 85% of the earlier ones; later volume at most 80% of the 50-day average when the rest began.
6. **Level:** the highest high of the rest. Within 4% below it is READY. The first close above it is BREAKOUT, listed for 5 sessions. More than 5% above is EXTENDED. Back under is FAILED.

The stop shown is a reference: the breakout day's low, or before a breakout the last three sessions' low. A stop wider than 1.5 average daily ranges fails its check, which is shown but does not change the status.

## Checked against the reference page (24 Dec 2026)
For 5 of its 6 cards the distance to the level agrees to about 0.1 point. For the sixth we use an older, lower level and read it as already broken the day before. We list one of the five as still rising, because its rest was only 3 sessions long. Two fall under the 3% daily range.

## How past breakouts went
`python -m app.technical.setups.history` (about 20 seconds, read-only). June 2020 to 23 Dec 2026, about 2,600 stocks. Bought at the breakout day's close, stopped at that day's low, sold at the first close under the 20-day average (10-day when the daily range is 10% or more), 0.5% taken off for costs.

| 3,500 breakouts | |
|---|---|
| Made money | 26% |
| Middle result | -3.4% |
| Average result | +1.3% |
| Average without the best 5% | -1.7% |
| Average win / average loss | +18.4% / -4.8% |
| 20 sessions later, against other liquid stocks | average +1.0 point, middle -1.3 |

By year, average result: 2020 +4.0, 2021 +3.7, 2022 -1.8, 2023 +4.5, 2024 -0.8, 2025 -1.0, 2026 -0.4.

What it says:
- The method lives on a few big winners. Most breakouts lose a little.
- It paid in 2020, 2021 and 2023 and lost in the other four years.
- The tightness signs did not separate winners from losers (28% won with none of them, 27% with all three).
- More volume on the day won more often (28% against 22%) but lost more when it failed, so the averages are close.
- When 60% or more of stocks were above their 200-day average the average was +1.8%, against +0.3% at 40 to 60% and +0.9% under 40%. That is uneven, and mostly the good years again.

No rule was tuned to these figures, and none should be.

Limits: delisted stocks are missing, so results are somewhat flattering. A stop is assumed to fill at its price unless the day opens below it. Lower-circuit days are not modelled. Our index history begins in September 2023, so market direction is read from the stocks themselves.

## The daily scan and the API
`python -m app.technical.setups.scan` reads every stock at the last completed close (about 6 seconds) and stores one row per stock in `setup_scan`. It runs after the Elliott scan in the nightly job, and with `--live` in the backend's own recalculation, where it does nothing once the last completed day is stored. Stocks that did not trade on the last day are not listed.

- `GET /api/technical/setups/qullamaggie`: every eligible stock with a status other than NONE, the counts, the limits used and the stocks left out. Any limit can be changed in the address (`?min_move_pct=25&min_value_cr=10`); the list is then worked out again in about 6 seconds and kept. A value out of range is refused.
- `GET /api/technical/setups/qullamaggie/HAL`: one stock's reading, eligible or not, with 130 sessions of bars and averages, or why it cannot be read.
- `GET /api/prices/breaks`: the stocks whose earlier prices are not used, with the reason.

## Unexplained price breaks (`app/prices/breaks.py`)
NSE's widest price band is 20%, so a stock cannot normally open much further than that from its last close. A session that both opens and closes more than 25% away, in the same direction, is a split, bonus, demerger or special dividend the stored prices were not adjusted for. A crash is different: PB Fintech closed 36% down on 24 Sep 2026 but opened only 10% down. Left out of the rule: a last close under Rs 2, a gap of more than 15 days between the sessions, and rights entitlements.

A stock is read from its last break on. It then counts as listed too recently and is left out until it has enough sessions again. This holds for: Setups, Stages, Trendline Pressure, Bollinger, RSI and MACD, Elliott, the Opportunities structure job, CANSLIM, relative strength and 12-1 momentum, Market Structure breadth and members, Daily Market Intelligence, results odds, the fundamental framework's technical and price statistics, and the chart's side panels. Not changed: price charts (they show the whole history), the portfolio's own figures and past P/E bands.

The daily price update asks NSE again about breaks of the last 120 days and rebuilds a stock's prices once an action that closes the gap is listed.

What was behind the first two cases:
- **VMARCIND**, 7 Jul 2026: a 5:1 bonus. NSE lists it, but on the small-company (SME) board's own list, and our reader only asked for the main board's. The reader now asks for both when a stock has ever traded on the SME board.
- **HEG**, 7 Sep 2026: NSE lists nothing. A new company, HEG Advanced Materials, appeared in September, so this was a demerger. The share has traded as HEGAM since 22 Sep 2026.

Since 2006 the stored prices hold breaks in 60 stocks (their last one each). Asked again on 24 Dec 2026, NSE explains 32 of them: bonuses on the SME board's list, from 2018 to 2026. The other 28 stay unexplained, are special dividends or demergers, or have a listed action that does not account for the gap (EIHOTEL 2006, WHEELS 2014). Nothing stored was corrected: that changes production data and needs the user's approval.
