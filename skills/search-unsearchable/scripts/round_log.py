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
import time
from datetime import datetime, timezone
from pathlib import Path

DEFAULT_LOG = Path("round-log.jsonl")
STUFFED_MIN_WORDS = 8
QUERY_KINDS = ("text", "image", "chart")
PAGE_STATUSES = ("opened", "blocked", "snippet")
EVENT_KINDS = ("phase", "gap", "provisional", "blocked", "saturation",
               "depth_offer", "depth_override", "note")
SOFT_CAP_DEPTH = 4
MEDIAN_WORDS_CEILING = 6
CANONICAL_TYPES = ("query", "page", "event")
# Consumer-written aliases seen in the wild; summarize normalizes them
# to the canonical type instead of silently counting zero. Canonical
# form is references/round-log-schema.md; aliases are read tolerance,
# never what new writers should emit.
TYPE_ALIASES = {"text": "query", "search": "query", "open": "page"}
KIND_ALIASES = {"text": "query", "search": "query", "image": "query",
                "chart": "query", "page": "page", "open": "page"}


class RoundLogError(Exception):
    """A round log problem the caller must fix."""


def normalize_event(event: dict[str, object]) -> dict[str, object]:
    """Return the event in canonical schema form.

    Canonical: type is query, page, or event; kind is a subfield
    (query: text/image/chart; event: EVENT_KINDS; page: none).
    Aliases normalized on read: kind or type text/search -> query,
    kind or type page/open -> page (open implies status opened),
    a bare event kind -> event. Query events carry words, computed
    from the query text when present.
    """
    normalized = dict(event)
    raw_type = str(normalized.get("type", "")).strip().lower()
    raw_kind = str(normalized.get("kind", "")).strip().lower()
    if raw_type in CANONICAL_TYPES:
        canonical = raw_type
    elif raw_type in TYPE_ALIASES:
        canonical = TYPE_ALIASES[raw_type]
    elif raw_type in EVENT_KINDS:
        canonical = "event"
        normalized.setdefault("kind", raw_type)
    elif raw_kind in KIND_ALIASES:
        canonical = KIND_ALIASES[raw_kind]
    elif raw_kind in EVENT_KINDS:
        canonical = "event"
    else:
        return normalized
    normalized["type"] = canonical
    if canonical == "query":
        if raw_kind in ("image", "chart"):
            normalized["kind"] = raw_kind
        else:
            normalized["kind"] = "text"
        query_text = str(normalized.get("query", ""))
        if query_text:
            normalized["words"] = len(query_text.split())
    elif canonical == "page":
        normalized.pop("kind", None)
        if not normalized.get("status"):
            normalized["status"] = "opened"
    return normalized


def parse_timestamp(value: str) -> datetime:
    """Parse an ISO 8601 timestamp, accepting a trailing Z for UTC."""
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as error:
        raise RoundLogError("timestamp must be ISO 8601") from error
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed


def append_event(path: Path, event: dict[str, object]) -> dict[str, object]:
    """Append one event as a JSON line, creating parent folders.

    Write containment: the round log writes only its declared file
    type, a .jsonl log, never an arbitrary path.
    """
    if path.suffix != ".jsonl":
        raise RoundLogError(f"round log path must end .jsonl, got {path}")
    event = normalize_event(event)
    if "seq" not in event:
        event = {**event, "seq": len(read_events(path)) + 1}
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
        events.append(normalize_event(event))
    return events


def integrity_problems(events: list[dict[str, object]]) -> list[str]:
    """Sequence and timestamp order; hand-typed logs fail here."""
    problems: list[str] = []
    previous_seq = 0
    previous_at: datetime | None = None
    for index, event in enumerate(events, start=1):
        seq = event.get("seq")
        if not isinstance(seq, int):
            problems.append(f"event {index} missing integer seq")
        elif seq <= previous_seq:
            problems.append(f"event {index} seq {seq} not after {previous_seq}")
        else:
            previous_seq = seq
        if not event.get("at"):
            problems.append(f"event {index} missing timestamp")
            continue
        stamp = parse_timestamp(str(event["at"]))
        if previous_at is not None and stamp < previous_at:
            problems.append(f"event {index} timestamp out of order")
        previous_at = stamp
    return problems


def verify_claimed_summary(events: list[dict[str, object]],
                           claimed: dict[str, object]) -> list[str]:
    """Recompute from events; a claimed summary must agree field by field."""
    actual = summarize(events)
    problems = [f"claimed {key}={claimed[key]!r} recomputed {actual[key]!r}"
                for key in claimed if key in actual and claimed[key] != actual[key]]
    if not events and claimed.get("searches"):
        problems.append("claimed summary has searches but no events: hand-typed")
    return problems


def summarize(events: list[dict[str, object]]) -> dict[str, object]:
    """Compute the counted diagnostic fields from recorded events."""
    events = [normalize_event(e) for e in events]
    queries = [e for e in events if e.get("type") == "query"]
    pages = [e for e in events if e.get("type") == "page"]
    word_counts = [words if isinstance((words := e.get("words")), int)
                   else len(str(e.get("query", "")).split()) for e in queries]
    stamps = sorted(parse_timestamp(str(e["at"])) for e in events if e.get("at"))
    elapsed = (stamps[-1] - stamps[0]).total_seconds() if len(stamps) >= 2 else 0
    depths = [d for e in events if isinstance((d := e.get("depth")), int)]
    by_depth: dict[str, int] = {}
    for depth in depths:
        by_depth[str(depth)] = by_depth.get(str(depth), 0) + 1
    notes = [e for e in events if e.get("type") == "event"]
    stuffed = sum(1 for count in word_counts if count >= STUFFED_MIN_WORDS)
    opened = sum(1 for e in pages if e.get("status") == "opened")
    gaps_named = sum(1 for e in pages if e.get("status") in ("blocked", "snippet")) + sum(
        1 for e in notes if e.get("kind") in ("gap", "blocked"))
    overrides = sum(1 for e in notes if e.get("kind") == "depth_override")
    median = statistics.median(word_counts) if word_counts else 0
    problems = integrity_problems(events)
    floors = {
        "stuffed_zero": stuffed == 0,
        "median_words_ceiling": median <= MEDIAN_WORDS_CEILING,
        "diagnostic_integrity": not problems and bool(events),
        "pages_opened_or_gap_named": opened > 0 or gaps_named > 0,
        "depth_override_recorded": overrides > 0 or not depths
        or max(depths) <= SOFT_CAP_DEPTH,
    }
    return {
        "all_floors_pass": all(floors.values()) and len(queries) > 0,
        "depth_overrides": overrides,
        "soft_cap_exceeded": bool(depths) and max(depths) > SOFT_CAP_DEPTH,
        "compliance_floors": floors,
        "max_depth_reached": max(depths) if depths else 0,
        "events_by_depth": by_depth,
        "saturation_stops": sum(1 for e in notes if e.get("kind") == "saturation"),
        "notifications": len(notes),
        "searches": len(queries),
        "median_words": median,
        "query_word_counts": word_counts,
        "integrity_problems": problems,
        "stuffed_count": stuffed,
        "image_chart_searches": sum(1 for e in queries if e.get("kind") in ("image", "chart")),
        "delegated_searches": sum(1 for e in queries if e.get("delegated")),
        "pages_opened": opened,
        "pages_blocked": sum(1 for e in pages if e.get("status") == "blocked"),
        "max_retry_after_seconds": max(
            (r for e in events if isinstance((r := e.get("retry_after")), (int, float))),
            default=0),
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


def check_depth(depth: int, override: bool = False) -> int:
    """Soft cap at 4: deeper needs the user go-ahead, then it is their call.

    Depth above the soft cap is never silently run and never hard
    refused. The warning names the cost (saturation, rate limits,
    diminishing returns); when the user explicitly says go ahead,
    pass override=True, record a depth_override event, and the round
    proceeds to the requested depth in one run. Saturation stop,
    per-layer caps, and sequential opens still apply.
    """
    if depth < 1:
        raise RoundLogError(f"depth must be at least 1, got {depth}")
    if depth > SOFT_CAP_DEPTH and not override:
        raise RoundLogError(
            f"WARNING soft cap: depth {depth} exceeds {SOFT_CAP_DEPTH}. "
            "Saturation, rate limits, and diminishing returns apply, and "
            "deeper layers return fewer new named types with weaker "
            "sources. If the user explicitly said go ahead, re-run with "
            "--override and record a depth_override event; the choice "
            "and its cost are then the user responsibility. Without "
            "that go-ahead, depth above the soft cap does not run."
        )
    return depth


def tail_events(path: Path, lines: int = 20, follow: bool = False,
                interval: float = 0.5, timeout: float = 0.0) -> list[dict[str, object]]:
    """Return last events; with follow, poll and print new events as appended."""
    seen = read_events(path)
    shown = seen[-lines:] if lines > 0 else []
    for event in shown:
        print(json.dumps(event, ensure_ascii=False), flush=True)
    if not follow:
        return shown
    deadline = time.monotonic() + timeout if timeout > 0 else None
    count = len(seen)
    while deadline is None or time.monotonic() < deadline:
        time.sleep(interval)
        current = read_events(path)
        for event in current[count:]:
            print(json.dumps(event, ensure_ascii=False), flush=True)
            shown.append(event)
        count = len(current)
    return shown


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
    query.add_argument("--depth", type=int, default=1, help="Recursion layer, default 1; above 4 needs --override.")
    query.add_argument("--override", action="store_true",
                       help="User explicitly approved depth above the soft cap 4.")
    query.add_argument("--at", default="", help="Event timestamp override (ISO 8601).")

    page = subparsers.add_parser("page", help="Record one page opened, blocked, or snippet-only.")
    _add_file_argument(page)
    page.add_argument("url", help="The page URL.")
    page.add_argument("--status", choices=PAGE_STATUSES, default="opened", help="Outcome (default opened).")
    page.add_argument("--depth", type=int, default=1, help="Recursion layer, default 1; above 4 needs --override.")
    page.add_argument("--override", action="store_true",
                      help="User explicitly approved depth above the soft cap 4.")
    page.add_argument("--retry-after", type=float, default=0.0,
                      help="Retry-After seconds when blocked (429 recovery).")
    page.add_argument("--at", default="", help="Event timestamp override (ISO 8601).")

    event = subparsers.add_parser("event", help="Record an immediate backbone notification event.")
    _add_file_argument(event)
    event.add_argument("kind", choices=EVENT_KINDS, help="Notification kind.")
    event.add_argument("message", help="Plain-words event message.")
    event.add_argument("--depth", type=int, default=1, help="Recursion layer, default 1; above 4 needs --override.")
    event.add_argument("--category", default="", help="Category the event belongs to.")
    event.add_argument("--override", action="store_true",
                       help="User explicitly approved depth above the soft cap 4.")
    event.add_argument("--retry-after", type=float, default=0.0,
                       help="Retry-After seconds for blocked events.")
    event.add_argument("--at", default="", help="Event timestamp override (ISO 8601).")

    tail = subparsers.add_parser("tail", help="Print recent events; --follow prints new ones as appended.")
    _add_file_argument(tail)
    tail.add_argument("--lines", type=int, default=20, help="Recent events to print first.")
    tail.add_argument("--follow", action="store_true", help="Keep polling and print new events.")
    tail.add_argument("--interval", type=float, default=0.5, help="Poll interval seconds.")
    tail.add_argument("--timeout", type=float, default=0.0, help="Stop following after N seconds (0 = until interrupted).")

    summary = subparsers.add_parser("summary", help="Print the counted diagnostic as JSON.")
    _add_file_argument(summary)

    check = subparsers.add_parser(
        "check", help="Exit 2 unless every compliance floor passes.")
    _add_file_argument(check)
    check.add_argument("--summary", default="",
                       help="Claimed summary JSON file to verify against events.")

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
                "words": len(args.query.split()),
                "kind": args.kind,
                "delegated": bool(args.delegated),
                "depth": check_depth(args.depth, args.override),
                "at": _timestamp(args),
            }
            print(json.dumps(append_event(path, event), ensure_ascii=False))
            return 0
        if args.command == "page":
            event = {"type": "page", "url": args.url, "status": args.status,
                     "retry_after": args.retry_after,
                     "depth": check_depth(args.depth, args.override), "at": _timestamp(args)}
            print(json.dumps(append_event(path, event), ensure_ascii=False))
            return 0
        if args.command == "event":
            event = {"type": "event", "kind": args.kind, "message": args.message,
                     "category": args.category, "retry_after": args.retry_after,
                     "depth": check_depth(args.depth, args.override),
                     "at": _timestamp(args)}
            print(json.dumps(append_event(path, event), ensure_ascii=False))
            return 0
        if args.command == "tail":
            tail_events(path, lines=args.lines, follow=args.follow,
                        interval=args.interval, timeout=args.timeout)
            return 0
        events = read_events(path)
        result = summarize(events)
        print(json.dumps(result, indent=2))
        if args.command == "check" and args.summary:
            claimed = json.loads(Path(args.summary).read_text(encoding="utf-8"))
            if not isinstance(claimed, dict):
                raise RoundLogError("claimed summary must be a JSON object")
            problems = verify_claimed_summary(events, claimed)
            if problems:
                print("SUMMARY INTEGRITY FAILED: " + "; ".join(problems),
                      file=sys.stderr)
                return 2
        if args.command == "check" and not result["all_floors_pass"]:
            print("COMPLIANCE FLOORS FAILED: round is provisional until "
                  "floors pass or gaps are named", file=sys.stderr)
            return 2
        return 0
    except RoundLogError as error:
        print(str(error), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
