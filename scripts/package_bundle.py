"""Build the distributable SearchUnsearchable bundle.

One versioned zip a consumer can embed or install without cloning:
the skill folder, requirements.txt, LICENSE, NOTICE, and an
IDENTITY.json stamp (origin, version, content hash). The hash is
computed over the sorted file list and file bytes, and the bundled
SKILL.md frontmatter placeholder is replaced with it, so a copy
whose hash does not match its stamp is stale or damaged. The printed
zip_sha256 is what a release publishes for consumers to compare.

Deterministic: sorted entries, fixed zip timestamps, no caches.
Standard library only. No network.
"""

from __future__ import annotations

import argparse
import hashlib
import importlib
import json
import re
import sys
import zipfile
from pathlib import Path
from typing import TYPE_CHECKING, cast

if TYPE_CHECKING:
    from collections.abc import Callable

ROOT = Path(__file__).resolve().parents[1]
SKILL_DIR = ROOT / "skills" / "search-unsearchable"
ORIGIN = "https://github.com/ZHEAISNSAABN/ZhEaIsNsAaBn.SearchUnsearchable"
FIXED_DATE = (2026, 1, 1, 0, 0, 0)

# One hash and one verifier, shipped in the skill and reused here.
sys.path.insert(0, str(SKILL_DIR / "scripts"))
_verify_copy = importlib.import_module("verify_copy")
PLACEHOLDER = cast("str", _verify_copy.PLACEHOLDER)
content_hash = cast("Callable[[dict[str, bytes]], str]", _verify_copy.content_hash)
verify = cast("Callable[[Path], dict[str, object]]", _verify_copy.verify)


def skill_version() -> str:
    """Read the version from SKILL.md frontmatter."""
    text = (SKILL_DIR / "SKILL.md").read_text(encoding="utf-8")
    match = re.search(r"^version:\s*(\S+)", text, re.MULTILINE)
    if not match:
        raise ValueError("SKILL.md frontmatter has no version")
    return match.group(1)


def collect_files() -> dict[str, bytes]:
    """Bundle payload: skill folder plus requirements and licence."""
    files: dict[str, bytes] = {}
    for path in sorted(SKILL_DIR.rglob("*")):
        if path.is_file() and "__pycache__" not in path.parts:
            arc = "search-unsearchable/" + path.relative_to(SKILL_DIR).as_posix()
            files[arc] = path.read_bytes()
    for name in ("requirements.txt", "LICENSE", "NOTICE"):
        files[f"search-unsearchable/{name}"] = (ROOT / name).read_bytes()
    return files


def build(out_dir: Path) -> Path:
    """Write the bundle zip and return its path."""
    version = skill_version()
    files = collect_files()
    digest = content_hash(files)
    skill_md = files["search-unsearchable/SKILL.md"].decode("utf-8")
    if PLACEHOLDER not in skill_md:
        raise ValueError("SKILL.md hash placeholder missing")
    files["search-unsearchable/SKILL.md"] = skill_md.replace(
        PLACEHOLDER, digest).encode("utf-8")
    stamp = {"origin": ORIGIN, "version": version,
             "content_hash": digest, "files": sorted(files)}
    files["search-unsearchable/IDENTITY.json"] = json.dumps(
        stamp, indent=2).encode("utf-8")
    out_dir.mkdir(parents=True, exist_ok=True)
    bundle = out_dir / f"search-unsearchable-{version}.zip"
    with zipfile.ZipFile(bundle, "w", zipfile.ZIP_DEFLATED) as archive:
        for name in sorted(files):
            info = zipfile.ZipInfo(name, date_time=FIXED_DATE)
            info.external_attr = 0o644 << 16
            archive.writestr(info, files[name])
    return bundle


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", default="dist", help="output directory")
    parser.add_argument("--verify", help="verify an existing bundle zip")
    args = parser.parse_args()
    if args.verify:
        print(json.dumps(verify(Path(args.verify)), indent=2))
        return 0
    bundle = build(Path(args.out))
    print(json.dumps({"bundle": str(bundle),
                      "zip_sha256": hashlib.sha256(bundle.read_bytes()).hexdigest(),
                      **verify(bundle)}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
