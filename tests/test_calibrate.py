import importlib.util
import json
import pathlib
import subprocess
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "calibrate.py"
GOLDEN = ROOT / "examples" / "golden-intake.json"
spec = importlib.util.spec_from_file_location("calibrate", SCRIPT)
assert spec is not None
assert spec.loader is not None
calibrate = importlib.util.module_from_spec(spec)
spec.loader.exec_module(calibrate)


class CalibrateTests(unittest.TestCase):
    def setUp(self) -> None:
        self.cases = calibrate.load_cases(GOLDEN)

    def test_golden_set_labelled(self) -> None:
        self.assertGreaterEqual(len(self.cases), 15)
        self.assertTrue(any(c["stuffed"] for c in self.cases))
        self.assertTrue(any(not c["stuffed"] for c in self.cases))

    def test_stuffed_detection_matches_labels(self) -> None:
        rows = calibrate.evaluate(self.cases)
        misses = [r["query"] for r in rows
                  if r["predicted_stuffed"] != r["label_stuffed"]]
        # Known miss: the detector has no "find tools" intent. Fixing it
        # against this set would be tuning on the reporting set.
        self.assertEqual(misses, ["chart ocr tools licence"])

    def test_sweep_reports_false_pass_and_fail(self) -> None:
        rows = calibrate.evaluate(self.cases)
        table = calibrate.sweep(rows, [0.0, 0.6, 1.0])
        self.assertEqual([t["threshold"] for t in table], [0.0, 0.6, 1.0])
        at_default = table[1]
        self.assertEqual(at_default["false_pass"], 0)
        self.assertIn("false_fail", at_default)

    def test_report_and_cli(self) -> None:
        result = calibrate.report(self.cases)
        self.assertEqual(result["cases"], len(self.cases))
        self.assertEqual(result["default_floor"], 0.6)
        completed = subprocess.run(
            [sys.executable, str(SCRIPT), "--golden", str(GOLDEN)],
            capture_output=True, text=True, check=False)
        self.assertEqual(completed.returncode, 0, completed.stderr)
        self.assertEqual(json.loads(completed.stdout)["cases"],
                         len(self.cases))


if __name__ == "__main__":
    unittest.main()
