"""Arm the hooks for one session when this skill loads.

Two host events lead here. PreToolUse on the Skill tool fires when the
model loads the skill; UserPromptExpansion fires when the user types
the slash command, which never reaches PreToolUse. Any other skill or
command is ignored.

Arming stores the time and the round log's path in the system temp
folder, one file per session. From then on query_gate_hook denies
search until a mode is declared. Sessions without that file behave as
if this hook did not exist.

Prints nothing on success: UserPromptExpansion output can reach the
conversation. Never exits 2, so it cannot block a skill from loading.
"""
from __future__ import annotations

import json
import re
import sys
import tempfile
import time
from pathlib import Path
from typing import Any

SKILL_NAME = "search-unsearchable"
ARMED_DIR = "search-unsearchable-armed"
RECENT_SECONDS = 6 * 3600


def armed_file(payload: dict[str, Any]) -> Path | None:
    """This session's arm file, or None when the host sent no session."""
    session = re.sub(r"[^A-Za-z0-9_-]", "", str(payload.get("session_id") or ""))
    return Path(tempfile.gettempdir()) / ARMED_DIR / session if session else None


def loads_this_skill(payload: dict[str, Any]) -> bool:
    """True when the event loads this skill, with or without a prefix."""
    tool_input = payload.get("tool_input")
    if payload.get("hook_event_name") == "UserPromptExpansion":
        name = payload.get("command_name")
    elif isinstance(tool_input, dict):
        name = tool_input.get("skill")
    else:
        name = None
    return str(name or "").strip().lstrip("/").rsplit(":", 1)[-1] == SKILL_NAME


def arm(payload: dict[str, Any]) -> None:
    """Record when this session loaded the skill, and in which folder."""
    path = armed_file(payload)
    if path is None:
        return
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    log = Path(str(payload.get("cwd") or ".")).absolute() / "round-log.jsonl"
    path.write_text(json.dumps({"at": time.time(), "log": str(log)}),
                    encoding="utf-8")


def armed_state(payload: dict[str, Any]) -> tuple[float, Path | None] | None:
    """Arm time and log for this session; None when it never armed.

    A damaged file still means armed: the file's own time stands in.
    """
    path = armed_file(payload)
    if path is None or not path.is_file():
        return None
    try:
        state = json.loads(path.read_text(encoding="utf-8"))
        return float(state["at"]), Path(str(state["log"]))
    except (OSError, ValueError, KeyError, TypeError):
        return path.stat().st_mtime, None


def waiting_logs() -> list[Path]:
    """Logs watched by sessions armed in the last six hours."""
    logs = set()
    for path in (Path(tempfile.gettempdir()) / ARMED_DIR).glob("*"):
        try:
            state = json.loads(path.read_text(encoding="utf-8"))
            if time.time() - float(state["at"]) < RECENT_SECONDS:
                logs.add(Path(str(state["log"])))
        except (OSError, ValueError, KeyError, TypeError):
            continue
    return sorted(logs)


def main() -> int:
    try:
        payload = json.loads(sys.stdin.read() or "{}")
    except json.JSONDecodeError:
        return 0
    if not isinstance(payload, dict) or not loads_this_skill(payload):
        return 0
    try:
        arm(payload)
    except OSError as error:
        print(f"arm hook: session not armed: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
