"""PreToolUse hook: deny stuffed search queries before they execute.

Reads host hook JSON on stdin (tool_input query/q). Exit 2 denies
with reason on stderr; exit 0 allows. Fail closed on stuffed.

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
import sys
from pathlib import Path
from typing import TYPE_CHECKING, Any, cast

if TYPE_CHECKING:
    from collections.abc import Callable


sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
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


def main() -> int:
    try:
        payload = json.loads(sys.stdin.read() or "{}")
    except json.JSONDecodeError:
        print("query gate: unreadable hook payload, denying", file=sys.stderr)
        return 2
    query = extract_query(payload if isinstance(payload, dict) else {})
    if not query:
        return 0
    result = intake(query)
    if result.get("stuffed"):
        print(f"query gate denied stuffed query before search: {query!r} "
              f"decompose via query_intake, search short parts", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
