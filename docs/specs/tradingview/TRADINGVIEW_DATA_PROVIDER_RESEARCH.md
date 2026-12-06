# TradingView-style workspace — market-data provider research

6 Dec 2026. Labels as in `TRADINGVIEW_AUDIT_CURRENT_STATE.md`:
- **[R]** repository fact
- **[M]** measured
- **[T]** API test today
- **[D]** official documentation
- **[S]** search or third-party, needs confirmation
- **[Rec]** recommendation
- **[A]** assumption

No paid API was used and no login was made. The only API calls were two small read-only NSE MCP calls plus reading the
tool schemas the servers publish.

## 0. Decisions taken 6 Dec 2026 (these override the earlier recommendation)
1. **5-minute is the finest timeframe.** No 1-, 2- or 3-minute charts, so no broker data API (Kite or Dhan) and no
   subscription.
2. **No new stored market values.** Candles and indicators are computed on request from what the app already stores,
   and the last candle follows the live feed.
3. **Intraday history: NSE first, Yahoo fills the gaps.** One source per candle, labelled. This is what the Bollinger
   chart does today.
4. **Price adjustment is handled carefully:** one rule, checked by tests (§8.2).

Kite Connect and Dhan stay in this document only as a future option, if exact exchange intraday OHLC is ever needed.

---

## 1. NSE MCP — what it can and cannot supply

### 1.1 What was checked
- **[R] Configuration:** `.mcp.json` lists two servers, `nse-bhavcopy` (`https://mcp.nseindia.in/bhavcopy/cm/mcp`)
  and `cm-market` (`https://mcp.nseindia.in/cmmkt/mcp`). No login.
- **[R] App wrapper:** `backend/app/ingestion/nse_mcp/client.py` speaks plain JSON-RPC. It keeps at least 1.5 s
  between calls and retries after 8 s, then 65 s.
- **[R] Pacing in Claude Code:** the hook `.claude/hooks/mcp_pretool.py` keeps 1 s between calls per server.
- **[T] Tool schemas.** These are the definitions the servers publish through `tools/list`, read on 6 Dec 2026.
  - **`nse-bhavcopy`:** `get_stock_history(symbol, months ≤ 3, endDate)`, described as "daily OHLCV … raw NSE
    bhavcopy data with NO corporate action adjustment". `get_index_history(indexName, months ≤ 12, endDate)`, daily.
    Plus `get_ltp_by_date`, `get_bulk_quote` (≤ 50 symbols), `get_corporate_actions`, `get_52_week_high_low`,
    `compare_stocks`, `get_stock_vs_index`, `get_price_performance`, `get_volume_analysis`, `get_volatility`,
    `moving_average`, `get_market_breadth`, `get_market_mood`, `get_index_snapshot`, `get_index_movers`,
    `get_index_performance`, `get_index_valuation`, `compare_indices`, `get_top_movers`, `get_top_by_volume`,
    `search_symbols`, `nse_lookup_symbol`, `get_cache_status`, `force_gc`.
    **No tool takes an interval parameter.**
  - **`cm-market`:** `cm_get_stock_quote`, `cm_get_equity_stocks` (≤ 500, "refreshes every 1 minute"),
    `cm_get_live_indices`, `cm_get_index_quote`, gainers and losers ("refreshes every 5 minutes"), `cm_get_market_wrap`,
    `cm_get_open_bell`, `cm_get_closing_bell`, `cm_get_sme_stocks`, `cm_get_bond_stocks`, `cm_get_call_auction_stocks`,
    status tools. All are **current snapshots**; none returns a time series.
- **[T] `get_cache_status`:** 7,117 symbols, dates 2021-12-06 → 2026-12-04, `retention_years`: 5.
- **[T] `get_stock_history` (RELIANCE, 1 month to 2026-12-04):** 21 rows, one per trading day, keyed by `date`
  (no time). Fields: symbol, series, open, high, low, close, ltp, prevClose, volume, totalTradedValue, mktType.
  `deliveryQty`, `ch52WeekHigh` and `ch52WeekLow` came back 0 (not filled in history rows).
- **[S] NSE's own page:** `https://www.nseindia.com/nse-mcp` (did not load today; summarised by search) describes
  ready-to-use tools under NSE's Terms of Use, Disclaimer and Privacy Policy. A third-party write-up says the live
  server lags 1–3 minutes. The actual terms of use were not read and must be checked before relying on them.

### 1.2 Capability table (the brief's §3.1 list)

| # | Capability | Status | Evidence |
|---|---|---|---|
| 1 | Current market price | Confirmed and implemented | `cm_get_stock_quote`, `cm_get_equity_stocks` [T]; the app uses `cm_get_equity_stocks` in `prices/live.py` [R] |
| 2 | Live or delayed updates | Confirmed: snapshots refreshed every minute (tool text). The delay itself is advertised but not verified | [T] schema text; [S] "1–3 min delay" |
| 3 | 1-minute OHLCV | **Not supported** | No intraday tool or interval parameter [T] |
| 4–7 | 5, 15, 30-minute and hourly OHLCV | **Not supported** | as above |
| 8 | Daily OHLCV | Confirmed and implemented | `get_stock_history` [T]; used for gaps in `ingestion/nse_mcp/history.py` [R] |
| 9–10 | Weekly and monthly | Not supported as tools; aggregated from daily by the app | `bollinger/candles.py` [R] |
| 11 | Historical intraday | **Not supported** | [T] |
| 12 | Historical daily | Confirmed: 5 years (2021-12-06 →) | [T] cache status |
| 13 | Volume | Confirmed: daily volume and traded value | [T] |
| 14–15 | Adjusted or corporate-action-adjusted prices | **Not supported:** prices are raw. Factors are available from `get_corporate_actions` (`adjustmentFactor`) | [T] schema; the app adjusts itself [R] |
| 16 | Market breadth | Confirmed, daily: `get_market_breadth`, `get_market_mood` | [T] schema |
| 17 | Sector and index data | Confirmed, daily: `get_index_history` and `get_index_snapshot` (about 170 indices, with PE/PB/yield); live: `cm_get_live_indices` | [T] |

**Conclusion [T]: NSE MCP cannot supply 1-minute, or any intraday, OHLCV candles.** It is the right source for daily
stock and index history, corporate actions, breadth and live snapshots. The app's own 5-minute candles come from NSE
**website** minute readings (`technical/bollinger/recorder.py`), not from MCP. They:
- are built from about one reading per minute (open = first reading, close = last, high/low = extremes, nudged out to
  the MCP day high/low);
- take volume as the change in the day's running volume.

So they are approximations of 5-minute OHLC, **not exchange candles**. Intrabar highs and lows between readings can be
missed. A 1-minute candle built the same way would be one reading per candle: what the brief calls manufacturing
1-minute candles from snapshots. It must not be done.

**[M] 5-minute coverage on 6 Dec 2026** (`intraday_bars`, interval `5m`):

| Source | Trading days | First → last | Bars | Stocks |
|---|---|---|---|---|
| NSE (recorded) | 2 | 2026-11-20 → 2026-12-02 | 38,415 (2,620 marked partial) | 1,092 |
| Yahoo (backfill) | 70 | 2026-08-24 → 2026-12-04 | 4,871,937 | 1,259 |

- **[R] NSE bars depend on the backend running.** The recorder is called from the live feed inside the backend process
  (`prices/live.py` L338-340), so NSE bars accrue only on days the backend runs during market hours (09:15–15:30).
- **[R] Bars are written as they form.** Each minute the recorder **upserts** the forming 5-minute bar into
  `intraday_bars` (`technical/bollinger/recorder.py` L91-97, `on conflict … do update set … source = 'NSE'`). A
  recorded NSE bar therefore replaces a Yahoo bar for the same slot.
- **[R] Who is recorded:** only the intraday universe, Nifty 500 plus watched stocks (`bollinger/universe.py`). Stocks
  outside it have no intraday bars until they are opened. Opening one in the Bollinger or MTF screens backfills about
  60 days from Yahoo and adds it to the watch list (`routes/technical/bollinger.py` L38, `routes/technical/mtf.py`
  L110).

## 2. Zerodha Kite Connect
- **[D] Endpoint:** `GET /instruments/historical/:instrument_token/:interval`.
  - Intervals: `minute`, `3minute`, `5minute`, `10minute`, `15minute`, `30minute`, `60minute`, `day`.
  - Each candle is `[timestamp (e.g. 2017-12-15T09:15:00+0530), open, high, low, close, volume]`, with optional `oi`.
  - Parameters `from`/`to` (`yyyy-mm-dd hh:mm:ss`), `continuous`, `oi`.
  - The page says the data is "archived … spanning back several years". It does not state the days-per-request limits
    or whether prices are adjusted.
  - https://kite.trade/docs/connect/v3/historical/
- **[D] Rate limits:** "Historical candle | 3req/second"; "Quote | 1req/second".
  https://kite.trade/docs/connect/v3/exceptions/
- **[D] WebSocket:** "up to 3000 instruments on a single WebSocket connection"; "upto 3 websocket connections" per API
  key. Modes ltp, quote and full; quote and full carry day OHLC and volume. Ticks are prices, not candles.
  https://kite.trade/docs/connect/v3/websocket/
- **[D] Cost:**
  - "₹500 per month per API key"; "Both historical and live market data are included at no additional cost".
  - The free Personal API "does not include live market data or historical data".
  - From October 2026, monthly brokerage of ₹2,000 or more earns 500 Developer Credits.
  - https://support.zerodha.com/category/trading-and-markets/general-kite/kite-api/articles/historical-data-and-live-market-data-payment-plan
- **[S] Per-request range** (Kite forum, staff replies): minute 60 days; 3/5/10-minute 100 days; 15/30-minute 200 days;
  60-minute 400 days; day 2,000 days. Minute data from about 2015. One user reported a 35-day minute limit, so this
  needs testing on your account.
- **[R] The app today:** `portfolio/kite_connect.py` is read-only, `/quote` only, used when an admin has a valid daily
  token. No historical call exists. The access token has to be renewed by logging in each day
  (`portfolio/kite_connect.py`, `/api/portfolio/broker/kite/*`).
- **[A] Corporate-action adjustment** of Kite candles is not stated in the documentation. It needs an account test on a
  stock with a recent split.

## 3. DhanHQ
From the official documentation export, https://docs.dhanhq.co/docs-export.md (the HTML pages render client-side):
- **[D] Intraday:** `POST https://api.dhan.co/v2/charts/intraday`.
  - Intervals 1, 5, 15, 25 and 60 minutes.
  - "only 90 days of data can be polled at once"; available for the "last 5 years".
- **[D] Daily:** `POST https://api.dhan.co/v2/charts/historical`, "back upto the date of its inception".
- **[D] Response:** parallel arrays of open, high, low, close, volume, open_interest and timestamp (epoch seconds).
  Instruments are identified by Dhan `securityId`, which needs Dhan's instrument master.
- **[D] Rate limits:** Data APIs 5 requests per second and 100,000 per day.
- **[D] Cost:** "Data APIs need an active Data API subscription": ₹499 per month (Data APIs), ₹999 per month (Pro).
  Trading APIs are free.
- **[D] Market quote REST:** up to 1,000 instruments per call. WebSocket per-connection limits were not in the part of
  the export read; they need checking.
- **[A] Adjustment** is not stated; needs an account test.
- **[R] The app today:** `portfolio/brokers.py` reads Dhan holdings and trades with a user token
  (`GET https://api.dhan.co/v2/holdings`, `/v2/trades`, read only). No Dhan market-data (charts) code exists.

## 4. Yahoo Finance (via yfinance)
- **[R] Version:** yfinance 1.7.0 is installed. Its own source (`scrapers/history.py` L117-118, L231-236) says:
  - "Intraday data cannot extend last 60 days";
  - by default `1m` reaches back 8 days, 2–90-minute intervals 60 days, `1h`/`60m` 730 days.
- **[R] Licence note** (github.com/ranaroussi/yfinance): "yfinance is not affiliated, endorsed, or vetted by Yahoo",
  "intended for research and educational purposes", "the Yahoo! finance API is intended for personal use only".
- **[R] In the app:**
  - `bollinger/backfill.py` (5m for 60 days, 60m for 720 days, `auto_adjust=False`);
  - `technical/data/market_data.py` (`auto_adjust=True`, non-session 4H, timestamps cut to dates);
  - `portfolio/intraday_curve.py`.
  - Yahoo rows are 97% of stored intraday bars today [M].
- **Limitations:**
  - unofficial;
  - personal-use terms;
  - short intraday windows;
  - adjustment rules that differ by call;
  - no exchange guarantee.
- **Decision (6 Dec): Yahoo fills the gaps.** Yahoo 5-minute and 1-hour bars cover the days NSE did not record, each
  candle labelled `YAHOO`, never merged with NSE readings inside one candle (`bollinger/candles.py` already keeps
  `source` per candle).
  - The chart reads them with the same split/bonus rule as NSE bars: `backfill.py` stores them with
    `auto_adjust=False`, and factors are applied at read time.
  - The chart must **not** use `technical/data/market_data.py`, whose Yahoo calls use `auto_adjust=True`, which also
    adjusts for dividends.
  - Acceptable while the app is for personal use. Revisit if the app is opened to other people.

## 5. Other providers
- **[R] NSE's own licensed real-time and historical feeds** (paid, through NSE Data & Analytics / authorised vendors).
  These are the legally clean route for redistribution to many users. Pricing and terms are not public and need an
  enquiry. Only relevant if the app becomes a product for others.
- **[A] Other broker APIs** (Upstox, Angel One SmartAPI, Fyers) offer similar candle APIs. The repo already has Upstox
  and Groww connections for the portfolio (read only). Not researched in depth: none offers a clear advantage over Kite
  or Dhan for this need without account-level testing. Listed as an option, not recommended.

## 6. Comparison

| Criteria | NSE MCP | Kite Connect | DhanHQ | Yahoo (yfinance) | NSE licensed feed |
|---|---|---|---|---|---|
| Live LTP | Yes, snapshots refreshed every minute [T] | Yes, `/quote` and WebSocket [D] | Yes, REST quote and WebSocket [D] | Delayed quotes (unofficial) | Yes (licensed) |
| Streaming / WebSocket | No | Yes: 3,000 instruments × 3 connections per key [D] | Yes; limits not verified | No | Yes |
| 1-minute OHLCV | **No** [T] | Yes, `minute` [D] | Yes, 1 [D] | 8 days back [R] | Yes (licensed) |
| 5-minute | No | Yes [D] | Yes [D] | 60 days [R] | Yes |
| 15-minute | No | Yes [D] | Yes [D] | 60 days [R] | Yes |
| Hourly | No | Yes, 60minute [D] | Yes, 60 [D] | 730 days [R] | Yes |
| Daily | Yes, 5 years [T] | Yes [D] | Yes, since listing [D] | Yes | Yes |
| Historical intraday depth | None | "several years" [D]; about 2015 for minute [S] | 5 years [D] | 8–730 days [R] | Depends on licence |
| Historical daily depth | 5 years [T] | about 2,000 days per request [S] | Since listing [D] | Long | Long |
| Full NSE equity coverage | Yes, 7,117 symbols [T] | Yes, via instrument tokens [D] | Yes, via security IDs [D] | Most; symbol gaps possible | Yes |
| Volume | Yes, daily [T] | Yes [D] | Yes [D] | Yes | Yes |
| Corporate-action adjustment | No; factors via `get_corporate_actions` [T] | Not stated [D]; needs testing | Not stated [D]; needs testing | `auto_adjust` option (Yahoo's own method) | Licence-dependent |
| Rate limits | NSE stalls bursts (~1 min); app paces 1.5 s [R] | Historical 3 per second [D] | 5 per second, 100,000 per day [D] | Unpublished; throttling seen | Licence |
| Cost | Free [T] | ₹500 per month per key [D] | ₹499 or ₹999 per month [D] | Free | Paid, on enquiry |
| Commercial-use limits | NSE terms apply; not read [S] | Broker API for the account holder's own use; redistribution terms not read [A] | Same as Kite [A] | "Personal use only" [R] | Licence defines |
| Reliability | Throttling and hangs noted in `.claude/skills/mcp-retrieval` [R] | Daily login token; 3 per second | Token; 100,000 per day | Unofficial, can break | High |

## 7. One-minute conclusion
- **NSE MCP:** no 1-minute (or any intraday) candles [T].
- **The app:** has none either. Its 5-minute candles are reconstructed from minute snapshots [R].
- **Genuine 1-minute OHLCV** needs a broker data API (Kite Connect, ₹500 per month, or Dhan Data API, ₹499 per month)
  or a licensed NSE feed.
- **Yahoo** gives 1-minute bars for the last 8 days only, under personal-use terms.
- **Decision (6 Dec):** 1-minute is out of scope. 5-minute is the finest timeframe.

## 8. Recommendation [Rec] (revised 6 Dec to the decisions in §0)
**No new provider, no new stored market data.**

| Job | Source | How |
|---|---|---|
| Daily stock history | **NSE**, as today: bhavcopy files, MCP gap-fill (`price_bars_daily`) | Read as stored; split/bonus factors applied at read time (§8.2) |
| Index and sector history | **NSE** index file (`index_bars_daily`), daily | Official index levels; never an average of member prices. No intraday index bars (no source without a broker) |
| Intraday history, 5M base | **Existing `intraday_bars`: NSE-recorded first, Yahoo fills days without NSE bars** | Read through `bollinger/candles.py`; one source per candle, labelled; 10/15/30/45M and 1H/2H/4H aggregated on request |
| The candle being formed | **Existing live feed** (`prices/live.py` → `recorder.py` upsert every minute; live provisional daily row) | Already written by the existing system; the chart re-reads its last candles every 60 s. Nothing new is stored |
| Corporate actions | **NSE**, as today (`nse_corporate_actions`) | Factors for read-time adjustment |
| Instrument mapping | `stocks` table only | No broker tokens needed |

**Kite Connect or Dhan** would only be needed for exact exchange intraday candles, 1-minute data or intraday index bars.
That is not planned (§2–§3 kept for reference).

### 8.1 Checks on read (computed each time, not stored)
- **OHLC sanity:** low ≤ open, close ≤ high; volume ≥ 0. A candle failing this is shown and flagged, never corrected.
- **Session and grid:** IST, 09:15–15:30 on an NSE trading day (`markets/daily/session.py`), aligned with
  `bollinger/sessions.py::bucket`. Holidays and weekends produce no candles.
- **Gaps:** expected 5-minute slots missing from both NSE and Yahoo are shown as gaps, never interpolated.
- **Partial and provisional:** NSE bars marked `partial` (volume unknown) and the forming candle (`complete = False`)
  are drawn as provisional, as the Bollinger chart does today.
- **Source label** on every candle (NSE, YAHOO, NSE (live)) and a source summary for the visible range.
- **Price gaps over 20%:** shown with the matching corporate-action marker if one exists, otherwise flagged.

### 8.2 Price adjustment rule (handled carefully)
**[R] How prices are adjusted today:**
- **Daily writers:**
  - `prices/nse_stocks.py`, the main daily path, writes `open/high/low/close` already scaled by NSE split and bonus
    factors. It sets `adj_close = close`: dividends are not adjusted (L21, L158).
  - `ingestion/nse_mcp/history.py::adjust`, the MCP gap-fill path, scales `close` for splits and bonuses but **folds
    dividends into `adj_close`** (L5, L62).
  - `prices/live.py` writes the provisional day with `adj_close = close` (L251).
- **Intraday:** `intraday_bars` is stored unadjusted. `bollinger/candles.py::_adjust` applies split and bonus factors
  at read time.
- **Yahoo:**
  - `bollinger/backfill.py` stores Yahoo intraday with `auto_adjust=False`;
  - `technical/data/market_data.py` uses `auto_adjust=True` (dividend-adjusted);
  - the old `prices/yahoo.py` writer stored Yahoo's dividend-adjusted Adj Close in `adj_close` (L3-4, L51; no longer
    called).

**[R] Who reads which column:**
- **`close` only:** the Bollinger and MTF candles (`bollinger/candles.py::daily_rows`) and the trendline route.
- **`adj_close`:**
  - Stage analysis (`stages/runner.py` L33, `stages/indicators.py`, scaled by adj_close / close);
  - the opportunity structure job (`opportunities/structure_job.py` L59-70);
  - `technical/data/stored_bars.py`;
  - market breadth and structure (`markets/structure/breadth.py` L25-30, `view.py` L110);
  - portfolio analysis (`portfolio/analysis.py` L83);
  - `fundamental/framework/price_stats.py` L96;
  - `/api/prices/stock`.

**[M] Measured 6 Dec 2026:**
- `price_bars_daily` holds only `NSE` (2,494,311) and `live_nse` (90) rows.
- **0 rows have `adj_close ≠ close`.**
- So today every reader sees the same split/bonus-adjusted, dividend-unadjusted prices.

**The risk is latent.** If the MCP gap-fill path writes rows for a stock (it does so for stocks the daily files don't
cover), those rows get a dividend-adjusted `adj_close`. From then on:
- Stage, opportunities, breadth and portfolio would see dividend-adjusted prices for that stock;
- Bollinger, MTF and the chart would not.

That is the inconsistency to guard against.

**[Rec] One rule for the chart:**
- **Daily:** stored `open/high/low/close` as written by `prices/nse_stocks.py`, already split/bonus-adjusted.
  **Never `adj_close`.**
- **Intraday:** stored bars × NSE split/bonus factors at read time (`bollinger/candles.py::_adjust`).
- **Dividends are never adjusted.**
- The chart never calls `technical/data/market_data.py`.

**[Rec] Roadmap Phase 1, careful and mostly read-only:**
- A test asserting `adj_close = close` for every `NSE` and `live_*` row. It fails the day a dividend-adjusted row
  appears.
- A guard test that no chart module reads `adj_close` or imports `market_data`.
- A test that chart candles equal `bollinger/candles.candles()` for the same stock and timeframe.
- A report listing the `adj_close` readers above.

Making the MCP gap-fill path write `adj_close = close` (or changing which column the Stage, opportunity, breadth and
portfolio code reads) is a **code and data change in existing screeners**. It needs its own approval and is not part of
the chart work.
Split by job, with as few providers as possible. Each source writes its own `source` value, and no series silently
mixes sources.

## 9. Open questions
These are carried into `TRADINGVIEW_OPEN_DECISIONS.md`:
1. Whether the MCP gap-fill path should stop folding dividends into `adj_close`. 0 rows are affected today [M], so this
   only prevents a future inconsistency. It is a change to an existing ingestion module, with its own approval.
2. The NSE terms of use for MCP and website data if other people use the app (accounts exist).
3. **Decided 6 Dec: the chart universe is every NSE stock the app tracks** (`stocks`, 2,624).
   - Intraday comes on demand on first open, as the Bollinger and MTF routes already do; recording all stocks remains
     decision D13.
   - Intraday bars cover 1,276 stocks today [M].
4. **Decided 6 Dec: the backend stays live** every trading day, so NSE bars accrue each session.
