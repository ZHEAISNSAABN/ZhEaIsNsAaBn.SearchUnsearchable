"""Build the distributable SearchUnsearchable bundle.

One versioned zip a consumer can embed or install without cloning:
the skill folder, requirements.txt, LICENSE, NOTICE, and an
IDENTITY.json stamp (origin, version, content hash). The hash is
computed over the sorted file list and file bytes, and the bundled
SKILL.md frontmatter placeholder is replaced with it, so a copy
whose hash does not match its stamp is stale or tampered.

Deterministic: sorted entries, fixed zip timestamps, no caches.
Standard library only. No network.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILL_DIR = ROOT / "skills" / "search-unsearchable"
ORIGIN = "https://github.com/ZHEAISNSAABN/ZhEaIsNsAaBn.SearchUnsearchable"
FIXED_DATE = (2026, 1, 1, 0, 0, 0)
PLACEHOLDER = "placeholder-filled-at-packaging"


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
            arc = "search-unsearchable/" + str(path.relative_to(SKILL_DIR))
            files[arc] = path.read_bytes()
    for name in ("requirements.txt", "LICENSE", "NOTICE"):
        files[f"search-unsearchable/{name}"] = (ROOT / name).read_bytes()
    return files


def content_hash(files: dict[str, bytes]) -> str:
    """Hash sorted names and bytes; the stamp itself is excluded."""
    digest = hashlib.sha256()
    for name in sorted(files):
        digest.update(name.encode())
        digest.update(b"\0")
        digest.update(files[name])
        digest.update(b"\0")
    return digest.hexdigest()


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


def verify(bundle: Path) -> dict[str, object]:
    """Check stamp hash against bundle contents; raise on mismatch."""
    with zipfile.ZipFile(bundle) as archive:
        names = archive.namelist()
        stamp = json.loads(archive.read(
            "search-unsearchable/IDENTITY.json"))
        files = {name: archive.read(name) for name in names
                 if not name.endswith("IDENTITY.json")}
    skill_md = files["search-unsearchable/SKILL.md"].decode("utf-8")
    files["search-unsearchable/SKILL.md"] = skill_md.replace(
        stamp["content_hash"], PLACEHOLDER).encode("utf-8")
    actual = content_hash(files)
    if actual != stamp["content_hash"]:
        raise ValueError(f"hash mismatch: stamp {stamp['content_hash']} "
                         f"actual {actual}")
    return dict(stamp)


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
                      **verify(bundle)}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
