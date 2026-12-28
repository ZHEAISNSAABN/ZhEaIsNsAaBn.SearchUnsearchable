"""Verify a SearchUnsearchable copy, zip or unpacked, against its stamp.

Ships inside the skill so a consumer needs no clone to run it. The
stamp travels with the files, so a match proves the copy is complete
and unchanged since packaging, not who packaged it. For that, compare
the zip's SHA-256 with the one on the GitHub release (--sha256).

Standard library only. No network. Writes nothing.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import zipfile
from pathlib import Path

PREFIX = "search-unsearchable/"
PLACEHOLDER = "placeholder-filled-at-packaging"


def content_hash(files: dict[str, bytes]) -> str:
    """Hash sorted names and bytes; the stamp itself is excluded."""
    digest = hashlib.sha256()
    for name in sorted(files):
        digest.update(name.encode())
        digest.update(b"\0")
        digest.update(files[name])
        digest.update(b"\0")
    return digest.hexdigest()


def read_copy(path: Path) -> dict[str, bytes]:
    """Every file in the copy, keyed by its name inside the bundle."""
    if path.is_dir():
        return {PREFIX + item.relative_to(path).as_posix(): item.read_bytes()
                for item in sorted(path.rglob("*"))
                if item.is_file() and "__pycache__" not in item.parts}
    with zipfile.ZipFile(path) as archive:
        return {name: archive.read(name) for name in archive.namelist()}


def verify(path: Path) -> dict[str, object]:
    """Return the stamp; raise ValueError when the copy does not match."""
    files = read_copy(path)
    stamp_bytes = files.pop(PREFIX + "IDENTITY.json", None)
    if stamp_bytes is None:
        raise ValueError(
            "no IDENTITY.json: this copy was not built by package_bundle.py. "
            "For a plugin or git install, the commit is the identity")
    stamp = json.loads(stamp_bytes)
    skill = PREFIX + "SKILL.md"
    if skill not in files:
        raise ValueError("copy has no SKILL.md")
    files[skill] = files[skill].decode("utf-8").replace(
        stamp["content_hash"], PLACEHOLDER).encode("utf-8")
    actual = content_hash(files)
    if actual != stamp["content_hash"]:
        raise ValueError(f"hash mismatch: stamp {stamp['content_hash']} "
                         f"actual {actual}")
    return dict(stamp)


def main(argv: list[str] | None = None) -> int:
    """Run the copy verifier CLI."""
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("path", nargs="?", type=Path,
                        default=Path(__file__).resolve().parent.parent,
                        help="Bundle zip or skill folder (default: this copy).")
    parser.add_argument("--sha256", default="",
                        help="Expected SHA-256 of the zip, from the release.")
    args = parser.parse_args(argv)
    try:
        if args.sha256:
            actual = hashlib.sha256(args.path.read_bytes()).hexdigest()
            if actual != args.sha256.strip().lower():
                raise ValueError(f"SHA-256 mismatch: file is {actual}")
        print(json.dumps(verify(args.path), indent=2))
    except (OSError, ValueError, KeyError, zipfile.BadZipFile) as error:
        print(f"NOT VERIFIED: {error}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
