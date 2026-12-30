"""`builder lane-preflight` (lane.preflight.branch-venv-contract): report only, never repair."""
from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

from fichero_builder import __main__ as cli
from fichero_builder import lane_preflight

REPO = Path(__file__).resolve().parents[2]
SCRIPT = "scripts/check_openapi_version_current.py"


def _tree(tmp_path: Path, contract_version: str = "2026.12.1", branch: str = "lane-x") -> Path:
    """A git worktree holding the real checker and a pyproject plus the three contracts it reads."""
    wt = tmp_path / "wt"
    (wt / "scripts").mkdir(parents=True)
    shutil.copy(REPO / SCRIPT, wt / SCRIPT)
    (wt / "fichero-server").mkdir()
    (wt / "fichero-server/pyproject.toml").write_text('[project]\nversion = "2026.12.1"\n')
    spec = importlib_spec(wt)
    for rel in spec.CONTRACTS:
        (wt / rel).parent.mkdir(parents=True, exist_ok=True)
        (wt / rel).write_text(json.dumps({"info": {"version": contract_version}}))
    for cmd in (["init", "-q", "-b", branch], ["config", "user.email", "a@b"], ["config", "user.name", "t"],
                ["add", "-A"], ["commit", "-q", "-m", "x"]):
        subprocess.run(["git", "-C", str(wt), *cmd], check=True)
    return wt


def importlib_spec(wt: Path):
    import importlib.util

    s = importlib.util.spec_from_file_location("_cov", wt / SCRIPT)
    m = importlib.util.module_from_spec(s)
    s.loader.exec_module(m)
    return m


def test_the_worktree_and_branch_are_reported(tmp_path, capsys):
    wt = _tree(tmp_path)
    assert cli.main(["lane-preflight", "--worktree", str(wt)]) == 0
    out = capsys.readouterr().out
    assert f"worktree: {wt}" in out
    assert "branch: lane-x" in out
    assert "contract: ok" in out


def test_a_stale_contract_version_is_reported(tmp_path, capsys):
    wt = _tree(tmp_path, contract_version="2026.9.8")
    before = (wt / "fichero-server/pyproject.toml").read_text()
    assert lane_preflight.main(wt) == 1
    out = capsys.readouterr().out
    assert "contract: STALE" in out and "2026.9.8" in out
    assert (wt / "fichero-server/pyproject.toml").read_text() == before, "report only: nothing is repaired"


def test_unreadable_input_is_a_failure_not_a_pass(tmp_path, capsys):
    wt = _tree(tmp_path)
    (wt / "fichero-server/pyproject.toml").unlink()
    assert lane_preflight.main(wt) == 2
    assert "contract: BLIND" in capsys.readouterr().out
    assert lane_preflight.main(tmp_path / "nowhere") == 2, "a worktree that is not there is a failure"
