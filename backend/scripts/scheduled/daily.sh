#!/bin/zsh
# Every evening: each person's broker import (the day's Kite trades, Dhan / Upstox history), prices, the day-after results re-reads (Quick Screener, Combined Score
# and decisions for stocks that reported), price-based scores for every stock, CANSLIM,
# stages and convergence, NSE's bhavcopy with delivery for Daily Market Intelligence, macro, FPI and news, company KPIs from new filings, then full analyses for stocks whose new quarter has landed.
JOB=daily
source "$(dirname "$0")/_common.sh"
$PY -m app.portfolio.nightly
$PY -m app.prices.runner
$PY -m app.results.runner
$PY -m app.results.estimates
$PY -m scripts.refresh_price_scores
$PY -m app.canslim.runner
$PY -m app.stages.runner
$PY -m app.trendlines.runner
$PY -m app.market.runner
$PY -m app.daily.runner
$PY -m app.convergence.runner
$PY -m app.macro.runner
$PY -m app.company_kpis.runner
$PY -m app.results.full_analysis
echo "=== $(date '+%Y-%m-%d %H:%M:%S') $JOB done"
