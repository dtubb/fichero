"""#9188: a session pytest names its test file (a .py path or a ::test id); whole suites belong to the check slots and the train.
The rule is the project's own harness.toml [policy], read by the real hook."""
from __future__ import annotations

from pathlib import Path

import pytest

from fichero_builder import policy_hook as ph

ROOT = Path(__file__).resolve().parents[2]


def _refused(cmd, tmp_path):
    return ph.check({"tool_name": "Bash", "tool_input": {"command": cmd}}, ph.load(ROOT), worktree=tmp_path / "wt", scratch=tmp_path / "s")


@pytest.mark.parametrize("cmd", [
    "pytest", "pytest -q", "python -m pytest", "python3 -m pytest -x tests/", "venv/bin/pytest fichero-builder/tests",
    "cd x && python -m pytest -q -k autofix", "FOO=1 pytest -q", "pytest -n 1 -q fichero-server/tests/unit",
    "python -X faulthandler -m pytest tests/unit/", "ls; pytest",
])
def test_a_pytest_that_names_no_test_file_is_refused_with_a_reason(cmd, tmp_path):
    reason = _refused(cmd, tmp_path)
    assert reason and "names its test file" in reason


@pytest.mark.parametrize("cmd", [
    "pytest fichero-builder/tests/test_autofix.py", "python -m pytest -q tests/test_a.py tests/test_b.py",
    "pytest tests/test_a.py::test_one -x", "pytest 'tests/x.py::T::test_a or b'", "cd x && venv/bin/python -m pytest -q t/test_c.py -k name",
    "grep -n pytest harness.toml", "git grep pytest -- scripts", "rg pytest fichero-builder", "pip install pytest",
    "echo x && pip install pytest-asyncio", "git log --oneline -3 -- pytest.ini",
])
def test_a_named_file_or_a_mention_of_pytest_is_not_refused(cmd, tmp_path):
    assert _refused(cmd, tmp_path) is None
