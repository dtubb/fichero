"""An MCP tool that needs a library takes the session's library when none is named, and an enum
parameter's doc lists its values (#8442; `openapi.cli.library-option-everywhere` and
`openapi.cli.enum-values-in-help` in `docs/contributor_manual/specs/harness/surfaces-from-openapi.md`)."""

from __future__ import annotations

import inspect
import typing

import pytest

from fichero_mcp import openapi_runtime
from fichero_mcp import openapi_tools_generated as generated


class _Client:
    def __init__(self, library_path, captured):
        self.library_path = library_path
        self._captured = captured

    def __enter__(self):
        return self

    def __exit__(self, *_exc):
        return None

    def request(self, method, path, params=None, json=None, files=None):
        self._captured.update(method=method, path=path, params=params, json=json)
        return {"ok": True}


@pytest.fixture
def session(monkeypatch):
    """Route the generated tools through a client whose session library the test names."""
    captured: dict = {}

    def use(library_path):
        monkeypatch.setitem(openapi_runtime._CLIENTS, "read", lambda: _Client(library_path, captured))
        monkeypatch.setitem(openapi_runtime._CLIENTS, "write", lambda: _Client(library_path, captured))
        return captured

    return use


def _description(fn, name: str) -> str:
    hint = typing.get_type_hints(fn, include_extras=True)[name]
    return next(m for m in hint.__metadata__ if hasattr(m, "description")).description


def test_library_path_of_a_generated_tool_is_optional():
    """The tool no longer refuses a call that names no library (`Missing argument 'library_path'`)."""
    parameter = inspect.signature(generated.fichero_storage_create_snapshot).parameters["library_path"]
    assert parameter.default is None


def test_generated_tool_without_library_path_sends_the_session_library(session):
    captured = session("/libs/Session.fichero")
    generated.fichero_storage_create_snapshot(initiator="ai")
    assert (captured["method"], captured["path"]) == ("POST", "/api/storage/snapshots")
    assert captured["params"]["library_path"] == "/libs/Session.fichero"


def test_generated_tool_with_an_explicit_library_path_wins(session):
    captured = session("/libs/Session.fichero")
    generated.fichero_storage_create_snapshot(library_path="/libs/Other.fichero")
    assert captured["params"]["library_path"] == "/libs/Other.fichero"


def test_generated_tool_with_no_library_at_all_is_refused_in_words(session):
    session(None)
    with pytest.raises(openapi_runtime.EngineError) as refused:
        generated.fichero_storage_create_snapshot()
    assert "library_path" in str(refused.value)
    assert "fichero_use_library" in str(refused.value)


def test_enum_parameter_doc_lists_its_values():
    """`initiator` is an enum (`SnapshotInitiatorType`): its doc names user, ai and system."""
    assert "One of: user, ai, system." in _description(generated.fichero_storage_create_snapshot, "initiator")
