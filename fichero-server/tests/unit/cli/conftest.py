"""Every CLI test reads its credential files from a temp dir of its own (#7410).

The CLI reads the bootstrap key, the CLI session and the app container's key from the user's Library; a test that does
not redirect them asserts the machine, not the code. A test that needs a file there writes it at the patched path
(`client_module._TOKEN_PATH`) or patches the path again itself. The fichero-cli tree's conftest does the same.
"""

from __future__ import annotations

import pytest


@pytest.fixture(autouse=True)
def _cli_credentials_in_tmp(monkeypatch, tmp_path_factory):
    from fichero_cli import client as client_module

    folder = tmp_path_factory.mktemp("cli-credentials")
    monkeypatch.setattr(client_module, "_TOKEN_PATH", folder / ".api-key")
    monkeypatch.setattr(client_module, "_CLI_SESSION_PATH", folder / "cli-session.json")
    monkeypatch.setattr(client_module, "_CONTAINER_SUPPORT", folder / "container")
    monkeypatch.setattr(client_module, "_CONTAINER_TOKEN_PATH", folder / "container" / ".api-key")
