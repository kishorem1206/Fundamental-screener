# Benchmark environment: source this before any baseline, replay or benchmark run.
#
#   source scripts/bench_env.sh
#
# Points the app at the screener_bench copy of the database, gives every Redis cache a bench-only
# prefix, and stops document writes to MinIO. Environment variables override backend/.env, so the
# production values there are left as they are. Never export ANTHROPIC_API_KEY here (see the plan).

if [ ! -f "$PWD/app/config.py" ]; then
  echo "bench_env.sh: source this from the backend folder" >&2
  return 1 2>/dev/null || exit 1
fi

# Reports, rendered PDFs and the BSE/NSE PDF download cache (<reports_dir>/../cache) all derive from
# REPORTS_DIR, so a bench run never writes next to production reports (whose ids it would collide with).
export REPORTS_DIR="$PWD/reports/bench/output"
export DATABASE_URL="postgresql://screener:screener@localhost:5434/screener_bench"
export REDIS_KEY_PREFIX="fa_bench:"
export TECHNICAL_REDIS_KEY_PREFIX="screener_bench:"
export STORAGE_READ_ONLY="true"
export LIVE_PRICES="false"
export FNO_UPDATES="false"
export FNO_DATA="$PWD/data/fno-bench"      # a copy: cp -c -R data/fno data/fno-bench
export FA_BENCH="1"
export VALIDATION_MODE="record"      # Phase 2 shadow validation (production: off until migration 0076 is approved)
