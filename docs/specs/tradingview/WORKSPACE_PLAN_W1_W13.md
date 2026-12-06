# Plan: a full TradingView-style chart workspace, every option in the screenshots (W1–W13)

## Context
Phases 0–10 of the chart workspace are built on the branch `tradingview-workspace`:
- 11 timeframes and 7 chart types;
- 29 indicators and 13 drawing tools;
- patterns, sector and index charts;
- layouts and replay.

You sent 35 TradingView screenshots and asked for the same options everywhere, planned first and built in phases. That covers chart exploration, every drawing tool, every indicator, chart types, email alerts, replay, the right-hand panels and the other screens for a stock (news, filings and so on). Fundamentals come last. You also asked that scrolling over the right-hand price axis stretch or squeeze prices.

This plan replaces the old Phase 11. Its two items, opening the chart from any page and screener signals on the chart, move into W1.

What I checked:
- **What the app already has** (data and code inventory):
  - statements: Screener annual P&L, balance sheet and cash flow (~12 years), and quarterly P&L only;
  - statistics and analyst forecasts (consensus, targets, EPS estimates and revisions);
  - filings with links (decks, transcripts, results, annual reports), and news per stock;
  - the results calendar, and NSE corporate actions with dividend amounts.
- **What it doesn't have:**
  - options or F&O data;
  - which ETFs or funds hold a stock, and corporate bonds;
  - alerts or email sending;
  - watchlists, apart from the Stage page's.
- **The chart library (Lightweight Charts 5.3)** supports:
  - setting the price axis range, which gives scroll-to-scale;
  - log, percent and indexed-to-100 scales, and inverted scales;
  - custom series (needed for Renko, Kagi and volume profiles);
  - screenshots, and moving series between panes.

## Your answers (7 Dec)
1. **Alert email:** Gmail with an app password. You add `SMTP_USER` and `SMTP_APP_PASSWORD` to `backend/.env` yourself; I never write `.env`.
2. **AI features you start yourself** (AI range, "Alert me when…"): free models only, Groq or Gemini. These features are pinned to the free models whatever `LLM_PRIMARY` says, the same way the scheduled jobs are.
3. **Technical ratings:** counts only, no buy or sell words.
4. **Phase flow:** stop after each phase. I report and wait for your go-ahead before the next.

## Rules that stay in force
- **Stored data:** no new market data. Only things you make are stored: watchlists, alerts and alert history, settings, notes, images, scripts. Candles, indicators and the option chain are computed or read when asked.
- **Prices:** 5-minute is the finest timeframe, NSE comes first, and prices are adjusted for splits and bonuses. The **ADJ** button (dividend-adjusted view) is off by default. When on, it is worked out at read time from NSE's dividend amounts (`nse_corporate_actions.dividend_per_share`), never from `adj_close`, and is labelled. Screeners are unaffected.
- **No recommendations:**
  - Technical "ratings" show counts, e.g. "9 of 15 oscillators bullish", not Buy or Sell labels.
  - The strategy tester shows past results with a "not a forecast" note.
  - Analyst consensus is shown as third-party data with its source.
- **No orders:** no BUY/SELL, Trade or order-placing controls. Brokers stay read-only.
- **AI:** scheduled jobs never use Claude. The chart's AI features use the free models only (your answer 2); a test confirms no Claude call is made.
- **Visual identity:** our own icons and names, no TradingView logos or branding.

## Phases (each phase is one commit, with the same checks as before)

**W1. Chart frame and navigation**
- **Top bar:** symbol search, compare or add any symbol (stocks too, not only indices), interval menu with your own intervals (multiples of 5M, 2D/3D, 2W, 3M/6M/12M), chart-type menu, Indicators, Alert, Replay, undo/redo, layout menu and save, quick search, settings, fullscreen, screenshot (the library's `takeScreenshot`).
- **Left tool rail:** collapsible groups, like the screenshots.
- **Right icon strip** (each panel arrives in its phase): watchlist and details, alerts, object tree, AI, technicals, calendar, news, notifications, chat (the app's AI Assistant), app pages, help and shortcuts.
- **Bottom bar:** range buttons 1D 5D 1M 3M 6M YTD 1Y 5Y All, go to date, IST clock, **ADJ** button, and the % / log / auto price-scale buttons.
- **Price axis:**
  - **The mouse wheel over the axis stretches or squeezes prices**, anchored at the pointer (`priceScale().setVisibleRange`).
  - Dragging scales, double-clicking resets.
  - A right-click scale menu: auto, lock price to bar ratio, regular / percent / indexed to 100 / log, invert, scale labels, move scale left.
  - The symbol name on the last-price label, plus a countdown to the bar's close.
- **Legend:** status line (symbol, interval, exchange, market open or closed, OHLC, change, volume), and per-indicator buttons to hide, open settings or remove it.
- **Events on the time axis:** earnings E (results calendar), dividends D, splits and bonuses S (NSE corporate actions). Hovering shows the detail.
- **Settings dialog:** symbol colours, status line, scales, canvas (background, grid, crosshair, watermark), events. Saved per user.
- **Keyboard shortcuts**, matching the screenshots' hints: Alt+T trendline, Alt+H horizontal line, Alt+J horizontal ray, Alt+V vertical line, Alt+C crossline, Alt+F fib, Alt+Shift+R rectangle, and so on.
- **Old Phase 11:**
  - "Open chart" in the stock glance drawer and on every screener row;
  - screener signals drawn on the chart: Stage, trendline lines, Bollinger and MTF flags;
  - a consistency test that screener numbers equal the chart's.

**W2. Chart types** (Lightweight Charts built-in series where they exist, custom series otherwise):
- **Built-in series:** Bars, Candles, Hollow candles, Volume candles, Line, Line with markers, Step line, Area, HLC area, Baseline, Columns, High-low, Heikin Ashi.
- **Built from closes (custom series):** Renko (ATR or fixed box), Line break, Kagi, Point & figure, Range bars.
- **From 5-minute volume (approximate, labelled):** TPO (time price opportunity, intraday sessions) and Session volume profile.
- **Volume footprint: not built.** It needs bid/ask trades inside each candle; NSE's minute readings don't carry them.

**W3. Drawing engine and the first ~45 tools**
- **Engine refactor:** each tool becomes one entry in a registry (render, hit test, handles, points needed, style). That replaces the five switch statements.
  - Any number of points, with handles for all of them.
  - Fills, dashes, levels and fonts in the style.
  - The backend's list of allowed kinds and its checks are extended.
- **Pointer modes:** Cross, Dot, Arrow, Demonstration (click ripples), Eraser (click to delete), Values tooltip on long press.
- **Magnet:** weak or strong (snap to O/H/L/C), and snap to indicators.
- **Rail tools:** Stay in drawing mode, Zoom in (drag a box) and Zoom out, Measure (ruler).
- **Menus:**
  - Lock: drawings, indicators, all.
  - Hide: drawings, indicators, positions, all.
  - Remove: drawings, indicators, both, with "always remove locked".
- **Object tree:** every drawing and indicator, with show/hide, lock, delete and order. Undo/redo for drawings.
- **Lines:** Trendline, Ray, Info line, Extended line, Trend angle, Horizontal line, Horizontal ray, Vertical line, Crossline.
- **Channels:** Parallel channel, Regression trend, Flat top/bottom, Disjoint channel.
- **Measurers:** Price range, Date range, Date and price range.
- **Arrows:** Arrow marker, Arrow, Arrow mark up, Arrow mark down.
- **Brushes:** Brush, Highlighter.
- **Shapes:** Rectangle, Rotated rectangle, Path, Circle, Ellipse, Polyline, Triangle, Arc, Curve, Double curve.
- **Text and notes:** Text, Note, Price note, Pin, Table, Callout, Comment, Price label, Signpost, Flag mark.
- **Content:** Image (uploaded to the app's MinIO, kept per user), Idea (a private note pinned to the chart).
- **Emoji, stickers and icons** (the smiley button).

**W4. Drawing tools, the rest**
- **Pitchforks:** Pitchfork, Schiff, Modified Schiff, Inside.
- **Fibonacci:** Fib retracement, Trend-based fib extension, Fib channel, Fib time zone, Fib speed resistance fan, Trend-based fib time, Fib circles, Fib spiral, Fib speed resistance arcs, Fib wedge, Pitchfan. Levels editable.
- **Gann:** Gann box, Gann square fixed, Gann square, Gann fan.
- **Patterns:** XABCD, Cypher, Head and shoulders, ABCD, Triangle pattern, Three drives. Each shows its ratios.
- **Elliott waves:** Impulse (1-2-3-4-5), Correction (A-B-C), Triangle (A-B-C-D-E), Double combo (W-X-Y), Triple combo (W-X-Y-X-Z).
- **Cycles:** Cyclic lines, Time cycles, Sine line.
- **Forecasting:**
  - Long position and Short position: entry, target and stop, with risk/reward. These are drawings only, never orders.
  - Position forecast, Bars pattern (copy bars forward), Ghost feed (draw imagined bars), Sector.
- **Volume-based:** Anchored VWAP, Fixed range volume profile, Anchored volume profile.

**W5. Indicators I: the indicator dialog and the full built-in list**
- **Dialog:** search, and tabs as in the screenshots:
  - Favorites;
  - My scripts (W6);
  - Technicals, with sub-tabs Indicators / Strategies / Profiles / Patterns / Options;
  - Fundamentals (W13).
- **Per-indicator settings:** inputs, style, visibility per timeframe, and "apply to another indicator" as its source.
- **Data window:** every series' value under the crosshair.
- **New studies.** Formulas are tested against hand values, and the screeners' own where one exists (as now). The 29 already built stay.
  - **Moving averages:** ALMA (Arnaud Legoux), Hull, DEMA, TEMA, Smoothed (SMMA), VWMA, LSMA (least squares), McGinley Dynamic, MA Ribbon, EMA Cross, Envelope, Median, Multi-time-period charts.
  - **Trend:** DMI, Aroon, Aroon oscillator, Vortex, Williams Alligator, Chande Kroll Stop, Volatility Stop, Trend Strength Index, Zig Zag, Linear Regression Channel, Chop Zone, Choppiness Index, Williams Fractals, Pivot Points High Low.
  - **Pivot Points Standard:** Traditional, Fibonacci, Woodie, Classic, DM, Camarilla.
  - **Automatic drawings:** Auto trendlines (from the Trendline Pressure engine), Auto fib retracement, Auto fib extension, Auto pitchfork, Auto key levels (from the existing resistance zones).
  - **Momentum and oscillators:** Momentum, Awesome Oscillator, Ultimate Oscillator, True Strength Index, TRIX, Know Sure Thing, Coppock Curve, DPO, Price Oscillator, Chande Momentum Oscillator, Connors RSI, Fisher Transform, Relative Vigor Index, Relative Volatility Index, SMI Ergodic Indicator and Oscillator, Stochastic Momentum Index, Woodies CCI, Balance of Power, Bull Bear Power, Elder Force Index, Rank Correlation Index, RCI Ribbon, BBTrend, Mass Index.
  - **Volatility:** BB %B, BB Width, Average Daily Range, Historical Volatility, Standard Error, Standard Error Bands.
  - **Volume:** Chaikin Oscillator, Ease of Movement, Klinger Oscillator, Net Volume, Price Volume Trend, Volume Oscillator, TWAP, Visible Average Price, Relative Volume at Time, 52-week high/low.
  - **Breadth, on index charts** (from the existing breadth rules over index members): Advance-decline line, Advance-decline ratio, Advance-decline ratio (bars), Cumulative volume index.
  - **Other:** Correlation Coefficient, Correlation Log, Relative Strength, Performance, Seasonality, Gaps, Moon phases, Trading sessions, Technical ratings (counts only).
  - **Rob Booker set:** intraday pivot points, Knoxville divergence, missed pivot points, reversal, Ziv ghost pivots.
- **Checking the list:** at the start of W5 I compare this list with TradingView's current built-in catalogue and add anything missing.
- **Not built, with reasons:**
  - 24-hour volume: crypto only.
  - Up/Down volume and Cumulative volume delta: need trades inside the candle.
  - Open interest: comes in W12 with the options data.

**W6. Indicators II: profiles, patterns, strategies, my scripts**
- **Profiles** (built from 5-minute or daily volume, marked approximate): TPO, Session TPO, Auto anchored volume profile, Fixed range volume profile, Periodic volume profile, Session volume profile, Session volume profile HD, Visible range volume profile.
- **Patterns tab:**
  - **Chart patterns** (extending the Phase 8 engine): All chart patterns, Bearish flag, Bullish flag, Bearish pennant, Bullish pennant, Cup and handle, Inverted cup and handle, Double top and bottom, Triple top and bottom, Head and shoulders and its inverse, Rectangle, Triangle, Rising and Falling wedge, Elliott wave.
  - **Candlestick patterns:** "All candlestick patterns" plus the full set, from 17 today to about 45. Abandoned baby, Doji star, Dragonfly/Gravestone doji, Harami cross, Kicking, Long upper/lower shadow, Spinning top, Rising/Falling three methods, Rising/Falling window, Up/Downside tasuki gap, On neck, Tri-star, Morning/Evening doji star, Marubozu black/white, and the rest of TradingView's list.
- **Strategies, plus a strategy tester:** performance summary, list of trades, equity curve; history only, labelled.
  - Bar up/down, Bollinger Bands, Bollinger Bands directed, Channel breakout, Consecutive up/down, Greedy, Inside bar, Keltner channels, MACD, Momentum, Moving average crossover, MovingAvg2Line cross, Outside bar, Parabolic SAR, Pivot extension, Pivot reversal, Price channel, RSI, Stochastic slow, Supertrend, Technical ratings, Volty expan close.
- **My scripts:** your own indicators written as a small, safe formula language (e.g. `ema(close,20) - ema(close,50)`), checked on the server and saved per user. No code is executed.

**W7. Alerts**
- **Conditions:** price, any indicator line, or a drawing (trendline, channel, horizontal line).
  - crossing, crossing up, crossing down, greater or less than, entering or exiting a channel, moving up or down by % within N bars.
- **How often:** once, once per bar, once per bar close, every time. Each alert has an expiry.
- **Checking:** the backend checks them every minute while the live feed runs, on the forming candle, or the closed one for "bar close".
- **Notifications:** in-app pop-up and sound, the notifications panel, the alert log, and **email** (method per your answer to the email question below).
- **"Alert me when…":** you type a condition in words; it is turned into a structured alert you confirm before it's saved (model per your answer below).
- **Alerts manager:** list, edit, pause, delete.
- **Stored (yours only):** `chart_alerts` and `chart_alert_events` tables.

**W8. Replay II**
- **Controls:** select bar, play/pause, step one bar, speed 0.1×–10×, the interval to step by (e.g. replay daily while stepping 5M), jump to real time, exit.
- **Changing interval during replay:** the higher-timeframe candle in progress is built only from data up to the replay point, which fixes Phase 10's known issue.
- **Several charts:** all charts in a layout replay to the same moment.

**W9. Watchlists and market panels** (no fundamentals yet)
- **Watchlists:** several named lists, add/remove, columns Last / Chg / Chg% from the live feed, sort, flag colours, and a click to open in the active chart. Stored in a new `chart_watchlists` table. The Stage page keeps its own list.
- **Hotlists:** gainers, losers, most active, 52-week highs and lows (the existing market-movers route and NSE files).
- **Calendar:** results / earnings (the existing results calendar).
  - An economic calendar for India only if an official free source is found; otherwise not shown, with the reason.
- **News stream:** existing `company_news` and `market_news`.
- **Notifications panel** (alert events), and a help panel with shortcuts.

**W10. AI range**
- Choose a date range on the chart. The app works out the facts:
  - the move, the largest days, volume against average, the indicators' state;
  - filings, news, results and corporate actions inside the range.
- Then "Explain this price move", "Find events behind this move", "Analyse technicals in this area" and "Ask about this range…".
- A model only puts those facts into words, never adds numbers, and cites each source. Which model follows your answer to the AI-model question.

**W11. Stock screens I** (from the symbol menu: Chart, Technicals, Seasonals, News, Filings)
- **Technicals:** gauges for oscillators, moving averages and a summary on each timeframe, as counts.
- **Seasonals:** monthly and yearly return tables, and seasonal lines by year.
- **News:** the company's news, newest first.
- **Filings:** by year and quarter, with Slides, Call transcript, Interim report and Earnings call where linked. Annual reports, and an "All / Earnings / Reports / Events" filter.

**W12. Stock screens II**
- **Options:** NSE's live option chain for F&O stocks, read when you open the page, never stored.
  - calls and puts, OI, volume, IV, distance to strike, expiries;
  - a volatility tab;
  - an open-interest indicator on the chart.
  - If NSE's endpoint can't be read reliably, the page says so.
- **Bonds** (the company's listed debt) and **ETFs** (which hold the stock): checked against NSE, SEBI and AMFI files at the start of W12. Built if a free official source exists; otherwise the page shows "no source" and the reason.
- **Community:** your own notes and ideas on the stock, private. TradingView's public community isn't available to the app.

**W13. Fundamentals, last as you asked**
- **Indicator dialog → Fundamentals tabs:** Income statement, Balance sheet, Cash flow, Statistics, Forecasts, each plotted in its own pane as quarterly or annual steps.
  - Values come from the stored Screener, NSE and estimate data.
  - Metrics with no stored source are listed as "not available", e.g. quarterly balance sheet, which Screener doesn't give.
- **Financials page:** statements annual and quarterly, ratios.
- **Forecast page:** price target range, EPS and revenue estimates with revisions, analyst distribution, all labelled with source.
- **Details panel** (right side): price, market status, volume against the 30-day average, the latest news item, key stats (next earnings, market cap, dividend yield, P/E), EPS actual vs estimate chart, performance 1W–1Y, a seasonals mini chart, an income-statement mini chart (annual or quarterly), and "More financials".
- **Price target** indicator.
- **Final check:** every page opens the chart, 20 stocks in a row, the full suite and the export build.

## Not built, and why
- **Trading:** BUY/SELL buttons, "Trade", and hiding "positions and orders" for real orders. The app never places orders.
- **Upsell and ads:** "Get real-time", "Upgrade", the ads. Our data is NSE's live minute feed; there is no paid tier.
- **Publishing:** "Post" to X and publishing ideas publicly. Nothing is posted outside the app.
- **Community scripts:** Editors' picks, Top, Trending, Marketplace, Purchased. There is no source; "My scripts" replaces them.
- **Data we can't get:** Volume footprint, Cumulative volume delta, Up/Down volume (need trades inside each candle) and 24-hour volume (crypto).
- **Other:** intervals under 5 minutes (decision of 6 Dec), and the currency selector (INR only, shown as a label).

## Files touched (pattern; each phase lists its own)
- **Frontend:** `frontend/src/pages/technical/chart/`.
  - New folders: `shell/` (top, left, right and bottom bars), `series/` (custom series), `drawings/tools/*` (one file per tool family), `indicators/dialog/`, `alerts/`, `replay/`, `panels/` (watchlist, details, news, calendar), and `screens/` (Technicals, Seasonals, News, Filings, Options, Financials, Forecast).
  - These change: `engine/ChartView.tsx` (scale, wheel, events), `drawings/useDrawings.ts` and `DrawingsPrimitive.ts` (registry), `chartApi.ts`.
- **Backend:**
  - Extended: `backend/app/technical/chart/studies.py` (studies), `chart/patterns/*`, `chart/store.py` (user content).
  - New: `chart/alerts.py` (with a minute check hooked into `app/prices/live.py` while the feed runs), `chart/strategies.py`, `chart/script.py` (formula language), `chart/screens.py` (reads the existing filings, news, results, estimates and `metric_store`), `ingestion/nse_options.py` (live read, not stored).
  - Routes added in `backend/app/routes/technical/chart.py`.
- **Reused:** `metric_store.get_metric_history`, `NseFilings`, the `documents` table, `company_news`, `analyst_consensus`, `estimate_snapshots`, `results_calendar`, `nse_corporate_actions`, the market-movers route, the breadth functions, the Trendline engine, the structure functions, and `app/llm/client.ask`.
- **New tables (user content only):** `chart_user_settings`, `chart_watchlists`, `chart_alerts`, `chart_alert_events`, `chart_notes`, `chart_images`, `chart_scripts`.

## Checks for every phase (as for Phases 4–10)
- **Code checks:** the type check, `npm run build` and `build:export`, and the full pytest run (without bench settings).
- **Bench browser test** with the network guard: screenshots reviewed, no console errors or tracebacks, no outside calls.
- **New formulas:** each tested against hand-worked values, and against the screener's value where one exists.
- **New tools:** each drawing tool is tested for saving and reloading, including dragging every handle.
- **W7 (alerts):** tested with a simulated feed, plus one real test email.
- **W12 (options):** the option chain is checked against NSE's own page for one stock.
- **Commits:** one per phase, on `tradingview-workspace`. Issues collected for a final report.

## Size and flow
This is about 13 large phases; W3–W6 are the biggest. After each phase I report what was built, the checks and any issues, then wait for your go-ahead. W1 starts first.
