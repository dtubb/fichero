"""#6444 item 4: scripts/check_no_fixed_sleeps_in_tests.py flags a fixed sleep a batch ADDS to a test file; a deadline wait passes."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

SLEEP = "time." + "sleep"  # built in parts: the guard reads this file too
SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "check_no_fixed_sleeps_in_tests.py"


def _git(cwd, *a):
    subprocess.run(["git", "-C", str(cwd), "-c", "user.name=t", "-c", "user.email=t@t", *a], check=True, capture_output=True)


def _repo(tmp_path: Path, added: str) -> subprocess.CompletedProcess:
    _git(tmp_path, "init", "-q", "-b", "integration")
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests" / "test_a.py").write_text(f"import time\n\ndef test_old():\n    {SLEEP}(1)\n")
    _git(tmp_path, "add", "-A")
    _git(tmp_path, "commit", "-qm", "base")
    _git(tmp_path, "update-ref", "refs/remotes/origin/integration", "HEAD")
    (tmp_path / "tests" / "test_a.py").write_text(f"import time\n\ndef test_old():\n    {SLEEP}(1)\n\ndef test_new():\n" + added)
    _git(tmp_path, "add", "-A")
    _git(tmp_path, "commit", "-qm", "batch")
    return subprocess.run([sys.executable, str(SCRIPT)], cwd=tmp_path, capture_output=True, text=True,
                          env={"PATH": "/usr/bin:/bin", "FICHERO_SLEEP_GUARD_ROOT": str(tmp_path)})


def test_an_added_fixed_sleep_in_a_test_is_red(tmp_path):
    r = _repo(tmp_path, f"    {SLEEP}(0.5)\n")
    assert r.returncode == 1 and "tests/test_a.py" in r.stdout and "deadline" in r.stdout, r.stdout + r.stderr


def test_an_old_sleep_and_a_deadline_wait_are_green(tmp_path):
    r = _repo(tmp_path, f"    deadline = time.monotonic() + 5\n    while time.monotonic() < deadline:\n        {SLEEP}(0.05)  # poll: ok\n")
    assert r.returncode == 0, r.stdout + r.stderr
