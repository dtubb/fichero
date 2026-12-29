"""#9188 item 1: a worker session runs only the test files it names; whole suites and test directories belong to the
check slots and the train (owner 12-29: light writer sessions, so more writers fit on one Mac)."""
from __future__ import annotations

from pathlib import Path

import pytest

from fichero_builder import policy_hook as ph

ROOT = Path(__file__).resolve().parents[2]


def _bash(cmd):
    return {"tool_name": "Bash", "tool_input": {"command": cmd}}


@pytest.mark.parametrize("cmd", ["uv run pytest fichero-server/tests/unit", "pytest -k recipes", "cd x && .venv/bin/pytest tests",
                                 "uv run --no-project pytest -q", "python -m pytest fichero-builder/tests"])
def test_a_whole_suite_or_directory_run_is_refused(tmp_path, cmd):
    why = ph.check(_bash(cmd), ph.load(ROOT), worktree=tmp_path, scratch=tmp_path)
    assert why and "#9188" in why, cmd


@pytest.mark.parametrize("cmd", ["python -m pytest -x -q fichero-builder/tests/test_a.py::test_b",
                                 "PYTHONPATH=src python -m pytest tests/unit/x/test_y.py", "pytest tests/test_x.py && echo ok",
                                 "grep -n pytest pyproject.toml", "rg pytest src | head", "pip show pytest"])
def test_named_files_and_mentions_are_allowed(tmp_path, cmd):
    assert ph.check(_bash(cmd), ph.load(ROOT), worktree=tmp_path, scratch=tmp_path) is None, cmd
