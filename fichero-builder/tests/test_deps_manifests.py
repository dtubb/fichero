"""local.deps.weekly: a dependency bump changes every Python manifest together (dep-7177 shape: ultralytics 8.4.175 -> 8.4.220)."""
from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

from fichero_builder import deps

REPO = Path(__file__).resolve().parents[2]
PYPROJECT = '''[tool.briefcase.app.fichero_server]
requires = [
    "ultralytics==8.4.175",
    "httpx>=0.27",
]
[tool.briefcase.app.fichero_server.macOS]
requires = [
    "ultralytics==8.4.175",
]
[project]
name = "x"
dependencies = [
    "ultralytics==8.4.175",
    "ultralytics-thop>=2.2.2",
    "httpx>=0.27",
]
'''
REQS = "ultralytics==8.4.175\nhttpx>=0.27\nultralytics-thop>=2.2.2\n"


def _tree(tmp_path: Path, pyproject: str = PYPROJECT, reqs: str = REQS) -> Path:
    (tmp_path / "fichero-server").mkdir()
    (tmp_path / "fichero-server" / "pyproject.toml").write_text(pyproject)
    (tmp_path / "fichero-server" / "requirements.txt").write_text(reqs)
    (tmp_path / "scripts").mkdir()
    shutil.copy(REPO / "scripts" / "check_requirements_matches_pyproject.py", tmp_path / "scripts")
    return tmp_path


def _guard(tree: Path) -> int:
    return subprocess.run([sys.executable, str(tree / "scripts" / "check_requirements_matches_pyproject.py")], capture_output=True).returncode


def test_bump_rewrites_every_manifest_and_the_guard_passes(tmp_path):
    tree = _tree(tmp_path)
    changed = deps.sync_manifests(tree, [("ultralytics", "8.4.175", "8.4.220")])
    assert changed == ["fichero-server/pyproject.toml", "fichero-server/requirements.txt"]
    py = (tree / "fichero-server" / "pyproject.toml").read_text()
    assert py.count('"ultralytics==8.4.220"') == 3 and "8.4.175" not in py
    assert "ultralytics-thop>=2.2.2" in py
    assert (tree / "fichero-server" / "requirements.txt").read_text() == "ultralytics==8.4.220\nhttpx>=0.27\nultralytics-thop>=2.2.2\n"
    assert deps.sync_manifests(tree, [("ultralytics", "8.4.175", "8.4.220")]) == []
    assert _guard(tree) == 0


def test_a_half_edited_tree_is_finished(tmp_path):
    tree = _tree(tmp_path, PYPROJECT.replace("==8.4.175", "==8.4.220", 1))
    assert _guard(tree) != 0
    deps.sync_manifests(tree, [("Ultralytics", "8.4.175", "8.4.220")])
    assert _guard(tree) == 0


def test_the_brief_tells_the_worker_to_sync():
    pr = {"number": 7177, "title": "Bump ultralytics from 8.4.175 to 8.4.220", "body": "Bumps ultralytics from 8.4.175 to 8.4.220."}
    assert "builder deps-sync --tree . ultralytics:8.4.175:8.4.220" in deps.brief(pr, [], "red", "integration")
