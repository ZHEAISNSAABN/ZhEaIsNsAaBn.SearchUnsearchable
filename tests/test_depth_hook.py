"""An accepted depth is finished: the Stop hook returns an early finish.

Runs the exact commands in hooks/hooks.json. The payloads are simulated.
"""

import json
import subprocess
import sys

from test_arming import SCRIPTS, SimulatedHost


class DepthHookTest(SimulatedHost):
    def setUp(self) -> None:
        super().setUp()
        self.load()

    def log_event(self, *words: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, str(SCRIPTS / "round_log.py"), "event", *words],
            cwd=self.cwd, env=self.env, capture_output=True, text=True, check=False)

    def study(self, name: str, parent: str = "") -> None:
        """List a category, search it, and open a page for it."""
        split = ["--parent", parent] if parent else []
        done = self.log_event("category", name, *split)
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual(self.search(f"{name} types").returncode, 0)
        self.fire("PostToolUse", "WebFetch", tool_name="WebFetch",
                  tool_input={"url": f"https://example.com/{name}"},
                  tool_response={"code": 200, "result": "text"})

    def stop(self) -> str:
        """The reason the turn may not end, or "" when it may."""
        done = self.fire("Stop", "")
        self.assertEqual((done.returncode, done.stderr), (0, ""))
        return str(json.loads(done.stdout)["reason"]) if done.stdout else ""

    def test_early_finish_is_sent_back_until_depth_is_reached(self) -> None:
        self.declare("full", "--target-depth", "2")
        self.assertIn("main categories are not listed", self.stop())
        self.study("shape")
        reason = self.stop()
        self.assertIn("depth 2 and this round has reached depth 1", reason)
        self.assertIn("shape: not split", reason)
        self.study("straight", "shape")
        self.assertEqual(self.stop(), "")

    def test_accepted_depth_is_not_warned_about_again(self) -> None:
        warned = self.declare("full", "--target-depth", "6")
        self.assertEqual(warned.returncode, 1)
        self.assertIn("about 189 searches", warned.stderr)
        self.assertEqual(self.stop(), "", "nothing accepted yet, so the turn can end")
        self.declare("full", "--target-depth", "6", "--override")
        parent = ""
        for name in ("one", "two", "three", "four", "five"):
            self.study(name, parent)
            self.assertIn("Still owed", self.stop())
            parent = name
        self.study("six", parent)
        self.assertEqual(self.stop(), "")
        refused = self.log_event("category", "seven", "--parent", "six")
        self.assertIn("depth 7 exceeds", refused.stderr)

    def test_no_new_work_lets_the_turn_end(self) -> None:
        self.declare("full", "--target-depth", "2")
        self.study("shape")
        self.assertTrue(self.stop())
        self.fire("PostToolUse", "WebFetch", tool_name="WebFetch",
                  tool_input={"url": "https://example.com/blocked"},
                  tool_response="Not fetched: https://example.com/blocked failed")
        self.assertEqual(self.stop(), "")
        self.study("position")
        self.assertIn("position", self.stop())

    def test_saturated_branches_end_a_deep_round(self) -> None:
        self.declare("full", "--target-depth", "10", "--override")
        self.study("shape")
        self.log_event("saturation", "one kind only", "--category", "shape")
        self.assertEqual(self.stop(), "")

    def test_other_rounds_and_sessions_are_never_held(self) -> None:
        self.assertEqual(self.stop(), "", "no mode declared")
        self.declare("light")
        self.assertEqual(self.stop(), "")
        self.declare("full")
        self.assertEqual(self.stop(), "", "no depth declared")
        self.declare("full", "--target-depth", "2")
        self.assertEqual(self.fire("Stop", "", session="another").stdout, "")
        self.assertTrue(self.stop())

    def test_lowering_the_depth_needs_a_reason(self) -> None:
        self.declare("full", "--target-depth", "10", "--override")
        lowered = self.declare("full", "--target-depth", "2")
        self.assertEqual(lowered.returncode, 1)
        self.assertIn("needs --reason", lowered.stderr)
        self.assertEqual(self.declare("full", "--target-depth", "2", "--reason",
                                      "user said 2 is enough").returncode, 0)

    def test_broken_log_never_traps_the_user(self) -> None:
        self.declare("full", "--target-depth", "2")
        with self.log.open("a", encoding="utf-8") as log:
            log.write("{broken\n")
        self.assertNotIn("block", self.fire("Stop", "").stdout)
