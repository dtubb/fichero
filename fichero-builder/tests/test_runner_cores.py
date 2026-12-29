"""local.speed.runner-cores (owner 2026-12-03: the iMac and the M4 Air, 10 cores each, sat at about 10% while work waited): every
engine pytest rung runs under pytest-xdist where it is installed, `--dist loadfile`, with the runner's cores minus
`[check].pytest_runner_spare` workers on a runner and at most `[check].pytest_workers` here; the count is read on the machine
that runs the tests, so one argv fits every runner."""
from __future__ import annotations

import importlib.util
import subprocess
from pathlib import Path
import sys
import types

import pytest

from fichero_builder import check_tool, measure


def _words(monkeypatch, value: str, cores: int, have: bool = True, autoload_off: bool = True) -> list[str]:
    real = importlib.util.find_spec
    monkeypatch.setattr(importlib.util, "find_spec", lambda n, *a: (object() if have else None) if n == "xdist" else real(n, *a))
    fake = types.SimpleNamespace(environ={check_tool.WORKERS_ENV: value, **({"PYTEST_DISABLE_PLUGIN_AUTOLOAD": "1"} if autoload_off else {})}, cpu_count=lambda: cores)
    ns = {"os": fake, "a": ["-q", "t.py"]}
    exec(check_tool.XDIST_CODE, ns)  # noqa: S102 - the very text pytest_argv's code runs
    assert check_tool.WORKERS_ENV not in fake.environ, "read and removed: a test's own subprocess never sees it"
    return ns["a"][:-2]


@pytest.mark.parametrize("value,cores,have,words", [
    ("runner-2", 10, True, ["-p", "xdist.plugin", "-n", "8", "--dist", "loadfile"]),
    ("2", 16, True, ["-p", "xdist.plugin", "-n", "2", "--dist", "loadfile"]),
    ("2", 1, True, []),
    ("0", 10, True, []),
    ("", 10, True, []),
    ("runner-2", 3, True, []),
    ("runner-2", 10, False, []),
])
def test_the_worker_count_is_cores_minus_spare_on_a_runner_and_capped_here(monkeypatch, value, cores, have, words):
    assert _words(monkeypatch, value, cores, have) == words


def test_with_plugin_autoload_on_xdist_is_not_named_twice(monkeypatch):
    assert _words(monkeypatch, "runner-2", 10, autoload_off=False) == ["-n", "8", "--dist", "loadfile"]


def test_every_pytest_rung_argv_carries_the_rule_and_the_env_carries_the_count(tmp_path, monkeypatch):
    argv = check_tool.pytest_argv(tmp_path, ["tests/test_a.py"], check_tool.Config())
    assert check_tool.XDIST_CODE in argv[-1]
    assert check_tool._env(tmp_path, check_tool.Config(pytest_workers=2))[check_tool.WORKERS_ENV] == "2"
    assert check_tool._env(tmp_path, check_tool.Config())[check_tool.WORKERS_ENV] == "0", "off by default"


@pytest.mark.parametrize("spare,want", [(2, "runner-2"), (-1, "0")])
def test_a_remote_run_asks_for_the_runners_cores_minus_spare(tmp_path, monkeypatch, spare, want):
    seen = {}
    monkeypatch.setattr(check_tool, "_ship", lambda root, cfg, remote="": str(tmp_path))
    monkeypatch.setattr(check_tool, "_gate_python", lambda cfg, gate: sys.executable)
    monkeypatch.setattr(check_tool, "_remote_heavy", lambda py, lock, script, **k: script)
    monkeypatch.setattr(check_tool, "_remote_back", lambda remote: None)
    monkeypatch.setattr(check_tool, "run_command", lambda name, argv, *a, **k: seen.setdefault("script", argv[-1]) and {"exit_code": 0, "stderr_tail": ""})
    check_tool._remote_run("t", [sys.executable, "-c", "import os; print(os.environ.get('FICHERO_CHECK_PYTEST_WORKERS'))"], tmp_path, 60,
                           check_tool.Config(remote="m4:/gate", pytest_workers=2, pytest_runner_spare=spare), None, None)
    out = subprocess.run(["sh", "-c", seen["script"]], capture_output=True, text=True, env={"HOME": str(tmp_path), "PATH": "/usr/bin:/bin"})
    assert out.stdout.strip() == want, out.stderr


def test_the_keys_load_and_runner_sync_installs_xdist(tmp_path):
    (tmp_path / "harness.toml").write_text("[check]\npytest_workers = 2\npytest_runner_spare = 2\n")
    c = check_tool.load(tmp_path)
    assert (c.pytest_workers, c.pytest_runner_spare) == (2, 2)
    assert (check_tool.Config().pytest_workers, check_tool.Config().pytest_runner_spare) == (0, -1)
    assert "pytest-xdist" in measure.TEST_PLUGINS, "`builder machines sync` puts it in each runner's venv"


def _small(tmp_path, files, package=""):
    code = check_tool.pytest_argv(tmp_path, files, check_tool.Config(), package=package)[-1]
    return next(ln for ln in code.splitlines() if ln.startswith("a = ")).rpartition("SMALL = ")[2]


def test_a_selection_below_the_file_floor_runs_without_xdist_a_larger_or_whole_one_keeps_it(tmp_path):
    n = check_tool.XDIST_MIN_FILES
    assert _small(tmp_path, [f"tests/t{i}.py" for i in range(n - 1)]) == "True"
    assert _small(tmp_path, [f"tests/t{i}.py" for i in range(n)]) == "False"
    assert _small(tmp_path, [], package="fichero-builder") == "False"


def test_the_small_flag_turns_xdist_off_even_where_cores_allow_it(monkeypatch):
    real = importlib.util.find_spec
    monkeypatch.setattr(importlib.util, "find_spec", lambda n, *a: object() if n == "xdist" else real(n, *a))
    for small, words in ((True, []), (False, ["-n", "8", "--dist", "loadfile"])):
        fake = types.SimpleNamespace(environ={check_tool.WORKERS_ENV: "runner-2"}, cpu_count=lambda: 10)
        ns = {"os": fake, "a": ["-q", "t.py"], "SMALL": small}
        exec(check_tool.XDIST_CODE, ns)  # noqa: S102
        assert ns["a"][:-2] == words


def test_the_lock_and_the_dev_extra_carry_pytest_xdist():
    """#7212: the runners' gate venvs are synced from the candidate's uv.lock (bb-7766), so the dev extra must pin
    pytest-xdist and the lock must resolve it; a lock without it leaves the runner's pytest one process."""
    import tomllib

    root = Path(__file__).resolve().parents[2]
    dev = tomllib.loads((root / "fichero-server" / "pyproject.toml").read_text())["project"]["optional-dependencies"]["dev"]
    assert any(d.replace(" ", "").startswith("pytest-xdist==") for d in dev), dev
    lock = tomllib.loads((root / "fichero-server" / "uv.lock").read_text())
    locked = [p["name"] for p in lock["package"] if p["name"] == "pytest-xdist"]
    assert locked == ["pytest-xdist"]
