#!/usr/bin/env bash
# Browser check of the Elliott Wave tab (E3), on the bench only: see scripts/e2e_elliott.py.
#   cd backend && scripts/e2e_elliott.sh            # all cases (X1–X4)
#   cd backend && scripts/e2e_elliott.sh X1 X2      # some cases
set -euo pipefail
cd "$(dirname "$0")/.."
# shellcheck disable=SC1091
source scripts/bench_env.sh >/dev/null
export LLM_PRIMARY=groq
exec uv run python scripts/e2e_elliott.py "$@"
