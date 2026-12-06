# Claude migration: working record

The app's model calls are moving from Groq GPT-OSS 20B (OpenAI SDK) to Claude through the Anthropic SDK:
**Haiku 5.5 (`claude-haiku-5-5`) for extraction, Opus 5.5 (`claude-opus-5-5`) for reasoning**, with Groq
kept as the fallback. The approved plan (revision 4) is `~/.claude/plans/fizzy-nibbling-lantern.md`.

| File | What it holds |
|---|---|
| [STATUS.md](STATUS.md) | Where each phase and batch stands, user decisions, how to run the bench and gates, what is next |
| [FINDINGS.md](FINDINGS.md) | Everything found along the way: bugs fixed, production issues, data traps, design decisions and why |
| [METRICS.md](METRICS.md) | Measured results: pilots, gates, accuracy against the gold sets, latency, cost |

Related code and data:
- Adapter: `backend/app/llm/client.py` (`ask`, `extract_json`), prices `backend/app/llm/pricing.py`, schemas `backend/app/llm/schemas/`
- Number check: `backend/app/fundamental/validation/grounding.py`
- Bench tooling: `backend/app/bench/` (trace, SOURCE_REPLAY), `backend/scripts/bench_env.sh`, `bench_reset.sh`,
  `baseline_capture.py`, `idempotency_audit.py`, `dedupe_metric_ledger.py`
- Gold sets (verified): `backend/tests/gold/` (see its README)
- Run outputs (gitignored): `backend/reports/baseline/2026-12-05/` (baseline, replays, pilot_1b, pilot_1e1, pilot_1e2, pilot_1e3, pilot_1c_side_by_side.md)

Last updated: 2026-12-05, before batch 1e-4.
