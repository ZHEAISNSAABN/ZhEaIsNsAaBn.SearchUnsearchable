"""Hook launcher interpreter selection, incl. Windows without python3.

Fake interpreters on a controlled PATH print how they were called, so
selection order, Store-stub probing, and exit-code preservation are
checked without a real Windows machine. A live Claude Code session
on Windows (with Git Bash) is still owed; these tests cover the
launcher logic only.
"""

import json
import os
import shutil
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LAUNCHER = ROOT / "skills/search-unsearchable/scripts/hooks/run_hook.sh"


def _fake_interpreter(
    directory: Path, name: str, exit_code: int = 0, stub: bool = False
) -> None:
    """Fake interpreter; a stub fails every call, probe included.

    A working fake answers the launcher's `-c` probe with exit 0 and
    prints `called:` only for the real hook run (probe output is
    discarded by the launcher anyway).
    """
    path = directory / name
    if stub:
        body = f"exit {exit_code}\n"
    else:
        body = (
            'case "$*" in *"-c"*) exit 0 ;; esac\n'
            f'echo "called:{name}:$*"\n'
            f"exit {exit_code}\n"
        )
    path.write_text("#!/bin/sh\n" + body, encoding="utf-8")
    path.chmod(path.stat().st_mode | stat.S_IXUSR)


class HookLauncherTest(unittest.TestCase):
    def _run(
        self, interpreters: dict[str, tuple[int, bool]]
    ) -> subprocess.CompletedProcess[str]:
        with tempfile.TemporaryDirectory() as tmp:
            bin_dir = Path(tmp) / "bin"
            hook_dir = Path(tmp) / "hooks"
            bin_dir.mkdir()
            hook_dir.mkdir()
            shutil.copy(LAUNCHER, hook_dir / "run_hook.sh")
            (hook_dir / "query_gate_hook.py").write_text("# fake hook\n")
            for name, (code, stub) in interpreters.items():
                _fake_interpreter(bin_dir, name, code, stub)
            return subprocess.run(
                ["/bin/sh", str(hook_dir / "run_hook.sh"),
                 "query_gate_hook.py", "--round-only"],
                capture_output=True,
                text=True,
                env={"PATH": str(bin_dir)},
                check=False,
            )

    def test_prefers_python3(self) -> None:
        result = self._run(
            {"python3": (0, False), "python": (0, False), "py": (0, False)}
        )
        self.assertEqual(result.returncode, 0)
        self.assertIn("called:python3:", result.stdout)
        self.assertIn("--round-only", result.stdout)

    def test_windows_without_python3_uses_python(self) -> None:
        result = self._run({"python": (0, False), "py": (0, False)})
        self.assertEqual(result.returncode, 0)
        self.assertIn("called:python:", result.stdout)

    def test_windows_py_launcher_only(self) -> None:
        result = self._run({"py": (0, False)})
        self.assertEqual(result.returncode, 0)
        self.assertIn("called:py:-3 ", result.stdout)

    def test_gate_deny_exit_code_preserved_no_fallback_rerun(self) -> None:
        result = self._run({"python3": (2, False), "python": (0, False)})
        self.assertEqual(result.returncode, 2)
        self.assertEqual(result.stdout.count("called:"), 1)

    def test_store_stub_python3_falls_through_to_python(self) -> None:
        result = self._run({"python3": (49, True), "python": (2, False)})
        self.assertEqual(result.returncode, 2)
        self.assertIn("called:python:", result.stdout)
        self.assertEqual(result.stdout.count("called:"), 1)

    def test_two_stubs_fall_through_to_py(self) -> None:
        result = self._run(
            {"python3": (49, True), "python": (49, True), "py": (2, False)}
        )
        self.assertEqual(result.returncode, 2)
        self.assertIn("called:py:-3 ", result.stdout)

    def test_stubs_only_fail_loud(self) -> None:
        result = self._run(
            {"python3": (49, True), "python": (49, True), "py": (49, True)}
        )
        self.assertEqual(result.returncode, 1)
        self.assertIn("no Python interpreter", result.stderr)

    def test_no_interpreter_fails_loud(self) -> None:
        result = self._run({})
        self.assertEqual(result.returncode, 1)
        self.assertIn("no Python interpreter", result.stderr)
        self.assertIn("provisional", result.stderr)

    def test_launcher_lf_and_gitattributes_rule(self) -> None:
        self.assertNotIn(b"\r", LAUNCHER.read_bytes())
        attributes = (ROOT / ".gitattributes").read_text(encoding="utf-8")
        self.assertIn("*.sh text eol=lf", attributes)

    def test_real_gate_through_real_launcher(self) -> None:
        """Stuffed denied, short allowed, payload survives the probe."""
        with tempfile.TemporaryDirectory() as tmp:
            bin_dir = Path(tmp) / "bin"
            bin_dir.mkdir()
            (bin_dir / "python3").symlink_to(sys.executable)
            env = {
                "PATH": str(bin_dir),
                "SEARCH_UNSEARCHABLE_ROUND_LOG": str(Path(tmp) / "log.jsonl"),
                "HOME": tmp,
            }
            stuffed = {
                "tool_input": {
                    "query": "female hairline shape aesthetics age 40 "
                             "trichology natural hairline design women"
                }
            }
            short = {"tool_input": {"query": "hairline types chart"}}
            for payload, expected in ((stuffed, 2), (short, 0)):
                result = subprocess.run(
                    ["/bin/sh", str(LAUNCHER),
                     "query_gate_hook.py", "--round-only"],
                    input=json.dumps(payload),
                    capture_output=True,
                    text=True,
                    env={**os.environ, **env},
                    check=False,
                )
                self.assertEqual(result.returncode, expected, result.stderr)


if __name__ == "__main__":
    unittest.main()
