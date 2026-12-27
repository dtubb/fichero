"""lane_ready_check.sh --pinned and the presubmit give the same verdict: one function (check_tool.pinned_ready) judges both, so a guard the
tree's copy passes but the pinned copy fails is NOT READY in the lane, not only at `builder done` (#8484)."""
import os
import subprocess
import sys
from pathlib import Path

import pytest

from fichero_builder import journal, queue

SCRIPT = next(p for p in Path(__file__).resolve().parents if (p / "scripts" / "lane_ready_check.sh").exists()) / "fichero-builder" / "fichero_builder" / "scripts" / "lane_ready_check.sh"
# the pinned ready script: runs every guard under scripts/ and names each red one, as the real ready check's guard rung does
FAKE_READY = '#!/bin/bash\nrc=0\nfor g in scripts/check_*.py; do python3 "$g" >/dev/null 2>&1 || { echo "FAIL: $g"; rc=1; }; done\n[ "$rc" = 0 ] && echo READY\nexit $rc\n'
GUARD_OK = "import sys\n"
GUARD_RED = "import sys\nsys.exit(1)\n"
RULES = '[check]\nready = ["scripts/lane_ready_check.sh", "--no-guards", "HEAD"]\ncheck_paths = ["scripts/"]\n'


def _git(cwd, *a):
    return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *a], cwd=cwd, check=True, capture_output=True, text=True).stdout.strip()


def _repo(d: Path, guard: str):
    files = {"scripts/lane_ready_check.sh": FAKE_READY, "scripts/check_x.py": guard, "harness.toml": RULES}
    for name, text in files.items():
        (d / name).parent.mkdir(parents=True, exist_ok=True)
        (d / name).write_text(text)
    _git(d, "init", "-q", "-b", "main")
    _git(d, "add", "."), _git(d, "commit", "-qm", "base")


def _ready(tree: Path, pinned: Path):
    r = subprocess.run(["bash", str(SCRIPT), "--pinned", str(pinned), "HEAD"], cwd=tree, capture_output=True, text=True,
                       env={**os.environ, "FICHERO_PYTHON_BIN": sys.executable})
    return r.returncode, r.stdout + r.stderr


def test_a_guard_the_tree_passes_and_the_pinned_copy_fails_is_not_ready_with_that_guard_named(tmp_path):
    pinned, tree = tmp_path / "pinned", tmp_path / "tree"
    _repo(pinned, GUARD_RED)
    _repo(tree, GUARD_OK)
    code, out = _ready(tree, pinned)
    assert code == 1 and "NOT READY" in out, out
    assert "FAIL: scripts/check_x.py" in out, out


def test_a_guard_the_pinned_copy_passes_is_ready(tmp_path):
    pinned, tree = tmp_path / "pinned", tmp_path / "tree"
    _repo(pinned, GUARD_OK)
    _repo(tree, GUARD_RED)  # the tree's own red copy is not what judges
    code, out = _ready(tree, pinned)
    assert code == 0 and "READY" in out, out


@pytest.fixture
def lane(tmp_path, monkeypatch):
    monkeypatch.setattr(journal, "STATE", tmp_path / "s")
    pinned, wt = tmp_path / "pinned", tmp_path / "wt"
    _repo(pinned, GUARD_RED)
    _repo(wt, GUARD_OK)
    monkeypatch.setattr(queue, "PRESUBMIT_ROOT", [str(pinned)])
    queue.add("ext", str(wt), "1.1", str(tmp_path / "b"), [7], kind="external")
    return pinned, wt


def test_the_presubmit_and_lane_ready_check_give_the_same_verdict_on_the_same_fixture(lane):
    pinned, wt = lane
    code, out = _ready(wt, pinned)
    ok, said = queue.presubmit("ext", _git(wt, "rev-parse", "HEAD"))
    assert (code == 0) == ok, (out, said)
    assert not ok and "FAIL: scripts/check_x.py" in said, said


STALE = 'KNOWN = {"a", "b"}\nimport sys\nsys.exit(1 if "b" in KNOWN else 0)\n'
RULES_AUTO = RULES + 'auto = ["allowlist-entries-only-removed"]\nbase_ref = "origin/integration"\n'


def test_a_batch_that_only_removes_an_allowlist_entry_is_ready_in_the_lane_and_in_the_presubmit(tmp_path, monkeypatch):
    """The pinned guard is red on its stale entry; head's copy with the entry removed judges (stricter_files), in both callers."""
    monkeypatch.setattr(journal, "STATE", tmp_path / "s")
    pinned, wt = tmp_path / "pinned", tmp_path / "wt"
    _repo(pinned, STALE)
    (pinned / "harness.toml").write_text(RULES_AUTO), _git(pinned, "commit", "-qam", "rules")
    _repo(wt, STALE)
    (wt / "harness.toml").write_text(RULES_AUTO), _git(wt, "commit", "-qam", "rules")
    _git(wt, "update-ref", "refs/remotes/origin/integration", "HEAD")
    (wt / "scripts/check_x.py").write_text(STALE.replace('{"a", "b"}', '{"a"}')), _git(wt, "commit", "-qam", "drop the entry")
    monkeypatch.setattr(queue, "PRESUBMIT_ROOT", [str(pinned)])
    queue.add("ext", str(wt), "1.1", str(tmp_path / "b"), [7], kind="external")
    code, out = _ready(wt, pinned)
    ok, said = queue.presubmit("ext", _git(wt, "rev-parse", "HEAD"))
    assert code == 0 and ok, (out, said)
