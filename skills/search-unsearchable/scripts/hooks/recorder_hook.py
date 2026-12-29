"""PostToolUse hook recorder: writes query/page evidence from tool calls.

Reads host hook JSON stdin: tool_name, tool_input, tool_response.
Appends to round log (env SEARCH_UNSEARCHABLE_ROUND_LOG or
./round-log.jsonl) with source hook_recorder, results count from
response, invocation inherited by round_log append. Model-typed
counts are never used. Each event is signed with the recorder key, and
the intake gate is run here on the real query, never assumed passed.
The layer and category come from the latest `phase` or `category`
event the agent logged: a hook sees the call, not the plan behind it.

With --round-only it records nothing unless a round is active.

Sibling modules (query_gate_hook beside this file, round_log one
level up) are loaded with importlib by fixed literal names from
this skill's own directories, not by bare import: hooks run
outside any package, and a bare import reads as an undeclared
dependency to tooling. The spec_from_file_location plus
exec_module form is not used: SkillSpector flags it as dynamic
import (AST3), while literal-name importlib loads are the
allowlist form its remediation asks for. Declared skill
permissions for this hook: env (log path) and file_write (append).
"""
from __future__ import annotations

import importlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import TYPE_CHECKING, Any, cast

if TYPE_CHECKING:
    from collections.abc import Callable


_HOOKS_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(_HOOKS_DIR))
sys.path.insert(0, str(_HOOKS_DIR.parent))
_gate = importlib.import_module("query_gate_hook")
extract_query = cast("Callable[[dict[str, Any]], str]", _gate.extract_query)
round_log_path = cast("Callable[[dict[str, Any]], Path]", _gate.round_log_path)
round_is_active = cast("Callable[[dict[str, Any]], bool]", _gate.round_is_active)
_log = importlib.import_module("round_log")
append_event = cast(
    "Callable[[Path, dict[str, object], bytes | None], dict[str, object]]",
    _log.append_event)
read_events = cast("Callable[[Path], list[dict[str, object]]]", _log.read_events)
load_key = cast("Callable[[bool], bytes | None]", _log.load_key)
is_stuffed = cast(
    "Callable[[str], bool]",
    importlib.import_module("query_intake").is_stuffed,
)
PAGE_TOOL_WORDS = ("fetch", "browser", "open")
# WebFetch can answer with a notice instead of a page, as ordinary text
# with no error flag. Compared with the start of the reply, lowercase.
NOTICES = {"redirect detected": "redirect", "not fetched:": "not_fetched"}


def _list_count(items: list[Any]) -> int:
    """Count hits; some hosts nest them in blocks with a content list."""
    blocks = [item["content"] for item in items
              if isinstance(item, dict) and isinstance(item.get("content"), list)]
    return sum(len(block) for block in blocks) if blocks else len(items)


def result_count(response: object) -> int:
    if isinstance(response, dict):
        for key in ("results", "result_count", "count"):
            value = response.get(key)
            if isinstance(value, list):
                return _list_count(value)
            if isinstance(value, int) and not isinstance(value, bool):
                return value
        for value in response.values():
            found = result_count(value)
            if found:
                return found
    if isinstance(response, list):
        return _list_count(response)
    return 0


def _http_failure(response: dict[str, Any]) -> str:
    """Why the status code means no page was read, or ""."""
    for key in ("code", "status_code", "status"):
        value = response.get(key)
        if isinstance(value, int) and not isinstance(value, bool) and value >= 300:
            return "redirect" if value < 400 else f"http {value}"
    return ""


def _texts(response: object) -> list[str]:
    """Text in a reply: a string, a known field, or content blocks."""
    if isinstance(response, str):
        return [response]
    if isinstance(response, list):
        return [text for item in response for text in _texts(item)]
    if isinstance(response, dict):
        return [text for key in ("result", "content", "text")
                for text in _texts(response.get(key))]
    return []


def page_failure(payload: dict[str, Any]) -> str:
    """Why this fetch gave no page content; "" when it was opened.

    A redirect notice, a "Not fetched" notice, and an empty body are
    not pages. A redirect target has to be opened in its own call,
    which is recorded then.
    """
    if payload.get("hook_event_name") == "PostToolUseFailure" or payload.get("error"):
        return "error"
    response = payload.get("tool_response")
    if isinstance(response, dict):
        if response.get("error") or response.get("is_error") is True:
            return "error"
        failure = _http_failure(response)
        if failure:
            return failure
    texts = _texts(response)
    for text in texts:
        for notice, reason in NOTICES.items():
            if text.lstrip().lower().startswith(notice):
                return reason
    return "empty" if texts and not any(text.strip() for text in texts) else ""


def round_context(log: Path) -> tuple[int, str]:
    """Layer and category the agent last declared; (1, "") by default."""
    for event in reversed(read_events(log)):
        if event.get("type") == "event" and event.get("kind") in ("phase", "category"):
            depth = event.get("depth")
            return (depth if isinstance(depth, int) else 1,
                    str(event.get("category") or ""))
    return 1, ""


def build_event(payload: dict[str, Any], log: Path) -> dict[str, object] | None:
    """The page or query event this tool call evidences, if any."""
    stamp = datetime.now(timezone.utc).isoformat()
    tool = str(payload.get("tool_name") or payload.get("tool") or "").lower()
    tool_input = payload.get("tool_input") or {}
    url = str(tool_input.get("url") or "") if isinstance(tool_input, dict) else ""
    depth, category = round_context(log)
    if url and any(word in tool for word in PAGE_TOOL_WORDS):
        failure = page_failure(payload)
        return {"type": "page", "url": url,
                "status": "blocked" if failure else "opened", "reason": failure,
                "method": "browser_load" if "browser" in tool else "host_fetch",
                "source": "hook_recorder", "category": category,
                "depth": depth, "at": stamp}
    query = extract_query(payload)
    if not query or payload.get("hook_event_name") == "PostToolUseFailure":
        return None
    return {"type": "query", "query": query, "words": len(query.split()),
            "kind": "text", "category": category,
            "results": result_count(payload.get("tool_response")),
            "executed_at": stamp,
            "intake_gate": "failed" if is_stuffed(query) else "passed",
            "source": "hook_recorder", "depth": depth, "at": stamp}


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    try:
        payload = json.loads(sys.stdin.read() or "{}")
    except json.JSONDecodeError:
        return 0
    if not isinstance(payload, dict):
        return 0
    if "--round-only" in args and not round_is_active(payload):
        return 0
    log = round_log_path(payload)
    try:
        event = build_event(payload, log)
        if event is not None:
            append_event(log, event, load_key(True))
    except Exception as error:  # a recorder fault must be visible, not fatal
        print(f"recorder hook: event not recorded: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
