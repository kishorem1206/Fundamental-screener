#!/usr/bin/env bash
# Resets the benchmark database to its frozen starting state, so every baseline and replay run
# begins from identical data.
#
#   scripts/bench_reset.sh seed    # once: freeze the current screener_bench as screener_bench_seed
#   scripts/bench_reset.sh reset   # before each run: screener_bench := copy of screener_bench_seed
#
# Only ever touches the two bench databases; the production "screener" database is refused by name.
set -euo pipefail

CONTAINER=screener-postgres
PGUSER=screener
BENCH=screener_bench
SEED=screener_bench_seed

psql_c() { docker exec "$CONTAINER" psql -U "$PGUSER" -d postgres -v ON_ERROR_STOP=1 -At -c "$1"; }

guard() {
  for name in "$@"; do
    case "$name" in
      screener_bench|screener_bench_seed) ;;
      *) echo "refusing to touch database '$name'" >&2; exit 2 ;;
    esac
  done
}

drop_connections() {
  psql_c "select pg_terminate_backend(pid) from pg_stat_activity where datname = '$1' and pid <> pg_backend_pid();" >/dev/null
}

case "${1:-}" in
  seed)
    guard "$BENCH" "$SEED"
    if [ "$(psql_c "select 1 from pg_database where datname = '$SEED'")" = "1" ]; then
      echo "$SEED already exists; leaving it as it is"; exit 0
    fi
    drop_connections "$BENCH"
    psql_c "create database $SEED template $BENCH;"
    echo "seeded $SEED from $BENCH"
    ;;
  reset)
    guard "$BENCH" "$SEED"
    [ "$(psql_c "select 1 from pg_database where datname = '$SEED'")" = "1" ] || { echo "no $SEED; run: $0 seed" >&2; exit 1; }
    drop_connections "$BENCH"
    drop_connections "$SEED"
    psql_c "drop database if exists $BENCH;"
    psql_c "create database $BENCH template $SEED;"
    echo "reset $BENCH from $SEED"
    ;;
  *)
    echo "usage: $0 seed|reset" >&2; exit 1 ;;
esac
