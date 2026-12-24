#!/bin/zsh
# Sunday: SEBI orders and rating letters, decisions with the current flags, analysts'
# estimates, corporate actions, new IPO listings, NSE's index lists, then the trendline backtest.
JOB=weekly
source "$(dirname "$0")/_common.sh"
# NIGHTLY_RUNNER=chain in backend/.env (plan Phase 8, needs the user's approval): the same steps through
# app/jobs/nightly.py under the price-jobs lock the backend's catch-up also takes. Default: the lines below.
if grep -qE '^NIGHTLY_RUNNER="?chain"?' .env 2>/dev/null; then
  $PY -m app.jobs.nightly weekly
  echo "=== $(date '+%Y-%m-%d %H:%M:%S') $JOB done"
  exit 0
fi
$PY -m app.fundamental.risk.runner --sebi --read-orders --credit --months 2 --refresh-decisions
$PY -m app.ingestion.estimate_revisions_client
$PY -m app.ingestion.nse_mcp.runner --actions
$PY -m app.prices.runner --shares   # NSE issued shares and market cap for every stock
$PY -m scripts.update_ipo_universe
$PY -m scripts.refresh_nifty_lists
$PY -m app.technical.trendlines.backtest
$PY -m app.technical.elliott.backtest   # how past Elliott readings went (display only; skips until 0087 is applied)
$PY -m app.technical.setups.history --save
$PY -m app.technical.bollinger.maintain
echo "=== $(date '+%Y-%m-%d %H:%M:%S') $JOB done"
