# 20 — Buying options on a Bollinger squeeze breakout does not pay

**Result: on a year of NIFTY data, buying the at-the-money weekly option on a squeeze breakout lost about 3 points a trade after costs.** The signals did slightly better than random entries, but by no more than luck could explain. No group and no rule change made money reliably.

> **Update, 23 December 2026:** the exact rules are now known and have been tested in [study 21](21-big-move-signal.md), which also finds no edge. The dashboard's *Signals* page now shows that study instead of this one.

Run it: `python -m optionsbot.research.option_signal_study data/market data/study` (about 13 seconds).

## Read this first: the entry rules are a reconstruction

This study was meant to re-test an earlier index-point backtest with option P&L. That test's exact rules were not recorded, so the rules here are a reasonable guess at them, and they do **not** reproduce its numbers:

| Last six months, index points, middle-band exit | Earlier test | These rules |
|---|---|---|
| 5-minute | 58 trades, −494 | 96 trades, +1,433 |
| 15-minute | 24 trades, +56 | 61 trades, −229 |

So this is evidence about the *idea*, not about those exact signals. With the original rules, change `SignalRule` and `Study.signals` and run it again.

## Rules, fixed before any P&L was seen

- **Squeeze:** Bollinger(20,2) width on the previous bar is in the lowest 20% of the 100 bars before it.
- **Entry:** close outside the band, with RSI(14) above 60 for a call or below 40 for a put. Fill at the next 5-minute open, 09:30–14:25, at most one signal an hour.
- **Option:** nearest-50 strike, next weekly expiry (same-day on expiry day), one lot.
- **Exit:** 35% of premium lost, a 2 × ATR(14) move in favour, or 60 minutes. If one bar touches both stop and target, the stop counts.
- **Costs:** 1 point of slippage each way, plus brokerage, STT and all other charges from `costs.py`.
- **Random baseline:** 4,000 sets of random entries, matched to the signals on time of day, direction and days to expiry.

## Results

Data: 23 Dec 2025 to 23 Dec 2026, 246 full trading days. Figures are premium points per trade. The range is a 95% interval, resampling whole days.

| 5-minute signals | Trades | Before costs | After costs | Range | Random |
|---|---|---|---|---|---|
| All | 197 | −0.09 | **−3.07** | −6.28 to +0.05 | −4.48 |
| Expiry day | 36 | −3.92 | −6.74 | −11.86 to −1.10 | −4.73 |
| Other days | 161 | +0.77 | −2.25 | −6.02 to +1.41 | −4.44 |
| 30m and 1h agree | 118 | −0.17 | −3.14 | −6.76 to +0.44 | −4.76 |
| 30m and 1h do not agree | 79 | +0.03 | −2.97 | −8.76 to +2.88 | −4.20 |

| 15-minute signals | Trades | Before costs | After costs | Range | Random |
|---|---|---|---|---|---|
| All | 106 | +0.50 | **−2.51** | −7.91 to +3.12 | −3.79 |
| Expiry day | 26 | −1.51 | −4.37 | −14.34 to +5.96 | −4.70 |
| Other days | 80 | +1.15 | −1.90 | −8.49 to +4.84 | −3.56 |
| 30m and 1h agree | 61 | −0.78 | −3.78 | −10.79 to +3.45 | −4.04 |
| 30m and 1h do not agree | 45 | +2.24 | −0.79 | −9.50 to +8.11 | −3.56 |

What this says about each question:

- **Do the signals beat random?** Not provably: 18% (5-minute) and 31% (15-minute) of random sets did as well or better.
- **Are breakouts followed by bigger moves?** On 5-minute bars, 38% reached the 2 × ATR target against 33% of random entries. On 15-minute bars, 9% against 11%.
- **Is expiry day worse?** On 5-minute signals, yes: two in three were stopped out. That is only 36 trades.
- **Does the 30m and 1h filter help?** No. Trades that agreed with the higher timeframes did no better on either timeframe.
- **Where does the money go?** Costs take about 3 points a trade, two of them slippage. Before costs the trades roughly break even.

### Changing the rules

Fourteen variations were run per timeframe (stop, time limit, decay model, volatility, slippage, squeeze and RSI settings, and the exit). None had a range that stayed above zero.

Holding to the middle band is worth knowing about. It was the best 5-minute exit, at **+0.38 points** (−4.94 to +6.45), against −3.07 for the 2 × ATR target. It was tested *after* the main results were seen, so it is a lead to check on new data, not a finding.

The last six months of 5-minute signals look good against random (−0.04 against −4.71). The six months before averaged −5.95, and the 15-minute signals show the reverse pattern. With about 40 comparisons, one or two will look this good by chance.

## Can the option prices be trusted?

Kite has no price history for expired contracts, so premiums are modelled with Black-76 from India VIX. `option_model_check.py` compares the model with real 5-minute premiums for contracts still trading on 23 Dec 2026:

| Change over the holding period | Bars | Average error | Typical single error | Correlation |
|---|---|---|---|---|
| NIFTY 29 Dec, 30 min | 6,098 | −0.10 | 4.6 | 0.96 |
| NIFTY 29 Dec, 60 min | 5,548 | −0.36 | 5.9 | 0.97 |
| SENSEX 24 Dec weekly, 30 min | 1,893 | +0.07 | 12.3 | 0.97 |
| SENSEX 24 Dec weekly, 60 min | 1,716 | −0.46 | 14.7 | 0.98 |

- Averages over many trades are dependable. A single modelled trade is not.
- Real at-the-money volatility ran at about 0.92 × VIX, which is what the study uses. That ratio and the decay clock were chosen on these same contracts, so this is a fit, not an independent test.
- Decay is the midpoint of calendar time and market-hours time. Calendar time alone flatters buyers and market-hours time alone punishes them; both are in the variations.
- **Not checked:** expiry day itself, and NIFTY weeklies under 6 days from expiry. The SENSEX weekly stands in for those down to 1 day.

Dhan's API offers history for expired options (`/charts/rollingoption`). With a Dhan data subscription, the study could use real premiums instead of modelled ones.
