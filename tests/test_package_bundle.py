"""Bundle contents, stamp, hash verify, determinism."""

import importlib.util
import tempfile
import unittest
import zipfile
from pathlib import Path

SPEC = importlib.util.spec_from_file_location(
    "package_bundle",
    Path(__file__).resolve().parents[1] / "scripts" / "package_bundle.py")
assert SPEC
assert SPEC.loader
bundle_mod = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(bundle_mod)


class PackageBundleTest(unittest.TestCase):
    def test_bundle_contents_and_hash(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            bundle = bundle_mod.build(Path(tmp))
            stamp = bundle_mod.verify(bundle)
            self.assertEqual(stamp["origin"], bundle_mod.ORIGIN)
            self.assertTrue(stamp["version"])
            with zipfile.ZipFile(bundle) as archive:
                names = archive.namelist()
                skill = archive.read(
                    "search-unsearchable/SKILL.md").decode()
            for required in ("search-unsearchable/SKILL.md",
                             "search-unsearchable/requirements.txt",
                             "search-unsearchable/LICENSE",
                             "search-unsearchable/IDENTITY.json",
                             "search-unsearchable/scripts/query_intake.py",
                             "search-unsearchable/scripts/round_log.py",
                             "search-unsearchable/scripts/extract_page.py"):
                self.assertIn(required, names)
            self.assertNotIn(bundle_mod.PLACEHOLDER, skill)
            self.assertIn(stamp["content_hash"], skill)
            self.assertFalse(any("__pycache__" in n for n in names))

    def test_deterministic(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            first = bundle_mod.build(Path(tmp) / "a").read_bytes()
            second = bundle_mod.build(Path(tmp) / "b").read_bytes()
            self.assertEqual(first, second)


if __name__ == "__main__":
    unittest.main()
