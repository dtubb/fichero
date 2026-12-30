"""#7410 item 5: a CLI unit test that names no key file never reads or rewrites the machine's own (`.api-key`, the app container's
copy, `cli-session.json`): the autouse `isolated_cli_key_files` fixture in this folder's conftest points them at a temp dir."""
from __future__ import annotations

from pathlib import Path

from fichero_cli import client as client_module


def test_the_key_files_a_cli_unit_test_gets_are_temp_and_empty():
    paths = [client_module._TOKEN_PATH, client_module._CONTAINER_TOKEN_PATH, client_module._CLI_SESSION_PATH]
    for p in paths:
        assert not p.exists(), p
        assert Path.home() not in p.parents, f"{p} is under the real home"
    assert client_module._key_file_keys() == []
