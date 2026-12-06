# Daily Market Intelligence

Markets → Daily Market Intelligence. A daily discovery layer: it ranks and points, and feeds no score.
It shares stock data and prices with the rest of the app, but no scoring method. Built in four phases
on 2026-11-12.

## Pages and components

| Part | File |
|---|---|
| Page, filters, overview, sector heatmap | `frontend/src/pages/markets/daily/DailyPage.tsx` |
| Ranked table (sort, top N, CSV, watchlist star, expandable rows) | `frontend/src/pages/markets/daily/MoverTable.tsx` |
| Column definitions | `frontend/src/pages/markets/daily/columns.tsx` |
| Unusual volume, Expansion, Highs & lows, Closing strength, Accumulation, Delivery activity, Sector rotation, Research shortlist | `frontend/src/pages/markets/daily/sections.tsx` |
| Types | `frontend/src/pages/markets/daily/types.ts` |
| Drawer "Open Stage chart / Trendline chart" | `frontend/src/shared/components/StockGlance.tsx` (`openOnPage`), `App.tsx` |

## Backend and endpoints

| Item | File / endpoint |
|---|---|
| NSE bhavcopy fetch and store, ETF list | `backend/app/markets/daily/bhavcopy.py` |
| Session table (every formula below) | `backend/app/markets/daily/session.py` |
| Accumulation measures and score | `backend/app/markets/daily/accumulation.py` |
| Other engines' readings for the shortlist | `backend/app/markets/daily/research.py` |
| Nightly step | `backend/app/markets/daily/runner.py` (in `scripts/scheduled/daily.sh`, after `app.markets.structure.runner`) |
| `GET /api/daily/session?on=` | one completed session, all shares, gzipped (about 450 KB) |
| `GET /api/daily/sessions` | stored sessions for the date picker |
| `GET /api/daily/research` | framework, convergence, Quick Screener, CANSLIM, stage, trendline, sector rotation per stock |
| Tables | `nse_bhavcopy_daily` (migration 0064), `nse_etfs` (0065) |

## Sources

| Metric | Source |
|---|---|
| Close, previous close, OHLC, volume, turnover, trades, delivery qty and % | NSE full bhavcopy `sec_bhavdata_full_DDMMYYYY.csv` (official, completed session) |
| Nifty 50 / 500 | NSE index close file (`app/prices/nse_indices.py`), filled by the nightly step when the price job missed a day |
| Split and bonus factors | `nse_corporate_actions` |
| Index membership | `index_constituents` (Nifty 50 / 100 / 200 / 500) |
| ETFs | NSE `eq_etfseclist.csv` |
| % above 20 / 50 / 200-day averages | Market Structure's breadth (`market_breadth_daily`), not recomputed |
| Sector rotation class | Market Structure (RS-ratio and momentum of the sector's NSE index against Nifty 500) |
| Fundamentals, stage, trendline, CANSLIM, Quick Screener | each engine's stored table, read as is |

## Formulas

All on split-adjusted series of completed sessions. A session is left out of its own averages.

- **Change %**: close ÷ NSE's previous close − 1.
- **Avg volume 20 / 50**: the mean of the 20 / 50 sessions before. It needs 15 / 40 of them traded.
- **RVOL**: volume ÷ avg volume 20.
- **Volume trend**: the mean volume of the last 5 sessions ÷ avg volume 20.
- **Turnover**: NSE turnover (₹ lakh) ÷ 100.
- **Delivery change**: delivery % − the previous session's delivery %, in points.
- **RSI 14**: Wilder's RSI on adjusted closes. It needs 30 sessions.
- **RS 20**: the 20-session return − Nifty 500's 20-session return.
- **CLV**: ((close − low) − (high − close)) ÷ (high − low). It is blank when high = low.
- **20-day high**: the highest high of the 20 sessions before. "Near resistance" means 0–3% below it; a
  "breakout" is a close above it.
- **10 / 20-day range**: (highest high − lowest low) ÷ close.
- **52-week high / low**: Market Structure's rule. The session's high (low) beats the highest (lowest) of
  the 251 sessions before, with at least 200 traded.
- **Stored-history high**: the highest high in the app's price store, from Sep 2023. It is not an all-time
  high.
- **Weekly / monthly blocks**: the last 5 / 21 sessions as one bar. Change is against the close before it,
  RVOL against the mean of the 4 / 3 blocks before, and CLV on the block's high, low and close.
- **OBV / A/D 20**: the change over 20 sessions in On-Balance Volume and in Σ(CLV × volume), measured in
  days of average volume.
- **Up/down volume**: volume on up days ÷ volume on down days over 20 sessions.
- **Delivery trend**: the mean delivery % of the last 10 sessions − the 40 before. The delivery quantity
  trend is the same comparison as a ratio.
- **Delivery vs usual**: today's delivery % − its mean of the 60 sessions before, also shown in standard
  deviations.
- **ATR ratio**: ATR 14 now ÷ ATR 14 twenty sessions ago.
- **Dry-up**: the mean volume of the last 5 sessions ÷ the 50-session average.
- **Early-accumulation score**: given only to consolidating shares. That means a 20-session range ≤ 15%,
  a net move ≤ 60% of the range, and a 20-session return between −8% and +15%. Points per sign:
  - up/down volume: 20;
  - OBV: 20;
  - A/D: 15;
  - volume shape: 10;
  - delivery: 15;
  - support: 10;
  - contraction: 10.

  The total is rescaled to 100 over the signs that have data. ETFs are never scored. It counts signs
  present: **it is not a forecast and has not been tested against later returns.**
- **Research shortlist**: seven checks, each reading one engine's number. A stock is listed by how many it
  meets, then by accumulation score. Nothing is blended.
  - quality ≥ 70;
  - sector index Leading or Improving;
  - RS 20 > 0;
  - accumulation ≥ 60;
  - 20-session range ≤ 12% and close 0–5% below the 20-day high;
  - a daily or weekly trendline pre-breakout or developing, with the price 0–3% below the line;
  - Stage 1 near breakout, or early or established Stage 2.

## Refresh

- NSE's file arrives in the evening (usually by 18:30 IST).
- The nightly daily job (20:30) runs `app.markets.daily.runner`. It fetches every missing session and the ETF
  list, fills missing NSE index closes, and clears the cached session table. A missed night catches up
  on the next run.
- Engine readings for the shortlist are cached for 10 minutes. They can be newer than the completed
  session, because some engines also update during market hours.

## Unavailable or limited

- **Intraday**: the page shows completed sessions only. Live candles exist elsewhere in the app, but not
  here.
- **Institutional buying**: there is no institutional transaction data. Delivery is never labelled as
  institutional.
- **All-time high**: only the stored history from Sep 2023, and it is labelled so.
- **EMA breadth**: % above the averages uses Market Structure's simple averages, not EMAs.
- **Watchlist**: the Stage watchlist, which is shared by every account, not per person.
- **Excel export**: CSV, which opens in Excel.
- **Holiday files**: on a holiday NSE's archive serves the previous session's file again. The date inside
  the file decides, and copies stored before that check were removed (16).
- **Partial breadth**: when Market Structure's breadth read too few stocks on a day (the nightly job had
  not run), the overview marks it incomplete.
- **Unused endpoint**: the older `/api/market-movers` (IndianAPI.in free plan) is not used by any page.
