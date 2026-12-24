"""PostToolUse hook recorder: writes query/page evidence from tool calls.

Reads host hook JSON stdin: tool_name, tool_input, tool_response.
Appends to round log (env SEARCH_UNSEARCHABLE_ROUND_LOG or
./round-log.jsonl) with source hook_recorder, results count from
response, invocation inherited by round_log append. Model-typed
counts are never used.
"""
from __future__ import annotations

import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from query_gate_hook import extract_query

from round_log import append_event


def result_count(response: object) -> int:
    if isinstance(response, dict):
        for key in ("results", "result_count", "count"):
            value = response.get(key)
            if isinstance(value, list):
                return len(value)
            if isinstance(value, int):
                return value
        for value in response.values():
            found = result_count(value)
            if found:
                return found
    if isinstance(response, list):
        return len(response)
    return 0

def main() -> int:
    try:
        payload = json.loads(sys.stdin.read() or "{}")
    except json.JSONDecodeError:
        return 0
    if not isinstance(payload, dict):
        return 0
    log = Path(os.environ.get("SEARCH_UNSEARCHABLE_ROUND_LOG", "round-log.jsonl"))
    stamp = datetime.now(timezone.utc).isoformat()
    tool = str(payload.get("tool_name") or payload.get("tool") or "")
    tool_input = payload.get("tool_input") or {}
    url = str(tool_input.get("url") or "") if isinstance(tool_input, dict) else ""
    if url and ("fetch" in tool.lower() or "browser" in tool.lower() or "open" in tool.lower()):
        method = "browser_load" if "browser" in tool.lower() else "host_fetch"
        append_event(log, {"type": "page", "url": url, "status": "opened",
                           "method": method, "source": "hook_recorder",
                           "depth": 1, "at": stamp})
        return 0
    query = extract_query(payload)
    if query:
        append_event(log, {"type": "query", "query": query,
                           "words": len(query.split()), "kind": "text",
                           "results": result_count(payload.get("tool_response")),
                           "executed_at": stamp, "intake_gate": "passed",
                           "source": "hook_recorder", "depth": 1, "at": stamp})
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
