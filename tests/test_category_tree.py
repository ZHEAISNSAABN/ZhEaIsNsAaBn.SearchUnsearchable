"""Depth means subcategories of the category above, not more topics."""

import importlib
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "skills/search-unsearchable/scripts"
sys.path.insert(0, str(SCRIPTS))
round_log = importlib.import_module("round_log")
Event = dict[str, object]
AT = "2026-12-29T10:00:00+00:00"


def mode(target: int) -> Event:
    return {"type": "event", "kind": "mode", "message": "full", "mode": "full",
            "target_depth": target}


def listed(name: str, parent: str = "", **more: object) -> Event:
    return {"type": "event", "kind": "category", "message": name,
            "category": name, "parent": parent, **more}


def searched(name: str, page: bool = True) -> list[Event]:
    events: list[Event] = [{"type": "query", "query": f"{name} types", "category": name,
                            "results": 5, "executed_at": AT}]
    if page:
        events.append({"type": "page", "url": f"https://example.invalid/{name}",
                       "status": "opened", "category": name})
    return events


def closed(name: str, kind: str = "saturation") -> Event:
    return {"type": "event", "kind": kind, "message": "nothing left", "category": name}


def layer_1() -> list[Event]:
    """Topic hairlines: its categories, listed first, then searched."""
    return [listed("shape"), listed("position"), *searched("shape"), *searched("position")]


def layer_2() -> list[Event]:
    """The subcategories of both of those."""
    return [listed("widow peak", "shape"), listed("straight", "shape"),
            listed("high", "position"), *searched("widow peak"),
            *searched("straight"), *searched("high")]


class TreeDepthTest(unittest.TestCase):
    def depth(self, *events: Event) -> dict[str, Any]:
        report: dict[str, Any] = round_log.summarize(list(events))
        return report

    def test_subcategories_of_every_category_are_depth_two(self) -> None:
        report = self.depth(mode(2), *layer_1(), *layer_2())
        self.assertEqual((report["computed_depth"], report["depth_result"]), (2, "reached"))
        self.assertFalse(report["depth_provisional"])

    def test_ten_flat_topics_are_depth_one_whatever_their_numbers(self) -> None:
        events: list[Event] = [mode(10)]
        for i in range(1, 11):
            events += [listed(f"topic {i}", depth=i), *searched(f"topic {i}")]
            events.append({"type": "event", "kind": "relation", "message": f"r{i}"})
        report = self.depth(*events)
        self.assertEqual(report["computed_depth"], 1)
        self.assertEqual(report["depth_result"], "incomplete")
        self.assertTrue(report["depth_provisional"])
        self.assertIn("names no parent", str(report["depth_problems"]))

    def test_one_long_branch_does_not_carry_the_others(self) -> None:
        report = self.depth(mode(3), *layer_1(), listed("widow peak", "shape"),
                            *searched("widow peak"), listed("deep v", "widow peak"),
                            *searched("deep v"))
        self.assertEqual((report["computed_depth"], report["deepest_branch"]), (1, 3))
        self.assertEqual(report["depth_open_branches"],
                         ["position: not split into subcategories"])
        self.assertTrue(report["depth_provisional"])

    def test_saturated_branch_is_finished(self) -> None:
        report = self.depth(mode(2), *layer_1(), *layer_2()[:2], closed("position"),
                            *searched("widow peak"), *searched("straight"))
        self.assertEqual((report["computed_depth"], report["depth_provisional"]), (2, False))

    def test_everything_saturated_stops_early_honestly(self) -> None:
        report = self.depth(mode(4), *layer_1(), closed("shape"), closed("position"))
        self.assertEqual(report["computed_depth"], 1)
        self.assertEqual(report["depth_result"], "stopped early: nothing left to split")
        self.assertFalse(report["depth_provisional"])

    def test_saturation_does_not_replace_the_search(self) -> None:
        report = self.depth(mode(1), listed("shape"), listed("position"),
                            *searched("shape"), closed("position"))
        self.assertEqual(report["depth_open_branches"], ["position: not searched"])

    def test_out_of_scope_is_excluded_by_name(self) -> None:
        report = self.depth(mode(1), listed("shape"), listed("position"),
                            *searched("shape"), closed("position", "out_of_scope"))
        self.assertFalse(report["depth_provisional"])
        self.assertIn({"category": "position", "layer": 1, "status": "out_of_scope",
                       "parent": ""}, report["category_tree"])

    def test_depth_one_needs_a_page_for_every_category(self) -> None:
        listing = [listed("shape"), listed("position"),
                   *searched("shape", page=False), *searched("position", page=False)]
        loose: Event = {"type": "page", "url": "https://example.invalid/any",
                        "status": "opened"}
        for start in ([], [mode(1)]):
            report = self.depth(*start, *listing, loose)
            self.assertEqual((report["computed_depth"], report["depth_provisional"]), (0, True))
            self.assertFalse(report["compliance_floors"]["computed_depth_evidence"])
            self.assertEqual(len(report["depth_open_branches"]), 2)
        self.assertFalse(self.depth(mode(1), *layer_1())["depth_provisional"])

    def test_rounds_before_252_keep_depth_one(self) -> None:
        for version, depth in (("2.5.1", 1), ("2.5.2", 0)):
            attested: Event = {"type": "event", "kind": "attestation", "message": "loaded",
                               "skill_version": version, "expected_version": version}
            report = self.depth(attested, listed("shape"), *searched("shape", page=False))
            self.assertEqual(report["computed_depth"], depth, version)

    def test_branch_log_uses_its_parents_version_and_mode(self) -> None:
        parent: list[Event] = [mode(1), {"type": "event", "kind": "attestation",
                               "message": "loaded", "skill_version": "2.5.1",
                               "expected_version": "2.5.1"}]
        query: Event = {**searched("x")[0], "category": ""}
        self.assertEqual(round_log.summarize([query], parent)["computed_depth"], 1)
        parent[1].update(skill_version="2.5.2", expected_version="2.5.2")
        report = round_log.summarize([query], parent)
        self.assertEqual(report["depth_problems"], ["full round logged no categories"])

    def test_only_a_light_round_may_log_no_categories(self) -> None:
        query: Event = {**searched("x")[0], "category": ""}
        light: Event = {"type": "event", "kind": "mode", "message": "light", "mode": "light"}
        self.assertFalse(self.depth(light, query)["depth_provisional"])
        report = self.depth(mode(1), query)
        self.assertEqual(report["depth_problems"], ["full round logged no categories"])
        self.assertTrue(report["depth_provisional"])

    def test_covered_elsewhere_is_named_and_still_owed(self) -> None:
        events = [mode(1), listed("shape"), listed("position"), *searched("shape"),
                  closed("position", "covered_elsewhere")]
        report = self.depth(*events)
        self.assertEqual(report["depth_open_branches"], ["position: covered elsewhere"])
        self.assertTrue(report["depth_provisional"])
        self.assertFalse(self.depth(*events, *searched("position"))["depth_provisional"])

    def test_search_without_a_page_is_not_enough(self) -> None:
        report = self.depth(mode(1), listed("shape"), listed("position"),
                            *searched("shape"), *searched("position", page=False))
        self.assertEqual(report["depth_open_branches"], ["position: no page opened"])

    def test_one_page_is_evidence_for_one_category(self) -> None:
        events = [mode(1), *layer_1()]
        for event in events:
            if event["type"] == "page":
                event["url"] = "https://example.invalid/same"
        self.assertEqual(self.depth(*events)["depth_open_branches"],
                         ["position: no page opened"])

    def test_relations_do_not_add_depth(self) -> None:
        relations: list[Event] = [{"type": "event", "kind": "relation", "message": f"r{i}"}
                                  for i in range(9)]
        self.assertEqual(self.depth(*layer_1(), *relations)["computed_depth"], 1)

    def test_unknown_parent_and_moved_category_are_problems(self) -> None:
        report = self.depth(*layer_1(), listed("x", "nowhere"), listed("shape", "position"))
        self.assertEqual(len(report["depth_problems"]), 2)

    def test_older_rounds_keep_the_older_rule(self) -> None:
        old: Event = {"type": "event", "kind": "attestation", "message": "loaded",
                      "skill_version": "2.4.1", "expected_version": "2.4.1"}
        events = [old]
        for i in (1, 2):
            events += [{**searched(f"t{i}")[0], "depth": i}, searched(f"t{i}")[1]]
        self.assertEqual(self.depth(*events)["computed_depth"], 2)
        old.update(skill_version="2.5.0", expected_version="2.5.0")
        self.assertEqual(self.depth(*events)["computed_depth"], 1)

    def test_branch_log_answers_only_for_its_branch(self) -> None:
        branch = [listed("widow peak", "shape"), *searched("widow peak")]
        report = round_log.summarize(branch, [mode(2), *layer_1(), listed("straight", "shape")])
        self.assertEqual((report["computed_depth"], report["depth_open_branches"]), (2, []))

    def test_flat_topics_fixture_fails(self) -> None:
        path = ROOT / "examples/round-log-depth10-flat-topics-failing.jsonl"
        report = round_log.summarize(round_log.read_events(path))
        self.assertEqual((report["asserted_depth"], report["computed_depth"]), (10, 1))
        self.assertFalse(report["compliance_floors"]["computed_depth_evidence"])


class TreeCommandTest(unittest.TestCase):
    def setUp(self) -> None:
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.env = {**os.environ, "TMPDIR": temp.name,
                    "SEARCH_UNSEARCHABLE_KEY_FILE": str(self.root / "test.key")}
        self.env.pop("SEARCH_UNSEARCHABLE_ROUND_LOG", None)

    def run_log(self, *args: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run([sys.executable, str(SCRIPTS / "round_log.py"), *args],
                              cwd=self.root, env=self.env, capture_output=True,
                              text=True, check=False)

    def hook(self, script: str, **payload: object) -> None:
        subprocess.run([sys.executable, str(SCRIPTS / "hooks" / script)],
                       input=json.dumps({"cwd": str(self.root), "session_id": "s",
                                         **payload}),
                       env=self.env, text=True, capture_output=True, check=True)

    def test_layer_comes_from_the_parent(self) -> None:
        self.assertEqual(self.run_log("event", "category", "shape").returncode, 0)
        done = self.run_log("event", "category", "straight", "--parent", "Shape")
        self.assertEqual(json.loads(done.stdout)["depth"], 2)
        done = self.run_log("query", "straight types", "--category", "straight", "--results", "3")
        self.assertEqual(json.loads(done.stdout)["depth"], 2)

    def test_misplaced_categories_are_refused(self) -> None:
        self.run_log("event", "category", "shape")
        for words in (["colour", "--depth", "2"], ["x", "--parent", "nowhere"],
                      ["shape", "--parent", "shape"], ["y", "--parent", "shape", "--depth", "3"]):
            self.assertEqual(self.run_log("event", "category", *words).returncode, 1, words)
        for kind in ("out_of_scope", "covered_elsewhere"):
            self.assertEqual(self.run_log("event", kind, "no", "--category", "zzz")
                             .returncode, 1)
        self.assertEqual(self.run_log("event", "mode", "full", "--target-depth", "6")
                         .returncode, 1)

    def test_recorder_puts_the_category_on_pages(self) -> None:
        self.run_log("event", "mode", "full", "--target-depth", "2")
        for words in (["shape"], ["straight", "--parent", "shape"]):
            self.run_log("event", "category", *words)
            self.hook("recorder_hook.py", tool_name="WebSearch",
                      tool_input={"query": f"{words[0]} types"}, tool_response={"results": [1]})
            self.hook("recorder_hook.py", tool_name="WebFetch",
                      tool_input={"url": f"https://example.com/{words[0]}"},
                      tool_response={"code": 200})
        report = json.loads(self.run_log("summary").stdout)
        self.assertEqual((report["computed_depth"], report["depth_result"]), (2, "reached"))

    def test_mode_in_the_wrong_file_says_so(self) -> None:
        self.hook("arm_hook.py", hook_event_name="PreToolUse", tool_input={
            "skill": "search-unsearchable"})
        wrong = self.run_log("--file", "elsewhere.jsonl", "event", "mode", "light")
        self.assertIn((self.root / "round-log.jsonl").as_posix(), wrong.stderr)
        self.assertEqual(self.run_log("event", "mode", "light").stderr, "")

    def test_default_log_is_the_one_the_hooks_use(self) -> None:
        self.env["SEARCH_UNSEARCHABLE_ROUND_LOG"] = str(self.root / "named.jsonl")
        self.run_log("event", "mode", "light")
        self.assertTrue((self.root / "named.jsonl").exists())


if __name__ == "__main__":
    unittest.main()
