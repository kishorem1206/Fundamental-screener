#!/usr/bin/env bash
# Browser tests of the drawing tools (D1), on the bench only: see scripts/e2e_drawings.py.
#   cd backend && scripts/e2e_drawings.sh            # all cases (E1–E14)
#   cd backend && scripts/e2e_drawings.sh E3 E4      # some cases
set -euo pipefail
cd "$(dirname "$0")/.."
# shellcheck disable=SC1091
source scripts/bench_env.sh >/dev/null
export LLM_PRIMARY=groq
exec uv run python scripts/e2e_drawings.py "$@"
