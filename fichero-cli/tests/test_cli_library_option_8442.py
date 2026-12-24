"""The global `--library` reaches every command that needs a library, names included; `docs update`
takes a language; `docs list` answers a whole library; a generated enum flag lists its values (#8442;
`openapi.cli.library-option-everywhere`, `openapi.cli.docs-list-answers`, `openapi.cli.docs-update-language`
and `openapi.cli.enum-values-in-help` in `docs/contributor_manual/specs/harness/surfaces-from-openapi.md`)."""

from __future__ import annotations

import pytest
from typer.testing import CliRunner

from fichero_cli import __main__ as cli_main

runner = CliRunner()
PROJECT_PATH = "/libs/Istmina.fichero"


class _Recorder:
    calls: list[tuple[str, str, dict | None, object]] = []
    snapshots: list[str] = []
    list_kwargs: list[dict] = []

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
        return {"ok": True}

    def create_library_snapshot(self, path, reason=""):
        type(self).snapshots.append(path)
        raise _StopAfterSnapshot()

    def list_documents(self, **kwargs):
        type(self).list_kwargs.append(kwargs)
        return []


class _StopAfterSnapshot(Exception):
    """The recorder has what it needs; the command's own rendering of a snapshot is not under test."""


@pytest.fixture
def recorder(monkeypatch):
    _Recorder.calls = []
    _Recorder.snapshots = []
    _Recorder.list_kwargs = []
    monkeypatch.setattr(cli_main, "FicheroClient", _Recorder)
    return _Recorder


def _invoke(*args: str):
    return runner.invoke(cli_main.app, list(args), catch_exceptions=True)


def test_generated_command_takes_the_global_library__no_library_path_given(recorder):
    """`--library <path> storage create-snapshot` sends that package, not `Missing option '--library-path'`."""
    result = _invoke("--library", PROJECT_PATH, "storage", "create-snapshot", "--initiator", "ai")
    assert result.exit_code == 0, result.output
    method, path, params, _ = recorder.calls[-1]
    assert (method, path) == ("POST", "/api/storage/snapshots")
    assert params["library_path"] == PROJECT_PATH


def test_generated_command_takes_the_global_library__a_name_is_resolved(recorder):
    """The global `--library` names a project: the command sends the package it resolves to, never the name (`Library not found: <name>`)."""
    result = _invoke("--library", "Istmina", "storage", "create-snapshot")
    assert result.exit_code == 0, result.output
    assert recorder.calls[-1][2]["library_path"] == PROJECT_PATH


def test_generated_command_an_explicit_library_path_wins(recorder):
    result = _invoke("--library", PROJECT_PATH, "storage", "create-snapshot", "--library-path", "/libs/Other.fichero")
    assert result.exit_code == 0, result.output
    assert recorder.calls[-1][2]["library_path"] == "/libs/Other.fichero"


def test_generated_command_with_no_library_at_all_says_what_to_pass(recorder):
    """No `--library`, no `--library-path`: refused in words before any request, naming both options."""
    result = _invoke("storage", "create-snapshot")
    assert result.exit_code != 0
    assert "pass --library" in result.output
    assert recorder.calls == []


def test_library_snapshot_uses_the_resolved_global_library(recorder):
    """`--library <name> library snapshot` snapshots the package the name resolves to."""
    result = _invoke("--library", "Istmina", "library", "snapshot")
    assert recorder.snapshots == [PROJECT_PATH], result.output


def test_library_snapshot_resolves_a_name_given_as_the_argument(recorder):
    result = _invoke("library", "snapshot", "Istmina")
    assert recorder.snapshots == [PROJECT_PATH], result.output


def test_generated_enum_flag_lists_its_values_in_help():
    """`storage create-snapshot --initiator` names what it takes: user, ai or system (not only 'Query parameter')."""
    result = runner.invoke(cli_main.app, ["storage", "create-snapshot", "--help"], env={"COLUMNS": "400"})
    assert result.exit_code == 0, result.output
    text = " ".join(result.output.split())
    assert "One of: user, ai, system." in text


def test_docs_update_takes_a_language_and_sends_it_as_the_action_the_app_uses(recorder):
    """`docs update <id> --language Spanish` invokes `document.set_language` (undoable), the engine's own setter."""
    result = _invoke("docs", "update", "doc-1", "--language", "Spanish")
    assert result.exit_code == 0, result.output
    method, path, _params, body = recorder.calls[-1]
    assert (method, path) == ("POST", "/api/actions/invoke")
    assert body == {"name": "document.set_language", "params": {"doc_id": "doc-1", "language": "Spanish"}}


def test_docs_list_asks_for_the_whole_library_as_a_lean_answer(recorder):
    """`docs list --limit 5000` passes its limit and asks for the lean answer: no page text for a listing."""
    result = _invoke("docs", "list", "--limit", "5000")
    assert result.exit_code == 0, result.output
    assert recorder.list_kwargs[-1]["limit"] == 5000
    assert recorder.list_kwargs[-1]["summary"] is True


def test_docs_list_full_asks_for_the_page_text(recorder):
    result = _invoke("docs", "list", "--full")
    assert result.exit_code == 0, result.output
    assert recorder.list_kwargs[-1]["summary"] is False


def test_docs_list_with_no_documents_says_so(recorder):
    """An empty listing is said in words, never silence (exit 0 and nothing written)."""
    result = _invoke("docs", "list")
    assert result.exit_code == 0
    assert "No documents." in result.output
