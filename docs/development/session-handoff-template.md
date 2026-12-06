# Session handoff template

The research orchestrator writes `.claude/runs/handoff.json` in this shape before a session ends. The
`Stop` and `PreCompact` hooks add a `stamp` (project path, branch, HEAD commit, time, content hash). At the
next `SessionStart` the hook puts it back into context only if the project, branch and HEAD still match and it
is under 24 hours old; otherwise it prints `stale handoff ignored: <reason>`.

```json
{
  "run_id": "2026-12-05-maruti-volumes",
  "phase": "retrieval | verification | write-up | done",
  "question": "the user's question, in one line",
  "completed": [{"task_id": "t1", "summary": "FY26 domestic volume 19,74,939 (deck p16)", "file": ".claude/runs/<run_id>/t1.json"}],
  "pending": [{"task_id": "t3", "waiting_on": "t2", "what": "..."}],
  "failed": [{"task_id": "t2", "reason": "get_corporate_actions timed out twice"}],
  "files": [".claude/runs/<run_id>/tasks.json"],
  "validation_status": "VERIFIED | PARTLY_VERIFIED | NOT_VERIFIED, with the verifier's summary",
  "next_step": "one line"
}
```

Required keys: `run_id`, `phase`, `completed`, `pending`, `files`, `validation_status`. Do not write the `stamp`
yourself, and do not edit a stamped handoff by hand: the hook rejects one whose content changed after stamping.
