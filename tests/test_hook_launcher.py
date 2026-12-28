"""Hook launcher interpreter selection, incl. Windows without python3.

Fake interpreters on a controlled PATH print how they were called, so
selection order and exit-code preservation are checked without a real
Windows machine. A live Claude Code session on Windows is still owed;
these tests cover the launcher logic only.
"""

import stat
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LAUNCHER = ROOT / "hooks" / "run_hook.sh"


def _fake_interpreter(directory: Path, name: str, exit_code: int = 0) -> None:
    path = directory / name
    path.write_text(
        "#!/bin/sh\n"
        f'echo "called:{name}:$*"\n'
        f"exit {exit_code}\n",
        encoding="utf-8",
    )
    path.chmod(path.stat().st_mode | stat.S_IXUSR)


class HookLauncherTest(unittest.TestCase):
    def _run(self, interpreters: dict[str, int]) -> subprocess.CompletedProcess[str]:
        with tempfile.TemporaryDirectory() as tmp:
            bin_dir = Path(tmp) / "bin"
            hook_dir = Path(tmp) / "hooks"
            bin_dir.mkdir()
            hook_dir.mkdir()
            (hook_dir / "query_gate_hook.py").write_text("# fake hook\n")
            for name, code in interpreters.items():
                _fake_interpreter(bin_dir, name, code)
            env = {
                "PATH": str(bin_dir),
                "SEARCH_UNSEARCHABLE_HOOK_DIR": str(hook_dir),
            }
            return subprocess.run(
                ["/bin/sh", str(LAUNCHER), "query_gate_hook.py", "--round-only"],
                capture_output=True,
                text=True,
                env=env,
                check=False,
            )

    def test_prefers_python3(self) -> None:
        result = self._run({"python3": 0, "python": 0, "py": 0})
        self.assertEqual(result.returncode, 0)
        self.assertIn("called:python3:", result.stdout)
        self.assertIn("--round-only", result.stdout)

    def test_windows_without_python3_uses_python(self) -> None:
        result = self._run({"python": 0, "py": 0})
        self.assertEqual(result.returncode, 0)
        self.assertIn("called:python:", result.stdout)

    def test_windows_py_launcher_only(self) -> None:
        result = self._run({"py": 0})
        self.assertEqual(result.returncode, 0)
        self.assertIn("called:py:-3 ", result.stdout)

    def test_gate_deny_exit_code_preserved_no_fallback_rerun(self) -> None:
        result = self._run({"python3": 2, "python": 0})
        self.assertEqual(result.returncode, 2)
        self.assertEqual(result.stdout.count("called:"), 1)

    def test_no_interpreter_fails_loud(self) -> None:
        result = self._run({})
        self.assertEqual(result.returncode, 1)
        self.assertIn("no Python interpreter", result.stderr)
        self.assertIn("provisional", result.stderr)


if __name__ == "__main__":
    unittest.main()
