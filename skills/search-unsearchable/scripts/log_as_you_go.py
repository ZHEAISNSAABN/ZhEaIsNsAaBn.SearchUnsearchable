"""Log-as-you-go wrapper: record evidence at execution time only.

Branch agents batch-wrote round logs after searching; prose
"log as you go" did not survive subagent execution. This wrapper is
the narrow path: it stamps events with the current time (no --at
backdating), requires execution evidence for queries, and fails
loud on unknown flags before writing anything (argparse strict).
Where the host supports hooks, prefer the PostToolUse recorder
hook, which needs no model cooperation at all; this wrapper is the
fallback for hookless hosts and delegated branch workers.
"""

from __future__ import annotations

import argparse
import importlib
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import TYPE_CHECKING, cast

if TYPE_CHECKING:
    from collections.abc import Callable

_SCRIPTS_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(_SCRIPTS_DIR))
append_event = cast(
    "Callable[[Path, dict[str, object]], dict[str, object]]",
    importlib.import_module("round_log").append_event,
)
check_depth = cast(
    "Callable[[int, bool], int]",
    importlib.import_module("round_log").check_depth,
)
known_layer = cast(
    "Callable[[Path, str], int]",
    importlib.import_module("round_log").known_layer,
)
guard_typed_query_append = cast(
    "Callable[[Path], None]",
    importlib.import_module("round_log").guard_typed_query_append,
)


is_stuffed = cast(
    "Callable[[str], bool]",
    importlib.import_module("query_intake").is_stuffed,
)


def build_parser() -> argparse.ArgumentParser:
    """Strict parser: unknown flags exit nonzero, nothing written."""
    parser = argparse.ArgumentParser(
        description="Record one executed search or page, timestamped now.")
    parser.add_argument("--file", default=os.environ.get("SEARCH_UNSEARCHABLE_ROUND_LOG") or "round-log.jsonl",
                        help="Round log JSONL file.")
    subparsers = parser.add_subparsers(dest="command", required=True)
    query = subparsers.add_parser("query", help="Record an executed search.")
    query.add_argument("query", help="Exact query text searched.")
    query.add_argument("--results", type=int, required=True,
                       help="Result count the search returned.")
    query.add_argument("--category", default="", help="Category.")
    query.add_argument("--kind", choices=("text", "image", "chart"),
                       default="text", help="Search kind.")
    query.add_argument("--depth", type=int, default=1, help="Layer.")
    query.add_argument("--override", action="store_true",
                       help="User approved depth above soft cap 4.")
    query.add_argument("--parent-log", default="",
                       help="Parent log this branch inherits from.")
    page = subparsers.add_parser("page", help="Record a page outcome.")
    page.add_argument("url", help="Page URL.")
    page.add_argument("--status", choices=("opened", "blocked", "snippet"),
                      default="opened", help="Outcome.")
    page.add_argument("--method",
                      choices=("extract_page", "host_fetch", "browser_load"),
                      default="extract_page", help="Evidence method.")
    page.add_argument("--category", default="",
                      help="Category this page was opened for.")
    page.add_argument("--depth", type=int, default=1, help="Layer.")
    page.add_argument("--override", action="store_true",
                      help="User approved depth above soft cap 4.")
    page.add_argument("--parent-log", default="",
                      help="Parent log this branch inherits from.")
    return parser


def main(argv: list[str] | None = None) -> int:
    """Stamp now, append, print the recorded event."""
    args = build_parser().parse_args(argv)
    stamp = datetime.now(timezone.utc).isoformat()
    try:
        depth = check_depth(known_layer(Path(args.file), args.category)
                            or args.depth, args.override)
    except Exception as error:  # RoundLogError from sibling module
        print(str(error), file=sys.stderr)
        return 1
    if args.command == "query":
        try:
            guard_typed_query_append(Path(args.file))
        except Exception as error:  # RoundLogError from sibling module
            print(str(error), file=sys.stderr)
            return 1
        if args.results < 0:
            print("results count cannot be negative", file=sys.stderr)
            return 1
        event: dict[str, object] = {
            "type": "query", "query": args.query,
            "words": len(args.query.split()), "kind": args.kind,
            "category": args.category, "results": args.results,
            "executed_at": stamp,
            "intake_gate": "failed" if is_stuffed(args.query) else "passed",
            "source": "log_as_you_go", "depth": depth, "at": stamp,
            "parent_log": args.parent_log,
        }
    else:
        event = {
            "type": "page", "url": args.url, "status": args.status,
            "method": args.method, "category": args.category, "depth": depth, "at": stamp,
            "parent_log": args.parent_log,
        }
    print(json.dumps(append_event(Path(args.file), event),
                     ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
