# TradingView-style workspace — open decisions

6 Dec 2026, revised the same day.

## Decided on 6 Dec 2026
| # | Decision | Effect |
|---|---|---|
| 1 | **5-minute is the finest timeframe** | No 1-, 2- or 3-minute charts; no broker data API; no subscription. Timeframes: 5M, 10M, 15M, 30M, 45M, 1H, 2H, 4H, 1D, 1W, 1M |
| 2 | **No new stored market values; mimic in real time** | Candles and indicators computed on request from the existing tables. The last candle follows the existing live feed, which already writes the forming 5M bar and today's provisional daily row. No new market-data tables, caches or retention changes |
| 3 | **Intraday history: NSE first, Yahoo fills the gaps** | As the Bollinger chart does today: one source per candle, labelled. NSE bars accrue only while the backend runs during market hours |
| 4 | **Save only your own chart work, per user** | New tables only for drawings, layouts and indicator templates |
| 5 | **Price adjustment handled carefully** | Chart rule: daily `open/high/low/close` (split/bonus-adjusted), intraday × split/bonus factors at read time, dividends never adjusted, `adj_close` never read. Guard tests in roadmap Phase 1 |
| 6 (was D1) | **Chart engine: TradingView Lightweight Charts** | Apache-2.0; TradingView attribution must be visible (`attributionLogo`). Drawing tools built by us as series primitives. Advanced Charts and Highcharts are not used |
| 7 (was D4) | **Chart universe: all NSE stocks the app tracks** (`stocks`, 2,624 today) | Daily, weekly and monthly charts for every one of them (daily bars exist for 2,618; 2,593 traded in the last 10 days) |
| 8 (was D12) | **Keep the backend live** every trading day during market hours | NSE-recorded 5M bars accrue every session; Yahoo is needed only for days before recording started or when the backend was off |

## Still for you to decide

| # | Decision | Options | Recommendation | Blocks |
|---|---|---|---|---|
| D13 | Intraday coverage for all stocks (follows from decision 7) | (a) **On demand:** today's mechanism. When a stock outside the universe is opened, the route backfills about 60 days of Yahoo 5M and 60M at once (`routes/technical/bollinger.py` L38, `routes/technical/mtf.py` L110) and the stock joins `bb_intraday_watch` (`technical/bollinger/universe.py`), so the recorder records it from the next minute (Nifty 500 always). The chart would do the same on first open · (b) **Record every stock:** widen the recorder's universe to all `stocks`. No extra API calls (NSE's minute feed already lists every traded stock), but about 2,624 × 75 bars × 62 sessions ≈ 12 million 5M rows ≈ 2.3 GB within today's 90-day window (today ≈ 4.9 million). Yahoo backfill (`backfill.py`) uses the same universe, so it would also grow | **(a)**: every NSE stock gets intraday charts on first open, using only existing mechanisms, and storage grows only with the stocks you actually look at. (b) is a one-line universe change if you later want recording for all | Phase 4 |
| D7 | Existing manual trendlines (`trendline_manual`, shared) | Show read-only in the workspace · leave on the Trendline page only | Show read-only | Phase 6 |
| D8 | MCP gap-fill path folds dividends into `adj_close` (0 rows affected today) | Change it to write `adj_close = close` (a change to an existing ingestion module, its own approval) · leave it and rely on the guard test | Leave it now; the guard test fails the day it matters, then decide | After Phase 1 |
| D9 | Which signals define "trend" per timeframe in the matrix | e.g. close vs EMA 20/50 plus Supertrend · Stage rules on weekly | Agree before Phase 7 | Phase 7 |
| D10 | Chart patterns to show | All in the brief · only those with reliable rules (double top/bottom, triangles, flags, breakouts) | Start with candlestick patterns and the breakout family | Phase 8 |

## Terms to read before relying on data
- **NSE:** the Terms of Use and Disclaimer that the NSE MCP page refers to (the page did not load during the audit).
  This matters if other accounts in the app see the data.
- **Yahoo:** "intended for personal use only" (yfinance README). Acceptable while the app is personal.
- **Lightweight Charts:** Apache-2.0 NOTICE; the TradingView attribution link must stay visible on the chart.

## Kept for reference only
Kite Connect (₹500 per month) and Dhan Data API (₹499 per month) would be needed only for exact exchange intraday
candles, 1-minute data or intraday index bars. Not planned (`TRADINGVIEW_DATA_PROVIDER_RESEARCH.md` §2–§3).
