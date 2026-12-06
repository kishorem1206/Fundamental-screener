"""Multi-timeframe RSI and MACD screeners (asked 2026-11-20: "the same kinda page" as the Bollinger screener).

Built on the Bollinger screener's candle store (app/technical/bollinger/candles.py: NSE daily prices for 1M/1W/1D, NSE-recorded
5-minute candles with a Yahoo backfill for intraday, session-aligned 2H/4H, completed vs in-progress candles), and on the
Technical Screener's existing engines, run per timeframe with standard settings (user decision):
  rsi.py        Wilder RSI 14; momentum signals from the RSI Momentum engine (60 as the line, 20-candle lookback);
                divergences from the RSI Divergence engine (regular and hidden, bullish and bearish)
  macd.py       MACD 12/26/9 EMA on close from the MACD engine: histogram state, crossovers with zero-line context
  confluence.py the 0–100 score and readiness, shared shape, indicator-specific rules in rsi.py / macd.py
  scan.py       one pass per stock computes both, stores mtf_scan / mtf_confluence; incremental by completed candles
Everything uses completed candles only; the forming candle is reported separately. Nothing feeds another score.
"""
