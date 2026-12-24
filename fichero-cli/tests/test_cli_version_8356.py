"""`fichero --version` prints the installed version and exits 0 without an engine (#8356): the install-tools
self-check runs it to prove the wrapper reaches the CLI."""

from __future__ import annotations

import os
import pathlib
import re
import subprocess
import sys

from typer.testing import CliRunner

from fichero_cli import __main__ as cli_main
from fichero_cli import __version__

runner = CliRunner()


def test_version_prints_the_package_version_and_needs_no_engine():
    result = runner.invoke(cli_main.app, ["--version"])
    assert result.exit_code == 0, result.output
    assert result.output.strip() == __version__


def test_the_version_is_the_one_in_pyproject():
    text = (pathlib.Path(__file__).parents[1] / "pyproject.toml").read_text()
    assert re.search(r'^version = "(.+)"', text, re.M).group(1) == __version__


def test_a_checkout_run_through_pythonpath_prints_the_version_with_no_engine(tmp_path):
    """The Dev Local wrapper's way in: `python -m fichero_cli` over the checkout's src folders, no package metadata."""
    root = pathlib.Path(__file__).parents[2]
    env = {
        "PATH": os.environ.get("PATH", ""),
        "PYTHONPATH": ":".join(str(root / name / "src") for name in ("fichero-cli", "fichero-mcp", "fichero-server")),
        "HOME": str(tmp_path),
    }
    done = subprocess.run([sys.executable, "-m", "fichero_cli", "--version"], env=env, cwd=tmp_path,
                          capture_output=True, text=True, timeout=300)
    assert done.returncode == 0, done.stderr
    assert done.stdout.strip() == __version__
