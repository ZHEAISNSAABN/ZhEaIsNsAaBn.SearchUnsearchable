"""Bundle contents, stamp, hash verify, determinism."""

import importlib
import importlib.util
import os
import subprocess
import sys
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

    def test_bundle_verifies_itself_and_catches_edits(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            bundle = bundle_mod.build(Path(tmp))
            with zipfile.ZipFile(bundle) as archive:
                archive.extractall(tmp)
            copy = Path(tmp) / "search-unsearchable"

            def verify(*args: str) -> int:
                return subprocess.run(
                    [sys.executable, "-B", str(copy / "scripts" / "verify_copy.py"), *args],
                    capture_output=True, text=True, check=False).returncode

            self.assertEqual(verify(), 0)
            self.assertEqual(verify(str(bundle), "--sha256", "0" * 64), 2)
            (copy / "LICENSE").write_text("changed")
            self.assertEqual(verify(), 2)

    def test_source_tree_is_named_unstamped(self) -> None:
        with self.assertRaisesRegex(ValueError, "commit is the identity"):
            bundle_mod.verify(bundle_mod.SKILL_DIR)


if __name__ == "__main__":
    unittest.main()


class BundleComplianceFloorsTest(unittest.TestCase):
    """Fix 3: bundled round_log enforces floors from the zip itself."""

    def test_bundled_round_log_check_pass_and_fail(self) -> None:
        import json
        with tempfile.TemporaryDirectory() as tmp:
            bundle = bundle_mod.build(Path(tmp))
            with zipfile.ZipFile(bundle) as archive:
                archive.extractall(tmp)
            script = (Path(tmp) / "search-unsearchable" / "scripts"
                      / "round_log.py")
            self.assertTrue(script.exists())
            log = str(Path(tmp) / "round.jsonl")
            os.environ["SEARCH_UNSEARCHABLE_KEY_FILE"] = str(Path(tmp) / "k" / "test.key")
            self.addCleanup(os.environ.pop, "SEARCH_UNSEARCHABLE_KEY_FILE", None)
            signer = importlib.import_module("round_log")

            def run(*args: str) -> subprocess.CompletedProcess[str]:
                return subprocess.run(
                    [sys.executable, str(script), "--file", log, *args],
                    capture_output=True, text=True, check=False)

            run("event", "attestation", "loaded", "--skill-version", "2.3.4",
                "--expected-version", "2.3.4", "--audience", "human", "--enforcement", "hook", "--at", "2026-12-23T11:58:00+00:00")
            run("event", "sections_read", "core", "--sections", "trigger_modes,presentation_contract,phase_0,phase_1,phase_2,phase_3,phase_4,phase_5,provisional_ledger,merged_intake_extraction",
                "--at", "2026-12-23T11:59:00+00:00")
            self.assertEqual(run(
                "event", "script", "query_intake gate ran",
                "--script", "query_intake",
                "--at", "2026-12-23T12:00:00+00:00").returncode, 0)
            self.assertEqual(run(
                "query", "hairline types chart", "--results", "9",
                "--category", "shape", "--intake-gate", "passed",
                "--at", "2026-12-23T12:01:00+00:00").returncode, 0)
            # Simulate PostToolUse recorder stamping source on query.
            lines = [json.loads(line) for line in Path(log).read_text().splitlines()]
            key = signer.load_key(create=True)
            for entry in lines:
                if entry.get("type") == "query":
                    entry["source"] = "hook_recorder"
                    entry["sig"] = signer.sign_event(entry, key)
            Path(log).write_text("\n".join(json.dumps(e) for e in lines) + "\n")
            self.assertEqual(run(
                "event", "script", "extract_page ran",
                "--script", "extract_page",
                "--at", "2026-12-23T12:02:00+00:00").returncode, 0)
            self.assertEqual(
                run("page", "https://example.invalid/chart",
                    "--at", "2026-12-23T12:03:00+00:00").returncode, 0)
            run("event", "human_summary", "Verified: shape taxonomy found.",
                "--conclusions-status", "verified",
                "--next-step", "user decides",
                "--at", "2026-12-23T12:04:00+00:00")
            checked = run("check")
            self.assertEqual(checked.returncode, 0, checked.stderr)
            summary = json.loads(checked.stdout)
            self.assertTrue(summary["all_floors_pass"])
            self.assertTrue(all(summary["compliance_floors"].values()))
            # Typed appends are refused once signed recorder evidence
            # exists; a hand-appended typed duplicate breaks the floor.
            refused = run("query", "one two three four five six seven eight")
            self.assertEqual(refused.returncode, 1)
            self.assertIn("typed query refused", refused.stderr)
            lines = [json.loads(line) for line in Path(log).read_text().splitlines()]
            duplicate = dict(lines[3], seq=len(lines) + 1)
            duplicate.pop("sig", None)
            duplicate.pop("source", None)
            Path(log).write_text(
                "\n".join(json.dumps(e) for e in [*lines, duplicate]) + "\n")
            failed = run("check")
            self.assertEqual(failed.returncode, 2)
            self.assertIn("COMPLIANCE FLOORS FAILED", failed.stderr)
            self.assertFalse(json.loads(failed.stdout)["all_floors_pass"])
