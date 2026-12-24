"""`fichero --version` prints the installed version and exits 0 without an engine (#8356): the install-tools
self-check runs it to prove the wrapper reaches the CLI."""

from __future__ import annotations

from importlib.metadata import version

from typer.testing import CliRunner

from fichero_cli import __main__ as cli_main

runner = CliRunner()


def test_version_prints_the_package_version_and_needs_no_engine():
    result = runner.invoke(cli_main.app, ["--version"])
    assert result.exit_code == 0, result.output
    assert result.output.strip() == version("fichero-cli")
