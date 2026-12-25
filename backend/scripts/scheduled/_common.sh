# Shared by the launchd jobs: move to the backend and make sure the database is up.
export PATH=/usr/local/bin:/opt/homebrew/bin:/usr/bin:/bin:/usr/sbin:/sbin
ulimit -n 8192   # launchd starts jobs at 256 open files, far too few for Yahoo's threaded downloads
cd "$(dirname "$0")/../.." || exit 1
PY=.venv/bin/python
# Scheduled jobs use the free models only (user, 2026-12-06): these override backend/.env for every step, so
# LLM_PRIMARY=claude there applies only to what the user starts in the app. See app/jobs/free_models.py.
export LLM_PRIMARY=groq COMPANY_KPI_READER=gemini
echo "=== $(date '+%Y-%m-%d %H:%M:%S') $JOB start"
caffeinate -i -w $$ &  # a long run must not stop for idle sleep
renice 15 $$ >/dev/null  # the app and everything else on the Mac go first (user, 25 Dec 2026)
if ! nc -z localhost 5434 2>/dev/null; then
  open -a Docker
  for _ in $(seq 1 40); do docker info >/dev/null 2>&1 && break; sleep 3; done
  docker compose -p containers -f ../containers/docker-compose.yml up -d
  for _ in $(seq 1 30); do nc -z localhost 5434 2>/dev/null && break; sleep 2; done
fi
if ! nc -z localhost 5434 2>/dev/null; then
  echo "=== $(date '+%Y-%m-%d %H:%M:%S') $JOB stopped: database not reachable"
  exit 1
fi
# Each step of the job is kept for the app's Background jobs page (app/jobs/steps.py). The job itself is kept from its first step on.
RUN=
job_step() {  # called as "$PY -m module arguments"
  shift
  if [[ "$1" == app.jobs.nightly ]]; then .venv/bin/python -m "$@"; return; fi  # keeps its own record
  if [[ -z "$RUN" ]]; then
    RUN=$(.venv/bin/python -m app.jobs.steps begin $JOB $$)
    if [[ $? -eq 3 ]]; then echo "=== $(date '+%Y-%m-%d %H:%M:%S') $JOB stopped: it is already running"; RUN=; exit 0; fi
    [[ -z "$RUN" ]] && RUN=none
  fi
  .venv/bin/python -m app.jobs.steps step $RUN "$@"
}
trap '[[ -n "$RUN" ]] && .venv/bin/python -m app.jobs.steps end $RUN' EXIT
PY=job_step
