"""Every CLI test reads its credentials from a temp dir, never the machine's own key files (#7410)."""

from __future__ import annotations

from pathlib import Path

from fichero_cli import client as client_module


def test_every_credential_path_is_under_the_test_temp_dir(tmp_path_factory):
    temp_root = tmp_path_factory.getbasetemp()
    for name in ("_TOKEN_PATH", "_CLI_SESSION_PATH", "_CONTAINER_SUPPORT", "_CONTAINER_TOKEN_PATH"):
        path = Path(getattr(client_module, name))
        assert path.is_relative_to(temp_root), f"{name} is {path}, outside the test temp dir {temp_root}"
