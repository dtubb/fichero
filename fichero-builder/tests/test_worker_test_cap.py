"""#6887 item 2: a worker's own test runs are capped from [jail].test_workers (default 1, #8262 xdist-small), and its session runs at nice 10 under
taskpolicy -b, so the pytest it starts inherits both."""
from __future__ import annotations

from pathlib import Path

import pytest

from fichero_builder import jail as J
from fichero_builder import policy_hook as ph
from fichero_builder import start_tool as S


def _jail_toml(tmp_path, extra=""):
    (tmp_path / "harness.toml").write_text(f'[jail]\nuser = "w"\nworkroot = "{tmp_path}"\n{extra}')
    return J.load(tmp_path)


def test_test_workers_defaults_to_one_and_is_read_from_the_jail(tmp_path):
    assert _jail_toml(tmp_path).test_workers == 1
    assert _jail_toml(tmp_path, "test_workers = 3\n").test_workers == 3
    with pytest.raises(ValueError):
        _jail_toml(tmp_path, "test_workers = 0\n")


def test_the_worker_session_carries_the_cap_nice_and_taskpolicy():
    argv = S.capped(J.Jail(user="w", test_workers=2), ["sh", "-c", "x"])
    assert argv[:5] == ["nice", "-n", "10", "/usr/sbin/taskpolicy", "-b"]
    assert "PYTEST_XDIST_AUTO_NUM_WORKERS=2" in argv
    assert argv[-3:] == ["sh", "-c", "x"]


def test_harness_start_wraps_the_session_in_the_cap():
    text = (Path(S.__file__).parent / "scripts" / "harness_start.py").read_text()
    assert "S.capped(jail, argv)" in text


def _bash(cmd):
    return {"tool_name": "Bash", "tool_input": {"command": cmd}}


@pytest.mark.parametrize("cmd", ["python -m pytest -n 4 tests", "uv run pytest tests -n8", "pytest --numprocesses=3 x",
                                 "pytest --numprocesses 16", "PYTEST_XDIST_AUTO_NUM_WORKERS=8 pytest -n auto"])
def test_a_workers_pytest_cannot_start_more_than_the_cap(tmp_path, cmd):
    why = ph.check(_bash(cmd), {}, worktree=tmp_path, scratch=tmp_path, test_workers=2)
    assert why and "test_workers" in why, cmd


@pytest.mark.parametrize("cmd", ["pytest -n 2 tests", "pytest -n auto tests", "pytest tests | head -n 40", "pytest -n1 x"])
def test_within_the_cap_is_allowed(tmp_path, cmd):
    assert ph.check(_bash(cmd), {}, worktree=tmp_path, scratch=tmp_path, test_workers=2) is None, cmd
