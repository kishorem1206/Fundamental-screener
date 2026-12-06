> Saved 6 Dec 2026. Scope agreed with the user: the chart workspace lives under the **Technical Screener page first**;
> opening it from every page's stock click comes later. The brief below is the user's text, unchanged.

# Project: TradingView-Style Technical Analysis Workspace — Repository Audit and Phased Implementation Roadmap

## Your role

Act as a senior quantitative trading platform architect, market-data engineer, charting-library specialist and full-stack application architect.

I want to evolve my existing Fundamental Screener into a comprehensive TradingView-style technical analysis platform.

This is an existing application. We already have charting functionality somewhere in the frontend. You MUST inspect the current implementation before proposing replacements, redesigns or new libraries.

**This task is strictly an audit, technical research and phased planning exercise. Do not implement anything yet.**

Use Plan Mode. Think through the architecture, inspect the repository, identify dependencies and risks, and prepare a detailed implementation roadmap. Stop and wait for my approval.

---

# 1. Overall objective

I want a TradingView-like charting experience for all stocks in our existing stock universe.

The goal is to make the chart a complete technical analysis workspace rather than a basic price chart with a few indicators.

The experience should eventually support:

- Multiple chart types and candlestick styles.
- Configurable technical indicators.
- Multiple timeframes.
- Multi-timeframe technical analysis.
- Drawing tools and annotations.
- Candlestick pattern recognition.
- Chart pattern recognition.
- Price measurements and percentage movements.
- Sector and industry-level analysis.
- Stock-versus-sector and stock-versus-index comparisons.
- Historical analysis and replay capabilities where feasible.
- Saving chart layouts, indicator configurations and drawings.
- Reliable historical and intraday market data.

Use TradingView as the functional reference.

Reference:
https://www.tradingview.com/

Do not assume that reproducing every TradingView feature is technically or legally possible with an open-source library. Evaluate the available options and licensing requirements.

# 2. First: inspect our existing chart implementation

Before recommending any changes, locate and inspect every chart-related implementation.

Inspect:

- Frontend chart pages.
- Chart components.
- Chart libraries and dependencies.
- Technical analysis pages.
- Stock detail pages.
- Multi-timeframe analysis components.
- Bollinger Band pages.
- RSI and MACD components.
- Trendline and breakout analysis.
- Stage Analysis charts.
- Sector analysis charts.
- API endpoints supplying chart data.
- Backend services generating OHLCV candles.
- Existing indicator calculations.
- Existing drawing or annotation functionality.
- Existing chart configuration and state management.
- Existing caching and historical data storage.
- Existing chart-related tests.

Trace the complete data flow:

Frontend chart → API client → backend route → service → database or external data provider → response → chart rendering.

Identify which features already exist, which are partially implemented and which are missing.

Do not create duplicate functionality where an existing implementation can be extended.

## Required output

Create a feature inventory:

| Feature | Existing implementation | Frontend location | Backend/API location | Data source | Status | Gap |
|---|---|---|---|---|---|---|

Use actual file paths and actual implementation evidence.

Do not infer that a feature exists merely because a file has a relevant name.

# 3. Market-data investigation — highest priority

The charting experience will only be useful if the underlying market data is reliable.

I specifically want to know whether our current NSE MCP integration can provide the data required for professional charting.

## 3.1 Inspect our existing NSE MCP integration

Locate the NSE MCP integration in the repository.

Inspect:

- MCP server configuration.
- Available tools and their schemas.
- Tool descriptions and supported parameters.
- Existing tool wrappers.
- API response structures.
- Historical data functions.
- Live market data functions.
- Current caching mechanisms.
- Any existing NSE data ingestion pipelines.
- Whether data is stored in PostgreSQL or another database.
- How timestamps and exchange trading sessions are handled.

Determine whether it actually provides:

1. Current market price.
2. Live or delayed price updates.
3. One-minute OHLCV candles.
4. Five-minute OHLCV candles.
5. Fifteen-minute OHLCV candles.
6. Thirty-minute OHLCV candles.
7. Hourly OHLCV candles.
8. Daily OHLCV candles.
9. Weekly OHLCV candles.
10. Monthly OHLCV candles.
11. Historical intraday candles.
12. Historical daily candles.
13. Volume data.
14. Adjusted historical prices.
15. Corporate-action-adjusted data.
16. Market breadth.
17. Sector/index data.

For each capability, identify whether it is:

- Confirmed and implemented.
- Advertised but not verified.
- Not supported.
- Unknown because the documentation or tool schema is insufficient.

**Important:** Do not confuse a live LTP/quote endpoint with a historical one-minute candle endpoint.

A price returned every few minutes does not mean we have genuine one-minute OHLCV data.

Do not manufacture one-minute candles from occasional price snapshots.

## 3.2 Evaluate alternative data providers

Compare the following:

### A. NSE MCP

Official reference:
https://www.nseindia.com/

Also inspect the official NSE MCP documentation and actual tool schemas.

Evaluate:

- Data coverage.
- Historical depth.
- Update frequency.
- Intraday intervals.
- Delays.
- Rate limits.
- Usage restrictions.
- Commercial-use restrictions.
- Reliability.
- Suitability for charting an entire stock universe.

### B. Zerodha Kite Connect

Official documentation:
https://kite.trade/docs/connect/v3/historical/

Evaluate:

- Historical candle intervals.
- One-minute data availability.
- Historical depth and date-range limitations.
- WebSocket streaming.
- Instrument-token mapping.
- API rate limits.
- Subscription and account requirements.
- Whether we can retrieve and maintain candles for our entire stock universe.
- Whether the API is suitable for historical backfills and ongoing ingestion.

### C. DhanHQ API

Official documentation:
https://dhanhq.co/docs/v1/historical-data/

Evaluate:

- One-minute intraday candle availability.
- Historical intraday date range.
- Five-minute, fifteen-minute, hourly and other intervals.
- Daily historical data.
- WebSocket streaming.
- Security ID mapping.
- Rate limits.
- API subscription costs.
- Authentication and token management.
- Whether the API can support the entire stock universe.

### D. Yahoo Finance

Evaluate:

- Intraday intervals.
- Historical intraday limitations.
- Reliability.
- Missing candles.
- Data adjustments.
- Rate limits and practical restrictions.
- Whether it is appropriate for a serious technical analysis application.

Do not recommend Yahoo merely because it is easy to integrate.

### E. Other suitable providers

Investigate additional legitimate providers only if they offer a meaningful advantage for Indian NSE equities.

Prioritise official documentation and verifiable capabilities.

## 3.3 Create a data-provider comparison

Prepare a detailed comparison:

| Criteria | NSE MCP | Kite Connect | DhanHQ | Yahoo Finance | Other |
|---|---|---|---|---|---|
| Live LTP | | | | | |
| Streaming/WebSocket | | | | | |
| One-minute OHLCV | | | | | |
| Five-minute OHLCV | | | | | |
| Fifteen-minute OHLCV | | | | | |
| Hourly OHLCV | | | | | |
| Daily OHLCV | | | | | |
| Historical intraday depth | | | | | |
| Historical daily depth | | | | | |
| Full NSE stock coverage | | | | | |
| Volume availability | | | | | |
| Corporate-action adjustments | | | | | |
| API rate limits | | | | | |
| Cost/subscription | | | | | |
| Commercial-use restrictions | | | | | |
| Reliability | | | | | |

Do not fill unknown values with assumptions.

Cite the relevant official documentation and identify when information needs account-level verification.

## 3.4 Data-provider recommendation

Recommend an architecture based on actual findings.

Consider separating:

- Historical daily data.
- Historical intraday data.
- Live or delayed price updates.
- Instrument master and symbol mapping.
- Corporate-action adjustments.
- Sector/index data.

Evaluate whether we should use one provider or multiple providers.

For example, a possible architecture could use one provider for historical daily candles, another for intraday candles and a separate source for live updates. This is only a hypothesis to evaluate, not a predetermined design.

Do not introduce multiple providers without a clear reason.

### Critical data validation requirements

Explain how we would validate:

- Missing candles.
- Duplicate candles.
- Incorrect timestamps.
- Timezone inconsistencies.
- Exchange holidays.
- Trading-session boundaries.
- Incorrect OHLC relationships.
- Volume anomalies.
- Price gaps.
- Corporate actions.
- Data-provider inconsistencies.
- Delayed versus real-time data.

Do not silently combine different providers' candles without reconciliation rules.

# 4. Charting library and architecture investigation

Inspect the existing charting library and evaluate whether it can support the desired functionality.

Compare suitable alternatives, including:

- TradingView Advanced Charts / Charting Library.
- TradingView Lightweight Charts.
- Apache ECharts.
- Highcharts Stock.
- Other suitable charting libraries if justified.

For each option, investigate:

- Candlestick chart quality.
- Zooming and panning.
- Crosshair.
- Timeframe switching.
- Indicator support.
- Custom indicators.
- Multiple indicator panels.
- Drawing tools.
- Trendlines.
- Horizontal and vertical lines.
- Channels.
- Fibonacci tools.
- Rectangles and zones.
- Pattern annotations.
- Price and percentage measurement.
- Chart synchronization.
- Multiple charts.
- Responsive performance.
- Large historical datasets.
- Licensing.
- Commercial-use restrictions.
- Customisation limits.
- Integration complexity with our existing frontend.

Pay particular attention to the difference between:

1. A chart library that renders candles.
2. A charting platform that provides drawing tools, indicators, layouts and advanced interactions.

Do not assume that Lightweight Charts provides the entire TradingView drawing experience out of the box.

If custom drawing tools are needed, estimate the development effort.

Recommend the best option based on our existing application, not just feature count.

# 5. Desired chart functionality

Break the following requirements into functional modules.

## 5.1 Chart types

Evaluate support for:

- Candlestick.
- Hollow candles.
- Heikin Ashi.
- OHLC bars.
- Line.
- Area.
- Baseline.
- Renko.
- Other useful chart types.

Clearly distinguish chart types that can be derived from existing OHLCV data from those requiring additional data.

## 5.2 Timeframe selector

I want to analyse stocks using:

- 1 minute.
- 2 minutes.
- 3 minutes.
- 5 minutes.
- 10 minutes.
- 15 minutes.
- 30 minutes.
- 45 minutes.
- 1 hour.
- 2 hours.
- 4 hours.
- Daily.
- Weekly.
- Monthly.

Investigate which intervals should be retrieved directly from the provider and which can safely be aggregated from a smaller base interval.

For aggregated candles, define:

- Open = first candle open.
- High = maximum high.
- Low = minimum low.
- Close = last candle close.
- Volume = sum of volume.

Handle session boundaries correctly.

Do not aggregate across trading sessions or holidays.

Explain whether we need to store every interval or generate higher intervals from a validated base timeframe.

## 5.3 Indicators with add/remove/configuration options

I want an indicator library similar to TradingView.

Investigate and categorise:

**Trend indicators**
- SMA.
- EMA.
- WMA.
- VWAP.
- Supertrend.
- Ichimoku Cloud.
- Parabolic SAR.
- ADX.

**Momentum indicators**
- RSI.
- MACD.
- Stochastic.
- Stochastic RSI.
- CCI.
- ROC.
- Williams %R.

**Volatility indicators**
- Bollinger Bands.
- ATR.
- Keltner Channels.
- Donchian Channels.
- Standard deviation.

**Volume indicators**
- Volume.
- Volume SMA.
- OBV.
- MFI.
- CMF.
- Accumulation/Distribution.
- Relative Volume.

**Other useful tools**
- Pivot Points.
- Fibonacci levels.
- Moving average crossovers.
- Relative Strength.
- Anchored VWAP.
- Volume Profile, if data and implementation support it.

For each indicator, inspect whether we already have calculations implemented in the backend or frontend.

Avoid duplicating indicator formulas.

The future interface should support:

- Search indicators.
- Add/remove indicators.
- Multiple instances of an indicator.
- Configure input parameters.
- Configure colours and line styles.
- Show/hide indicators.
- Move indicators between chart panels where supported.
- Save indicator templates.
- Apply templates to other stocks.
- Apply indicators to different timeframes.

Explain which calculations should be performed in the frontend and which should be performed in the backend.

Maintain consistent calculation definitions between screener signals and chart indicators.

## 5.4 Multi-timeframe analysis

This is particularly important.

I want to see multiple timeframe signals for the same stock.

For example:

- Monthly trend.
- Weekly trend.
- Daily trend.
- 4-hour trend.
- 1-hour trend.
- 15-minute trend.
- 5-minute trend.

Evaluate a multi-timeframe dashboard showing:

- Price versus moving averages.
- RSI.
- MACD.
- Bollinger Band position.
- Supertrend.
- ADX.
- Trend direction.
- Momentum direction.
- Volume confirmation.
- Support and resistance.
- Breakout/breakdown status.

The interface should make it possible to identify when different timeframes agree or conflict.

Do not assume that a bullish daily signal means the hourly or weekly timeframe is bullish.

Define the calculation and data freshness rules for each timeframe.

## 5.5 Drawing tools and annotations

I want manual chart analysis, not just automated indicators.

Evaluate the ability to draw:

- Trendlines.
- Horizontal support/resistance lines.
- Vertical lines.
- Parallel channels.
- Rectangles and price zones.
- Fibonacci retracement.
- Fibonacci extension.
- Fibonacci fans/arcs where feasible.
- Regression channels.
- Arrows.
- Text annotations.
- Freehand drawings.
- Price-range measurements.
- Date-range measurements.
- Percentage movement measurements.

The user should be able to select, move, resize, edit and delete drawings.

Investigate persistence:

- Save drawings per stock.
- Save drawings per timeframe.
- Save chart layouts.
- Restore drawings when reopening a stock.
- Optionally synchronise drawings across timeframes where appropriate.
- Support multiple named chart layouts.

Inspect whether the current application already stores chart settings or annotations.

Do not propose a drawing system without explaining its data model and persistence strategy.

## 5.6 Price movement and measurement tools

I specifically want to measure how much a stock has moved over different periods.

Examples:

- How much has it risen in the last 5 trading sessions?
- How much has it fallen from its recent swing high?
- Percentage movement from a selected candle to another candle.
- Absolute price difference.
- Percentage change.
- Number of candles.
- Number of trading sessions.
- Date and time range.
- High-to-low movement.
- Drawdown from a selected peak.
- Recovery from a selected bottom.

Support measurement across different timeframes.

Ensure that the measurement is based on actual candle data and not chart pixel positions.

## 5.7 Candlestick pattern recognition

Evaluate automatic detection of:

- Doji.
- Hammer.
- Inverted Hammer.
- Shooting Star.
- Hanging Man.
- Bullish Engulfing.
- Bearish Engulfing.
- Piercing Line.
- Dark Cloud Cover.
- Morning Star.
- Evening Star.
- Three White Soldiers.
- Three Black Crows.
- Harami.
- Tweezer Top.
- Tweezer Bottom.
- Marubozu.

For each pattern, define:

- Mathematical detection conditions.
- Required preceding candles.
- Bullish/bearish classification.
- Confirmation rules.
- Volume confirmation, if applicable.
- Timeframe dependency.
- False-positive limitations.

Do not treat a candlestick pattern as a guaranteed reversal signal.

The chart should be able to display detected patterns as annotations and provide an explanation when selected.

## 5.8 Chart pattern recognition

Evaluate automatic detection of:

- Double Top.
- Double Bottom.
- Head and Shoulders.
- Inverse Head and Shoulders.
- Ascending Triangle.
- Descending Triangle.
- Symmetrical Triangle.
- Bull Flag.
- Bear Flag.
- Cup and Handle.
- Rounding Bottom.
- Rising Wedge.
- Falling Wedge.
- Rectangle.
- Support and resistance breakouts.
- Trendline breakouts.

Investigate whether we can reuse our existing trendline, breakout and Stage Analysis logic.

Do not create an independent pattern engine if existing code can be extended.

Explain which patterns can be detected algorithmically with reasonable confidence and which require manual confirmation.

# 6. Sector and industry-level analysis

I want technical analysis at the sector level as well as the individual stock level.

Inspect our existing sector master, sector mapping, index data and sector analysis pages.

Evaluate:

- Sector index charts.
- Sector-wise daily/weekly/monthly trends.
- Sector relative strength.
- Sector performance comparison.
- Sector breadth.
- Advance/decline ratio.
- Stocks above 20 EMA.
- Stocks above 50 EMA.
- Stocks above 200 DMA.
- Sector RSI.
- Sector MACD.
- Sector Bollinger Band position.
- Sector breakouts.
- Sector breakdowns.
- Sector volume trends.
- Sector leaders and laggards.

I also want to compare:

- Individual stock versus its sector.
- Individual stock versus Nifty 50.
- Individual stock versus Nifty 500.
- Sector versus Nifty 50.
- Sector versus broader market.

Determine whether the existing stock universe has reliable sector and industry mappings.

Identify the source of sector index data and whether it is available for historical and intraday analysis.

Do not calculate a sector index by simply averaging constituent stock prices. Explain the correct methodology and available index-data options.

# 7. Multiple charts and layout

Investigate whether the charting workspace should support:

- One large chart.
- Two charts side by side.
- Four-chart layout.
- Synchronized timeframes.
- Synchronized crosshair.
- Synchronized drawings where applicable.
- Different indicators per chart.
- Different timeframes for the same stock.
- Different stocks in the same layout.
- Save/load layout.

Evaluate performance and implementation complexity.

Do not implement multiple charts in the first phase unless the architecture already supports them.

# 8. Performance and coverage

Our application covers approximately 750 stocks.

The architecture must be designed for this universe, not just a single chart.

Investigate:

- How to backfill historical data.
- How to avoid requesting data for all stocks repeatedly.
- How to schedule incremental updates.
- How to cache OHLCV data.
- How to store candles efficiently.
- How to query chart ranges efficiently.
- How to avoid duplicate downloads.
- How to handle provider outages.
- How to handle rate limits.
- How to prioritise frequently viewed stocks.
- How to calculate indicators efficiently.
- How to generate sector-level metrics.
- How to support multiple users in the future.

Estimate storage requirements for:

- Daily candles for all stocks.
- 1-minute candles for all stocks.
- Five-minute candles for all stocks.
- Multiple years of historical intraday data.

Show the assumptions behind the estimates.

Do not propose downloading five years of one-minute data for every stock without evaluating API limits, storage, cost and actual user value.

Consider an incremental strategy:

- Daily historical data for the full universe.
- Intraday backfill for selected stocks or a rolling window.
- On-demand historical intraday retrieval.
- Background updates for frequently viewed stocks.

Treat this as an option to evaluate, not a predetermined decision.

# 9. Architecture and database impact

Inspect the current database schema and existing market-data tables.

Identify whether we need:

- Instrument master.
- Exchange and symbol mapping.
- OHLCV candle tables.
- Provider/source metadata.
- Data quality status.
- Corporate-action adjustments.
- Sector/index candle tables.
- Indicator cache.
- Saved chart layouts.
- Drawing objects.
- User chart preferences.

For each proposed table, explain:

- Purpose.
- Primary key.
- Important indexes.
- Time-series query patterns.
- Retention requirements.
- Whether it is actually necessary.

Do not make database migrations or schema changes during this audit.

Do not introduce Redis, TimescaleDB or another database unless there is a measurable reason.

# 10. Integration with our existing Fundamental Screener

The chart should not become an isolated technical analysis application.

Evaluate how it can connect with our existing:

- Fundamental scores.
- Company analysis.
- Stage Analysis.
- Relative Strength.
- Bollinger Band screener.
- MACD screener.
- RSI divergence.
- Trendline breakout screener.
- Technical opportunity dashboard.
- Sector analysis.
- Stock watchlists.

A stock detail page should eventually allow movement between fundamental and technical analysis without losing context.

Consider a future combined view showing:

- Fundamental score.
- Stage.
- Technical trend.
- Multi-timeframe confluence.
- Sector strength.
- Relative strength.
- Valuation context.
- Potential entry and invalidation levels, where supported by defined methodology.

Do not change the existing scoring model or screening rules as part of this charting project.

# 11. Phased implementation plan

After completing the audit and research, create a phased roadmap.

The phases must be independently implementable, testable and reversible.

Use this as a suggested structure. Adjust it based on actual repository findings.

### Phase 0 — Existing implementation audit and baseline

- Locate existing charts.
- Map frontend/backend/data flow.
- Inventory existing indicators and calculations.
- Identify reusable code.
- Capture existing functionality and performance baseline.
- Identify dependencies and risks.

No source-code changes.

### Phase 1 — Market-data capability and provider decision

- Inspect NSE MCP.
- Verify one-minute data availability.
- Compare Kite, DhanHQ, Yahoo and other justified providers.
- Evaluate API costs and limits.
- Run a small controlled data-quality comparison if access is available and explicitly authorised.
- Recommend a provider architecture.

Do not purchase subscriptions or use paid APIs without approval.

### Phase 2 — Charting library and technical architecture

- Evaluate chart libraries.
- Review licensing.
- Select charting architecture.
- Define chart data contracts.
- Define candle aggregation.
- Define caching and persistence.
- Define drawing-object model.

### Phase 3 — Reliable historical and intraday data foundation

- Instrument mapping.
- Historical OHLCV ingestion.
- Intraday candle ingestion.
- Data validation.
- Missing-candle handling.
- Incremental updates.
- Storage and query optimisation.

### Phase 4 — Core chart experience

- Candlestick chart.
- Chart types.
- Timeframe selector.
- Zoom and pan.
- Crosshair.
- Volume.
- Indicator panels.
- Stock search and navigation.

### Phase 5 — Indicator library

- Add/remove indicators.
- Parameter configuration.
- Multiple indicators.
- Indicator templates.
- Consistent calculations with existing screeners.

### Phase 6 — Drawing and measurement tools

- Trendlines.
- Support/resistance.
- Channels.
- Fibonacci.
- Rectangles and annotations.
- Price and percentage measurements.
- Save and restore drawings.

### Phase 7 — Multi-timeframe analysis

- Multiple timeframe panels.
- Technical signal matrix.
- Trend and momentum confluence.
- Volume confirmation.
- Cross-timeframe comparison.

### Phase 8 — Candlestick and chart pattern recognition

- Candlestick pattern detection.
- Chart pattern detection.
- Pattern annotations.
- Confirmation rules.
- Confidence and false-positive handling.

### Phase 9 — Sector and index technical analysis

- Sector charts.
- Sector breadth.
- Sector relative strength.
- Stock-versus-sector comparison.
- Index comparison.
- Sector leaders and laggards.

### Phase 10 — Advanced chart workspace

- Multiple chart layouts.
- Synchronised charts.
- Saved layouts.
- Chart templates.
- Replay functionality, if data availability supports it.
- Advanced performance improvements.

### Phase 11 — Screener integration and final validation

- Link chart signals with existing screeners.
- Integrate with Stage Analysis and fundamental scores.
- Validate consistency across chart and screener calculations.
- Performance testing across the stock universe.
- Final regression testing.

For each phase, specify:

1. Objective.
2. Exact existing files/modules involved.
3. New files/modules potentially required.
4. Backend changes.
5. Frontend changes.
6. Database changes, if any.
7. External API dependencies.
8. Data requirements.
9. Implementation steps.
10. Acceptance criteria.
11. Automated tests.
12. Manual verification.
13. Performance considerations.
14. Rollback strategy.
15. Dependencies on earlier phases.
16. Estimated complexity: Low / Medium / High.
17. Unresolved decisions.

Do not estimate implementation time without sufficient repository evidence.

# 12. Mandatory safeguards

- Do not modify source code.
- Do not move or rename files.
- Do not modify database schemas.
- Do not run migrations.
- Do not modify .env files.
- Do not change existing API endpoints.
- Do not replace the current charting library.
- Do not install packages.
- Do not purchase API subscriptions.
- Do not make live trading or order-placement requests.
- Do not trigger large historical data downloads.
- Do not make unnecessary external API calls.
- Do not change existing screeners or scoring logic.
- Do not delete existing functionality.
- Do not assume the current chart is inadequate before inspecting it.
- Do not invent API capabilities.
- Do not treat a provider's marketing statement as verified technical capability.

If credentials are missing, identify what must be tested later rather than inventing a result.

If an external provider requires a subscription, explain that clearly.

All recommendations must distinguish:

- Verified repository facts.
- Verified official documentation.
- Results from actual API testing.
- Architectural recommendations.
- Assumptions requiring my approval.

# 13. Required deliverables

Create these documentation files only:

1. `TRADINGVIEW_AUDIT_CURRENT_STATE.md`
   - Existing chart implementation.
   - Existing technical functionality.
   - Existing data flow.
   - Existing gaps.

2. `TRADINGVIEW_DATA_PROVIDER_RESEARCH.md`
   - NSE MCP findings.
   - Kite comparison.
   - DhanHQ comparison.
   - Yahoo comparison.
   - Other provider research if relevant.
   - 1-minute data conclusion.
   - Cost, rate limits and licensing.
   - Final recommendation and unresolved questions.

3. `TRADINGVIEW_CHARTING_ARCHITECTURE.md`
   - Chart library comparison.
   - Recommended architecture.
   - Frontend/backend responsibilities.
   - Data model.
   - Persistence.
   - Performance strategy.

4. `TRADINGVIEW_FEATURE_GAP_ANALYSIS.md`
   - Requested feature inventory.
   - Existing versus missing functionality.
   - Reusable components.
   - Implementation complexity.

5. `TRADINGVIEW_IMPLEMENTATION_ROADMAP.md`
   - Detailed phased plan.
   - Dependencies.
   - Acceptance criteria.
   - Tests.
   - Rollback.
   - Decisions requiring my approval.

6. `TRADINGVIEW_OPEN_DECISIONS.md`
   - Questions that cannot be answered from the repository or official documentation.
   - Account/subscription verification requirements.
   - Decisions requiring my input.

# 14. Final response

Once the audit is complete, provide:

1. What charting functionality we already have.
2. What we are missing compared with the requested TradingView-style experience.
3. Whether NSE MCP can actually supply one-minute OHLCV candles.
4. Which data provider or combination of providers you recommend and why.
5. Which charting library you recommend and its licensing implications.
6. The proposed architecture.
7. The implementation phases in dependency order.
8. The biggest technical, data, licensing and performance risks.
9. The first phase you recommend implementing.
10. Decisions you need from me.

Do not begin Phase 0 implementation or any other implementation.

**Stop after producing the audit documents and wait for my explicit approval.**
