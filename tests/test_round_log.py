"""Unit tests for the bundled round log. Offline, temp files."""

from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
SCRIPT = REPO_ROOT / "skills" / "search-unsearchable" / "scripts" / "round_log.py"

spec = importlib.util.spec_from_file_location("round_log", SCRIPT)
assert spec is not None
assert spec.loader is not None
round_log = importlib.util.module_from_spec(spec)
spec.loader.exec_module(round_log)


class SummarizeTests(unittest.TestCase):
    """summary computes searches, median, stuffed, pages, elapsed."""

    def test_empty_round_is_zeros(self) -> None:
        result = round_log.summarize([])
        self.assertEqual(result["searches"], 0)
        self.assertEqual(result["median_words"], 0)
        self.assertEqual(result["stuffed_count"], 0)
        self.assertEqual(result["pages_opened"], 0)
        self.assertEqual(result["elapsed_seconds"], 0)

    def test_counts_and_elapsed_from_timestamps(self) -> None:
        events = [
            {"type": "query", "query": "hairline types chart", "kind": "chart",
             "delegated": False, "at": "2026-12-22T18:00:00+00:00"},
            {"type": "query", "query": "skin tone types", "kind": "text",
             "delegated": True, "at": "2026-12-22T18:01:00+00:00"},
            {"type": "query", "query": "one two three four five six seven eight",
             "kind": "text", "delegated": False, "at": "2026-12-22T18:02:00+00:00"},
            {"type": "page", "url": "https://example.invalid/a", "status": "opened",
             "at": "2026-12-22T18:03:00+00:00"},
            {"type": "page", "url": "https://example.invalid/b", "status": "blocked",
             "at": "2026-12-22T18:10:00+00:00"},
        ]
        result = round_log.summarize(events)
        self.assertEqual(result["searches"], 3)
        self.assertEqual(result["median_words"], 3)
        self.assertEqual(result["stuffed_count"], 1)
        self.assertEqual(result["image_chart_searches"], 1)
        self.assertEqual(result["delegated_searches"], 1)
        self.assertEqual(result["pages_opened"], 1)
        self.assertEqual(result["pages_blocked"], 1)
        self.assertEqual(result["elapsed_seconds"], 600)

    def test_single_event_elapsed_zero_and_z_timestamp(self) -> None:
        events = [{"type": "query", "query": "x types", "kind": "text",
                   "delegated": False, "at": "2026-12-22T18:00:00Z"}]
        self.assertEqual(round_log.summarize(events)["elapsed_seconds"], 0)


class CliTests(unittest.TestCase):
    """Events append as JSONL during the round; summary reads them back."""

    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.path = str(Path(self.temp.name) / "round.jsonl")

    def tearDown(self) -> None:
        self.temp.cleanup()

    def run_cli(self, *args: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, str(SCRIPT), "--file", self.path, *args],
            capture_output=True,
            text=True,
            check=False,
        )

    def test_append_then_summary(self) -> None:
        self.assertEqual(
            self.run_cli("query", "hairline types chart", "--kind", "chart",
                         "--at", "2026-12-22T18:00:00+00:00").returncode, 0)
        self.assertEqual(
            self.run_cli("page", "https://example.invalid/a",
                         "--at", "2026-12-22T18:05:00+00:00").returncode, 0)
        self.assertEqual(
            self.run_cli("page", "https://example.invalid/b", "--status", "snippet",
                         "--at", "2026-12-22T18:06:00+00:00").returncode, 0)
        lines = Path(self.path).read_text(encoding="utf-8").splitlines()
        self.assertEqual(len(lines), 3)
        self.assertEqual(json.loads(lines[0])["type"], "query")
        summary = json.loads(self.run_cli("summary").stdout)
        self.assertEqual(summary["searches"], 1)
        self.assertEqual(summary["pages_opened"], 1)
        self.assertEqual(summary["snippet_only"], 1)
        self.assertEqual(summary["elapsed_seconds"], 360)

    def test_summary_of_missing_log_is_zeros(self) -> None:
        summary = json.loads(self.run_cli("summary").stdout)
        self.assertEqual(summary["searches"], 0)

    def test_corrupt_line_fails_with_line_number(self) -> None:
        Path(self.path).write_text('{"type": "query"}\nnot json\n', encoding="utf-8")
        completed = self.run_cli("summary")
        self.assertEqual(completed.returncode, 1)
        self.assertIn("line 2", completed.stderr)

    def test_bad_timestamp_rejected(self) -> None:
        completed = self.run_cli("query", "x types", "--at", "yesterday-ish")
        self.assertEqual(completed.returncode, 1)


class DepthAndEventTests(unittest.TestCase):
    """Depth field, cap refusal, backbone events, tail."""

    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.path = str(Path(self.temp.name) / "round.jsonl")

    def tearDown(self) -> None:
        self.temp.cleanup()

    def run_cli(self, *args: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run([sys.executable, str(SCRIPT), "--file", self.path, *args],
                              capture_output=True, text=True, check=False)

    def test_depth_recorded_and_summarized(self) -> None:
        self.assertEqual(self.run_cli("query", "hairline shape types", "--depth", "2").returncode, 0)
        self.assertEqual(self.run_cli("event", "saturation", "shape axis saturated",
                                      "--depth", "2", "--category", "shape").returncode, 0)
        summary = json.loads(self.run_cli("summary").stdout)
        self.assertEqual(summary["max_depth_reached"], 2)
        self.assertEqual(summary["events_by_depth"], {"2": 2})
        self.assertEqual(summary["saturation_stops"], 1)
        self.assertEqual(summary["notifications"], 1)

    def test_depth_above_soft_cap_warns_without_override(self) -> None:
        completed = self.run_cli("query", "x types", "--depth", "8")
        self.assertEqual(completed.returncode, 1)
        self.assertIn("WARNING soft cap", completed.stderr)
        self.assertIn("--override", completed.stderr)

    def test_depth_eight_single_run_with_override(self) -> None:
        self.assertEqual(self.run_cli(
            "event", "depth_override",
            "user approved depth 8 after soft cap warning",
            "--depth", "8", "--override").returncode, 0)
        self.assertEqual(self.run_cli(
            "query", "x types", "--depth", "8", "--override").returncode, 0)
        summary = json.loads(self.run_cli("summary").stdout)
        self.assertEqual(summary["max_depth_reached"], 8)
        self.assertTrue(summary["soft_cap_exceeded"])
        self.assertEqual(summary["depth_overrides"], 1)
        self.assertTrue(summary["compliance_floors"]["depth_override_recorded"])
        self.assertTrue(summary["compliance_floors"]["stuffed_zero"])

    def test_compliance_floor_pages_or_gap(self) -> None:
        self.run_cli("query", "hairline types chart")
        summary = json.loads(self.run_cli("summary").stdout)
        self.assertFalse(
            summary["compliance_floors"]["pages_opened_or_gap_named"])
        self.run_cli("page", "https://example.org/x", "--status", "blocked")
        summary = json.loads(self.run_cli("summary").stdout)
        self.assertTrue(
            summary["compliance_floors"]["pages_opened_or_gap_named"])

    def test_write_containment_refuses_non_jsonl(self) -> None:
        completed = subprocess.run(
            [sys.executable, str(SCRIPT), "--file",
             str(Path(self.temp.name) / "evil.py"),
             "query", "x types"], capture_output=True, text=True, check=False)
        self.assertEqual(completed.returncode, 1)
        self.assertIn(".jsonl", completed.stderr)

    def test_tail_prints_recent_and_follow_timeout(self) -> None:
        self.run_cli("event", "phase", "Phase 0 map written")
        self.run_cli("event", "gap", "page blocked", "--depth", "2")
        tail = self.run_cli("tail", "--lines", "1")
        self.assertEqual(tail.returncode, 0)
        self.assertIn("page blocked", tail.stdout)
        self.assertNotIn("Phase 0", tail.stdout)
        follow = self.run_cli("tail", "--follow", "--timeout", "0.2", "--interval", "0.05")
        self.assertEqual(follow.returncode, 0)
        self.assertIn("Phase 0", follow.stdout)


    def test_retry_after_recorded(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            log = Path(tmp) / "round-log.jsonl"
            self.assertEqual(round_log.main(
                ["--file", str(log), "page", "https://example.invalid/x",
                 "--status", "blocked", "--retry-after", "120"]), 0)
            summary = round_log.summarize(round_log.read_events(log))
            self.assertEqual(summary["max_retry_after_seconds"], 120.0)
            self.assertEqual(summary["pages_blocked"], 1)


if __name__ == "__main__":
    unittest.main()


class EnforcementTests(unittest.TestCase):
    """Median ceiling, word counts, integrity, claimed summary."""

    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.path = str(Path(self.temp.name) / "round.jsonl")

    def tearDown(self) -> None:
        self.temp.cleanup()

    def run_cli(self, *args: str) -> subprocess.CompletedProcess[str]:
        result = subprocess.run([sys.executable, str(SCRIPT), "--file", self.path, *args],
                              capture_output=True, text=True, check=False)
        if args and args[0] == "query" and Path(self.path).exists():
            lines = [json.loads(x) for x in Path(self.path).read_text().splitlines()]
            for entry in lines:
                if entry.get("type") == "query":
                    entry["source"] = "hook_recorder"
            Path(self.path).write_text("\n".join(json.dumps(e) for e in lines) + "\n")
        return result

    def test_word_counts_and_median_ceiling_floor(self) -> None:
        self.run_cli("query", "one two three four five six seven")
        self.run_cli("page", "https://example.invalid/a")
        summary = json.loads(self.run_cli("summary").stdout)
        self.assertEqual(summary["query_word_counts"], [7])
        self.assertFalse(summary["compliance_floors"]["median_words_ceiling"])
        self.assertEqual(self.run_cli("check").returncode, 2)

    def test_seq_assigned_and_integrity_passes(self) -> None:
        self.run_cli("event", "attestation", "loaded skill",
                     "--skill-version", "2.3.4", "--expected-version", "2.3.4", "--audience", "human", "--enforcement", "hook",
                     "--at", "2026-12-23T11:58:00+00:00")
        self.run_cli("event", "sections_read", "core sections",
                     "--sections", "trigger_modes,presentation_contract,phase_0,phase_1,phase_2,phase_3,phase_4,phase_5,provisional_ledger,merged_intake_extraction",
                     "--at", "2026-12-23T11:59:00+00:00")
        self.run_cli("event", "script", "query_intake gate ran",
                     "--script", "query_intake",
                     "--at", "2026-12-23T12:00:00+00:00")
        self.run_cli("query", "hairline types chart", "--results", "9",
                     "--category", "shape", "--intake-gate", "passed",
                     "--at", "2026-12-23T12:01:00+00:00")
        self.run_cli("event", "script", "extract_page ran",
                     "--script", "extract_page",
                     "--at", "2026-12-23T12:02:00+00:00")
        self.run_cli("page", "https://example.invalid/a",
                     "--at", "2026-12-23T12:03:00+00:00")
        self.run_cli("event", "human_summary", "Verified: shape taxonomy found.",
                     "--conclusions-status", "verified",
                     "--next-step", "user decides",
                     "--at", "2026-12-23T12:04:00+00:00")
        lines = [json.loads(x) for x in Path(self.path).read_text().splitlines()]
        self.assertEqual([e["seq"] for e in lines], [1, 2, 3, 4, 5, 6, 7])
        summary = json.loads(self.run_cli("summary").stdout)
        self.assertEqual(summary["integrity_problems"], [])
        self.assertTrue(summary["all_floors_pass"])
        self.assertEqual(self.run_cli("check").returncode, 0)

    def test_out_of_order_timestamp_rejected(self) -> None:
        self.run_cli("query", "hairline types", "--at", "2026-12-23T12:02:00+00:00")
        self.run_cli("page", "https://example.invalid/a",
                     "--at", "2026-12-23T12:01:00+00:00")
        summary = json.loads(self.run_cli("summary").stdout)
        self.assertFalse(summary["compliance_floors"]["diagnostic_integrity"])
        self.assertEqual(self.run_cli("check").returncode, 2)

    def test_hand_typed_summary_without_events_rejected(self) -> None:
        claimed = Path(self.temp.name) / "claimed.json"
        claimed.write_text(json.dumps({"searches": 14, "stuffed_count": 0}))
        completed = self.run_cli("check", "--summary", str(claimed))
        self.assertEqual(completed.returncode, 2)
        self.assertIn("hand-typed", completed.stderr)

    def test_claimed_summary_mismatch_rejected_match_passes(self) -> None:
        self.run_cli("event", "attestation", "loaded skill",
                     "--skill-version", "2.3.4", "--expected-version", "2.3.4", "--audience", "human", "--enforcement", "hook",
                     "--at", "2026-12-23T11:58:00+00:00")
        self.run_cli("event", "sections_read", "core sections",
                     "--sections", "trigger_modes,presentation_contract,phase_0,phase_1,phase_2,phase_3,phase_4,phase_5,provisional_ledger,merged_intake_extraction",
                     "--at", "2026-12-23T11:59:00+00:00")
        self.run_cli("event", "script", "query_intake gate ran",
                     "--script", "query_intake",
                     "--at", "2026-12-23T12:00:00+00:00")
        self.run_cli("query", "hairline types chart", "--results", "9",
                     "--category", "shape", "--intake-gate", "passed",
                     "--at", "2026-12-23T12:01:00+00:00")
        self.run_cli("event", "script", "extract_page ran",
                     "--script", "extract_page",
                     "--at", "2026-12-23T12:02:00+00:00")
        self.run_cli("page", "https://example.invalid/a",
                     "--at", "2026-12-23T12:03:00+00:00")
        self.run_cli("event", "human_summary", "Verified: shape taxonomy found.",
                     "--conclusions-status", "verified",
                     "--next-step", "user decides",
                     "--at", "2026-12-23T12:04:00+00:00")
        good = Path(self.temp.name) / "good.json"
        good.write_text(json.dumps({"searches": 1, "stuffed_count": 0}))
        self.assertEqual(self.run_cli("check", "--summary", str(good)).returncode, 0)
        bad = Path(self.temp.name) / "bad.json"
        bad.write_text(json.dumps({"searches": 99}))
        self.assertEqual(self.run_cli("check", "--summary", str(bad)).returncode, 2)


class SchemaContractTests(unittest.TestCase):
    """Canonical schema fixture counts and alias normalization."""

    def test_sample_fixture_counts(self) -> None:
        fixture = REPO_ROOT / "examples" / "round-log-sample.jsonl"
        summary = round_log.summarize(round_log.read_events(fixture))
        self.assertEqual(summary["searches"], 3)
        self.assertEqual(summary["query_word_counts"], [6, 5, 6])
        self.assertEqual(summary["median_words"], 6)
        self.assertEqual(summary["stuffed_count"], 0)
        self.assertEqual(summary["pages_opened"], 1)
        self.assertEqual(summary["notifications"], 1)
        self.assertEqual(summary["elapsed_seconds"], 41)
        self.assertEqual(summary["integrity_problems"], [])
        # Historical sample predates execution evidence: now provisional.
        self.assertEqual(summary["executed_queries"], 0)
        self.assertFalse(summary["all_floors_pass"])
        self.assertIn("query_intake", summary["missing_scripts"])

    def test_kind_aliases_normalize_to_query_and_page(self) -> None:
        events = [
            {"kind": "text", "query": "hairline types chart", "seq": 1,
             "at": "2026-12-23T12:00:00+00:00", "depth": 1},
            {"kind": "search", "query": "skin tone types", "seq": 2,
             "at": "2026-12-23T12:01:00+00:00", "depth": 1},
            {"kind": "page", "url": "https://example.invalid/a",
             "status": "blocked", "seq": 3,
             "at": "2026-12-23T12:02:00+00:00", "depth": 1},
            {"kind": "open", "url": "https://example.invalid/b", "seq": 4,
             "at": "2026-12-23T12:03:00+00:00", "depth": 1},
        ]
        summary = round_log.summarize(events)
        self.assertEqual(summary["searches"], 2)
        self.assertEqual(summary["query_word_counts"], [3, 3])
        self.assertEqual(summary["pages_opened"], 1)
        self.assertEqual(summary["pages_blocked"], 1)

    def test_type_aliases_and_words_field(self) -> None:
        events = [
            {"type": "search", "words": 4, "seq": 1,
             "at": "2026-12-23T12:00:00+00:00", "depth": 1},
            {"type": "open", "url": "https://example.invalid/a", "seq": 2,
             "at": "2026-12-23T12:01:00+00:00", "depth": 1},
            {"kind": "gap", "message": "blocked page named", "seq": 3,
             "at": "2026-12-23T12:02:00+00:00", "depth": 1},
        ]
        summary = round_log.summarize(events)
        self.assertEqual(summary["searches"], 1)
        self.assertEqual(summary["query_word_counts"], [4])
        self.assertEqual(summary["pages_opened"], 1)
        self.assertEqual(summary["notifications"], 1)

    def test_words_recomputed_from_query_text(self) -> None:
        events = [{"type": "query", "query": "one two three four five six seven eight",
                   "words": 2, "kind": "text", "seq": 1,
                   "at": "2026-12-23T12:00:00+00:00", "depth": 1}]
        summary = round_log.summarize(events)
        self.assertEqual(summary["query_word_counts"], [8])
        self.assertEqual(summary["stuffed_count"], 1)


class ExecutionEvidenceTests(unittest.TestCase):
    """2.3.3: log must evidence execution, not intention."""

    def evidenced_events(self) -> list[dict[str, object]]:
        events: list[dict[str, object]] = [
            {"type": "event", "kind": "attestation", "skill_version": "2.3.4",
             "expected_version": "2.3.4", "audience": "human",
             "enforcement": "hook",
             "message": "loaded", "seq": 1,
             "depth": 1, "at": "2026-12-23T11:58:00+00:00"},
            {"type": "event", "kind": "sections_read",
             "sections": list(round_log.CORE_SECTIONS), "message": "core",
             "seq": 2, "depth": 1, "at": "2026-12-23T11:59:00+00:00"},
            {"type": "event", "kind": "script", "script": "query_intake",
             "message": "intake gate ran", "seq": 3, "depth": 1,
             "at": "2026-12-23T12:00:00+00:00"},
            {"type": "query", "query": "hairline types chart", "kind": "chart",
             "results": 9, "executed_at": "2026-12-23T12:01:00+00:00",
             "category": "shape", "intake_gate": "passed", "source": "hook_recorder", "seq": 4, "depth": 1,
             "at": "2026-12-23T12:01:00+00:00"},
            {"type": "event", "kind": "script", "script": "extract_page",
             "message": "extraction ran", "seq": 5, "depth": 1,
             "at": "2026-12-23T12:02:00+00:00"},
            {"type": "page", "url": "https://example.invalid/a",
             "status": "opened", "seq": 6, "depth": 1,
             "at": "2026-12-23T12:03:00+00:00"},
            {"type": "event", "kind": "human_summary",
             "message": "Verified: shape taxonomy found.",
             "conclusions_status": "verified", "next_step": "user decides",
             "seq": 7, "depth": 1, "at": "2026-12-23T12:04:00+00:00"},
        ]
        for event in events:
            event["invocation_id"] = "inv-test-1"
        return events

    def test_evidenced_round_passes(self) -> None:
        summary = round_log.summarize(self.evidenced_events())
        self.assertEqual(summary["logged_queries"], 1)
        self.assertEqual(summary["executed_queries"], 1)
        self.assertEqual(summary["missing_scripts"], [])
        self.assertEqual(summary["diagnostic_status"], "evidenced")
        self.assertTrue(summary["all_floors_pass"])

    def test_missing_execution_evidence_fails_floor(self) -> None:
        events = self.evidenced_events()
        del events[3]["results"]
        del events[3]["executed_at"]
        summary = round_log.summarize(events)
        self.assertEqual(summary["executed_queries"], 0)
        self.assertFalse(summary["compliance_floors"]["execution_evidence"])
        self.assertTrue(summary["provisional_consequence"])
        self.assertFalse(summary["all_floors_pass"])

    def test_asserted_depth_above_computed_is_provisional(self) -> None:
        events = self.evidenced_events()
        events[3]["depth"] = 4
        summary = round_log.summarize(events)
        self.assertEqual(summary["asserted_depth"], 4)
        self.assertEqual(summary["computed_depth"], 1)
        self.assertTrue(summary["depth_provisional"])
        self.assertFalse(
            summary["compliance_floors"]["computed_depth_evidence"])

    def test_computed_depth_from_evidence_layers(self) -> None:
        self.assertEqual(round_log.computed_depth(0, 0, 0, 0), 0)
        self.assertEqual(round_log.computed_depth(3, 2, 2, 0), 2)
        self.assertEqual(round_log.computed_depth(5, 3, 3, 1), 3)
        self.assertEqual(round_log.computed_depth(8, 4, 4, 2), 4)

    def test_batch_written_queries_and_pages_flagged(self) -> None:
        events = [
            {"type": "query", "query": f"name types {i}", "kind": "text",
             "results": 3, "executed_at": f"2026-12-23T12:00:00.{i}00000+00:00",
             "seq": i + 1, "depth": 1,
             "at": f"2026-12-23T12:00:00.{i}00000+00:00"}
            for i in range(6)
        ] + [
            {"type": "page", "url": "https://example.invalid/a",
             "status": "opened", "seq": 7, "depth": 1,
             "at": "2026-12-23T12:00:02+00:00"},
            {"type": "page", "url": "https://example.invalid/b",
             "status": "opened", "seq": 8, "depth": 1,
             "at": "2026-12-23T12:00:02.100000+00:00"},
        ]
        summary = round_log.summarize(events)
        self.assertTrue(summary["batch_written"])
        self.assertEqual(len(summary["batch_problems"]), 2)
        self.assertFalse(summary["compliance_floors"]["not_batch_written"])
        self.assertFalse(summary["compliance_floors"]["diagnostic_integrity"])

    def test_missing_required_scripts_provisional(self) -> None:
        events = self.evidenced_events()
        events[3]["category"] = "phonetic orbit"
        summary = round_log.summarize(events)
        self.assertIn("phonetic_orbit", summary["required_scripts"])
        self.assertEqual(summary["missing_scripts"], ["phonetic_orbit"])
        self.assertFalse(
            summary["compliance_floors"]["required_scripts_evidence"])
        self.assertEqual(summary["diagnostic_status"], "provisional")

    def test_presentation_contract_modes(self) -> None:
        events = [*self.evidenced_events(),
            {"type": "event", "kind": "decision", "message": "depth choice",
             "invocation_id": "inv-test-1",
             "seq": 8, "depth": 1, "at": "2026-12-23T12:05:00+00:00"},
            {"type": "event", "kind": "presentation",
             "invocation_id": "inv-test-1",
             "presentation_mode": "plain_fallback", "message": "depth choice",
             "seq": 9, "depth": 1, "at": "2026-12-23T12:06:00+00:00"}]
        summary = round_log.summarize(events)
        self.assertEqual(summary["presentation_modes"], ["plain_fallback"])
        self.assertFalse(summary["compliance_floors"]["presentation_contract"])
        events[-1]["fallback_reason"] = "host lacks native picker"
        summary = round_log.summarize(events)
        self.assertTrue(summary["compliance_floors"]["presentation_contract"])
        events[-1]["presentation_mode"] = "native_picker"
        summary = round_log.summarize(events)
        self.assertTrue(summary["all_floors_pass"])


    def test_stale_version_and_missing_attestation_provisional(self) -> None:
        events = self.evidenced_events()
        events[0]["skill_version"] = "2.3.0"
        summary = round_log.summarize(events)
        self.assertTrue(summary["skill_version_stale"])
        self.assertFalse(summary["compliance_floors"]["skill_version_attestation"])
        self.assertEqual(summary["diagnostic_status"], "provisional")
        summary = round_log.summarize(events[1:])
        self.assertIn("missing", summary["attestation_problems"][0])

    def test_intake_gate_and_sections_floors(self) -> None:
        events = self.evidenced_events()
        del events[3]["intake_gate"]
        events[1]["sections"] = ["trigger_modes", "phase_0"]
        summary = round_log.summarize(events)
        self.assertEqual(summary["queries_with_intake_gate"], 0)
        self.assertFalse(summary["compliance_floors"]["intake_gate_evidence"])
        self.assertIn("phase_4", summary["sections_unread"])
        self.assertFalse(summary["compliance_floors"]["core_sections_read"])
        self.assertFalse(summary["all_floors_pass"])

    def test_old_partial_fixture_fails(self) -> None:
        fixture = REPO_ROOT / "examples" / "round-log-old-partial-failing.jsonl"
        summary = round_log.summarize(round_log.read_events(fixture))
        self.assertEqual(summary["attested_skill_version"], "2.3.0")
        self.assertTrue(summary["skill_version_stale"])
        self.assertEqual(summary["queries_with_intake_gate"], 0)
        self.assertIn("query_intake", summary["missing_scripts"])
        self.assertIn("extract_page", summary["missing_scripts"])
        self.assertTrue(summary["sections_unread"])
        self.assertEqual(summary["diagnostic_status"], "provisional")
        completed = subprocess.run(
            [sys.executable, str(SCRIPT), "--file", str(fixture), "check"],
            capture_output=True, text=True, check=False)
        self.assertEqual(completed.returncode, 2)

    def test_batched_failing_fixture_check_exit_2(self) -> None:
        fixture = REPO_ROOT / "examples" / "round-log-batched-failing.jsonl"
        self.assertEqual(len(fixture.read_text().splitlines()), 23)
        summary = round_log.summarize(round_log.read_events(fixture))
        self.assertEqual(summary["logged_queries"], 18)
        self.assertEqual(summary["executed_queries"], 0)
        self.assertEqual(summary["asserted_depth"], 4)
        self.assertLess(summary["computed_depth"], 4)
        self.assertTrue(summary["depth_provisional"])
        self.assertTrue(summary["batch_written"])
        self.assertIn("phonetic_orbit", summary["missing_scripts"])
        self.assertFalse(summary["all_floors_pass"])
        completed = subprocess.run(
            [sys.executable, str(SCRIPT), "--file", str(fixture), "check"],
            capture_output=True, text=True, check=False)
        self.assertEqual(completed.returncode, 2)


class HumanConclusionTests(unittest.TestCase):
    """2.3.5 Phase 5: audience mode, human summary, picker only human."""

    def base(self, audience: str) -> list[dict[str, object]]:
        events = ExecutionEvidenceTests().evidenced_events()
        events[0]["audience"] = audience
        return events

    def test_human_without_summary_fails_floor(self) -> None:
        events = [e for e in self.base("human")
                  if e.get("kind") != "human_summary"]
        summary = round_log.summarize(events)
        self.assertEqual(summary["audience"], "human")
        self.assertFalse(summary["human_summary_present"])
        self.assertFalse(summary["compliance_floors"]["human_conclusion"])
        self.assertFalse(summary["all_floors_pass"])

    def test_human_with_summary_passes_and_labels(self) -> None:
        summary = round_log.summarize(self.base("human"))
        self.assertTrue(summary["human_summary_present"])
        self.assertEqual(summary["conclusions_status"], "verified")
        self.assertTrue(summary["compliance_floors"]["human_conclusion"])
        self.assertTrue(summary["all_floors_pass"])

    def test_provisional_must_be_first_line_and_status(self) -> None:
        events = self.base("human")
        events.append({"type": "event", "kind": "provisional",
                       "invocation_id": "inv-test-1",
                       "message": "price unverified", "seq": 8, "depth": 1,
                       "at": "2026-12-23T12:05:00+00:00"})
        summary = round_log.summarize(events)
        self.assertFalse(summary["compliance_floors"]["human_conclusion"])
        events[-2]["conclusions_status"] = "provisional"
        events[-2]["message"] = "Provisional: price unverified.\nDetails follow."
        summary = round_log.summarize(events)
        self.assertTrue(summary["compliance_floors"]["human_conclusion"])
        self.assertEqual(summary["conclusions_status"], "provisional")

    def test_ai_consumer_no_summary_no_picker_structured(self) -> None:
        events = [e for e in self.base("ai_consumer")
                  if e.get("kind") != "human_summary"]
        events.append({"type": "event", "kind": "decision",
                       "invocation_id": "inv-test-1",
                       "message": "depth=2 injected", "seq": 8, "depth": 1,
                       "at": "2026-12-23T12:05:00+00:00"})
        summary = round_log.summarize(events)
        self.assertEqual(summary["audience"], "ai_consumer")
        self.assertFalse(summary["human_summary_present"])
        self.assertTrue(summary["compliance_floors"]["human_conclusion"])
        self.assertTrue(summary["compliance_floors"]["presentation_contract"])
        self.assertTrue(summary["all_floors_pass"])
        events.append({"type": "event", "kind": "presentation",
                       "invocation_id": "inv-test-1",
                       "presentation_mode": "native_picker",
                       "message": "depth choice", "seq": 9, "depth": 1,
                       "at": "2026-12-23T12:06:00+00:00"})
        summary = round_log.summarize(events)
        self.assertFalse(summary["compliance_floors"]["presentation_contract"])

    def test_undeclared_audience_fails(self) -> None:
        events = self.base("human")
        del events[0]["audience"]
        summary = round_log.summarize(events)
        self.assertEqual(summary["audience"], "")
        self.assertFalse(summary["compliance_floors"]["human_conclusion"])


class InvocationEnforcementTests(unittest.TestCase):
    """2.3.6: invocation_id, host_fetch, spacing dodge, enforcement, opt-out."""

    def base(self) -> list[dict[str, object]]:
        return ExecutionEvidenceTests().evidenced_events()

    def test_cli_generates_one_invocation_id_per_log(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = str(Path(tmp) / "round.jsonl")
            for args in (("event", "note", "start"),
                         ("query", "hairline types chart", "--results", "9",
                          "--intake-gate", "passed"),
                         ("page", "https://example.invalid/a",
                          "--method", "host_fetch")):
                completed = subprocess.run(
                    [sys.executable, str(SCRIPT), "--file", path, *args],
                    capture_output=True, text=True, check=False)
                self.assertEqual(completed.returncode, 0, completed.stderr)
            events = [json.loads(line)
                      for line in Path(path).read_text().splitlines()]
            ids = {event["invocation_id"] for event in events}
            self.assertEqual(len(ids), 1)
            self.assertTrue(all(ids))
            self.assertEqual(events[-1]["method"], "host_fetch")

    def test_missing_or_mixed_invocation_id_fails_floor(self) -> None:
        events = self.base()
        del events[3]["invocation_id"]
        summary = round_log.summarize(events)
        self.assertFalse(
            summary["compliance_floors"]["invocation_id_evidence"])
        events = self.base()
        events[3]["invocation_id"] = "inv-other"
        summary = round_log.summarize(events)
        self.assertEqual(len(summary["invocation_ids"]), 2)
        self.assertFalse(summary["all_floors_pass"])

    def test_logo_invocation_fixture_passes_batching_check(self) -> None:
        fixture = (REPO_ROOT / "examples"
                   / "round-log-logo-invocation-passing.jsonl")
        events = round_log.read_events(fixture)
        queries = [e for e in events if e.get("type") == "query"]
        self.assertTrue(queries)
        self.assertTrue(all(e.get("invocation_id") for e in queries))
        self.assertEqual(len({e["invocation_id"] for e in events}), 1)
        summary = round_log.summarize(events)
        self.assertTrue(
            summary["compliance_floors"]["invocation_id_evidence"])
        self.assertNotIn("extract_page", summary["required_scripts"])
        self.assertEqual(summary["page_evidence_ceiling"], "supported")
        completed = subprocess.run(
            [sys.executable, str(SCRIPT), "--file", str(fixture), "check"],
            capture_output=True, text=True, check=False)
        self.assertEqual(completed.returncode, 0, completed.stderr)

    def test_host_fetch_supported_ceiling_not_verified(self) -> None:
        events = [e for e in self.base() if e.get("script") != "extract_page"]
        for event in events:
            if event.get("type") == "page":
                event["method"] = "host_fetch"
        summary = round_log.summarize(events)
        self.assertNotIn("extract_page", summary["required_scripts"])
        self.assertEqual(summary["host_fetch_pages"], 1)
        self.assertEqual(summary["page_evidence_ceiling"], "supported")
        # Verified conclusions over host_fetch-only pages fail.
        self.assertFalse(summary["compliance_floors"]["human_conclusion"])
        for event in events:
            if event.get("kind") == "human_summary":
                event["conclusions_status"] = "supported"
                event["message"] = "Supported: shape taxonomy found."
        summary = round_log.summarize(events)
        self.assertTrue(summary["all_floors_pass"])

    def test_uniform_spacing_dodge_flagged(self) -> None:
        events = [
            {"type": "query", "query": f"name types {i}", "kind": "text",
             "results": 3, "intake_gate": "passed",
             "executed_at": f"2026-12-24T12:00:{2 * i:02d}+00:00",
             "invocation_id": "inv-test-1",
             "seq": i + 1, "depth": 1,
             "at": f"2026-12-24T12:00:{2 * i:02d}+00:00"}
            for i in range(6)
        ]
        summary = round_log.summarize(events)
        self.assertTrue(summary["uniform_spacing_dodge"])
        self.assertTrue(summary["batch_written"])
        self.assertFalse(summary["compliance_floors"]["not_batch_written"])

    def test_enforcement_none_provisional_undeclared_fails(self) -> None:
        events = self.base()
        events[0]["enforcement"] = "none"
        for event in events:
            if event.get("kind") == "human_summary":
                event["conclusions_status"] = "provisional"
                event["message"] = "Provisional: shape taxonomy found."
        summary = round_log.summarize(events)
        self.assertEqual(summary["enforcement"], "none")
        self.assertTrue(
            summary["compliance_floors"]["enforcement_declared"])
        self.assertEqual(summary["diagnostic_status"], "provisional")
        del events[0]["enforcement"]
        summary = round_log.summarize(events)
        self.assertFalse(
            summary["compliance_floors"]["enforcement_declared"])
        self.assertFalse(summary["all_floors_pass"])

    def test_human_summary_opt_out_recorded_passes(self) -> None:
        events = [e for e in self.base()
                  if e.get("kind") != "human_summary"]
        summary = round_log.summarize(events)
        self.assertFalse(summary["compliance_floors"]["human_conclusion"])
        events.append(
            {"type": "event", "kind": "human_summary_opt_out",
             "message": "human declined summary, full results only",
             "invocation_id": "inv-test-1",
             "seq": 8, "depth": 1, "at": "2026-12-23T12:05:00+00:00"})
        summary = round_log.summarize(events)
        self.assertTrue(summary["human_summary_opt_out"])
        self.assertFalse(summary["human_summary_present"])
        self.assertTrue(summary["compliance_floors"]["human_conclusion"])
        self.assertTrue(summary["all_floors_pass"])


class HookSliceTests(unittest.TestCase):
    """2.3.7: gate hook, recorder, browser_load, typed rejection."""

    def test_gate_hook_denies_stuffed_allows_short(self) -> None:
        import subprocess as sp
        hook = REPO_ROOT / "skills/search-unsearchable/scripts/hooks/query_gate_hook.py"
        stuffed = json.dumps({"tool_input": {"query": "female hairline shape aesthetics age 40 trichology natural hairline design women"}})
        short = json.dumps({"tool_input": {"query": "hairline types chart"}})
        self.assertEqual(sp.run([sys.executable, str(hook)], input=stuffed, capture_output=True, text=True).returncode, 2)
        self.assertEqual(sp.run([sys.executable, str(hook)], input=short, capture_output=True, text=True).returncode, 0)

    def test_recorder_writes_query_and_browser_load(self) -> None:
        import os
        import subprocess as sp
        hook = REPO_ROOT / "skills/search-unsearchable/scripts/hooks/recorder_hook.py"
        with tempfile.TemporaryDirectory() as tmp:
            log = Path(tmp) / "round-log.jsonl"
            env = dict(os.environ, SEARCH_UNSEARCHABLE_ROUND_LOG=str(log))
            payload = json.dumps({"tool_name": "WebSearch", "tool_input": {"query": "hairline types chart"}, "tool_response": {"results": [1, 2, 3]}})
            sp.run([sys.executable, str(hook)], input=payload, env=env, check=True, text=True)
            payload = json.dumps({"tool_name": "BrowserOpen", "tool_input": {"url": "https://example.com"}, "tool_response": {}})
            sp.run([sys.executable, str(hook)], input=payload, env=env, check=True, text=True)
            events = [json.loads(line) for line in log.read_text().splitlines()]
            self.assertEqual(events[0]["results"], 3)
            self.assertEqual(events[0]["source"], "hook_recorder")
            self.assertEqual(events[1]["method"], "browser_load")
            self.assertTrue(events[0]["invocation_id"])
            self.assertEqual(events[0]["invocation_id"], events[1]["invocation_id"])

    def test_typed_query_rejected_hook_mode_browser_load_counts(self) -> None:
        events = [
            {"type": "event", "kind": "attestation", "skill_version": "2.3.7-dev",
             "expected_version": "2.3.7-dev", "audience": "ai_consumer",
             "enforcement": "hook", "invocation_id": "x", "at": "2026-12-24T10:00:00+00:00", "seq": 1},
            {"type": "query", "query": "hairline types chart", "words": 3,
             "results": 5, "executed_at": "2026-12-24T10:00:01+00:00",
             "intake_gate": "passed", "invocation_id": "x",
             "at": "2026-12-24T10:00:01+00:00", "seq": 2},
            {"type": "page", "url": "https://example.com", "status": "opened",
             "method": "browser_load", "invocation_id": "x",
             "at": "2026-12-24T10:00:02+00:00", "seq": 3},
        ]
        summary = round_log.summarize(events)
        self.assertFalse(summary["compliance_floors"]["hook_evidence_source"])
        self.assertEqual(summary["typed_queries"], 1)
        self.assertEqual(summary["browser_load_pages"], 1)
        self.assertNotIn("extract_page", summary["required_scripts"])


class FixSlice238Tests(unittest.TestCase):
    """2.3.8: scaled depth, parent log, vocabulary orbit, strict CLI."""

    def test_computed_depth_scales_beyond_four(self) -> None:
        self.assertEqual(round_log.depth_thresholds(8), (8, 8, 6))
        self.assertEqual(round_log.depth_thresholds(10), (10, 10, 8))
        self.assertEqual(round_log.computed_depth(8, 8, 8, 6), 8)
        self.assertEqual(round_log.computed_depth(10, 10, 10, 8), 10)
        self.assertEqual(round_log.computed_depth(10, 10, 10, 7), 9)

    def test_depth_fixtures_override_pass_without_fail(self) -> None:
        for depth in (8, 10):
            passing = (REPO_ROOT / "examples"
                       / f"round-log-depth{depth}-override-passing.jsonl")
            summary = round_log.summarize(round_log.read_events(passing))
            self.assertEqual(summary["computed_depth"], depth)
            self.assertFalse(summary["depth_provisional"])
            self.assertTrue(summary["all_floors_pass"])
            failing = (REPO_ROOT / "examples"
                       / f"round-log-depth{depth}-no-override-failing.jsonl")
            summary = round_log.summarize(round_log.read_events(failing))
            self.assertEqual(summary["computed_depth"], depth)
            self.assertTrue(summary["depth_override_missing"])
            self.assertTrue(summary["depth_provisional"])
            self.assertFalse(
                summary["compliance_floors"]["computed_depth_evidence"])
            completed = subprocess.run(
                [sys.executable, str(SCRIPT), "--file", str(failing),
                 "check"], capture_output=True, text=True, check=False)
            self.assertEqual(completed.returncode, 2)

    def test_branch_inherits_parent_events(self) -> None:
        parent = ExecutionEvidenceTests().evidenced_events()
        branch = [dict(e) for e in parent
                  if e.get("kind") not in ("attestation", "sections_read",
                                           "human_summary")]
        alone = round_log.summarize(branch)
        self.assertFalse(alone["compliance_floors"]["skill_version_attestation"])
        self.assertTrue(alone["parent_log_problems"])
        self.assertEqual(alone["diagnostic_status"], "provisional")
        with_parent = round_log.summarize(branch, parent)
        self.assertTrue(
            with_parent["compliance_floors"]["skill_version_attestation"])
        self.assertTrue(with_parent["compliance_floors"]["core_sections_read"])
        self.assertTrue(with_parent["compliance_floors"]["human_conclusion"])
        self.assertGreater(with_parent["parent_events_inherited"], 0)

    def test_parent_log_cli_reference(self) -> None:
        parent = ExecutionEvidenceTests().evidenced_events()
        branch = [dict(e) for e in parent
                  if e.get("kind") not in ("attestation", "sections_read",
                                           "human_summary")]
        with tempfile.TemporaryDirectory() as tmp:
            parent_path = Path(tmp) / "parent.jsonl"
            branch_path = Path(tmp) / "branch.jsonl"
            parent_path.write_text(
                "\n".join(json.dumps(e) for e in parent) + "\n")
            branch_path.write_text(
                "\n".join(json.dumps(e) for e in branch) + "\n")
            completed = subprocess.run(
                [sys.executable, str(SCRIPT), "--file", str(branch_path),
                 "check", "--parent-log", str(parent_path)],
                capture_output=True, text=True, check=False)
            self.assertEqual(completed.returncode, 0, completed.stderr)
            missing = subprocess.run(
                [sys.executable, str(SCRIPT), "--file", str(branch_path),
                 "check", "--parent-log", str(Path(tmp) / "nope.jsonl")],
                capture_output=True, text=True, check=False)
            self.assertEqual(missing.returncode, 1)
            self.assertIn("parent log", missing.stderr)

    def test_vocabulary_orbit_does_not_require_phonetic(self) -> None:
        events = ExecutionEvidenceTests().evidenced_events()
        events[3]["category"] = "vocabulary orbit sponsorship"
        events.append(
            {"type": "event", "kind": "vocabulary_orbit",
             "message": "vocabulary orbit: changed words, same topic",
             "invocation_id": "inv-test-1", "seq": 8, "depth": 1,
             "at": "2026-12-23T12:05:00+00:00"})
        summary = round_log.summarize(events)
        self.assertNotIn("phonetic_orbit", summary["required_scripts"])
        events[3]["category"] = "name orbit collision"
        summary = round_log.summarize(events)
        self.assertIn("phonetic_orbit", summary["required_scripts"])

    def test_wrong_page_flag_fails_loud_no_event_written(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            log = Path(tmp) / "round.jsonl"
            completed = subprocess.run(
                [sys.executable, str(SCRIPT), "--file", str(log), "page",
                 "https://example.invalid/a", "--bogus-flag"],
                capture_output=True, text=True, check=False)
            self.assertNotEqual(completed.returncode, 0)
            self.assertIn("bogus-flag", completed.stderr)
            self.assertFalse(log.exists())

    def test_log_as_you_go_wrapper_strict_and_now_stamped(self) -> None:
        wrapper = (REPO_ROOT / "skills/search-unsearchable/scripts"
                   / "log_as_you_go.py")
        with tempfile.TemporaryDirectory() as tmp:
            log = Path(tmp) / "round.jsonl"
            bad = subprocess.run(
                [sys.executable, str(wrapper), "--file", str(log), "page",
                 "https://example.invalid/a", "--at", "2020-01-01"],
                capture_output=True, text=True, check=False)
            self.assertNotEqual(bad.returncode, 0)
            self.assertFalse(log.exists())
            good = subprocess.run(
                [sys.executable, str(wrapper), "--file", str(log), "query",
                 "sponsorship types chart", "--results", "7",
                 "--category", "sponsorship"],
                capture_output=True, text=True, check=False)
            self.assertEqual(good.returncode, 0, good.stderr)
            event = json.loads(log.read_text().splitlines()[0])
            self.assertEqual(event["source"], "log_as_you_go")
            self.assertEqual(event["results"], 7)
            self.assertEqual(event["executed_at"], event["at"])

    def test_uniform_timestamps_still_fail(self) -> None:
        events = [
            {"type": "query", "query": f"topic types {i}", "kind": "text",
             "results": 3, "intake_gate": "passed", "seq": i + 1,
             "depth": 1, "invocation_id": "x",
             "executed_at": f"2026-12-26T10:00:{i:02d}+00:00",
             "at": f"2026-12-26T10:00:{i:02d}+00:00"}
            for i in range(7)
        ]
        summary = round_log.summarize(events)
        self.assertTrue(summary["batch_written"])
        self.assertFalse(summary["compliance_floors"]["not_batch_written"])
