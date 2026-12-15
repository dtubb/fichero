"""code-org.folders.root: the repo root holds only the allowlisted files and folders."""
from __future__ import annotations

import importlib.util
import subprocess
import sys
from pathlib import Path

_SCRIPT = Path(__file__).resolve().parents[4] / "scripts" / "check_repo_root.py"
sys.path.insert(0, str(_SCRIPT.parent))
_SPEC = importlib.util.spec_from_file_location("check_repo_root", _SCRIPT)
assert _SPEC and _SPEC.loader
root_guard = importlib.util.module_from_spec(_SPEC)
sys.modules[_SPEC.name] = root_guard
_SPEC.loader.exec_module(root_guard)  # type: ignore[attr-defined]


def test_an_allowlisted_entry_is_fine_and_a_new_one_is_misplaced():
    assert root_guard.misplaced(["README.md", "scripts", "notes.txt"]) == ["notes.txt"]


def test_a_baselined_entry_is_tolerated_and_a_new_one_is_not():
    assert root_guard.misplaced(["pipeline"]) == []
    assert root_guard.misplaced(["scratch.py"]) == ["scratch.py"]


def test_an_allowlist_name_missing_from_the_tree_is_not_a_violation():
    assert root_guard.misplaced([]) == []


def test_self_test_passes():
    r = subprocess.run([sys.executable, str(_SCRIPT), "--self-test"], capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr


def test_the_real_tree_is_clean():
    r = subprocess.run([sys.executable, str(_SCRIPT)], capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr


def test_an_empty_root_is_blind_not_clean(tmp_path):
    r = subprocess.run([sys.executable, str(_SCRIPT), "--root", str(tmp_path)], capture_output=True, text=True)
    assert r.returncode == 2
