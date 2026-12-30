"""The CLI unit tests read credentials from files (`_TOKEN_PATH`, the app container's copy, `cli-session.json`); one that did not
name them read the machine's own keys, and `_ensure_bootstrap_token_written` could rewrite them (#7410). Every test here starts
with all three in a temp dir; a test that needs a key writes its own and patches the path itself."""
from __future__ import annotations

import pytest


@pytest.fixture(autouse=True)
def isolated_cli_key_files(monkeypatch, tmp_path_factory):
    from fichero_cli import client as client_module

    d = tmp_path_factory.mktemp("cli-key-files")
    monkeypatch.setattr(client_module, "_TOKEN_PATH", d / ".api-key")
    monkeypatch.setattr(client_module, "_CONTAINER_TOKEN_PATH", d / "container" / ".api-key")
    monkeypatch.setattr(client_module, "_CLI_SESSION_PATH", d / "cli-session.json")
