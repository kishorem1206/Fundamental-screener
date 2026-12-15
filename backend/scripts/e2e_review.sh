#!/usr/bin/env bash
# Browser check of the review queue on Portfolio → Reconciliation (T2), on the bench only: see scripts/e2e_review.py.
#   cd backend && scripts/e2e_review.sh --user 12 --cost-share 68.8503 --ipo TATACAP=326
set -euo pipefail
cd "$(dirname "$0")/.."
# shellcheck disable=SC1091
source scripts/bench_env.sh >/dev/null
export LLM_PRIMARY=groq
exec uv run python scripts/e2e_review.py "$@"
