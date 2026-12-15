"""`connection.cli-transport-fails-closed` (#7681): the CLI dials the Unix socket or HTTPS, never plain HTTP.

A server address the CLI could reach only over `http://` is refused before any request is made: nothing that is
sent (the key, a session token, the library path) crosses the network unencrypted to a host nobody verified.
"""

from __future__ import annotations

import pytest
from typer.testing import CliRunner

from fichero_cli import FicheroClient, FicheroError
from fichero_cli import __main__ as cli_main


@pytest.fixture(autouse=True)
def _no_socket(monkeypatch):
    monkeypatch.setenv("FICHERO_UDS", "0")
    monkeypatch.delenv("FICHERO_API_URL", raising=False)


@pytest.mark.parametrize("address", ["http://mac-m4.local:8765", "http://studio.tail1234.ts.net", "http://127.0.0.1:8765"])
def test_a_plain_http_address_is_refused_before_any_request(address):
    with pytest.raises(FicheroError) as caught:
        FicheroClient(base_url=address, token="t")
    message = str(caught.value)
    assert address in message and "https://" in message


def test_the_command_exits_non_zero_and_names_the_address():
    result = CliRunner().invoke(cli_main.app, ["--base-url", "http://mac-m4.local:8765", "--token", "t", "health"])
    assert result.exit_code != 0
    assert "http://mac-m4.local:8765" in result.output and "plain HTTP" in result.output


def test_the_unix_socket_is_still_dialled(monkeypatch, tmp_path):
    monkeypatch.setenv("FICHERO_UDS", str(tmp_path / "fichero.sock"))
    with FicheroClient(base_url="http://127.0.0.1:8765", token="t") as client:
        assert client._uds_path == str(tmp_path / "fichero.sock")
