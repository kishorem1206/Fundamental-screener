# Implement a Multi-Timeframe Bollinger Bands Screener in My Existing Technical Screener

I want to add a comprehensive **Multi-Timeframe Bollinger Bands Screener** to my existing stock screening application.

This is an enhancement to the existing application, not a new application or a complete redesign. Before making changes, inspect the current codebase, architecture, technical screener, data sources, stock database, existing indicators, API endpoints, UI components, background jobs, and caching strategy.

Understand how the existing screeners work and reuse the architecture, conventions, components, database, APIs, and styling wherever possible.

Do not duplicate functionality unnecessarily. Do not break or modify unrelated screeners.

---

## 1. Objective

Build a screening engine that calculates Bollinger Bands for the entire available stock universe across multiple timeframes.

The purpose is to identify:

- Bollinger Band squeezes and volatility contraction.
- Stocks approaching a potential volatility expansion.
- Bullish and bearish band breakouts.
- Stocks recovering from the middle band.
- Stocks riding the upper band during strong trends.
- Stocks approaching the lower band.
- Band expansions following a squeeze.
- Stocks showing bullish or bearish alignment across multiple timeframes.
- Stocks with potential refined entry setups when higher timeframes are aligned and lower timeframes begin showing entry confirmation.

This should be a screening and research tool, not an automated buy/sell recommendation system.

The most important feature is the ability to identify promising stocks from a broad universe and then refine their entries through multi-timeframe analysis.

---

## 2. Timeframes

Calculate Bollinger Bands independently for all stocks across the following timeframes:

- 1 Month
- 1 Week
- 1 Day
- 4 Hours
- 2 Hours
- 1 Hour
- 30 Minutes
- 15 Minutes
- 10 Minutes
- 5 Minutes

The user should be able to filter, sort, and analyze stocks based on any timeframe or combination of timeframes.

### Data requirements

Inspect the existing market data infrastructure and reuse it.

Determine which candle intervals are natively supported by the existing market data provider.

Where 2-hour or 4-hour candles are not available directly, aggregate supported lower-timeframe candles correctly.

Ensure:

- Candles are aligned with the actual NSE trading session.
- Intraday aggregation handles market opening and closing times correctly.
- No incomplete candle is mistakenly treated as a completed candle.
- Missing candles are handled correctly.
- Historical candle data is cached efficiently.
- Do not unnecessarily fetch historical data for every stock on every page refresh.
- Clearly distinguish live/in-progress candles from completed candles.
- Avoid look-ahead bias.
- Use sufficient historical candles to calculate indicators reliably.

For intraday calculations, use the correct trading session boundaries and timezone (Asia/Kolkata).

---

## 3. Bollinger Bands calculation

Use the standard default settings:

- Period: 20
- Moving average: Simple Moving Average (Sma)
- Standard deviation multiplier: 2
- Source: Close price

### Formulas

Middle Band:

Middle Band = 20-period SMA of closing prices

Upper Band:

Upper Band = Middle Band + (2 × Standard Deviation)

Lower Band:

Lower Band = Middle Band − (2 × Standard Deviation)

Bandwidth:

Bandwidth = ((Upper Band − Lower Band) / Middle Band) × 100

%B:

%B = (Close − Lower Band) / (Upper Band − Lower Band)

Use mathematically consistent calculations across every timeframe. Verify results against a trusted charting calculation for sample stocks.

Allow the BB settings to be configurable in the future, but use 20, 2, SMA as the default.

---

## 4. Additional metrics

Calculate and expose the following metrics for every stock and timeframe.

### A. Core Bollinger metrics

- Current price
- Middle Band
- Upper Band
- Lower Band
- Bandwidth percentage
- %B
- Distance from Middle Band (%)
- Distance from Upper Band (%)
- Distance from Lower Band (%)

### B. Volatility metrics

- Current Bandwidth
- Historical Bandwidth Percentile
- Bandwidth change over the previous 5 candles
- Bandwidth change over the previous 10 candles
- Bandwidth expansion/contraction status
- Bandwidth slope
- Current squeeze intensity

Use historical bandwidth distribution to determine whether volatility is unusually low or high.

A low historical bandwidth percentile should indicate volatility compression.

Do not use an arbitrary absolute bandwidth value as the only squeeze definition because volatility characteristics differ among stocks.

Use a configurable historical lookback for the bandwidth percentile, preferably approximately 120 completed candles where sufficient data is available.

### C. Trend metrics

- Middle Band slope
- Middle Band direction
- Price position relative to the Middle Band
- Price position relative to Upper and Lower Bands
- Band direction and expansion/contraction
- Trend persistence
- Recent higher-high/higher-low or lower-high/lower-low context, if available through the existing technical engine

Classify the Middle Band as:

- Rising
- Falling
- Flat

Use a normalized slope instead of raw price change so comparisons between stocks with different price levels are meaningful.

### D. Volume metrics

- Current volume
- Volume SMA 20
- Relative volume
- Volume change
- Breakout volume confirmation

Use completed candles for historical comparisons.

For intraday volume, ensure comparisons are fair. Where possible, compare the current intraday period with the same time-of-day periods on previous sessions rather than comparing an incomplete intraday candle against full-day volume.

---

## 5. Bollinger Band signal classification

Every stock/timeframe combination should receive a classification.

### 1. Squeeze

Conditions should identify unusually low Bandwidth relative to its historical range.

Characteristics:

- Low Bandwidth percentile.
- Bands contracting.
- Price consolidating.
- Volatility compressed.

Use a configurable percentile threshold, for example the bottom 20% of the historical Bandwidth distribution.

A squeeze does not indicate bullish or bearish direction by itself.

### 2. Squeeze Building

Identify stocks where:

- Bandwidth is decreasing.
- The bands are contracting.
- Price volatility is declining.
- Price is consolidating.

Distinguish between an already established squeeze and a squeeze that is actively developing.

### 3. Squeeze Release / Expansion Watch

Identify stocks where:

- A previously compressed Bandwidth is beginning to expand.
- The bands are starting to widen.
- Price momentum is beginning to move.
- Volume is increasing, if confirmed.

Determine whether the expansion is bullish or bearish based on price position, price direction, trend, and momentum.

### 4. Bullish Breakout

Identify stocks where:

- Price closes above the Upper Band.
- Bandwidth is expanding or has started expanding.
- Volume provides confirmation where available.
- Middle Band slope is considered.
- The breakout candle is evaluated for excessive extension.

Differentiate between:

- Breakout developing.
- Breakout confirmed.
- Breakout with strong volume.
- Breakout without volume confirmation.
- Extended breakout.

Do not classify every Upper Band touch as a breakout.

### 5. Bearish Breakdown

Identify stocks where:

- Price closes below the Lower Band.
- Bandwidth is expanding.
- Downward momentum is present.
- Volume confirmation is considered.

### 6. Upper Band Ride

Identify strong trending stocks that repeatedly trade near the Upper Band.

Consider:

- Price consistently near or above the upper portion of the bands.
- Rising Middle Band.
- Bandwidth behavior.
- Momentum.
- Trend continuation characteristics.

This must not be classified as automatically overbought or bearish.

### 7. Middle Band Pullback

Identify stocks in an established bullish trend where:

- Middle Band is rising.
- Price has pulled back toward the Middle Band.
- Price has not structurally destroyed the bullish setup.
- Price begins recovering or shows evidence of stabilization.

Separate stocks merely approaching the Middle Band from those showing recovery confirmation.

### 8. Lower Band Reversal Watch

Identify stocks where:

- Price touches or breaches the Lower Band.
- Price is potentially extended downward.
- Reversal evidence is beginning to appear.

Look for supporting factors such as:

- RSI recovery.
- Bullish candle structure.
- Improving volume.
- %B recovering.
- Price reclaiming the Lower Band.

A lower band touch alone must not produce a bullish signal.

### 9. Band Expansion

Identify stocks where:

- Bandwidth is increasing materially.
- Volatility is expanding.
- Price direction can be classified as bullish or bearish.

Distinguish expansion from a confirmed directional breakout.

### 10. Neutral

When no meaningful condition is met, classify the stock as Neutral.

---

## 6. Multi-Timeframe Analysis Engine

This is the most important component.

Do not merely calculate ten independent indicators and display them. Build a meaningful multi-timeframe analysis system.

The engine should understand how higher timeframes and lower timeframes interact.

### Higher timeframe context

Use:

- 1 Month
- 1 Week
- 1 Day

These timeframes should help determine:

- Long-term trend.
- Major volatility compression.
- Broad bullish or bearish structure.
- Swing trend.
- Major breakout potential.
- Whether the stock is in a favorable research environment.

### Swing and intermediate timeframe context

Use:

- 4 Hours
- 2 Hours
- 1 Hour

These should help identify:

- Momentum transition.
- Pullback structure.
- Intermediate trend alignment.
- Breakout development.
- Volatility expansion.

### Entry refinement

Use:

- 30 Minutes
- 15 Minutes
- 10 Minutes
- 5 Minutes

These should help identify:

- Entry preparation.
- Lower-timeframe squeeze.
- Breakout trigger.
- Volume expansion.
- Price recovery.
- Confirmation of higher timeframe setup.

Do not require all timeframes to have identical signals.

A healthy setup might look like:

- Monthly: Bullish
- Weekly: Squeeze
- Daily: Bullish structure
- 4H: Momentum building
- 2H: Band expansion beginning
- 1H: Above Middle Band
- 30M: Pullback holding
- 15M: Momentum recovering
- 10M: Breakout watch
- 5M: Entry trigger not yet confirmed

This should be considered a developing setup rather than a failed setup because lower timeframes are not yet fully confirmed.

---

## 7. Multi-Timeframe Confluence Score

Create a transparent Multi-Timeframe Confluence Score from 0–100.

The score must not be a black box.

Break it into meaningful components such as:

- Higher timeframe trend alignment.
- Weekly and daily structure.
- Volatility squeeze quality.
- Band expansion quality.
- Momentum alignment.
- Price position.
- Volume confirmation.
- Lower timeframe entry refinement.
- Risk of excessive extension.

Show the component scores and the reasoning behind the total.

Suggested framework:

### Higher timeframe context — 30 points

- Monthly trend
- Weekly trend
- Daily trend
- Higher timeframe BB structure

### Setup quality — 25 points

- Squeeze quality
- Band contraction
- Breakout or expansion quality
- Price consolidation characteristics

### Momentum confirmation — 20 points

- Price momentum
- Middle Band slope
- RSI or other existing momentum indicators, if already available
- Directional alignment

### Volume confirmation — 15 points

- Relative volume
- Volume expansion during breakout
- Volume behavior during consolidation

### Entry refinement — 10 points

- Lower timeframe alignment
- Price location
- Pullback behavior
- Entry trigger status

These weights should be configurable and not hard-coded throughout the application.

Important: A high score should mean strong technical alignment and setup quality, not guarantee a profitable trade.

---

## 8. Entry Readiness Classification

In addition to the score, create a clear status.

Possible statuses:

- Strong Confluence
- Setup Developing
- Squeeze Watch
- Breakout Watch
- Breakout Confirmed
- Pullback Entry Watch
- Entry Trigger Developing
- Entry Trigger Confirmed
- Extended / Chase Risk
- Weak Alignment
- Bearish
- Neutral

Classification must be driven by explainable rules.

Do not classify a stock as an entry just because it has a high score.

Separate:

1. Research candidate.
2. Setup developing.
3. Entry approaching.
4. Entry trigger confirmed.
5. Already extended.

---

## 9. Main Screener UI

Integrate this into the existing Technical Screener.

Do not redesign the entire application.

### Top summary cards

Include:

- Total Stocks Scanned
- Squeeze Candidates
- Squeeze Developing
- Breakout Watch
- Breakouts Confirmed
- Bullish Confluence
- Pullback Candidates
- Volatility Expansion
- Extended Stocks

All cards should be clickable and filter the table.

### Filters

Provide the following filters:

- Stock universe.
- Sector.
- Market capitalization, if available.
- Price range.
- Minimum volume/liquidity.
- Signal category.
- Confluence score.
- Bandwidth percentile.
- Timeframe.
- Trend direction.
- Relative volume.
- Upper/Lower Band proximity.
- Breakout status.
- Entry readiness.
- Higher timeframe alignment.
- Bullish/Bearish/Neutral.

Allow users to combine multiple filters.

### Main table

Display columns such as:

- Symbol
- Company Name
- Sector
- Current Price
- Price Change %
- Volume
- Relative Volume
- 1M Signal
- 1W Signal
- 1D Signal
- 4H Signal
- 2H Signal
- 1H Signal
- 30M Signal
- 15M Signal
- 10M Signal
- 5M Signal
- BB Setup
- Bandwidth %
- Bandwidth Percentile
- %B
- Middle Band Slope
- Confluence Score
- Entry Readiness
- Updated At

Use compact color-coded signal indicators for the timeframe columns.

Make the table:

- Sortable.
- Searchable.
- Filterable.
- Paginated or virtualized if necessary.
- Responsive.
- Consistent with existing screener design.

Prioritize high-confluence stocks.

---

## 10. Stock Detail Panel

When the user clicks a stock, open a detailed analysis view without forcing them to navigate away from the screener unnecessarily.

Display:

### A. Multi-Timeframe Overview

A matrix for all ten timeframes containing:

- Timeframe
- Current price
- Middle Band
- Upper Band
- Lower Band
- Bandwidth
- Bandwidth percentile
- %B
- Trend direction
- Signal
- Relative Volume, where relevant
- Candle status (completed/in-progress)

### B. Chart

Use the application's existing charting solution.

Allow the user to select a timeframe.

Display:

- Candlesticks.
- Upper Band.
- Middle Band.
- Lower Band.
- Volume.
- Relevant existing technical indicators, if available.

The Bollinger Bands must be correctly calculated and plotted, not just approximate visual lines.

### C. Analysis Summary

Generate a concise rule-based explanation.

Example:

"Weekly volatility has contracted into a squeeze. The daily Middle Band is rising, while price is holding above the SMA. The 4H Bandwidth has begun expanding and volume is improving. Lower timeframes are still consolidating, so the setup is developing but no entry trigger is confirmed yet."

The explanation must be derived from actual metrics and signals. Avoid generic AI descriptions.

### D. Entry refinement

Show:

- Higher timeframe bias.
- Setup status.
- Current price location.
- Potential trigger condition.
- Confirmation status.
- Extension risk.
- Invalidating conditions.

Do not fabricate entry, target, or stop-loss prices. If levels are shown, they must be derived from actual chart data and clearly labeled as technical reference levels rather than recommendations.

---

## 11. Dedicated Screener Views

Allow the user to switch between predefined views.

### View 1 — All Signals

All stocks with timeframe signal matrix.

### View 2 — Squeeze Scanner

Stocks with:

- Low Bandwidth percentile.
- Bands contracting.
- Consolidating price.
- Higher timeframe context.

Sort by squeeze intensity.

### View 3 — Bullish Squeeze

Stocks with:

- Squeeze.
- Bullish higher timeframe context.
- Price holding above or reclaiming the Middle Band.
- Improving momentum.

### View 4 — Breakout Watch

Stocks where:

- Squeeze has recently occurred.
- Price is approaching the Upper Band.
- Bandwidth may be starting to expand.
- Volume is improving.

### View 5 — Confirmed Breakouts

Stocks where:

- Close above the Upper Band.
- Bandwidth expanding.
- Volume confirmation, if available.

Separate strong confirmation from low-volume breakouts.

### View 6 — Pullback Entries

Stocks where:

- Higher timeframe trend is bullish.
- Price is retracing toward the Middle Band.
- Volatility is manageable.
- Lower timeframe momentum begins improving.

### View 7 — Upper Band Riding

Strong momentum stocks with price consistently riding the Upper Band.

### View 8 — Lower Band Reversal Watch

Stocks showing possible stabilization/reversal after lower-band extensions.

### View 9 — Multi-Timeframe Bullish Confluence

Stocks where monthly, weekly, daily and intermediate timeframes align bullishly while lower timeframes are developing an entry opportunity.

### View 10 — Entry Refinement

Higher timeframe setups with favorable lower timeframe alignment.

Prioritize setups where:

- Higher timeframe trend is bullish.
- Daily or weekly setup is constructive.
- 4H/2H momentum is improving.
- 1H/30M structure is favorable.
- 15M/10M/5M are approaching or confirming an entry trigger.

---

## 12. Technical logic and false signals

Avoid simplistic interpretations.

- Upper Band touch is not automatically a breakout.
- Lower Band touch is not automatically a buy.
- A squeeze does not predict direction.
- Narrow Bands alone do not imply a good trade.
- Band expansion alone does not imply bullishness.
- Price riding the Upper Band can indicate strong momentum, not overbought reversal.
- Breakout without volume confirmation must be flagged.
- An already extended breakout should not be ranked as an ideal fresh entry.
- A lower timeframe bullish signal against a strongly bearish higher timeframe should be penalized.
- Missing data must not be treated as bullish or bearish.
- In-progress candles should not generate false completed-candle breakout signals.
- Stocks with insufficient historical data should be marked accordingly.

Avoid look-ahead bias and future candle leakage in all calculations.

---

## 13. Performance and architecture

Inspect the current application architecture before implementation.

Reuse existing:

- Stock universe.
- Historical price storage.
- API endpoints.
- Technical indicator calculation infrastructure.
- Background jobs.
- Cache.
- Charting components.
- UI components.
- Database conventions.

Do not make the screener depend on excessive real-time API calls when historical data can be cached and reused.

Implement an efficient batch calculation strategy for the entire stock universe.

Use a background refresh process for calculations where appropriate, and expose calculation timestamps so users know how fresh the data is.

The UI should remain responsive even when scanning hundreds or thousands of stocks.

Avoid recalculating all ten timeframes for all stocks on every request.

Use appropriate caching, incremental updates, and background processing.

Make sure data-fetching failures for one stock do not crash the entire scan.

---

## 14. Validation

Before considering the implementation complete:

1. Validate Bollinger Band calculations against manually calculated sample data.
2. Cross-check selected stocks and timeframes against TradingView or another trusted charting platform using identical settings.
3. Verify aggregation of 2H and 4H candles.
4. Verify intraday session boundaries.
5. Verify completed vs in-progress candles.
6. Test squeeze detection.
7. Test breakout detection.
8. Test band expansion.
9. Test multi-timeframe scoring.
10. Test stocks with missing data.
11. Test caching and performance across the entire stock universe.
12. Ensure all calculations are reproducible and explainable.

---

## 15. Implementation approach

First, inspect the current codebase and identify:

- Existing Technical Screener routes and pages.
- Current technical screening architecture.
- Market data source.
- Historical OHLCV data availability.
- Indicator calculation utilities.
- Stock universe.
- Database structure.
- Existing chart component.
- Caching and background processing.
- API conventions.

Then provide a brief implementation plan identifying which existing components will be reused and which new components or modules are necessary.

After that, implement the feature.

Do not unnecessarily rewrite existing functionality.

Keep the implementation modular and maintainable.

Do not create mock metrics, fake results, hard-coded stock signals, or placeholder scores. All screener results must come from actual market data and calculations.

If a data source does not support a required timeframe, explicitly handle it using valid candle aggregation or report the limitation.

The final result should feel like a native, high-quality addition to my existing Technical Screener, not a separate application.

The ultimate goal is to scan the entire stock universe, identify promising Bollinger Band setups across multiple timeframes, and give me a prioritized list of stocks where the technical alignment is strong and the entry can be refined using lower timeframes.

My recommendation for the implementation priority
I would have Claude implement this in this order so the screener doesn't become overly complicated from day one:
1. Phase 1 — BB Calculation Engine: Accurate calculations across all 10 timeframes.
2. Phase 2 — Scanner: Squeeze, breakout, expansion, pullback and band-riding classifications.
3. Phase 3 — Multi-Timeframe Matrix: View all 10 timeframes together for each stock.
4. Phase 4 — Confluence Ranking: Score stocks by trend, setup, momentum, volume and timeframe alignment.
5. Phase 5 — Entry Refinement: Drill down into 1H, 30M, 15M, 10M and 5M for better timing.
6. Phase 6 — Optimization: Caching, background scans, incremental candle updates and performance.