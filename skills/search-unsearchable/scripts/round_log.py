"""Round log capture for SearchUnsearchable diagnostics.

Counts reconstructed after a round are estimates wearing a costume.
This script appends each query and page event to a JSONL file as it
happens, with a timestamp, so the counted diagnostic at the end of
the round is computed from the record: searches run, median query
words, stuffed-query count (eight or more words), pages opened, and
elapsed time from the first to the last event.

Standard library only. Default log: ./round-log.jsonl
"""

from __future__ import annotations

import argparse
import json
import statistics
import sys
from datetime import datetime, timezone
from pathlib import Path

DEFAULT_LOG = Path("round-log.jsonl")
STUFFED_MIN_WORDS = 8
QUERY_KINDS = ("text", "image", "chart")
PAGE_STATUSES = ("opened", "blocked", "snippet")


class RoundLogError(Exception):
    """A round log problem the caller must fix."""


def parse_timestamp(value: str) -> datetime:
    """Parse an ISO 8601 timestamp, accepting a trailing Z for UTC."""
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as error:
        raise RoundLogError(f"timestamp must be ISO 8601, got {value!r}") from error
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed


def append_event(path: Path, event: dict[str, object]) -> dict[str, object]:
    """Append one event as a JSON line, creating parent folders."""
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        with path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(event, ensure_ascii=False) + "\n")
    except OSError as error:
        raise RoundLogError(f"cannot write round log {path}: {error}") from error
    return event


def read_events(path: Path) -> list[dict[str, object]]:
    """Read all events; a missing file is an empty round."""
    if not path.exists():
        return []
    events: list[dict[str, object]] = []
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError as error:
        raise RoundLogError(f"cannot read round log {path}: {error}") from error
    for number, line in enumerate(lines, start=1):
        if not line.strip():
            continue
        try:
            event = json.loads(line)
        except json.JSONDecodeError as error:
            raise RoundLogError(f"round log {path} line {number} is not JSON: {error}") from error
        if not isinstance(event, dict):
            raise RoundLogError(f"round log {path} line {number} is not an event object")
        events.append(event)
    return events


def summarize(events: list[dict[str, object]]) -> dict[str, object]:
    """Compute the counted diagnostic fields from recorded events."""
    queries = [e for e in events if e.get("type") == "query"]
    pages = [e for e in events if e.get("type") == "page"]
    word_counts = [len(str(e.get("query", "")).split()) for e in queries]
    stamps = sorted(parse_timestamp(str(e["at"])) for e in events if e.get("at"))
    elapsed = (stamps[-1] - stamps[0]).total_seconds() if len(stamps) >= 2 else 0
    return {
        "searches": len(queries),
        "median_words": statistics.median(word_counts) if word_counts else 0,
        "stuffed_count": sum(1 for count in word_counts if count >= STUFFED_MIN_WORDS),
        "image_chart_searches": sum(1 for e in queries if e.get("kind") in ("image", "chart")),
        "delegated_searches": sum(1 for e in queries if e.get("delegated")),
        "pages_opened": sum(1 for e in pages if e.get("status") == "opened"),
        "pages_blocked": sum(1 for e in pages if e.get("status") == "blocked"),
        "snippet_only": sum(1 for e in pages if e.get("status") == "snippet"),
        "elapsed_seconds": elapsed,
        "first_event": stamps[0].isoformat() if stamps else None,
        "last_event": stamps[-1].isoformat() if stamps else None,
    }


def _log_path(args: argparse.Namespace) -> Path:
    return Path(args.file) if args.file else Path(args.top_file)


def _add_file_argument(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--file", default=None, help="Round log JSONL file (default ./round-log.jsonl).")


def _timestamp(args: argparse.Namespace) -> str:
    if args.at:
        return parse_timestamp(args.at).isoformat()
    return datetime.now(timezone.utc).isoformat()


def build_parser() -> argparse.ArgumentParser:
    """Build the CLI parser: query, page, summary."""
    parser = argparse.ArgumentParser(description="Append round events and summarize the diagnostic.")
    parser.add_argument(
        "--file",
        dest="top_file",
        default=str(DEFAULT_LOG),
        help="Round log JSONL file (default ./round-log.jsonl).",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    query = subparsers.add_parser("query", help="Record one search query as it runs.")
    _add_file_argument(query)
    query.add_argument("query", help="The exact query text searched.")
    query.add_argument("--kind", choices=QUERY_KINDS, default="text", help="Search kind (default text).")
    query.add_argument("--delegated", action="store_true", help="A delegated worker ran this search.")
    query.add_argument("--at", default="", help="Event timestamp override (ISO 8601).")

    page = subparsers.add_parser("page", help="Record one page opened, blocked, or snippet-only.")
    _add_file_argument(page)
    page.add_argument("url", help="The page URL.")
    page.add_argument("--status", choices=PAGE_STATUSES, default="opened", help="Outcome (default opened).")
    page.add_argument("--at", default="", help="Event timestamp override (ISO 8601).")

    summary = subparsers.add_parser("summary", help="Print the counted diagnostic as JSON.")
    _add_file_argument(summary)

    return parser


def main(argv: list[str] | None = None) -> int:
    """Run the round log CLI."""
    args = build_parser().parse_args(argv)
    path = _log_path(args)
    try:
        if args.command == "query":
            event: dict[str, object] = {
                "type": "query",
                "query": args.query,
                "kind": args.kind,
                "delegated": bool(args.delegated),
                "at": _timestamp(args),
            }
            print(json.dumps(append_event(path, event), ensure_ascii=False))
            return 0
        if args.command == "page":
            event = {"type": "page", "url": args.url, "status": args.status, "at": _timestamp(args)}
            print(json.dumps(append_event(path, event), ensure_ascii=False))
            return 0
        print(json.dumps(summarize(read_events(path)), indent=2))
        return 0
    except RoundLogError as error:
        print(str(error), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
