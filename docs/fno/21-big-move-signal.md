# 21 — The "big move" signal has no edge

**Result: after costs, the base rules lost money on NIFTY and on ten stocks, both in the first nine months and in the held-back three. None of the six changes passed either.** Nothing was tuned.

The dashboard's *Signals* page shows these signals for any symbol with candles, next to these results. It only shows them; the app cannot place orders.

## Rules

5-minute candles, mirrored for shorts:

- **Squeeze:** Bollinger (20, 2) width divided by the middle band is in the lowest 20% of the last 100 candles, on at least one of the previous 5 candles.
- **Entry at the signal close:** close beyond the band and beyond the previous candle's high (low for shorts), RSI(14) above 60 (below 40), MACD(12, 26, 9) on the right side of its signal, histogram growing that way. Between 09:30 and 14:45.
- **Exit:** signal candle's low (high) as the stop, a close back through the middle band, or 15:15.

## How it was tested

- **Data:** Kite 1-minute candles, which build every longer timeframe. NIFTY from 10 December 2025 and ten stocks from 29 December 2025; the first days only warm up the indicators.
- **Stocks:** SHRIRAMFIN, MCX, INFY, DIXON, RELIANCE, TATAELXSI, BHARTIARTL, CHOLAFIN, INDIGO, BSE. They were the ten most traded in options on 19 and 22 December 2025, so later winners weren't picked with hindsight.
- **No lookahead:** only closed candles are used, at every timeframe. The tests cut the data short at many points and check that no earlier signal changes.
- **Held-back months:** 23 September to 22 December 2026. The study refuses to open them with code that differs from the last development run.
- **Bar for an edge, set beforehand:** after costs, the whole 95% range above zero in the first nine months, and an average above zero in the held-back three.
- **Costs:** NIFTY as one futures lot with 1 point of slippage each way, about 14 points a round trip over the year. Stocks as a ₹5 lakh intraday share trade with 0.03% slippage each way, about 0.105%.
- One trade at a time per symbol. The stop is watched on 1-minute candles and counts before the target if both are touched.
- A **false signal** never got 1 × ATR ahead before its exit.

## Base rules

| | NIFTY, first nine months | NIFTY, held back | Stocks, first nine months | Stocks, held back |
|---|---|---|---|---|
| Trades | 192 | 64 | 1,672 | 634 |
| Winners | 26% | 27% | 27% | 26% |
| Net result | −1,543 pts | −314 pts | −145% | −43% |
| Per trade (95% range) | −8.0 (−15.6 to +0.6) | −4.9 (−19.6 to +11.5) | −0.087% (−0.117% to −0.055%) | −0.067% (−0.122% to −0.010%) |
| Per trade before costs | +5.6 | +11.5 | +0.018% | +0.038% |
| Profit factor | 0.67 | 0.82 | 0.64 | 0.73 |
| Largest drawdown | 1,568 pts | 844 pts | 145% | 46% |
| False signals | 49% | 38% | 49% | 51% |
| Reached 2 × ATR in 10 candles / random candles | 31% / 30% | 50% / 29% | 33% / 26% | 33% / 26% |

Stock percentages are of each trade's size, added up across all ten stocks.

**The one consistent pattern:** after a stock signal, a 2 × ATR move is more common than after a random candle. But moves the wrong way are more common too, and the gain does not cover costs.

## The six changes

Average per trade after costs, with the 95% range, then the number of trades. NIFTY in points, stocks in percent.

| Version | NIFTY, first nine months | NIFTY, held back | Stocks, first nine months | Stocks, held back |
|---|---|---|---|---|
| Base rules | −8.0 (−15.6 to +0.6), 192 | −4.9 (−19.6 to +11.5), 64 | −0.087% (−0.117% to −0.055%), 1,672 | −0.067% (−0.122% to −0.010%), 634 |
| 1. 3m trigger | −7.9 (−13.1 to −2.3), 253 | −11.7 (−21.5 to +0.6), 90 | −0.107% (−0.128% to −0.085%), 2,437 | −0.077% (−0.115% to −0.035%), 814 |
| 2. Top-down, full | −6.6 (−16.7 to +4.4), 79 | +0.1 (−19.2 to +21.2), 31 | −0.080% (−0.121% to −0.037%), 617 | +0.000% (−0.075% to +0.079%), 226 |
| 2a. Bias only | −14.4 (−22.8 to −5.2), 96 | −2.2 (−18.6 to +16.2), 39 | −0.083% (−0.124% to −0.041%), 817 | −0.026% (−0.096% to +0.051%), 307 |
| 2b. Bias and confirm | −3.9 (−18.0 to +11.8), 47 | +3.7 (−20.5 to +30.1), 23 | −0.068% (−0.124% to −0.008%), 419 | −0.019% (−0.108% to +0.077%), 162 |
| 2c. Bias, confirm, 5m or 3m | −7.8 (−17.0 to +2.1), 95 | −5.8 (−22.6 to +12.0), 37 | −0.074% (−0.111% to −0.035%), 724 | −0.028% (−0.096% to +0.041%), 267 |
| 3a. Divergence filter | −7.0 (−15.1 to +3.0), 167 | −7.7 (−22.4 to +9.3), 58 | −0.097% (−0.126% to −0.065%), 1,484 | −0.065% (−0.116% to −0.011%), 559 |
| 3b. Divergence only | −18.5 (−25.1 to −11.2), 110 | −20.1 (−39.1 to +1.4), 36 | −0.083% (−0.117% to −0.048%), 1,090 | −0.095% (−0.142% to −0.044%), 385 |
| 4. 2x ATR target | −11.6 (−16.7 to −6.5), 218 | −6.6 (−15.4 to +2.0), 78 | −0.091% (−0.108% to −0.074%), 1,918 | −0.098% (−0.133% to −0.062%), 720 |
| 4a. Target, no middle band | −10.7 (−16.0 to −5.5), 218 | −7.2 (−16.3 to +1.5), 77 | −0.089% (−0.107% to −0.071%), 1,888 | −0.097% (−0.130% to −0.064%), 713 |
| 5. Shorts without RSI | −8.9 (−15.6 to −1.3), 222 | −7.9 (−21.2 to +7.2), 76 | −0.092% (−0.118% to −0.064%), 1,912 | −0.067% (−0.120% to −0.013%), 708 |
| Base, longs only | −3.7 (−16.8 to +12.2), 86 | +2.7 (−19.0 to +27.4), 34 | −0.083% (−0.135% to −0.029%), 743 | −0.060% (−0.143% to +0.025%), 303 |
| Base, shorts only | −11.6 (−19.3 to −2.9), 106 | −13.6 (−32.0 to +7.5), 30 | −0.090% (−0.126% to −0.051%), 929 | −0.074% (−0.147% to +0.003%), 331 |
| 5a. Shorts only, without RSI | −12.2 (−19.3 to −4.8), 136 | −16.6 (−31.0 to +0.5), 42 | −0.097% (−0.128% to −0.064%), 1,169 | −0.073% (−0.137% to −0.007%), 405 |
| 6. Volume filter | – | – | −0.075% (−0.113% to −0.035%), 1,046 | −0.039% (−0.113% to +0.037%), 394 |

The full top-down version and its "bias and confirm" step averaged zero or better on NIFTY in the held-back months. That rests on 31 and 23 trades, both lost money in the first nine months, and both ranges run well below zero. With this many versions, a few will look good by chance.

Choices the request left open, made before any results: divergence uses RSI, with both swings within 50 candles and the break within 20. The volume filter is 1.5 × the average of the previous 20 candles. Top-down needs 1h and 30m closes beyond their middle bands and 15m and 10m MACD agreeing, then waits up to 5 minutes for a 1-minute dip that turns while 2m is beyond its middle band. Every version exits on the 5-minute middle band unless it says otherwise.

## Check cases, NIFTY, 23 December 2026

- **11:40, failed:** correctly skipped. RSI was 56.4.
- **12:20, followed through:** missed by a hair. RSI was 59.98 against 60. The rules entered at 12:35 (25,420.50) instead and were stopped at 13:32, before the later rise, for −22.5 points after costs. The 3-minute version entered at 12:24 and got 2.4 × ATR ahead, but left at 13:35 for −38.

## How far to trust this

- **The held-back months were not fully unseen.** The earlier 60-day test and [study 20](20-option-signal-study.md) had already covered them for this idea.
- **The earlier 60-day test is close but not reproduced.** It had 58 trades, 29% winners and −494 points. On those days this code gives 57 trades and −822 points after costs, or +140 before. The trade counts nearly match, so the exits or costs probably differ.
- **Costs decide much of it.** Before costs the averages are slightly positive, but for the base rules that is within what luck could explain in each period. An option buyer would pay time decay as well.
- INFY and MCX candles are adjusted for corporate actions (MCX for a 5:1 split). They differ from the exchange's raw closes by constant steps, which does not change percentage results.

## Run it

```bash
python -m optionsbot.marketdata.candles RELIANCE INFY --days 365   # needs today's Kite login
python -m optionsbot.research.big_move_study dev                   # the first nine months only
python -m optionsbot.research.big_move_study final                 # opens the held-back months
```

Code: [rules](../src/optionsbot/analysis/bigmove.py), [candles](../src/optionsbot/marketdata/candles.py), [study](../src/optionsbot/research/big_move_study.py), [tests](../tests/test_bigmove.py).
