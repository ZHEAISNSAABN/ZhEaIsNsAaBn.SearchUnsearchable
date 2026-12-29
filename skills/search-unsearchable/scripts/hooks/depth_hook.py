"""Stop hook: keep a full round going until its declared depth.

The skill told the agent to run to the depth the user accepted, but
nothing noticed when it ended the turn at depth 2 of 10. This hook
sends it back with the categories still owed.

It lets the turn end when the round owes nothing, declared no target,
or is not a full round, and when the category tree has not changed
since the last time the turn tried to end. That last rule is what
keeps it finite: a blocked or rate-limited round, or a later question
about something else, is never held. Pressing stop also works, since
the host does not run Stop hooks on an interrupt.

Only sessions that loaded this skill are touched. Any failure lets the
turn end.
"""
from __future__ import annotations

import importlib
import json
import sys
from pathlib import Path
from typing import TYPE_CHECKING, Any, cast

if TYPE_CHECKING:
    from collections.abc import Callable

_HOOKS_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(_HOOKS_DIR))
sys.path.insert(0, str(_HOOKS_DIR.parent))
armed_file = cast("Callable[[dict[str, Any]], Path | None]",
                  importlib.import_module("arm_hook").armed_file)
_gate = importlib.import_module("query_gate_hook")
round_log_path = cast("Callable[[dict[str, Any]], Path]", _gate.round_log_path)
round_is_active = cast("Callable[[dict[str, Any]], bool]", _gate.round_is_active)
_log = importlib.import_module("round_log")
read_events = cast("Callable[[Path], list[dict[str, object]]]", _log.read_events)
summarize = cast("Callable[[list[dict[str, object]]], dict[str, Any]]", _log.summarize)
SHOWN = 5


def still_owed(report: dict[str, Any]) -> list[str]:
    """What a full round with a declared depth has left to do."""
    if report.get("mode") != "full" or not report.get("target_depth"):
        return []
    if not report.get("category_tree"):
        return ["the main categories are not listed yet"]
    return list(report["depth_open_branches"])


def tree_changed(marker: Path, report: dict[str, Any]) -> bool:
    """True when the tree moved since this session last tried to stop."""
    tree = json.dumps([report["target_depth"], report["category_tree"]])
    before = marker.read_text(encoding="utf-8") if marker.is_file() else ""
    marker.write_text(tree, encoding="utf-8")
    return tree != before


def keep_going(report: dict[str, Any], owed: list[str]) -> str:
    """The instruction the agent gets instead of an ended turn."""
    more = len(owed) - SHOWN
    return (
        f"The user set depth {report['target_depth']} and this round has reached "
        f"depth {report['computed_depth']}. Continue it now. Do not repeat the depth "
        "warning, ask again, or offer to continue later. "
        f"Still owed: {'; '.join(owed[:SHOWN])}{f'; and {more} more' if more > 0 else ''}. "
        "For each category: search it, open a page, then split it with event category "
        '"<sub>" --parent "<category>". Close it with event saturation only when it '
        "really has no subcategories. If search is blocked or rate-limited, say so "
        "and deliver the round as incomplete.")


def main() -> int:
    try:
        payload = json.loads(sys.stdin.read() or "{}")
        session = armed_file(payload)
        if session is None or not session.is_file() or not round_is_active(payload):
            return 0
        report = summarize(read_events(round_log_path(payload)))
        owed = still_owed(report)
        if owed and tree_changed(session.with_name(session.name + ".stop"), report):
            print(json.dumps({"decision": "block", "reason": keep_going(report, owed)}))
    except Exception as error:  # a broken hook must not trap the user
        print(f"depth hook: not enforced: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
