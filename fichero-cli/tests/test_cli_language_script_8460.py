"""A document's language and script from the CLI (#8460), to the spec line `docs.set-language-script`:
settable per document and in bulk (by ids, a folder, or a file-name prefix) from the API, CLI and MCP.

WHY: the CLI had no way to set a document's language or script in bulk; `--metadata` replaces the whole
metadata object and does not reach them. The bulk command is the generated `docs set-language-script`, which
sends `PATCH /api/documents/language-script`. `docs update <id> --script` sets one document's script the same way.
"""

from __future__ import annotations

import pytest
from typer.testing import CliRunner

from fichero_cli import __main__ as cli_main

runner = CliRunner()
PROJECT_PATH = "/libs/Istmina.fichero"
PATCH_PATH = "/api/documents/language-script"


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
            return {"path": PROJECT_PATH}
        type(self).calls.append((method, path, params, json))
        return {"updated": 0, "document_ids": []}

    def get_document(self, doc_id, **_kw):
        return {"id": doc_id}

    def update_document(self, doc_id, **_kw):
        return {"id": doc_id}


@pytest.fixture
def recorder(monkeypatch):
    _Recorder.calls = []
    monkeypatch.setattr(cli_main, "FicheroClient", _Recorder)
    return _Recorder


def _invoke(*args: str):
    return runner.invoke(cli_main.app, list(args), catch_exceptions=True)


def _patches(recorder):
    return [call for call in recorder.calls if call[0] == "PATCH" and call[1] == PATCH_PATH]


def test_bulk_set_by_ids_sends_the_language_and_script_of_each_listed_document(recorder):
    result = _invoke("--library", PROJECT_PATH, "docs", "set-language-script",
                     "--document-ids", "doc-a,doc-b", "--language", "Italian", "--script", "Latn")
    assert result.exit_code == 0, result.output
    [(method, path, _params, body)] = _patches(recorder)
    assert body == {"document_ids": ["doc-a", "doc-b"], "language": "Italian", "script": "Latn"}


def test_bulk_set_by_file_name_prefix_inside_a_folder_needs_no_ids(recorder):
    """`--folder-id F --name-prefix letter` selects the documents in F whose file name starts with `letter`:
    no --document-ids is required for that."""
    result = _invoke("--library", PROJECT_PATH, "docs", "set-language-script",
                     "--folder-id", "folder-1", "--name-prefix", "letter", "--language", "Italian")
    assert result.exit_code == 0, result.output
    [(_m, _p, _params, body)] = _patches(recorder)
    assert body["folder_id"] == "folder-1"
    assert body["name_prefix"] == "letter"
    assert body["language"] == "Italian"
    assert "document_ids" not in body or body["document_ids"] == []


def test_docs_update_script_sets_one_documents_script_through_the_same_route(recorder):
    result = _invoke("--library", PROJECT_PATH, "docs", "update", "doc-a", "--script", "Latn")
    assert result.exit_code == 0, result.output
    [(_m, _p, _params, body)] = _patches(recorder)
    assert body == {"document_ids": ["doc-a"], "script": "Latn"}


def test_docs_update_still_sets_the_language_through_the_undoable_action(recorder):
    """`--language` on `docs update` keeps its path: the undoable action, not the PATCH (#8442)."""
    result = _invoke("--library", PROJECT_PATH, "docs", "update", "doc-a", "--language", "Italian")
    assert result.exit_code == 0, result.output
    assert _patches(recorder) == []
    assert any(call[1] == "/api/actions/invoke" for call in recorder.calls)


def test_docs_create_takes_the_language_and_script_of_the_new_document(recorder):
    result = _invoke("--library", PROJECT_PATH, "docs", "create", "--name", "letter.pdf",
                     "--language", "Italian", "--script", "Latn")
    assert result.exit_code == 0, result.output
    [(method, path, _params, body)] = [c for c in recorder.calls if c[1] == "/api/documents"]
    assert method == "POST"
    assert body["language"] == "Italian"
    assert body["script"] == "Latn"
