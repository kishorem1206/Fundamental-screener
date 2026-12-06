#!/usr/bin/env python3
"""PreToolUse hook for every MCP tool (settings.json matcher "mcp__.*"). Standard library only.

1. Deny write-type tools on the brokerage, portfolio and charting servers (orders, GTTs, trades, alerts,
   watchlists, drawings, saved Pine scripts, saved analyses). A second lock behind the deny list in
   .claude/settings.json, which only names the tools known today; this catches any tool those servers add.
2. Pace NSE's MCP servers (nse-bhavcopy, cm-market): at least MIN_INTERVAL_S seconds between calls to one
   server, across every Claude Code process and subagent. An exclusive fcntl lock on
   .claude/runs/.pace/<server> guards the last call time stored in that file: wait until last + interval,
   write the new time, release. NSE throttles bursts for about a minute (see the nse-mcp memory).

It never approves a call: it either denies (JSON on stdout) or stays silent, so the normal permission flow
decides everything else. The app's own API rate limits are not handled here.
"""
from __future__ import annotations

import fcntl
import json
import os
import re
import sys
import time
from pathlib import Path

MIN_INTERVAL_S = float(os.environ.get("NSE_MCP_MIN_INTERVAL_S", "1.0"))
PACED_SERVERS = {"nse-bhavcopy", "cm-market"}
GUARDED_SERVERS = re.compile(r"^mcp__(claude_ai_Kite|kite|claude_ai_Dhan|dhan|claude_ai_INDMoney|tradingview)__(.+)$")
WRITE_WORDS = re.compile(r"(?:^|_)(place|modify|cancel|delete|remove|create|save|trade|add|clear|update|edit|upload|exit|"
                         r"convert|set_source|buy|sell)(?:_|$)", re.I)


def deny_reason(tool_name: str) -> str | None:
    m = GUARDED_SERVERS.match(tool_name or "")
    if m and WRITE_WORDS.search(m.group(2)):
        return (f"{tool_name} changes the user's broker, portfolio or chart account. This project only reads them "
                "(standing rule: no orders, no automated changes).")
    return None


def pace(server: str, project: Path, interval: float = MIN_INTERVAL_S) -> float:
    """Wait until `interval` seconds after the last call to `server` from any process; returns the wait."""
    folder = project / ".claude" / "runs" / ".pace"
    folder.mkdir(parents=True, exist_ok=True)
    with open(folder / server, "a+") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        try:
            f.seek(0)
            raw = f.read().strip()
            last = float(raw) if raw else 0.0
            wait = max(0.0, last + interval - time.time())
            if wait:
                time.sleep(wait)
            f.seek(0)
            f.truncate()
            f.write(repr(time.time()))
            f.flush()
            os.fsync(f.fileno())
        finally:
            fcntl.flock(f, fcntl.LOCK_UN)
    return wait


def main() -> int:
    try:
        event = json.load(sys.stdin)
    except json.JSONDecodeError:
        return 0
    tool = event.get("tool_name") or ""
    reason = deny_reason(tool)
    if reason:
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny",
                                                 "permissionDecisionReason": reason}}))
        return 0
    parts = tool.split("__")
    if len(parts) >= 3 and parts[1] in PACED_SERVERS:
        project = Path(os.environ.get("CLAUDE_PROJECT_DIR") or event.get("cwd") or ".")
        pace(parts[1], project)
    return 0


if __name__ == "__main__":
    sys.exit(main())
