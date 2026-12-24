#!/bin/zsh
# Every evening: each person's broker import (the day's Kite trades, Dhan / Upstox history), prices, the day-after results re-reads (Quick Screener, Combined Score
# and decisions for stocks that reported), price-based scores for every stock, CANSLIM,
# stages and convergence, NSE's bhavcopy with delivery for Daily Market Intelligence, macro, FPI and news, company KPIs from new filings, then full analyses for stocks whose new quarter has landed.
JOB=daily
# Paused by the user on 23 Dec 2026 for a month: it runs again by itself from this date. Delete these lines to resume earlier.
PAUSED_UNTIL=2027-01-23
if [[ "$(date '+%Y-%m-%d')" < "$PAUSED_UNTIL" ]]; then
  echo "=== $(date '+%Y-%m-%d %H:%M:%S') $JOB paused until $PAUSED_UNTIL"
  exit 0
fi
source "$(dirname "$0")/_common.sh"
# NIGHTLY_RUNNER=chain in backend/.env (plan Phase 8, needs the user's approval): the same steps through
# app/jobs/nightly.py under the price-jobs lock the backend's catch-up also takes. Default: the lines below.
if grep -qE '^NIGHTLY_RUNNER="?chain"?' .env 2>/dev/null; then
  $PY -m app.jobs.nightly daily
  echo "=== $(date '+%Y-%m-%d %H:%M:%S') $JOB done"
  exit 0
fi
$PY -m app.portfolio.nightly
$PY -m app.prices.runner
$PY -m app.fundamental.results.runner
$PY -m app.fundamental.results.estimates
$PY -m scripts.refresh_price_scores
$PY -m app.canslim.runner
$PY -m app.technical.stages.runner
$PY -m app.technical.trendlines.runner
$PY -m app.technical.bollinger.gapfill   # 5-minute days missed while the backend was off, from Yahoo (60 days)
$PY -m app.technical.bollinger.yahoo_bars   # completed 5-minute candles of the last 5 sessions from Yahoo (real OHLCV)
$PY -m app.technical.bollinger.scan
$PY -m app.technical.mtf.scan
$PY -m app.technical.elliott.scan
$PY -m app.technical.setups.scan
$PY -m app.markets.structure.runner
$PY -m app.technical.opportunities.structure_job
$PY -m app.technical.opportunities.build --snapshot
$PY -m app.markets.daily.runner
$PY -m app.convergence.runner
$PY -m app.markets.macro.runner
$PY -m app.fundamental.company_kpis.runner
$PY -m app.fundamental.results.full_analysis
echo "=== $(date '+%Y-%m-%d %H:%M:%S') $JOB done"
