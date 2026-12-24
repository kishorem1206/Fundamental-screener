#!/bin/zsh
# Saves NSE's option prices of NIFTY and BANKNIFTY every minute, 9:15 to the close, for the F&O charts within the day (user, 24 Dec 2026).
# Runs with the app closed and needs no database. Not part of the nightly job, so that job's pause does not touch it. HOW_TO_RUN.md, "Scheduled runs".
export PATH=/usr/local/bin:/opt/homebrew/bin:/usr/bin:/bin:/usr/sbin:/sbin
cd "$(dirname "$0")/../.." || exit 1
caffeinate -i -w $$ &  # no idle sleep until the close
until .venv/bin/python -m app.fno.marketdata.record; do  # ends well after the close, on a holiday, or when another copy runs
  [[ "$(date '+%H%M')" -ge 1536 ]] && break
  echo "$(date '+%Y-%m-%d %H:%M:%S') stopped by an error, starting again in a minute"
  sleep 60
done
