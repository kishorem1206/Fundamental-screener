# Agent orchestration (Claude Code, Phase 3 of the Claude migration)

Written for whoever uses or changes the project's Claude Code setup. It covers research sessions run in
Claude Code; the app's own model calls are described in `docs/claude-migration/`.

## Shape
```
research-orchestrator (main session: claude --agent research-orchestrator)
 ├─ data-retriever  x <=3 at a time   Haiku 5.5, NSE MCP read-only tools, 10 turns, no CLAUDE.md
 └─ retrieval-verifier (once, at the end)  Opus 5.5, Read/Glob/Grep + 2 NSE spot checks, 8 turns, no CLAUDE.md
```
- One level of delegation: `CLAUDE_CODE_MAX_SUBAGENT_SPAWN_DEPTH=1` in `.claude/settings.json`.
- Workers are isolated: each gets one task and returns one JSON result; a failed worker fails only its task.
- Fan-out only for independent tasks; dependent steps run in order (the orchestrator's `tasks.json`).
- The verifier is separate from the retrievers and never changes a value.

## Safety
- Write-type tools on the brokerage, portfolio and charting servers are denied twice: by name in
  `.claude/settings.json` and by pattern in the `mcp_pretool.py` hook (orders, GTTs, trades, alerts,
  watchlists, drawings, saved scripts and analyses). No hook ever approves a call.
- NSE MCP pacing: at least 1 s between calls to each server across all processes (fcntl lock on
  `.claude/runs/.pace/<server>`). This is for the research sessions only; the app paces its own calls.

## Authentication and billing
Claude Code (these agents included) runs on the user's claude.ai login (Pro subscription) and its limits.
The backend's `ANTHROPIC_API_KEY` is for the app only; it must never be exported in a shell, or Claude Code
would switch to API billing.

## Two different verifiers
| | Claude Code `retrieval-verifier` | App's advisory verifier (Phase 6, not built yet) |
|---|---|---|
| Covers | development and research sessions | flagged findings in real analyses |
| Changes values | never | never |
| Replaces deterministic validation | no | no |
Deterministic validation (`backend/app/fundamental/validation/`) checks the stored data itself and is the only one that
can mark data REJECT.

## Handoffs
See `docs/development/session-handoff-template.md`. Hooks: `Stop`/`PreCompact` stamp, `SessionStart` injects
only a fresh handoff from the same project, branch and commit.

## Files
`.claude/settings.json`, `.claude/agents/*.md`, `.claude/hooks/{mcp_pretool,handoff}.py` (tests:
`cd backend && uv run pytest ../.claude/hooks/tests -q`), `.claude/skills/{mcp-retrieval,full-analysis-pipeline}`.
