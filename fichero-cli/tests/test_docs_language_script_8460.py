"""`docs set-language-script` (#8460): one document, a list of ids, a folder, or a file-name prefix,
sent as the one PATCH the API offers, with the language and script the user gave."""

from __future__ import annotations

import pytest
from typer.testing import CliRunner

from fichero_cli import __main__ as cli_main

runner = CliRunner()


class _Recorder:
    calls: list[tuple[str, str, dict | None, object]] = []

    def __init__(self, **kwargs):
        self.library_path = kwargs.get("library_path")

    def __enter__(self):
        return self

    def __exit__(self, *_exc):
        return None

    def request(self, method, path, params=None, json=None, **_kw):
        if path == "/api/registry/resolve":
            return {"path": "/libs/Istmina.fichero"}
        type(self).calls.append((method, path, params, json))
        return {"updated": 0, "document_ids": []}


@pytest.fixture
def recorder(monkeypatch):
    _Recorder.calls = []
    monkeypatch.setattr(cli_main, "FicheroClient", _Recorder)
    return _Recorder


def _invoke(*args: str):
    return runner.invoke(cli_main.app, list(args), catch_exceptions=True)


def test_ids_language_and_script_go_in_one_patch(recorder):
    result = _invoke("docs", "set-language-script", "--language", "it", "--script", "Latn", "--ids", "doc-1,doc-2")
    assert result.exit_code == 0, result.output
    method, path, _params, body = recorder.calls[-1]
    assert (method, path) == ("PATCH", "/api/documents/language-script")
    assert body == {"document_ids": ["doc-1", "doc-2"], "language": "it", "script": "Latn"}


def test_a_name_prefix_is_sent_as_the_filter(recorder):
    result = _invoke("docs", "set-language-script", "--script", "Latn", "--name-prefix", "Istmina 1880")
    assert result.exit_code == 0, result.output
    _method, _path, _params, body = recorder.calls[-1]
    assert body == {"name_prefix": "Istmina 1880", "script": "Latn"}


def test_a_folder_is_sent_as_the_scope(recorder):
    result = _invoke("docs", "set-language-script", "--language", "es", "--folder", "fld-9")
    assert result.exit_code == 0, result.output
    _method, _path, _params, body = recorder.calls[-1]
    assert body == {"folder_id": "fld-9", "language": "es"}


def test_nothing_to_set_is_refused_before_any_request(recorder):
    result = _invoke("docs", "set-language-script", "--ids", "doc-1")
    assert result.exit_code != 0
    assert recorder.calls == []
