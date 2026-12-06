# Trendline Pressure: technical design

Written before building, as the brief asks. The goal is to find stocks under a falling resistance line, tightening and being accumulated, before the breakout. It is a separate screener and feeds no score.

## Two phases

**Phase 1, a working scanner**
- Detection on weekly and daily candles, for every stock with prices, with a Nifty 500 filter.
- Quality score, distance to resistance, volume dry-up, accumulation, contraction and the Pressure Score.
- All statuses: Early Formation, Developing, Pre-Breakout, Breaking Out, Breakout Confirmed, Failed Breakout, Extended, Invalidated.
- A clear page with filters, an Explain book, and a chart on click: candles, trendline with its touch points, EMAs, support and resistance, volume, RSI, MACD and OBV.

**Phase 2, proof and links**
- Backtest over history with no look-ahead, in several market conditions.
- VCP detection, editable weights on the page, and manual adjustment of a line.
- Showing the results on the Fundamental, Stage and Combined Score pages.

The Pressure Score describes how a setup looks. The backtest below shows it is not evidence that setups work.

## How a trendline is found

**Your chart decided the timeframe.** Vadilal's lines run on weekly candles for months. Daily candles alone would mostly find short, noisy lines, so both timeframes are read and the page switches between them.

1. **Pivot highs.** A high beating 3 bars either side. It is only known 3 bars later, and only once price has fallen at least 1 ATR from it, so no bar uses a pivot from its future.
2. **Candidates.** Each swing high is joined to every lower swing high after it, as long as no candle's high stands above the line between them. So the major high to A, B and C, and A to B, B to C. Looking along the highs from a start, only highs that beat every earlier slope qualify, which keeps this a short list without testing every pair.
3. **A line through exact highs.** Resistance(t) = Intercept + Slope × t, through the two highs, in plain rupees to match the chart.
4. **Touches.** The two anchors sit exactly on the line. A further touch is a swing high just under it, within 0.15 ATR. A high above the line never counts as a touch.
5. **Confirmed.** A line is confirmed once price has fallen at least 2 ATRs from its last high. Until then it can only be a candidate. This is why a small wobble does not become resistance.

## Sequential lifecycle

Added 1 Nov 2026, from the user's Petronet LNG weekly chart. One dominant line is not how the method works: each break hands over to the next resistance, and the scanner must read the current one.

| State | Meaning |
|---|---|
| Candidate | Valid, but not selected, or not confirmed yet |
| Active | The one line the scanner reads |
| Approaching | Active, with price within 5% |
| Broken | A confirmed breakout. Permanent: it does not come back if price falls under it later |
| Superseded | Replaced while unbroken, by a re-draw or a stronger line |
| Retired | Price fell over 40% below it, or a year passed untouched since its last high |

**Selection.** `structure()` walks forward through time. The active line holds until it ends, then the strongest confirmed line still unbroken takes over. Before that, only two things can replace it: a re-draw through a high that poked it, or a stronger line from a high at least as major. Shorter lines underneath stay candidates, so the main structure leads.

**Numbers.** Trendline 1, 2, 3 follow the chart. A line keeps its number when it is re-drawn: the old line lasted under 8 weeks or 40 days, or the new line starts from the same high and its new high cleared the old line by under 2 ATR. Each number shows the line from its most major high.

**Breakout.** Only a close breaks a line. A wick never does, and a week still trading confirms nothing. The Method panel can also require extra ATRs, volume, or more than one close. The stock's status reads the active line, except while a real break is still news.

**No hindsight.** Every candidate records when it became known, was confirmed and ended, and each date reads only those facts up to that date. A test replays every past date and checks the answer matches a run with the later bars removed.

**Validation against the reference, not fitted to it in code.** Petronet weekly gives Trendline 1 from 359 through 333, 312 and 302, broken on 26 Dec 2025; Trendline 2 from 359 through 322.7, active at 306.50, 5.9% above the 289.50 close, so Developing; Trendline 3 from 322.7 through 299.6, a candidate at 297.44. Vadilal gives its 5,081 line broken on 7 Mar 2025 and its 7,311 line broken on 29 May 2026. Checked on every stock: 79,094 lines, none with a high above between its anchors, none with a close above before its end, every anchor on an actual high. The 2 ATR, 8-bar and 40% defaults were chosen while looking at these charts, so they are editable and carry that limit.

### The correction, 1 Nov 2026

The first version drew lines the way a statistics package would: it fitted through pivots and allowed a tolerance. On UNIVASTU this put 11 of 47 candles above the line, 5 of them closing above it, and skipped the 173.8 high. Three settings caused it: a 0.5 ATR touch tolerance, a 3% allowance for pokes, and a 0.25 ATR margin before a break counted. Ranking by touch count then chose the line with the most near-misses.

A trader's rule is stricter, and the user set it: the line touches two or more highs exactly, only highs, and no candle has a sustained high above it, otherwise the breakout already happened. All three settings were removed. Ranking now leads with the starting high, and touches are worth 20 points of 100, not 35.

Checked on every stock: 9,069 lines (3,610 primary, 5,459 secondary), none cut by a high between its touches, none with a close above before its break, every anchor on an actual high. UNIVASTU now runs 179 to 173.8, resistance 152.71, with 0 of 47 candles above it. Nothing is hardcoded for any stock.

## Trendline quality, 0 to 100

Quality looks only at the line. The number of touches alone cannot win.

| Part | Points |
|---|---:|
| Start: how major the first high is | 30 |
| Touches: 2, 3, or 4 and more (8, 15, 20) | 20 |
| Rejection: how far price fell after each touch | 15 |
| Span: how long it has held | 15 |
| Fit: how tightly touches sit on the line | 10 |
| Recency: how lately it was touched | 10 |

## The setup around the line

- **Prior advance.** The brief's first step. The high that starts the line must follow a rise of 20%+. Without this, a line on a long decline would look like a setup.
- **Distance.** ((Resistance − Price) ÷ Price) × 100. Under 2% Very Close, 2–5% Near, 5–8% Developing, above 8% Early Formation.
- **Volume dry-up.** Recent volume against the 50-bar average, and selling-day volume falling. Shown separately from accumulation.
- **Accumulation.** OBV direction, the Accumulation/Distribution line and up-day against down-day volume, read while price goes sideways. Three different views, averaged into one part so they are not counted three times.
- **Contraction.** ATR% against 50 bars ago, the 10-bar range against the 50-bar range, and how narrow the Bollinger Bands are in their own history.
- **Relative strength.** Reused from the Stage Screener, so it is not worked out twice.

## Statuses

| Status | Rule |
|---|---|
| Pre-Breakout | Within 5% under the line, 2+ touches, prior advance, tightening, volume dried up, accumulation positive |
| Developing | Within 8% under the line, quality 40+, not all Pre-Breakout conditions met |
| Early Formation | A valid line, more than 8% below it |
| Breaking Out | Closed above the line without the volume or candle to confirm |
| Breakout Confirmed | Recent close above the line, volume 1.5x the 20-bar average, bullish candle. An intraday poke never counts |
| Failed Breakout | Closed above the line, then closed back under it soon after |
| Extended | Well above the line, or the breakout is no longer recent |
| Invalidated | Closed clearly under the lowest low since the line began |

## Pressure Score

Trendline quality 25, proximity 20, volume dry-up 15, accumulation 15, contraction 15, relative strength 10. A part with no data is dropped and the rest reweighted.

## What it reuses

Stored prices and the bar builder from All Stocks, RSI and MACD from the Stage engine, and relative strength and stage from the Stage Screener. New tables hold only its own results.

## Phase 2

**Backtest.** `app.technical.trendlines.backtest` replays every stock on past dates, seeing nothing after each date, then follows each setup for 13 weeks or 60 days against the Nifty 500. It runs every Sunday. The result is on the page under Does it work?, beside what an ordinary stock did in the same market.

**What it found.** Setups have not clearly beaten an ordinary stock, and a higher Pressure Score has not meant better returns. "Broke the line" runs high for any stock, because a falling line meets even a stock that only goes sideways. The rules were not tuned to this result, because that would fit one period. The data covers about two years and delisted stocks are missing.

**VCP.** Two or more pullbacks, each shallower than the last. Shown as a filter and on the stock page. It is not in the Pressure Score.

**Method panel.** Weights, thresholds and tolerances can be edited on the page. Saving rescans every stock. The weights must add up to 100.

**Manual line.** Drag two handles on the chart. It is saved for your own reading, and status and score still use the detected line.

**Other pages.** The Stage page, the Combined Score page and the Full Analysis Stock Quality tab show the reading beside their own scores. It changes no score, gate or decision.
