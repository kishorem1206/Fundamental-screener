> **In this app** the options app is the F&O side (copied 23 Dec 2026). Start it, log in and fetch data as `HOW_TO_RUN.md` says, "Investing, Trading and
> F&O". Below, `optionsbot` is now `app.fno`, `data/` is `backend/data/fno/`, and there is no `secrets/` folder: keys are in Portfolio → Broker settings.

# Indian Options Trading Algorithm

[![CI](https://github.com/Tanishpd/Indian-options-trading-algorithm/actions/workflows/ci.yml/badge.svg)](https://github.com/Tanishpd/Indian-options-trading-algorithm/actions/workflows/ci.yml)

An automated, defined-risk options trading system for Indian index derivatives (NIFTY and SENSEX weekly options), currently operating in paper-trading mode. The project is built research-first, with risk management as the primary design constraint: a hard maximum-drawdown limit governs every component.

**Status:** Live paper trading using Angel One SmartAPI market data with simulated order execution and a complete transaction-cost model. No real orders are placed.

> ## ⚠️ Disclaimer — read [DISCLAIMER.md](DISCLAIMER.md) before using anything here
>
> This repository is for **educational and research purposes only** and is **not
> investment advice**. The author is **not a SEBI-registered Investment Adviser or
> Research Analyst.** All performance figures are **backtested and hypothetical** —
> they do not reflect actual trading, several are explicitly documented as partial
> or biased, and **past (including backtested) performance does not guarantee
> future results.** Any specific fund or security named (e.g. the HDFC NIFTY 200
> Momentum 30 Index Fund) is **illustrative of a method, not a recommendation.**
> Trading and investing carry a **substantial risk of loss.** The software is
> provided **"as is", without warranty; use at your own risk.** Consult a
> SEBI-registered adviser before making any decision. Full terms: **[DISCLAIMER.md](DISCLAIMER.md).**

## Documentation

| Document | Contents |
|---|---|
| [PLAN.md](PLAN.md) | Phased roadmap with explicit go/no-go gates |
| [SETUP.md](SETUP.md) | Development environment, data schema, and deployment sequence |
| [RUN.md](RUN.md) | Operating commands, report interpretation, and incident procedures |
| [RESEARCH.md](RESEARCH.md) | Verified research base covering regulation, costs, and market structure |
| [docs/](docs/) | Strategy selection, risk management, compliance, costs, architecture, and deployment |

## Components

- **Backtesting engine** with a date-aware transaction-cost model (STT, brokerage, exchange charges, GST) validated against manually computed P&L and a broker's own charges, to the paisa
- **Conservative fill simulation**: limit orders only, no assumed price improvement, and gap moves produce unfilled orders rather than fictitious executions
- **Live paper-trading session**: real-time quotes, simulated fills, intraday risk monitoring, atomic state persistence, and Telegram alerting; every observed option chain is archived to build a research dataset
- **Shared risk-management layer** enforcing the prohibition on naked short options, a per-trade worst-case loss limit, and a drawdown kill-switch that persists across restarts and requires an audited manual re-arm
- **Test suite** of 130+ tests covering cost arithmetic, fill logic, risk enforcement, calendar handling, and session persistence

## Analysis dashboard

A local web page for analysing options you trade yourself: option chain, implied volatility, Greeks, open interest, max pain, a screener, a multi-leg payoff builder that includes charges, and strategy backtests. It covers NIFTY, BANKNIFTY, SENSEX and NSE stock options. It is separate from the bot and **cannot place orders**: the broker clients refuse every address except market data, Kite's margin calculator, which only works out a figure, and two things in your Kite account that are only read: the free funds, to show the margin available, and your F&O positions, open or closed today, for the Positions and Strategy pages. Quantities and prices of positions are not stored.

```bash
pip install -e '.[web,backtest]'                    # backtest needs Python 3.12 or 3.13
npm --prefix web ci && npm --prefix web run build
python -m optionsbot.marketdata.eod --sessions 1240 # once: five years of closing prices (250 is one year)
python -m optionsbot.marketdata.ohlc                # once: daily candles and India VIX for the same days
python -m optionsbot.web                            # then open http://127.0.0.1:8765
```

Closing prices come from the public daily files of NSE and BSE, with weekend trading sessions for the last year. Five years take about 390 MB in `data/eod.sqlite`. NIFTY, BANKNIFTY and stocks go back to December 2021, and SENSEX to mid-May 2023, when its options began trading in earnest. While the dashboard runs, it fetches new files itself. Without broker keys every page uses the latest close and says so. For live prices:

1. Copy `config/marketdata.env.example` to `secrets/marketdata.env` and add your keys. Zerodha Kite is used first and Dhan if Kite fails.
2. In your Kite app settings, set the redirect URL to `http://127.0.0.1:8765/api/kite/callback`.
3. Restart, then press **Log in to Kite**. Kite ends every session at 6 am, so log in once each trading day.

The page is only reachable from your own computer. Code: [analysis](src/optionsbot/analysis/), [data sources](src/optionsbot/marketdata/), [API](src/optionsbot/web/), [front end](web/).

### Option chain

- **Views:** LTP, Greeks, Activity and All columns. All columns adds probability of profit, time and intrinsic value, break-even and price change. Settings changes the number of strikes, the shading, the order and the columns, and the browser remembers them. Prices can be shown per share or per lot.
- **Info** opens F&O figures, events, candlestick patterns, futures prices and contract details. Beside each pattern it shows how often the price really rose over the next five sessions, against the usual rate.
- **B and S** beside a strike open a panel with the payoff chart and table, P&L and Greeks at a price, day and volatility you choose, and the past price of the whole strategy. Trades can be saved to Drafts or copied as a list for your broker's app. The same analysis is on the Strategy page.
- P&L is after charges unless you turn that off.
- **Needs a Kite login:** margin for sold options, margin available, 15-minute strategy prices (closing prices are used otherwise), bid and offer, and futures beyond the nearest expiry. Bought options need only their premium, so that figure always works.

### Screener

One line per F&O name for a monthly expiry, as a table or a heat map. Filter by name, sector, volume, events, price and open interest together, and ranges of IV, IV percentile, PCR and changes. **More columns** adds longer price changes and option lots.

- Volume is the shares traded against the daily average of the last 200 days. The dashboard downloads that year from NSE itself the first time, which takes a minute or two.
- IV percentile compares the at-the-money IV with the past year of the nearest expiry's IV.
- "Liquid only" keeps the indices and the 50 stocks with the most money traded in the cash market on each of the last two days. A busy share usually has busy options, but not always.
- "OI % chg" adds up the first three futures, so positions moving to the next month cancel out. "OI, 1 month" is the chosen month's future alone.
- An open interest action, such as long build-up, is shown only when the future moved at least 1% and the open interest of this month and the next at least 3%.
- Live open interest can be far above the exchange's final count. On 23 December 2026 NIFTY showed +14.1% live and +3.7% in the closing file; almost all of that gap was in the December contract, which was about to expire. Every change in open interest and every action therefore says "live" or "closing".
- PCR adds up the two nearest monthly expiries, and for an index the next weekly one too. Point at a figure to see each expiry. Pointing at a row shows quick links to its charts and chain.
- With Kite, prices, IV, volume and open interest are live. PCR and max pain stay at the last close, because they need every option of every name.

### Stock data

Volume, open interest, technical signals and the strikes nearest the money for one symbol. You can add dated notes, and star names for the [watchlist](#watchlist) that the Screener and Technical signals pages can filter by. Both are saved in `data/desk.json`.

### Technical signals

Every F&O name whose candle touched its average of 50, 100 or 200 closes, or formed a candle pattern, by day, week or month. Hourly signals need Kite.

- A moving-average signal means the average lies between the candle's low and high. This gave 14 of the 15 daily signals Sensibull listed on 23 December 2026.
- Candle rules are fitted to the patterns Sensibull lists for SBIN and about 20 other names. They find every one of those, and one more that Sensibull does not show.
- **Show more** gives the name's PCR, volume, open interest, IV and results date, draws the closes and shows how often the price really rose after earlier signals, against the usual rate.
- "So far" marks a week or month that is not over. **More patterns** adds other well-known patterns, and all patterns of an index. Sensibull lists neither.
- Code: [signals.py](src/optionsbot/analysis/signals.py) and [screener.py](src/optionsbot/analysis/screener.py).

### Positions

Your F&O positions from Kite, by underlying or in groups you name: booked and unbooked P&L, limits, break-even, Greeks and decay. It needs a Kite login.

- **Analyse** opens the payoff, tables and Greeks of the ticked positions, with the profit and loss still left.
- **Exit list** is a list to copy into Kite. The app cannot place, change or close anything.
- P&L is before charges, as in Kite. **Charges** estimates them for today, line by line. **Add P&L** counts a result Kite no longer shows.
- The settings button hides columns, shows lots, and adds shares traded for the day (MIS).
- Groups and manual P&L are saved in `data/desk.json`. A group remembers contract names, never quantities or prices.

### Watchlist

Ten lists of names, single option or futures contracts, and strategies followed as one price. Drag entries into order, or press Alt with the up or down arrow.

- An opened name shows the day's range, ATM IV, IV percentile, PCR and max pain of the nearest expiry, with links to the other pages.
- **B** and **S** add a contract or strategy to the builder. They place nothing.
- The chart shows daily, weekly or monthly candles with open interest at each strike. It is one component, [SymbolChart.tsx](web/src/SymbolChart.tsx), that takes only a symbol.
- The star on other pages adds a name to the list used last. Lists are saved in `data/desk.json`; the single watchlist of earlier versions becomes list 1.

### Big moves

The Big moves page shows "big move" signals (a Bollinger squeeze breakout on 5-minute candles) for any symbol, with a checklist of which rules the latest candle meets. It shows signals only. **Tested on a year of 1-minute candles, these signals had no edge after costs**, and the page says so. Rules and results: [docs/21-big-move-signal.md](docs/21-big-move-signal.md).

Candles come from Kite once you log in: a new symbol loads its last 30 days by itself and then updates every 20 seconds while the page is open.

### Drafts

The Drafts page follows pretend trades. A portfolio holds strategies, and a strategy holds orders in options and futures. It shows booked and unbooked P&L, break-evens and Greeks, and supports part exits, notes and an orderbook. **Save as draft** on the Strategy page sends a position there.

- Drafts are saved in `data/drafts.json` on this computer. The version before the last save is kept in `data/drafts.json.bak`.
- P&L is at average cost, before charges unless you switch them on. Break-even, maximum profit and maximum loss are always after charges.
- Expired contracts settle at the exchange's closing price on expiry day, so they can differ from an app that keeps the last traded price.
- Futures beyond the nearest month need a live Kite login.

### FII / DII

The FII / DII page shows what foreign funds (FII), Indian funds (DII), brokers' own desks (Pro) and clients hold in futures and options, and what FII and DII buy and sell in the cash market. It has a one-day summary with a replay, a Futures and options tab with four daily charts for each participant, the cash market by day and month, and FII history. While the dashboard runs it checks for new figures every half hour after 6 pm.

- Set it up once with `python -m optionsbot.marketdata.flows --cash-history`. It fetches about a year of open interest and the earlier cash figures. The value file from NSE is old-format Excel, read with `xlrd` (in the `web` extra).
- NSE gives cash totals for the latest day only. Earlier days, from 16 March 2026, come from [lavaleshgupta-dev/fii-dii-data](https://github.com/lavaleshgupta-dev/fii-dii-data) (MIT) and [FinBizNet india-market-data](https://github.com/FinBizNet-AI-Tech-Pvt-Ltd/india-market-data) (CC BY 4.0). If the dashboard misses an evening, it tries those two for the gap.
- Bullish and bearish follow the direction of a position and its change. Mild, medium and strong are this app's own scale, explained on the page, and are not a forecast.
- Everything is stored in `data/flows.sqlite`.

### Calendar

Three tabs: Economic, Stock results and Holidays. The dashboard updates them by itself while it runs, or load them with
`.venv/bin/python -m optionsbot.marketdata.events`. Everything is kept in `data/calendar.json`.

- **Economic:** US dates are the published 2027 schedules (White House budget office, National Association of Realtors, Federal
  Reserve). India and China rows use the day each figure normally comes out and are marked "usual date". The date tables are in
  `src/optionsbot/analysis/economy.py`, end on 31 Dec 2027 and need extending once a year. RBI dates are known up to 5 Feb 2027.
  Figures come from FRED and India's statistics ministry (MoSPI), expected values from Forex Factory's weekly export.
  RBI's rate itself has no free feed, so that row shows only the date.
- **Stock results:** NSE's results dates, dividends, splits, bonuses, rights and buybacks for shares that have options.
- **Holidays:** NSE's own list, plus New York Stock Exchange holidays worked out from its rules.

### IV chart

Daily price candles with at-the-money (ATM) volatility drawn over them, for the three indices and every stock with options. Pick a line or candles, and any dates from the first stored day. Ranges too long for candles are drawn as a line. The dashboard adds each new day by itself in the evening.

- **Candles** come from the daily files of NSE (indices and shares) and BSE (SENSEX), with SENSEX before 15 April 2025 from Yahoo Finance, and are kept in `data/eod.sqlite`.
- **ATM IV** is this app's own figure, from the nearest expiry after each day. Against 30 days of Sensibull's NIFTY chart it was 0.6 points apart on average and 2.6 at most.
- Old prices are adjusted for splits and bonuses, but not for demergers. A demerger looks like a sudden fall, such as TMPV on 14 October 2025 or VEDL on 30 April 2026, which is probably one.

### Live charts and Straddles

**Live charts** draws eleven figures of one symbol on a shared time axis: the moving at-the-money (ATM) straddle, straddles and strangles you choose, options open interest and its change, PCR, max pain, futures open interest and its change, option IV, India VIX and IV percentile. **Straddles** compares up to eight strategies and breaks one down into its price, VWAP, each option and open interest. Both pages share one list of strategies, kept in your browser.

- **Without a Kite login** there is one point a day, from the stored closing files, for up to five years. Futures open interest is then all months together, and there is no VWAP.
- **With a Kite login** the charts can use 1, 5, 15, 30 or 60 minute candles from Kite and refresh every 20 seconds. Kite allows three requests a second and each contract needs its own, so the first load of an expiry takes about half a minute or more. Kite has no candles for expired contracts.
- To save requests, contracts that hold very little open interest keep the figure of the last close within the day. Together they are about 3% of an expiry's total.
- The number in brackets is the change since the previous close **of the same strikes**. The moving straddle changes strike as the price moves, so its line shows what an ATM straddle cost, not the profit of one trade.
- "Open interest change" compares the same contracts at both points, also on the day the nearest expiry moves on.

### Open interest

The Open interest page has five tabs: change at each strike, total at each strike, chosen strikes over time, all options over time, and futures over time.

- **OI change** compares two moments. With a Kite login those are any two minutes of the day, where 9:15 AM means the close before. **Custom range** counts from the start of the first day to the end of the last, up to five years back.
- **Open interest** also shows any past day. Striped parts of a bar were added that day and outlined parts were closed. **Replay change** plays the day: from one close to the next, or in steps within the day with a Kite login.
- **Multi-strike OI** starts with the three CE and three PE strikes that traded most. You can add your own strikes, and groups whose strikes are added up as one line. Both are kept in your browser.
- **Option OI over time** counts whatever was the current or next week or month on each day, and an expiry through its last day. **By date** follows fixed expiries instead.
- **Futures OI over time** colours each day by what the price and open interest did together. Open interest by month is stored for the last year; before that the bars count every month.
- Several expiries can be added together. A strike that was not listed at the start counts as zero then.
- The totals under the chart cover only the strikes shown.

### Strategy

The Strategy page has your trades and 38 ready-made strategies on the left, and what they can make or lose on the right. A ready-made strategy places its strikes in equal steps around the at-the-money strike, sized by the expected move. **Save strategy** keeps it in a portfolio named "Saved strategies", which is also on the Drafts page. Only 17 of the strategies can be backtested, and only those show the test button.

- Untick a trade to leave it out of every figure without removing it.
- **Shift** moves every strike, **Width** moves the CE and PE sides apart, and **Hedge** changes the gap to the outer strikes. Each step takes the prices of that moment as entry prices.
- **IV of each strike** changes the volatility of one strike or of all.
- **Positions** lists your open F&O positions from Kite and loads the ticked ones at their average price. The app cannot change or close them.

### Strategy wizard

Say that a name will be above, below or between prices on a day. The page lists the single options and small spreads that would gain, for one lot.

- Two expiries are searched: the first on or after your day, and the last of that month. Strikes run from ten below to ten above the price. Spreads are 4 to 10 strikes wide.
- Profit is at your price on your day, before charges, with volatility unchanged. For a range it is the lowest profit anywhere in the range. Break-even is at expiry.
- Capital is an estimate. It is within 1% of every trade in a list Sensibull showed on 23 December 2026, for an index. For shares the exchange sets margins one by one, so it can be further off. Opened rows show Kite's own margin after a login.
- Spreads that are paid for start at or out of the money. The others would only repeat a credit spread through options that trade less.
- Max loss and chance of profit are not on Sensibull's page. The list is sorted by profit if you are right, not by how likely that is.
- Code: [wizard.py](src/optionsbot/analysis/wizard.py).

### Market analysis

What each stored close says about NIFTY and BANKNIFTY, and a place for your own verdict.

- The app writes six parts from stored data: Chart, Open Interest, PCR, Participant Options Data, FII Futures Data and FII Stock Data. They are facts, not a forecast.
- A day's page is named after the session it is for, as on Sensibull. The page for 23 December describes the close of the 22nd.
- After an expiry day the page says that open interest and PCR mean little.
- **Verdict** and **Trades** are yours. They are saved in `data/desk.json` on this computer. The history shows them beside what NIFTY did in the session after.
- FII and DII figures go back about a year, closes about two years on this page.
- Code: [daybrief.py](src/optionsbot/analysis/daybrief.py).

### Orders

Today's orders of your Kite account, its stop-loss orders (GTT) and its alerts. It needs a Kite login.

- The app only reads these three lists. It cannot place, change or cancel anything, and it keeps no copy. Tests check that every other order address and method stays blocked, holdings included.
- Kite gives the current day's orders only. Finished GTT orders stay in its list for about a week.
- **Charges** are worked out order by order for options and futures. They match the 218.99 of a saved Sensibull page line by line. Shares are not counted.
- **Conditional exits** are Kite alerts: some only tell you, others place orders in Kite when their condition comes true.
- Code: [daybook.py](src/optionsbot/analysis/daybook.py), and `day_orders`, `stops` and `price_alerts` in [kite.py](src/optionsbot/marketdata/kite.py).

### Expiry trades

For NIFTY, BANKNIFTY and SENSEX, this page offers small trades with a limited loss, four for a bullish or bearish view and three for a neutral one, on the close at the nearest expiry.

- A bullish trade buys a CE and sells the CE at the named level. A bearish one does the same with PE. A neutral one is an iron condor.
- The levels are the strike nearest the price, the ones on either side, and one about 1% away. The neutral ranges run two strikes to each side of the nearest strike, one to each side, and from the nearest strike to the next one up. Spreads are about 0.5% of the price wide. This copies what Sensibull's page showed on 23 December 2026, and the names from Defensive to YOLO are not a measure of probability.
- Profit and loss on the cards are before charges. The details window shows the charges and the chance of profit.
- Code: [expirytrades.py](src/optionsbot/analysis/expirytrades.py).

### Backtests

The Backtest page runs 17 option strategies over the stored closing prices with [optopsy](https://github.com/goldspanlabs/optopsy). It uses each contract's real lot size and adds Indian charges and a bid-ask spread that you set. Each average comes with its 95% likely range, because a year holds only about 50 weekly trades. You can limit a test to trades opened since November 2024 or in the last year, and see the result year by year.

- Tests use **every stored year**, the one exception to the November 2024 start this project sets for its data (see [Design principles](#design-principles)). Older years had smaller lots and more weekly expiries, so they say less about trading today. STT and exchange charges are those of each trade's own day; brokerage and the other charges are today's.
- Entries, exits and stops use **daily closing prices**, so intraday rules can't be tested and a fast move can go past a stop.
- Margin for sold options is not counted.
- A contract that barely traded on a day gets an estimated price, and the page counts how often that was used. Trades never open at an estimated price.

optopsy is licensed under **AGPL-3.0**, unlike this MIT repository. That makes no difference for personal use. If you share this app or host it for others with optopsy installed, the AGPL's terms cover the combined work. Leave out the `backtest` extra to avoid that: the rest of the dashboard works without it.

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). Pull requests are welcome; only the repository owner merges to `main`, and all changes must pass the test suite in CI.

## Design principles

- Market data predating November 2024 is rejected everywhere except in the dashboard's charts and backtests: contract specifications and expiry conventions changed materially, making older data unrepresentative
- Positions are never valued optimistically: missing quotes carry the last known mark, never a fabricated price
- All safety-critical state survives process restarts
- Every tunable parameter lives in configuration, not code
