"""Count query-length diagnostics for a SearchUnsearchable research round.

Reads a text file with one search query per line and prints JSON with
the query count, the median words per query, and the stuffed-query
count (the bundled query_intake rule). Standard library only.
"""

from __future__ import annotations

import argparse
import importlib
import json
import statistics
import sys
from pathlib import Path
from typing import TYPE_CHECKING, cast

if TYPE_CHECKING:
    from collections.abc import Callable

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills"
                       / "search-unsearchable" / "scripts"))
is_stuffed = cast(
    "Callable[[str], bool]",
    importlib.import_module("query_intake").is_stuffed,
)


def word_counts(queries: list[str]) -> list[int]:
    """Return the word count of each non-empty query, in order."""
    return [len(query.split()) for query in queries if query.strip()]


def summarize(queries: list[str]) -> dict[str, float | int]:
    """Summarize query lengths as count, median words, stuffed count."""
    counts = word_counts(queries)
    if not counts:
        return {"count": 0, "median_words": 0, "stuffed_count": 0}
    return {
        "count": len(counts),
        "median_words": statistics.median(counts),
        "stuffed_count": sum(1 for q in queries if is_stuffed(q)),
    }


def main(argv: list[str] | None = None) -> int:
    """Run the diagnostic CLI and print the summary as JSON."""
    parser = argparse.ArgumentParser(
        description="Count queries, median words, and stuffed queries."
    )
    parser.add_argument(
        "queries_file",
        type=Path,
        help="Text file with one search query per line.",
    )
    args = parser.parse_args(argv)
    try:
        text = args.queries_file.read_text(encoding="utf-8")
    except OSError as error:
        print(f"cannot read {args.queries_file}: {error}", file=sys.stderr)
        return 1
    print(json.dumps(summarize(text.splitlines())))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
