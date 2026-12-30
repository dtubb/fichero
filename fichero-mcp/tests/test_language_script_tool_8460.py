"""The MCP tool for a document's language and script (#8460), to the spec line `docs.set-language-script`:
the agent can set them per document, or in bulk by ids, a folder, or a file-name prefix.

The tool is generated from `PATCH /api/documents/language-script`, so its parameters must be the route's
parameters: the selector a folder and a name prefix as well as the ids.
"""

from __future__ import annotations

import inspect

from fichero_mcp import openapi_runtime
from fichero_mcp import openapi_tools_generated as generated


def _capture(monkeypatch):
    sent: list[tuple[str, str, dict]] = []

    def fake_call(method, path, **kwargs):
        sent.append((method, path, kwargs))
        return {"updated": 0, "document_ids": []}

    monkeypatch.setattr(openapi_runtime, "call", fake_call, raising=True)
    return sent


def test_the_tool_takes_the_folder_and_name_prefix_selector(monkeypatch):
    params = inspect.signature(generated.fichero_documents_set_language_script).parameters
    assert {"document_ids", "folder_id", "name_prefix", "language", "script"} <= set(params)


def test_the_tool_sets_the_language_of_documents_in_a_folder_by_name_prefix(monkeypatch):
    sent = _capture(monkeypatch)
    generated.fichero_documents_set_language_script(folder_id="folder-1", name_prefix="letter", language="Italian")
    [(method, path, kwargs)] = sent
    assert (method, path) == ("PATCH", "/api/documents/language-script")
    body = kwargs["json"]
    assert body["folder_id"] == "folder-1"
    assert body["name_prefix"] == "letter"
    assert body["language"] == "Italian"


def test_the_tool_sets_the_script_of_listed_documents(monkeypatch):
    sent = _capture(monkeypatch)
    generated.fichero_documents_set_language_script(document_ids=["doc-a", "doc-b"], script="Latn")
    [(_method, _path, kwargs)] = sent
    assert kwargs["json"]["document_ids"] == ["doc-a", "doc-b"]
    assert kwargs["json"]["script"] == "Latn"


def test_the_create_tool_takes_the_language_and_script(monkeypatch):
    params = inspect.signature(generated.fichero_documents_create).parameters
    assert {"language", "script"} <= set(params)
