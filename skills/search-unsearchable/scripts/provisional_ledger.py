"""Provisional-claim ledger for SearchUnsearchable.

A provisional claim must not quietly become a default, a gate, or a
spending decision. This script keeps every provisional entry in one
JSON ledger file with an owner, a clear condition, and a due date, so
the re-open queue is a list command, not a memory. The ``check``
command is the spend gate: it exits nonzero and prints a warning when
provisional entries match the topic terms of a money decision.

Standard library only. Default ledger: ./provisional-ledger.json
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import date, datetime, timezone
from pathlib import Path

DEFAULT_LEDGER = Path("provisional-ledger.json")
SEARCHABLE_FIELDS = ("id", "claim", "value", "source_url", "owner", "clear_condition")


class LedgerError(Exception):
    """A ledger file or entry problem the caller must fix."""


def load_entries(path: Path) -> list[dict[str, str]]:
    """Load ledger entries; a missing file is an empty ledger."""
    if not path.exists():
        return []
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise LedgerError(f"cannot read ledger {path}: {error}") from error
    entries = payload.get("entries") if isinstance(payload, dict) else payload
    if not isinstance(entries, list) or not all(isinstance(e, dict) for e in entries):
        raise LedgerError(f"ledger {path} must hold a list of entries")
    return entries


def save_entries(path: Path, entries: list[dict[str, str]]) -> None:
    """Write entries back as indented JSON, creating parent folders.

    Write containment: the ledger script writes only its declared
    file type, a .json ledger, never an arbitrary path a page or a
    prompt talked it into.
    """
    if path.suffix != ".json":
        raise LedgerError(f"ledger path must end .json, got {path}")
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps({"entries": entries}, indent=2, ensure_ascii=False) + "\n"
    try:
        path.write_text(text, encoding="utf-8")
    except OSError as error:
        raise LedgerError(f"cannot write ledger {path}: {error}") from error


def next_id(entries: list[dict[str, str]]) -> str:
    """Return the next sequential id, prov-001, prov-002, and so on."""
    highest = 0
    for entry in entries:
        match = re.fullmatch(r"prov-(\d+)", str(entry.get("id", "")))
        if match:
            highest = max(highest, int(match.group(1)))
    return f"prov-{highest + 1:03d}"


def validate_date(value: str, field: str) -> str:
    """Return value unchanged when it is a real YYYY-MM-DD date."""
    try:
        date.fromisoformat(value)
    except ValueError as error:
        raise LedgerError(f"{field} must be a YYYY-MM-DD date, got {value!r}") from error
    return value


def add_entry(path: Path, fields: dict[str, str]) -> dict[str, str]:
    """Append one provisional entry and return it as stored."""
    if not fields["claim"].strip():
        raise LedgerError("claim must not be empty")
    if fields["due_date"]:
        validate_date(fields["due_date"], "due_date")
    entries = load_entries(path)
    entry_id = fields["id"] or next_id(entries)
    if any(entry.get("id") == entry_id for entry in entries):
        raise LedgerError(f"ledger already has an entry with id {entry_id}")
    entry = {
        "id": entry_id,
        "claim": fields["claim"],
        "value": fields["value"],
        "source_url": fields["source_url"],
        "status": "provisional",
        "owner": fields["owner"],
        "clear_condition": fields["clear_condition"],
        "due_date": fields["due_date"],
        "created": fields["created"] or datetime.now(timezone.utc).isoformat(),
    }
    entries.append(entry)
    save_entries(path, entries)
    return entry


def clear_entry(path: Path, entry_id: str) -> dict[str, str]:
    """Mark one entry cleared, keeping it in the ledger as history."""
    entries = load_entries(path)
    for entry in entries:
        if entry.get("id") == entry_id:
            entry["status"] = "cleared"
            entry["cleared_at"] = datetime.now(timezone.utc).isoformat()
            save_entries(path, entries)
            return entry
    raise LedgerError(f"no ledger entry with id {entry_id}")


def due_entries(entries: list[dict[str, str]], on: date) -> list[dict[str, str]]:
    """Provisional entries due on or before a date, oldest due first.

    This list is the re-open queue: each entry is a source to re-open
    or a claim to validate before its value may be locked or spent on.
    """
    due = [
        entry
        for entry in entries
        if entry.get("status") == "provisional"
        and entry.get("due_date")
        and date.fromisoformat(entry["due_date"]) <= on
    ]
    return sorted(due, key=lambda entry: (entry["due_date"], entry["id"]))


def matching_entries(entries: list[dict[str, str]], terms: list[str]) -> list[dict[str, str]]:
    """Provisional entries whose text contains any topic term."""
    needles = [term.lower() for term in terms if term.strip()]
    matches = []
    for entry in entries:
        if entry.get("status") != "provisional":
            continue
        haystack = " ".join(str(entry.get(field, "")) for field in SEARCHABLE_FIELDS).lower()
        if any(needle in haystack for needle in needles):
            matches.append(entry)
    return matches


def _ledger_path(args: argparse.Namespace) -> Path:
    return Path(args.file) if args.file else Path(args.top_file)


def _add_file_argument(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--file", default=None, help="Ledger JSON file (default ./provisional-ledger.json).")


def build_parser() -> argparse.ArgumentParser:
    """Build the CLI parser: add, list, clear, due, check."""
    parser = argparse.ArgumentParser(description="Provisional-claim ledger and spend gate.")
    parser.add_argument(
        "--file",
        dest="top_file",
        default=str(DEFAULT_LEDGER),
        help="Ledger JSON file (default ./provisional-ledger.json).",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    add = subparsers.add_parser("add", help="Add one provisional entry.")
    _add_file_argument(add)
    add.add_argument("--claim", required=True, help="The provisional claim, in plain words.")
    add.add_argument("--value", default="", help="The provisional value, if the claim carries one.")
    add.add_argument("--source-url", default="", help="Source page to re-open when clearing.")
    add.add_argument("--owner", default="", help="Who owns clearing this entry.")
    add.add_argument("--clear-condition", default="", help="What evidence clears this entry.")
    add.add_argument("--due-date", default="", help="Re-open by this YYYY-MM-DD date.")
    add.add_argument("--id", default="", help="Entry id (default: next prov-NNN).")
    add.add_argument("--created", default="", help="Creation timestamp override (ISO 8601).")

    listing = subparsers.add_parser("list", help="List entries as JSON.")
    _add_file_argument(listing)
    listing.add_argument("--status", default="", help="Only entries with this status.")

    clear = subparsers.add_parser("clear", help="Mark one entry cleared by id.")
    _add_file_argument(clear)
    clear.add_argument("entry_id", help="Id of the entry to clear.")

    due = subparsers.add_parser("due", help="List the re-open queue: provisional entries due.")
    _add_file_argument(due)
    due.add_argument("--on", default="", help="Due on or before this YYYY-MM-DD date (default today).")

    check = subparsers.add_parser("check", help="Spend gate: fail when provisional entries match topic terms.")
    _add_file_argument(check)
    check.add_argument("terms", nargs="+", help="Topic terms of the decision about to spend money.")

    return parser


def main(argv: list[str] | None = None) -> int:
    """Run the ledger CLI. check exits 2 when the spend gate trips."""
    args = build_parser().parse_args(argv)
    path = _ledger_path(args)
    try:
        if args.command == "add":
            entry = add_entry(
                path,
                {
                    "id": args.id,
                    "claim": args.claim,
                    "value": args.value,
                    "source_url": args.source_url,
                    "owner": args.owner,
                    "clear_condition": args.clear_condition,
                    "due_date": args.due_date,
                    "created": args.created,
                },
            )
            print(json.dumps(entry, indent=2, ensure_ascii=False))
            return 0
        if args.command == "list":
            entries = load_entries(path)
            if args.status:
                entries = [e for e in entries if e.get("status") == args.status]
            print(json.dumps(entries, indent=2, ensure_ascii=False))
            return 0
        if args.command == "clear":
            print(json.dumps(clear_entry(path, args.entry_id), indent=2, ensure_ascii=False))
            return 0
        if args.command == "due":
            on = date.fromisoformat(validate_date(args.on, "on")) if args.on else datetime.now(timezone.utc).date()
            print(json.dumps(due_entries(load_entries(path), on), indent=2, ensure_ascii=False))
            return 0
        matches = matching_entries(load_entries(path), args.terms)
        if matches:
            print(
                "SPEND GATE: provisional entries match this decision. Do not spend, "
                "lock, or default on these values until each entry is cleared by "
                "re-opening its source, or explicitly reclassified with approver "
                "and scope:",
                file=sys.stderr,
            )
            print(json.dumps(matches, indent=2, ensure_ascii=False))
            return 2
        print(json.dumps({"spend_gate": "clear", "matching_provisional": 0}))
        return 0
    except LedgerError as error:
        print(str(error), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
