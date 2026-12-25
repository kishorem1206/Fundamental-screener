#!/bin/zsh
# Once a week: NSE's IPO list, and the newly listed companies added to the app. No launchd schedule: the backend starts it
# (app/jobs/missed.py) once Sunday 9:00 has passed, the app is open and the market is closed. Log: cache/scheduled_ipo.log
JOB=ipo
source "$(dirname "$0")/_common.sh"
$PY -m scripts.update_ipo_universe
echo "=== $(date '+%Y-%m-%d %H:%M:%S') $JOB done"
