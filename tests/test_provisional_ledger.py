"""Unit tests for the bundled provisional ledger. Offline, temp files."""

from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
SCRIPT = REPO_ROOT / "skills" / "search-unsearchable" / "scripts" / "provisional_ledger.py"

spec = importlib.util.spec_from_file_location("provisional_ledger", SCRIPT)
assert spec is not None
assert spec.loader is not None
ledger = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ledger)


def fields(**overrides: str) -> dict[str, str]:
    base = {
        "id": "",
        "claim": "Renderer licence allows commercial output",
        "value": "allowed",
        "source_url": "https://example.invalid/licence",
        "owner": "research",
        "clear_condition": "Re-open the licence page and quote the clause",
        "due_date": "2026-12-29",
        "created": "2026-12-22T18:00:00+00:00",
    }
    base.update(overrides)
    return base


class LedgerFileTests(unittest.TestCase):
    """add/list/clear/due/check against a temporary ledger file."""

    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.path = Path(self.temp.name) / "ledger.json"

    def tearDown(self) -> None:
        self.temp.cleanup()

    def test_add_stores_all_fields_as_provisional(self) -> None:
        entry = ledger.add_entry(self.path, fields())
        self.assertEqual(entry["id"], "prov-001")
        self.assertEqual(entry["status"], "provisional")
        self.assertEqual(entry["claim"], "Renderer licence allows commercial output")
        self.assertEqual(entry["value"], "allowed")
        self.assertEqual(entry["source_url"], "https://example.invalid/licence")
        self.assertEqual(entry["owner"], "research")
        self.assertEqual(entry["due_date"], "2026-12-29")
        self.assertEqual(entry["created"], "2026-12-22T18:00:00+00:00")
        self.assertEqual(ledger.load_entries(self.path), [entry])

    def test_ids_increment_and_duplicates_rejected(self) -> None:
        ledger.add_entry(self.path, fields())
        second = ledger.add_entry(self.path, fields(claim="Second claim"))
        self.assertEqual(second["id"], "prov-002")
        with self.assertRaises(ledger.LedgerError):
            ledger.add_entry(self.path, fields(id="prov-001"))

    def test_bad_due_date_and_empty_claim_rejected(self) -> None:
        with self.assertRaises(ledger.LedgerError):
            ledger.add_entry(self.path, fields(due_date="next week"))
        with self.assertRaises(ledger.LedgerError):
            ledger.add_entry(self.path, fields(claim="  "))
        self.assertEqual(ledger.load_entries(self.path), [])

    def test_clear_marks_status_and_keeps_history(self) -> None:
        ledger.add_entry(self.path, fields())
        cleared = ledger.clear_entry(self.path, "prov-001")
        self.assertEqual(cleared["status"], "cleared")
        self.assertIn("cleared_at", cleared)
        self.assertEqual(len(ledger.load_entries(self.path)), 1)
        with self.assertRaises(ledger.LedgerError):
            ledger.clear_entry(self.path, "prov-999")

    def test_due_is_the_reopen_queue_oldest_first(self) -> None:
        ledger.add_entry(self.path, fields(due_date="2026-12-25"))
        ledger.add_entry(self.path, fields(claim="Later", due_date="2027-01-10"))
        ledger.add_entry(self.path, fields(claim="Earlier", due_date="2026-12-23"))
        ledger.add_entry(self.path, fields(claim="No date", due_date=""))
        due = ledger.due_entries(ledger.load_entries(self.path), date(2026, 12, 25))
        self.assertEqual([entry["id"] for entry in due], ["prov-004", "prov-003", "prov-001"])
        ledger.clear_entry(self.path, "prov-003")
        due = ledger.due_entries(ledger.load_entries(self.path), date(2026, 12, 25))
        self.assertEqual([entry["id"] for entry in due], ["prov-004", "prov-001"])

    def test_check_matches_provisional_only_case_insensitive(self) -> None:
        ledger.add_entry(self.path, fields())
        ledger.add_entry(self.path, fields(claim="Hairline range", value="2 cm",
                                           source_url="https://example.invalid/hair",
                                           clear_condition="Re-open the chart page"))
        entries = ledger.load_entries(self.path)
        self.assertEqual(len(ledger.matching_entries(entries, ["LICENCE"])), 1)
        self.assertEqual(len(ledger.matching_entries(entries, ["unrelated"])), 0)
        ledger.clear_entry(self.path, "prov-001")
        self.assertEqual(len(ledger.matching_entries(ledger.load_entries(self.path), ["licence"])), 0)

    def test_corrupt_ledger_is_an_error_not_an_overwrite(self) -> None:
        self.path.write_text("{not json", encoding="utf-8")
        with self.assertRaises(ledger.LedgerError):
            ledger.add_entry(self.path, fields())
        self.assertEqual(self.path.read_text(encoding="utf-8"), "{not json")


class CliTests(unittest.TestCase):
    """The CLI round-trips and the spend gate exits nonzero on a match."""

    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.path = str(Path(self.temp.name) / "ledger.json")

    def tearDown(self) -> None:
        self.temp.cleanup()

    def run_cli(self, *args: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, str(SCRIPT), "--file", self.path, *args],
            capture_output=True,
            text=True,
            check=False,
        )

    def test_add_list_due_clear_flow(self) -> None:
        added = self.run_cli(
            "add",
            "--claim", "Seat price is 40 per month",
            "--value", "40",
            "--source-url", "https://example.invalid/pricing",
            "--owner", "research",
            "--clear-condition", "Re-open pricing page",
            "--due-date", "2026-12-29",
        )
        self.assertEqual(added.returncode, 0)
        self.assertEqual(json.loads(added.stdout)["status"], "provisional")
        listed = self.run_cli("list", "--status", "provisional")
        self.assertEqual(len(json.loads(listed.stdout)), 1)
        due = self.run_cli("due", "--on", "2026-12-29")
        self.assertEqual(len(json.loads(due.stdout)), 1)
        cleared = self.run_cli("clear", "prov-001")
        self.assertEqual(json.loads(cleared.stdout)["status"], "cleared")
        self.assertEqual(json.loads(self.run_cli("due", "--on", "2027-01-01").stdout), [])

    def test_spend_gate_trips_then_clears(self) -> None:
        self.run_cli("add", "--claim", "Seat price is 40 per month", "--due-date", "2026-12-29")
        blocked = self.run_cli("check", "seat", "pricing")
        self.assertEqual(blocked.returncode, 2)
        self.assertIn("SPEND GATE", blocked.stderr)
        self.assertIn("prov-001", blocked.stdout)
        self.run_cli("clear", "prov-001")
        allowed = self.run_cli("check", "seat", "pricing")
        self.assertEqual(allowed.returncode, 0)
        self.assertEqual(json.loads(allowed.stdout)["matching_provisional"], 0)

    def test_missing_ledger_lists_empty_and_gate_blocks(self) -> None:
        self.assertEqual(json.loads(self.run_cli("list").stdout), [])
        blocked = self.run_cli("check", "anything")
        self.assertEqual(blocked.returncode, 2)
        self.assertIn("nothing was checked", blocked.stderr)
        self.assertEqual(self.run_cli("check", "anything", "--allow-missing").returncode, 0)

    def test_unmatched_entries_are_shown_and_stems_match(self) -> None:
        self.run_cli("add", "--claim", "Seat price is 40 per month")
        result = self.run_cli("check", "hosting")
        self.assertEqual(result.returncode, 0)
        self.assertEqual(json.loads(result.stdout)["spend_gate"], "no_match")
        self.assertIn("1 provisional", result.stderr)
        self.assertEqual(self.run_cli("check", "pricing").returncode, 2)

    def test_write_containment_refuses_non_json(self) -> None:
        completed = subprocess.run(
            [sys.executable, str(SCRIPT), "--file",
             str(Path(self.temp.name) / "evil.py"),
             "add", "--claim", "x"], capture_output=True, text=True,
            check=False)
        self.assertEqual(completed.returncode, 1)
        self.assertIn(".json", completed.stderr)

    def test_clear_unknown_id_fails(self) -> None:
        self.assertEqual(self.run_cli("clear", "prov-404").returncode, 1)


if __name__ == "__main__":
    unittest.main()
