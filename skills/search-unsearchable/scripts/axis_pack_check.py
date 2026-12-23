"""Axis pack depth floor check for SearchUnsearchable.

Counts bullet entries per ``## Pack:`` section. A pack below the
floor is thin: named in the output and exit 2, never silently used
as if it covered its domain. Standard library only.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

DEFAULT_MIN_ENTRIES = 4
DEFAULT_PACKS = Path(__file__).resolve().parent.parent / "references" / "axis-packs.md"


def count_packs(text: str) -> dict[str, int]:
    """Entries are top-level bullets under each Pack heading."""
    packs: dict[str, int] = {}
    current: str | None = None
    for line in text.splitlines():
        heading = re.match(r"^## Pack:\s*(.+)$", line)
        if heading:
            current = heading.group(1).strip()
            packs[current] = 0
        elif line.startswith("## "):
            current = None
        elif current is not None and line.startswith("- **"):
            packs[current] += 1
    return packs


def check(text: str, min_entries: int = DEFAULT_MIN_ENTRIES) -> dict[str, object]:
    """Report per-pack counts and thin packs below the floor."""
    packs = count_packs(text)
    thin = [name for name, count in packs.items() if count < min_entries]
    return {"packs": packs, "min_entries": min_entries,
            "thin_packs": thin, "ok": bool(packs) and not thin}


def main(argv: list[str] | None = None) -> int:
    """Run the axis pack depth check CLI."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("path", nargs="?", default=str(DEFAULT_PACKS),
                        help="axis packs markdown (default bundled reference)")
    parser.add_argument("--min-entries", type=int, default=DEFAULT_MIN_ENTRIES,
                        help="depth floor per pack (default 4)")
    args = parser.parse_args(argv)
    try:
        text = Path(args.path).read_text(encoding="utf-8")
    except OSError as error:
        print(f"cannot read axis packs {args.path}: {error}", file=sys.stderr)
        return 1
    result = check(text, args.min_entries)
    print(json.dumps(result, indent=2))
    if not result["ok"]:
        print(f"THIN AXIS PACKS below floor {args.min_entries}: "
              f"{result['thin_packs'] or 'no packs found'}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
