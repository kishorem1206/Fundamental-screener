#!/usr/bin/env python3
"""Session handoff hooks (template: docs/development/session-handoff-template.md). Standard library only.

    handoff.py stamp    # Stop and PreCompact: stamp .claude/runs/handoff.json with project, branch, HEAD, time
    handoff.py inject   # SessionStart: put a valid handoff back into context

The research orchestrator writes the handoff's content (run_id, phase, completed and pending tasks, files,
validation status). `stamp` records where and when it was written, only when the content has changed, so an
old handoff is never made to look new. `inject` re-uses it only when the project, branch and HEAD commit
all still match and it is under MAX_AGE_HOURS old; otherwise it prints "stale handoff ignored" and why.
"""
from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

MAX_AGE_HOURS = 24
REQUIRED = ("run_id", "phase", "completed", "pending", "files", "validation_status")


def _project(event: dict) -> Path:
    return Path(os.environ.get("CLAUDE_PROJECT_DIR") or event.get("cwd") or ".").resolve()


def _git(project: Path, *args: str) -> str | None:
    try:
        out = subprocess.run(["git", "-C", str(project), *args], capture_output=True, text=True, timeout=5)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return out.stdout.strip() if out.returncode == 0 else None


def where(project: Path) -> dict:
    return {"project": str(project), "branch": _git(project, "rev-parse", "--abbrev-ref", "HEAD"),
            "head": _git(project, "rev-parse", "HEAD")}


def _content_sha(data: dict) -> str:
    body = {k: v for k, v in data.items() if k != "stamp"}
    return hashlib.sha256(json.dumps(body, sort_keys=True, default=str).encode()).hexdigest()


def path_for(project: Path) -> Path:
    return project / ".claude" / "runs" / "handoff.json"


def stamp(project: Path, now: datetime | None = None) -> str:
    path = path_for(project)
    if not path.exists():
        return "no handoff"
    try:
        data = json.loads(path.read_text())
    except json.JSONDecodeError:
        return "handoff is not JSON"
    sha = _content_sha(data)
    if (data.get("stamp") or {}).get("content_sha") == sha:
        return "unchanged"
    data["stamp"] = {**where(project), "stamped_at": (now or datetime.now(timezone.utc)).isoformat(), "content_sha": sha}
    path.write_text(json.dumps(data, indent=1))
    return "stamped"


def check(project: Path, now: datetime | None = None) -> tuple[dict | None, str]:
    """(handoff, "ok") or (None, why it is not used)."""
    path = path_for(project)
    if not path.exists():
        return None, "no handoff"
    try:
        data = json.loads(path.read_text())
    except json.JSONDecodeError:
        return None, "handoff is not JSON"
    s = data.get("stamp") or {}
    here = where(project)
    if not s.get("stamped_at"):
        return None, "not stamped"
    if s.get("content_sha") != _content_sha(data):
        return None, "changed after it was stamped"
    for key in ("project", "branch", "head"):
        if s.get(key) != here[key]:
            return None, f"{key} differs ({s.get(key)} vs {here[key]})"
    age = (now or datetime.now(timezone.utc)) - datetime.fromisoformat(s["stamped_at"])
    if age > timedelta(hours=MAX_AGE_HOURS):
        return None, f"{age.total_seconds() / 3600:.0f} hours old"
    missing = [k for k in REQUIRED if k not in data]
    if missing:
        return None, f"missing {', '.join(missing)}"
    return data, "ok"


def inject(project: Path, now: datetime | None = None) -> str:
    data, why = check(project, now)
    if data is None:
        return "" if why == "no handoff" else f"stale handoff ignored: {why}"
    body = {k: v for k, v in data.items() if k != "stamp"}
    context = ("Handoff from the previous research session (same project, branch and commit, under "
               f"{MAX_AGE_HOURS} h old). Continue from it; re-check anything time-sensitive:\n" + json.dumps(body, indent=1))
    return json.dumps({"hookSpecificOutput": {"hookEventName": "SessionStart", "additionalContext": context}})


def main() -> int:
    mode = sys.argv[1] if len(sys.argv) > 1 else ""
    try:
        event = json.load(sys.stdin)
    except json.JSONDecodeError:
        event = {}
    project = _project(event)
    if mode == "stamp":
        stamp(project)
    elif mode == "inject":
        out = inject(project)
        if out:
            print(out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
