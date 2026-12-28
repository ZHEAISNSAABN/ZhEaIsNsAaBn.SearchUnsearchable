"""Tests for trigger_eval harness."""

from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import trigger_eval


class TriggerEvalTest(unittest.TestCase):
    def test_modes(self) -> None:
        self.assertEqual(trigger_eval.classify("What licence is X under?"), "skip")
        self.assertEqual(trigger_eval.classify("Verify this vendor claim"), "light")
        self.assertEqual(trigger_eval.classify("Design a taxonomy"), "full")

    def test_golden_cases(self) -> None:
        path = Path(__file__).resolve().parent.parent / "examples" / "trigger-cases.json"
        data = json.loads(path.read_text(encoding="utf-8"))
        result = trigger_eval.evaluate(data["cases"])
        self.assertEqual(result["scored"], "keyword_baseline")

    def test_recorded_decisions_scored(self) -> None:
        cases = [{"request": "a", "mode": "full"}, {"request": "b", "mode": "skip"}]
        result = trigger_eval.evaluate(cases, {"a": "full"})
        self.assertEqual((result["scored"], result["correct"]),
                         ("recorded_agent_decisions", 1))


if __name__ == "__main__":
    unittest.main()
