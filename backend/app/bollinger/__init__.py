"""Multi-timeframe Bollinger Bands screener (brief: Important md files/Bollinger band.md; decisions in memory, 19 Nov 2026).

  sessions.py   NSE's 09:15–15:30 IST session: which candle a moment belongs to, when a candle is complete.
  candles.py    the ten timeframes for one stock. 1M/1W/1D from the stored NSE daily prices (app/prices);
                5M from intraday_bars; 10M/15M/30M/1H built from 5M inside each session; 2H/4H from 1H; older
                1H from stored 60-minute candles. Each candle says whether it is complete.
  recorder.py   records 5-minute candles from NSE's minute feed (source NSE), called by the live-price job.
  backfill.py   fills past intraday candles from Yahoo once (source YAHOO) for the intraday universe.
  universe.py   which stocks get intraday candles: Nifty 500, plus flagged and opened stocks.
  engine.py     Bollinger Bands (20, SMA, 2σ, population σ as TradingView) and every metric in the brief's §4,
                on completed candles only; the in-progress candle is reported separately.

A research tool: nothing here is a buy or sell call, and nothing feeds another screen's score.
"""
