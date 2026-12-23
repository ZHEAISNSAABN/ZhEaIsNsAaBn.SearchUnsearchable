"""Unit tests for axis pack depth floor. Offline."""

from __future__ import annotations

import importlib.util
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
SCRIPT = REPO_ROOT / "skills" / "search-unsearchable" / "scripts" / "axis_pack_check.py"
spec = importlib.util.spec_from_file_location("axis_pack_check", SCRIPT)
assert spec is not None
assert spec.loader is not None
axis_pack_check = importlib.util.module_from_spec(spec)
spec.loader.exec_module(axis_pack_check)


class AxisPackCheckTests(unittest.TestCase):
    def test_bundled_packs_pass_floor(self) -> None:
        result = axis_pack_check.check(axis_pack_check.DEFAULT_PACKS.read_text())
        self.assertTrue(result["ok"], result)
        self.assertGreaterEqual(min(result["packs"].values()), 4)

    def test_thin_pack_named_and_exit_2(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "packs.md"
            path.write_text("## Pack: thin\n\n- **One:** x\n- **Two:** y\n")
            completed = subprocess.run([sys.executable, str(SCRIPT), str(path)],
                                       capture_output=True, text=True, check=False)
            self.assertEqual(completed.returncode, 2)
            self.assertIn("thin", completed.stderr)


if __name__ == "__main__":
    unittest.main()
