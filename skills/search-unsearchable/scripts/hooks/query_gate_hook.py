"""PreToolUse hook: deny stuffed search queries before they execute.

Reads host hook JSON on stdin (tool_input query/q). Exit 2 denies
with reason on stderr; exit 0 allows. Fail closed on stuffed.

With --round-only (how the plugin's hooks.json calls it) the hook
acts only while a research round is active, so installing the plugin
does not police searches that have nothing to do with this skill.

Once arm_hook has armed the session, search is also denied until a
mode (skip, light, full) is declared after the skill loaded. It never
prints an allow decision, which would skip the user's own permission
prompt: it denies, or stays silent.

The sibling query_intake module is loaded with importlib by its
fixed literal name from this skill's own scripts directory, not by
bare import: hooks run outside any package, and a bare import reads
as an undeclared dependency to tooling. The spec_from_file_location
plus exec_module form is not used: SkillSpector flags it as dynamic
import (AST3), while a literal-name importlib load is the allowlist
form its remediation asks for.
"""
from __future__ import annotations

import importlib
import json
import os
import shlex
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import TYPE_CHECKING, Any, cast

if TYPE_CHECKING:
    from collections.abc import Callable


MODES = ("skip", "light", "full")
LOG_ENV = "SEARCH_UNSEARCHABLE_ROUND_LOG"
ACTIVE_ROUND_SECONDS = 6 * 3600
# Some file systems store modification times to the nearest 2 seconds.
MTIME_SLACK_SECONDS = 2.0

_SCRIPTS = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(_SCRIPTS / "hooks"))
sys.path.insert(0, str(_SCRIPTS))
armed_state = cast(
    "Callable[[dict[str, Any]], tuple[float, Path | None] | None]",
    importlib.import_module("arm_hook").armed_state,
)
intake = cast(
    "Callable[[str], dict[str, Any]]",
    importlib.import_module("query_intake").intake,
)


def extract_query(payload: dict[str, Any]) -> str:
    tool_input = payload.get("tool_input") or payload.get("input") or {}
    if isinstance(tool_input, dict):
        for key in ("query", "q", "search_query"):
            if tool_input.get(key):
                return str(tool_input[key])
    return str(payload.get("query") or "")


def round_log_path(payload: dict[str, Any]) -> Path:
    """Log named by the environment, else round-log.jsonl in the host cwd.

    An armed session keeps the folder it loaded the skill in, so a later
    `cd` does not lose the round.
    """
    configured = os.environ.get(LOG_ENV)
    if configured:
        return Path(configured)
    armed = armed_state(payload)
    if armed and armed[1]:
        return armed[1]
    return Path(str(payload.get("cwd") or ".")) / "round-log.jsonl"


def mode_declared_since(log: Path, since: float) -> bool:
    """True when the log holds a mode event newer than the arm time."""
    try:
        if log.stat().st_mtime + MTIME_SLACK_SECONDS < since:
            return False
        lines = log.read_text(encoding="utf-8").splitlines()
    except (OSError, UnicodeDecodeError):
        return False
    return any(_is_mode_after(line, since) for line in lines if '"mode"' in line)


def _is_mode_after(line: str, since: float) -> bool:
    try:
        event = json.loads(line)
        return (event.get("kind") == "mode" and event.get("mode") in MODES
                and datetime.fromisoformat(str(event["at"])).timestamp() >= since)
    except (AttributeError, KeyError, ValueError):
        return False


def round_is_active(payload: dict[str, Any]) -> bool:
    """Whether a round is running for this session.

    Armed: a mode was declared after the skill loaded, so a log left by
    another chat does not count. Not armed: the log was written in the
    last six hours, or the environment names one.
    """
    armed = armed_state(payload)
    if armed:
        return mode_declared_since(round_log_path(payload), armed[0])
    if os.environ.get(LOG_ENV):
        return True
    try:
        written = round_log_path(payload).stat().st_mtime
    except OSError:
        return False
    return time.time() - written < ACTIVE_ROUND_SECONDS


def undeclared_message(payload: dict[str, Any]) -> str:
    """Why search is denied, with a command that works as printed."""
    log = round_log_path(payload)
    command = " ".join(shlex.quote(part) for part in (
        Path(sys.executable).as_posix(), (_SCRIPTS / "round_log.py").as_posix(),
        "--file", log.as_posix(), "event", "mode", "light"))
    message = ("search-unsearchable is loaded but no mode is declared, so search "
               f"is denied. Declare one, then search again: {command} (use skip "
               "for one known fact, light for a bounded check, full for anything "
               "you will design, build, buy or publish). Pass the same --file to "
               "every round_log.py call this round")
    if log.exists():
        message += (f". {log.as_posix()} already holds an older round: for a new "
                    "one, rename that file first")
    return message


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    try:
        payload = json.loads(sys.stdin.read() or "{}")
    except json.JSONDecodeError:
        print("query gate: unreadable hook payload, denying", file=sys.stderr)
        return 2
    payload = payload if isinstance(payload, dict) else {}
    query = extract_query(payload)
    if not query:
        return 0
    if not round_is_active(payload):
        if armed_state(payload):
            print(undeclared_message(payload), file=sys.stderr)
            return 2
        if "--round-only" in args:
            return 0
    result = intake(query)
    if result.get("stuffed"):
        print(f"query gate denied stuffed query before search: {query!r} "
              f"decompose via query_intake, search short parts", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
