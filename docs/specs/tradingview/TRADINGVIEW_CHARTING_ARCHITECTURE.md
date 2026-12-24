# TradingView-style workspace — charting architecture

6 Dec 2026. Labels as in `TRADINGVIEW_AUDIT_CURRENT_STATE.md`. Nothing here is implemented. Package installs, new
tables and new endpoints are proposals for later phases, each needing your approval.

---

## 1. Chart library comparison

| | Existing SVG charts | TradingView Advanced Charts | TradingView Lightweight Charts | Highcharts Stock | Apache ECharts |
|---|---|---|---|---|---|
| What it is | Hand-written SVG per screen [R] | Full charting platform (download and host; you supply the datafeed) [D] | Rendering library (canvas) [D] | Charting library with a "Stock Tools" GUI [D] | General charting library [D] |
| Candles, OHLC, line, area, baseline | Candles only [R] | Yes, many types [D] | Candlestick, Bar, Line, Area, Baseline, Histogram [D] | Yes [D] | Candlestick (K-line), line, area |
| Zoom, pan, crosshair | Crosshair only [R] | Yes | Yes (built in) | Yes | Yes (`dataZoom`) |
| Indicator panes | Fixed panes per chart [R] | Yes, "100+ technical indicators" [D] | Panes supported (v5.x) [D]; indicators computed by us | Indicators module (`indicators-all.js`) [D] | Computed by us |
| Drawing tools | One manual trendline [R] | "110+ smart drawing tools" [D] | **None built in**: "series primitives" = "a drawing tool, annotation, or overlay" you build [D] | Stock Tools toolbar with annotations (`annotations-advanced.js`) [D] | None built in |
| Licence | Ours | "Free", "you can use the library on public websites only" [D]; application and attribution required; personal or paywalled use excluded [S] | Apache-2.0; must credit TradingView with a visible link (`attributionLogo`) [D] | Free for personal, non-commercial use under the EULA; commercial from about USD 366 per seat plus Stock USD 366 [D]/[S] | Apache-2.0 [D] |
| Fit with this app | — | **Likely ineligible.** The app is behind a sign-in (`auth`), not a public website [R]/[A]. Would need an application to TradingView | Good: small, React-friendly, our data stays ours. Drawing tools are our work | Good feature fit; licence depends on how the app is used (several accounts exist) | Weak for trading interactions |

**Decided 6 Dec: Lightweight Charts v5** as the engine for the new workspace:
- no licence risk beyond visible attribution;
- canvas performance for long histories;
- panes for indicators;
- a plugin API (series and pane primitives) for drawings and pattern markers.

**The cost is building the drawing tools ourselves.** The existing `TrendlineChart.tsx` manual line (two draggable
handles, saved through the API) is the working pattern to generalise.
- **Rough size, no time estimate** (the brief forbids estimating without evidence):
  - one primitive class per tool family: lines/rays, horizontal/vertical, channel, rectangle, Fibonacci, text, arrow,
    measure;
  - plus a shared selection/drag/edit controller and a persistence layer.
- **Attribution:** the TradingView attribution link (`attributionLogo`) stays visible on every chart, as the
  Apache-2.0 NOTICE requires.

The existing SVG charts stay as they are. The new workspace is added beside them; nothing is replaced in early phases.

## 2. Placement in the app (agreed scope)
- **Phase 4 (first visible step):** a new **"Chart" tab** in `pages/technical/TechnicalScreener.tsx`. A stock search
  opens one stock.
- **Then:** an **"Open in chart"** button in `BollingerDetail`, `MtfDetail` and `OpportunityDetail`, passing the
  stock and timeframe; and row clicks in `TVScreenerPage`, which open nothing today.
- **Later (separate phase):** the chart becomes openable from any page.
  - `StockGlance`'s drawer gets "Open chart" through the existing `openOnPage` mechanism (`shared/components/StockGlance.tsx`
    L151/L183, `App.tsx:97-99`).
  - No page-specific chart code is needed elsewhere.

## 3. Architecture

```
frontend/src/pages/technical/chart/          (new)
  ChartWorkspace.tsx      toolbar: symbol, timeframe, chart type, indicators, drawings, layouts
  engine/                 Lightweight Charts wrapper: series, panes, crosshair, time scale
  drawings/               primitives (trendline, ray, h/v line, channel, rect, fib, text, arrow, measure)
  indicators/             registry of indicator definitions (id, inputs, panes, style) → backend series
  chartApi.ts             typed calls to /api/technical/chart/*
backend/app/technical/chart/                 (new)
  candles.py              thin wrapper: reuse app/technical/bollinger/candles.py + sessions.py; adds 45M and `since`
  indicators.py           registry mapping ids → existing engines (plugins, mtf, bollinger, stages, trendlines)
  patterns/               candlestick + chart patterns (later phase)
  store.py                drawings, layouts, templates (per user)
backend/app/routes/technical/chart.py        (new, under /api/technical/chart)
```

### 3.1 Responsibilities
- **Backend: candles.**
  - One service, reusing `bollinger/candles.py` (session-aligned aggregation, read-time split/bonus adjustment, `done`
    and `partial` flags).
  - The Yahoo intraday path in `technical/data/market_data.py` is not used by the workspace.
- **Backend: indicators.**
  - Every indicator that a screener also uses is computed by the screener's engine, so chart values equal screener
    values: RSI and MACD from `technical/indicators/plugins` and `mtf`; Bollinger from `bollinger/engine.py`; Stage
    from `stages`; trendlines from `trendlines/engine.py`.
  - New indicators (Supertrend, ADX, Stochastic, ATR channel, VWAP and so on) get **one** implementation in
    `technical/indicators/plugins/`.
  - The duplicate `sma`/`ema`/`atr` in `opportunities/structure.py`, trendlines and stages are left untouched (no
    screener changes). The chart uses the plugin versions, and a test checks they agree with those copies.
- **Frontend: derived views only.**
  - Chart types computed from the returned candles: hollow candles, Heikin Ashi, line, area, baseline, OHLC bars.
  - Drawings and the measurement tool, computed from candle values (time and price), not pixels.
  - Renko and other non-time chart types need brick rules and are a later option.
- **Backend: patterns (later phase).** They reuse trendline pivots, breakout and Stage logic where they overlap.

### 3.2 Proposed endpoints
New and additive; no existing endpoint changes.
- `GET /api/technical/chart/{symbol}/candles?tf=&to=&limit=&since=`. Returns:
  - candles `{t, o, h, l, c, v, done, partial, src}`;
  - `adjusted: "split_bonus"`;
  - corporate-action markers;
  - session metadata.
  - Paged backwards by `to`. With `since`, it returns only candles at or after that time, for the 60-second refresh
    (§3.4).
- `GET /api/technical/chart/{symbol}/indicators?tf=&to=&limit=&specs=[…]` returns a series per indicator instance.
- `GET/PUT/DELETE /api/technical/chart/drawings?symbol=&tf=` for the current user.
- `GET/PUT /api/technical/chart/layouts`, `…/templates` for the current user.

### 3.3 Timeframes and aggregation

| Timeframe | Source | Rule |
|---|---|---|
| 5M (finest; decision 6 Dec) | Existing `intraday_bars`: NSE-recorded first, Yahoo fills the gaps | One source per candle, labelled; recorded NSE bars replace Yahoo for the same slot (`recorder.py` upsert) |
| 10M, 15M, 30M, 1H | From 5M | Existing `candles.py::aggregate` |
| 45M | From 5M or 15M | 09:15 + k×45. 375 minutes ÷ 45 leaves the last bucket 15:00–15:30 short (marked) |
| 2H, 4H | From 1H | Existing rules: 4H = 09:15–13:15, 13:15–15:30 |
| 1D | `price_bars_daily` (NSE) | — |
| 1W, 1M (month) | From 1D | Weeks start Monday (existing); months by calendar |

- **Aggregation:** O = first open, H = max high, L = min low, C = last close, V = sum.
- **Boundaries:** buckets never cross a session or a holiday (already true in `sessions.py`).
- **Storage: no new market data is stored** (decision 6 Dec). The chart reads the existing tables, unchanged:
  - `price_bars_daily`;
  - `intraday_bars`, as kept today: Yahoo 5-minute about 60 days, NSE 5-minute about 80–90 days (`maintain.py`),
    1-hour from Dec 2023;
  - `index_bars_daily`.

  Every higher timeframe is computed at read time, as today.
- **Universe (decided 6 Dec): every NSE stock the app tracks** (`stocks`, 2,624).
  - Daily, weekly and monthly are available for all of them now.
  - Intraday: Nifty 500 is always recorded. For any other stock, opening it in the chart triggers the existing
    on-demand step the Bollinger and MTF routes already use (`routes/technical/bollinger.py` L38,
    `routes/technical/mtf.py` L110): about 60 days of Yahoo 5M and 60M are fetched at once, and the stock joins
    `bb_intraday_watch`, so the recorder records it from the next minute.
  - Recording every stock all the time is the alternative (open decision D13).
- **Live (decided 6 Dec):** the backend stays running every trading day, so NSE-recorded bars accrue each session and
  Yahoo is only needed for older days.

### 3.4 Real-time forming candle (nothing new stored)
**[R] The existing live feed already keeps the forming candle current:**
- **5-minute bar:** every minute during the session, the recorder upserts the forming 5-minute bar into
  `intraday_bars` (`technical/bollinger/recorder.py` L48-97, called from `prices/live.py` L338-340).
- **Daily row:** the live feed writes today's provisional daily row (`source = live_nse` or `live_kite`,
  `prices/live.py` L251).
- **Status:** `bollinger/candles.py` already returns both, with `complete = False` until the bucket ends
  (`sessions.complete`), plus the `partial` flag.

**[Rec] The chart mimics the live market by re-reading, not by storing:**
- While NSE is open, the chart calls `…/candles?tf=&since=<start of the last candle>` every **60 seconds**, the feed's
  own cadence. It replaces the last candle (and appends one when a new bucket starts).
- This works on any timeframe, because the server aggregates the forming 5-minute bars with the same `aggregate()`
  rules.
- Outside market hours, or when the backend's live feed is off, there is no polling. The chart shows "Closed" or
  "Live feed off" from the existing `GET /api/prices/live` (`routes/markets/prices.py` L23-28, the feed's `state`:
  `running`, `market_open`, `updated_at`).
- The forming candle is drawn as provisional (hollow, dashed), as `BollingerChart.tsx` already does.
- Indicators are recomputed on the same request (the window plus warm-up). No values are cached or stored.

### 3.5 Price adjustment rule
Full evidence is in `TRADINGVIEW_DATA_PROVIDER_RESEARCH.md` §8.2.
- **Daily:** the stored `open/high/low/close` of `price_bars_daily` (already split/bonus-adjusted by
  `prices/nse_stocks.py`). **Never `adj_close`.**
- **Intraday:** each stored day is moved to its own daily close's basis at read time, and volume is scaled by NSE's split/bonus factors (`bollinger/candles.py::_adjust`). Yahoo restates intraday prices after a split, so stored days are on either basis and a factor alone adjusted some twice (KMEW, 24 Dec 2026).
- **Dividends:** never adjusted.
- **Never use `technical/data/market_data.py`:** it reads Yahoo with `auto_adjust=True`, which adjusts for dividends.
- **Tests lock it in:**
  - no chart module reads `adj_close` or imports `market_data`;
  - chart candles equal `bollinger/candles.candles()`;
  - every NSE and live row has `adj_close = close` (0 rows differ today [M]). This test catches the latent MCP
    gap-fill inconsistency the day it appears.

## 4. Data model
**No new market-data tables.** The only new tables hold your own chart work, per user (decision 6 Dec):

| Table | Purpose | Primary key | Indexes | Query pattern | Retention |
|---|---|---|---|---|---|
| `chart_drawings` (new) | user drawings | id; unique (user_id, stock_id, tf_scope, id) | (user_id, stock_id) | load all for a stock | until deleted |
| `chart_layouts` (new) | named layouts (symbol, tf, chart type, indicator instances, panes) | (user_id, name) | user_id | load on open | until deleted |
| `indicator_templates` (new) | named indicator sets | (user_id, name) | user_id | apply to any stock | until deleted |

Existing tables are unchanged, retention included: `price_bars_daily`, `intraday_bars`, `index_bars_daily`,
`nse_corporate_actions`, `trendline_manual`.

**Not needed:**
- a 1-minute table;
- a broker instrument map;
- a stored data-quality table (quality badges are computed on read);
- an indicator cache;
- Redis or TimescaleDB.

**Drawing object:** `{id, user_id, stock_id, tf_scope ('all' | '1D' | …), kind, points: [{t, p}], style, text,
locked, created_at, updated_at}`.
- Points are candle time plus price, never pixels.
- So a drawing renders on any timeframe whose range includes its times (`tf_scope='all'` for cross-timeframe lines).

`trendline_manual` stays as it is for the Trendline page. A later step can show its line in the workspace as a
read-only drawing.

Postgres already holds about 10 million intraday rows at about 191 bytes each [M]. Range queries on the composite key
`(stock_id, interval, bar_start)` serve the chart.

## 5. Persistence and users
- Every drawing, layout and template is **per user** (`auth` already gives `user_id`). This differs from today's
  shared `trendline_manual`.
- Saving is debounced, and a version field guards against two tabs overwriting each other.

## 6. Performance and storage
**New storage:** user content only (drawings, layouts, templates): kilobytes per user. No market data.

**Why 1-minute storage was dropped** (estimate kept for the record; about 200 bytes per row as measured [M], 248
trading days, 375 one-minute bars a session):
- 1-minute for one year: about 14 GB for 750 stocks, 49 GB for 2,624.
- Five years: about 70 GB and 244 GB.
- It would also need a paid broker API.

**Querying:**
- The chart asks for the visible window plus a margin (`limit` about 500–1,500 candles) and pages backwards on scroll.
- Indicators are computed on the window plus their warm-up (for example 200 bars for SMA 200), on every request,
  never cached.
- The 60-second live refresh asks only for candles since the last one (§3.4). That's one small query per open chart a
  minute.
- Target, to be measured in Phase 4: under 300 ms server time for 1,500 candles with 5 indicators. If a target is
  missed, it is measured first; a cache is added only with your approval.

**Data freshness and outages:**
- Intraday history is as complete as the stored bars: NSE when the backend ran, Yahoo otherwise.
- Gaps are shown, never filled.
- If the live feed is off during market hours, the chart says so instead of showing stale candles as live.

## 7. Risks
- **Licence:** Advanced Charts likely ineligible (non-public site). Highcharts commercial if not personal use.
  Lightweight needs visible attribution.
- **Data:**
  - 5-minute is the finest timeframe (decision).
  - NSE-recorded bars are approximations built from minute readings, and exist only for days the backend ran (2 days
    so far). Yahoo fills the rest (97% of today's intraday rows).
  - Price adjustment is consistent today (0 rows differ) but has a latent gap: the MCP gap-fill path folds dividends
    into `adj_close`, which Stage, opportunities, breadth and portfolio read. Guarded by tests (§3.5).
- **Effort:** drawing tools and pattern recognition are the largest custom work.
- **Consistency:** three copies of SMA/EMA/ATR exist today. Chart and screeners must use one definition per
  indicator, or their numbers will differ.
