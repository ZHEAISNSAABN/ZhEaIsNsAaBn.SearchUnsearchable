"""Unit tests for scripts/diagnostic.py. Run with unittest discovery."""

from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
SCRIPT = REPO_ROOT / "scripts" / "diagnostic.py"

spec = importlib.util.spec_from_file_location("diagnostic", SCRIPT)
assert spec is not None
assert spec.loader is not None
diagnostic = importlib.util.module_from_spec(spec)
spec.loader.exec_module(diagnostic)


class SummarizeTests(unittest.TestCase):
    """summarize() counts queries, median words, and stuffed queries."""

    def test_empty_input(self) -> None:
        self.assertEqual(
            diagnostic.summarize([]),
            {"count": 0, "median_words": 0, "stuffed_count": 0},
        )

    def test_blank_lines_ignored(self) -> None:
        result = diagnostic.summarize(["", "  ", "hairline types chart"])
        self.assertEqual(result["count"], 1)
        self.assertEqual(result["median_words"], 3)

    def test_median_and_stuffed(self) -> None:
        queries = [
            "hairline types chart",
            "hair type chart",
            "female hairline shape aesthetics age 40 trichology design",
            "skin tone types",
        ]
        result = diagnostic.summarize(queries)
        self.assertEqual(result["count"], 4)
        self.assertEqual(result["median_words"], 3)
        self.assertEqual(result["stuffed_count"], 1)

    def test_stuffed_threshold_is_eight_words(self) -> None:
        seven = "one two three four five six seven"
        eight = "one two three four five six seven eight"
        result = diagnostic.summarize([seven, eight])
        self.assertEqual(result["stuffed_count"], 1)


class CliTests(unittest.TestCase):
    """The CLI prints the same summary as JSON."""

    def test_cli_json_output(self) -> None:
        with tempfile.NamedTemporaryFile(
            "w", encoding="utf-8", suffix=".txt", delete=False
        ) as handle:
            handle.write("hairline types chart\nskin tone types undertone chart\n")
            path = handle.name
        completed = subprocess.run(
            [sys.executable, str(SCRIPT), path],
            capture_output=True,
            text=True,
            check=True,
        )
        payload = json.loads(completed.stdout)
        self.assertEqual(payload["count"], 2)
        self.assertEqual(payload["stuffed_count"], 0)

    def test_cli_missing_file_fails(self) -> None:
        completed = subprocess.run(
            [sys.executable, str(SCRIPT), "does-not-exist.txt"],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(completed.returncode, 1)


if __name__ == "__main__":
    unittest.main()
