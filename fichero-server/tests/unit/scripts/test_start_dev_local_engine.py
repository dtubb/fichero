"""scripts/start_dev_local_engine.sh finds its Python in a fixed order and its library roots (#7104,
`engine.dev-local-starts-its-engine` in docs/contributor_manual/specs/harness/engine-startup-lifecycle.md).

The Dev Local app runs the script itself, so it must find a Python without one typed by hand: FICHERO_PYTHON_BIN,
then the checkout's fichero-server/.venv, then ../fichero-gate/venv; none working says which variable to set.
Its library roots are the defaults (with ~/Fichero, the owner's ruling) plus FICHERO_LIBRARY_ALLOWED_ROOTS plus the
Allow file. Each test copies the script into a scratch checkout with fake Pythons and a scratch HOME, and asks
`--print-python` or `--print-roots`, which start nothing.
"""

from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[4]
SCRIPT = REPO_ROOT / "scripts" / "start_dev_local_engine.sh"

pytestmark = pytest.mark.skipif(shutil.which("zsh") is None, reason="the script is zsh")


def _python(path: Path, works: bool = True) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(f"#!/bin/sh\nexit {0 if works else 1}\n", encoding="utf-8")
    path.chmod(0o755)
    return path


def _checkout(tmp_path: Path) -> Path:
    root = tmp_path / "checkout"
    (root / "scripts").mkdir(parents=True)
    shutil.copy(SCRIPT, root / "scripts" / SCRIPT.name)
    return root


def _print_python(
    root: Path, tmp_path: Path, python_bin: str | None = None, flag: str = "--print-python", **extra: str
) -> subprocess.CompletedProcess:
    # A scratch HOME, so no ~/.zshenv of this machine's runs (the owner's exports FICHERO_LIBRARY_ALLOWED_ROOTS).
    env = {"PATH": os.environ["PATH"], "HOME": str(tmp_path / "home"), **extra}
    if python_bin is not None:
        env["FICHERO_PYTHON_BIN"] = python_bin
    return subprocess.run(
        ["zsh", str(root / "scripts" / SCRIPT.name), flag],
        env=env, capture_output=True, text=True, timeout=30,
    )


def test_python_is_found_in_order_env_then_checkout_venv_then_gate_venv(tmp_path):
    root = _checkout(tmp_path)
    explicit = _python(tmp_path / "explicit" / "python")
    venv = _python(root / "fichero-server" / ".venv" / "bin" / "python")
    gate = _python(tmp_path / "fichero-gate" / "venv" / "bin" / "python")

    assert _print_python(root, tmp_path, str(explicit)).stdout.strip() == str(explicit)
    assert _print_python(root, tmp_path).stdout.strip() == str(venv)
    venv.unlink()
    assert Path(_print_python(root, tmp_path).stdout.strip()).resolve() == gate.resolve()


def test_a_python_that_does_not_run_is_passed_over(tmp_path):
    root = _checkout(tmp_path)
    venv = _python(root / "fichero-server" / ".venv" / "bin" / "python")
    broken = _python(tmp_path / "broken" / "python", works=False)
    assert _print_python(root, tmp_path, str(broken)).stdout.strip() == str(venv)


def test_no_working_python_names_the_variable_to_set(tmp_path):
    root = _checkout(tmp_path)
    result = _print_python(root, tmp_path, str(tmp_path / "missing"))
    assert result.returncode == 1
    assert "Set FICHERO_PYTHON_BIN" in result.stderr
    log = tmp_path / "home" / "code" / "fichero-worktrees" / ".devlogs" / "dev_engine.log"
    assert "Set FICHERO_PYTHON_BIN" in log.read_text(encoding="utf-8")


def _roots(tmp_path: Path, **extra: str) -> list[str]:
    root = _checkout(tmp_path)
    python = _python(tmp_path / "explicit" / "python")
    result = _print_python(root, tmp_path, str(python), flag="--print-roots", **extra)
    assert result.returncode == 0, result.stderr
    return result.stdout.strip().split(":")


def test_the_default_roots_include_the_real_library_folders(tmp_path):
    home = tmp_path / "home"
    assert _roots(tmp_path) == [
        f"{home}/Fichero Dev Test", f"{home}/Fichero Test Corpus", f"{home}/Fichero Projects", f"{home}/Fichero",
    ]


def test_roots_from_the_environment_are_added_and_win_nothing_away(tmp_path):
    roots = _roots(tmp_path, FICHERO_LIBRARY_ALLOWED_ROOTS="/Volumes/Archive:/tmp/extra")
    assert roots[-2:] == ["/Volumes/Archive", "/tmp/extra"]
    assert f"{tmp_path / 'home'}/Fichero" in roots


def test_a_folder_allowed_in_the_app_is_a_root_for_every_start(tmp_path):
    roots_file = tmp_path / "home" / "Fichero Dev Test" / "allowed_library_roots"
    roots_file.parent.mkdir(parents=True)
    roots_file.write_text("/Volumes/Archive/Projects\n\n", encoding="utf-8")
    assert _roots(tmp_path)[-1] == "/Volumes/Archive/Projects"
