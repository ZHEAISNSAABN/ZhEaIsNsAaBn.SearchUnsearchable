"""Arming: loading the skill gates search until a mode is declared.

Every hook call here runs the exact command in hooks/hooks.json, picked
by event and matcher as the host does. The payloads are simulated; a
live Claude Code session is still owed.
"""

import json
import os
import re
import shlex
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "skills/search-unsearchable/scripts"
HOOKS = json.loads((ROOT / "hooks/hooks.json").read_text(encoding="utf-8"))["hooks"]
STUFFED = "female hairline shape aesthetics age 40 trichology natural design"
SHORT = "hairline types chart"


def matches(matcher: str, value: str) -> bool:
    """The host's rule: a plain list is exact, anything else a regex."""
    if re.fullmatch(r"[\w\-, |]*", matcher):
        return value in re.split(r"[|,]", matcher)
    return re.search(matcher, value) is not None


class SimulatedHost(unittest.TestCase):
    """Fires the registered hooks as the host would."""

    def setUp(self) -> None:
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.cwd = self.root / "my project"
        (self.root / "tmp").mkdir()
        self.cwd.mkdir()
        self.log = self.cwd / "round-log.jsonl"
        self.env = {k: v for k, v in os.environ.items()
                    if k != "SEARCH_UNSEARCHABLE_ROUND_LOG"}
        self.env.update(TMPDIR=str(self.root / "tmp"), CLAUDE_PLUGIN_ROOT=str(ROOT),
                        SEARCH_UNSEARCHABLE_KEY_FILE=str(self.root / "test.key"))

    def fire(self, event: str, subject: str, session: str = "s-1",
             **payload: object) -> subprocess.CompletedProcess[str]:
        commands = [hook["command"] for group in HOOKS.get(event, [])
                    if matches(group.get("matcher", ""), subject) or "matcher" not in group for hook in group["hooks"]]
        if not commands:
            return subprocess.CompletedProcess([], 0, "", "")
        self.assertEqual(len(commands), 1)
        body = {"hook_event_name": event, "session_id": session,
                "cwd": str(self.cwd), **payload}
        return subprocess.run(["/bin/sh", "-c", commands[0]], input=json.dumps(body),
                              env=self.env, capture_output=True, text=True, check=False)

    def load(self, skill: str = "zheaisnsaabn:search-unsearchable",
             session: str = "s-1") -> None:
        done = self.fire("PreToolUse", "Skill", session, tool_name="Skill",
                         tool_input={"skill": skill})
        self.assertEqual((done.returncode, done.stdout, done.stderr), (0, "", ""))

    def search(self, query: str, session: str = "s-1") -> subprocess.CompletedProcess[str]:
        call: dict[str, Any] = {"tool_name": "WebSearch", "tool_input": {"query": query}}
        gate = self.fire("PreToolUse", "WebSearch", session, **call)
        self.assertEqual(gate.stdout, "", "a decision on stdout could auto-allow")
        if gate.returncode == 0:
            after = self.fire("PostToolUse", "WebSearch", session,
                              tool_response={"results": [1, 2]}, **call)
            self.assertEqual(after.returncode, 0, after.stderr)
        return gate

    def declare(self, *words: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run([sys.executable, str(SCRIPTS / "round_log.py"), "event",
                               "mode", *words], cwd=self.cwd, env=self.env,
                              capture_output=True, text=True, check=False)

    def events(self) -> list[dict[str, object]]:
        return [json.loads(line) for line in self.log.read_text().splitlines()]


class ArmingTest(SimulatedHost):
    def test_never_loaded_is_unchanged(self) -> None:
        self.assertEqual(self.search(STUFFED).returncode, 0)
        self.assertFalse(self.log.exists())

    def test_loaded_without_mode_denies_and_command_works(self) -> None:
        self.load()
        denied = self.search(SHORT)
        self.assertEqual(denied.returncode, 2)
        self.assertFalse(self.log.exists())
        command = denied.stderr.split("search again: ")[1].split(" (use skip")[0]
        self.assertIn((SCRIPTS / "round_log.py").as_posix(), command)
        # Run from elsewhere: the printed command must name the log itself.
        subprocess.run(shlex.split(command), cwd=self.root, env=self.env,
                       capture_output=True, check=True)
        self.assertEqual(self.search(SHORT).returncode, 0)

    def test_typed_slash_command_arms(self) -> None:
        for number, name in enumerate(("search-unsearchable", "x:search-unsearchable")):
            session = f"typed-{number}"
            done = self.fire("UserPromptExpansion", name, session,
                             expansion_type="slash_command", command_name=name)
            self.assertEqual((done.returncode, done.stdout), (0, ""))
            denied = self.search(SHORT, session)
            self.assertEqual(denied.returncode, 2)
            self.assertIn("event mode light", denied.stderr)

    def test_light_allows_short_denies_stuffed_and_signs(self) -> None:
        self.load()
        self.assertEqual(self.declare("light").returncode, 0)
        self.assertEqual(self.search(SHORT).returncode, 0)
        self.assertEqual(self.search(STUFFED).returncode, 2)
        queries = [e for e in self.events() if e["type"] == "query"]
        self.assertEqual([q["query"] for q in queries], [SHORT])
        self.assertTrue(queries[0]["sig"])

    def test_skip_allows_and_is_logged_not_evidenced(self) -> None:
        self.load()
        self.declare("skip")
        self.assertEqual(self.search(SHORT).returncode, 0)
        self.assertEqual(self.search(STUFFED).returncode, 2)
        done = subprocess.run([sys.executable, str(SCRIPTS / "round_log.py"), "summary"],
                              cwd=self.cwd, env=self.env, capture_output=True,
                              text=True, check=True)
        summary = json.loads(done.stdout)
        self.assertEqual((summary["mode"], summary["diagnostic_status"]),
                         ("skip", "provisional"))

    def test_old_log_from_another_chat_does_not_count(self) -> None:
        self.declare("full")
        self.load()
        denied = self.search(SHORT)
        self.assertEqual(denied.returncode, 2)
        self.assertIn("already holds an older round", denied.stderr)
        self.declare("full")
        self.assertEqual(self.search(SHORT).returncode, 0)

    def test_new_events_in_old_log_do_not_replace_a_mode(self) -> None:
        self.load()
        self.log.write_text(json.dumps({"type": "event", "kind": "note",
                                        "message": "mode", "at": "2099-01-01T00:00:00+00:00"}))
        self.assertEqual(self.search(SHORT).returncode, 2)

    def test_other_session_in_folder_is_not_affected(self) -> None:
        self.load()
        self.assertEqual(self.search(SHORT, "s-2").returncode, 0)
        self.assertEqual(self.search(STUFFED, "s-2").returncode, 0)

    def test_other_skills_do_not_arm(self) -> None:
        for name in ("docx", "search-unsearchable:other", "my-search-unsearchable"):
            self.load(name)
            self.fire("UserPromptExpansion", name, command_name=name)
        self.assertEqual(self.search(SHORT).returncode, 0)

    def test_webfetch_is_open_until_a_mode_then_recorded(self) -> None:
        self.load()
        call: dict[str, Any] = {"tool_name": "WebFetch", "tool_input": {"url": "https://example.com/a"}}
        self.assertEqual(self.fire("PreToolUse", "WebFetch", **call).returncode, 0)
        self.fire("PostToolUse", "WebFetch", tool_response={"code": 200}, **call)
        self.assertFalse(self.log.exists())
        self.declare("light")
        self.fire("PostToolUse", "WebFetch", tool_response={"code": 200}, **call)
        self.assertEqual(self.events()[-1]["type"], "page")

    def test_unarmed_fresh_log_still_records(self) -> None:
        self.log.write_text("")
        self.assertEqual(self.search(SHORT).returncode, 0)
        self.assertEqual(self.search(STUFFED).returncode, 2)
        self.assertEqual(len(self.events()), 1)

    def test_environment_log_still_needs_a_mode_once_armed(self) -> None:
        self.log = self.root / "named.jsonl"
        self.env["SEARCH_UNSEARCHABLE_ROUND_LOG"] = str(self.log)
        self.assertEqual(self.search(SHORT).returncode, 0)
        self.load()
        denied = self.search(SHORT)
        self.assertEqual(denied.returncode, 2)
        self.assertIn("named.jsonl", denied.stderr)

    def test_changing_folder_keeps_the_round(self) -> None:
        self.load()
        self.declare("light")
        self.cwd = self.root
        self.assertEqual(self.search(SHORT).returncode, 0)
        self.assertEqual(self.events()[-1]["query"], SHORT)

    def test_loading_again_asks_again(self) -> None:
        self.load()
        self.declare("light")
        self.load()
        self.assertEqual(self.search(SHORT).returncode, 2)

    def test_damaged_arm_file_still_gates(self) -> None:
        self.load()
        armed = self.root / "tmp" / "search-unsearchable-armed" / "s-1"
        armed.write_text("not json")
        self.assertEqual(self.search(SHORT).returncode, 2)

    def test_session_id_cannot_leave_the_folder(self) -> None:
        self.load(session="../../escape")
        folder = self.root / "tmp" / "search-unsearchable-armed"
        self.assertEqual([p.name for p in folder.iterdir()], ["escape"])

    def test_mode_rules(self) -> None:
        self.assertEqual(self.declare("medium").returncode, 1)
        self.assertEqual(self.declare("light").returncode, 0)
        self.assertEqual(self.declare("full").returncode, 0)
        refused = self.declare("light")
        self.assertEqual(refused.returncode, 1)
        self.assertIn("--reason", refused.stderr)
        self.assertEqual(self.declare("light", "--reason", "scope cut").returncode, 0)
        self.assertEqual([e["mode"] for e in self.events()], ["light", "full", "light"])


if __name__ == "__main__":
    unittest.main()
