"""`fichero annotations` group (#8405): list/create/delete are generated, update and export are hand-written."""

import json

import httpx
from typer.main import get_command
from typer.testing import CliRunner

from fichero_cli import __main__ as cli
from fichero_cli.__main__ import app

runner = CliRunner()


class _Client:
    calls: list = []

    def __enter__(self): return self
    def __exit__(self, *a): return False

    def request(self, method, path, **kw):
        type(self).calls.append((method, path, kw))
        if path.endswith("annotations.jsonld"):
            return {"type": "AnnotationPage", "items": []}
        return {"id": "a1"}


def test_the_group_has_every_verb():
    group = get_command(app).commands["annotations"]
    assert {"list", "create", "update", "delete", "export"} <= set(group.commands)


def test_update_sends_only_what_was_named(monkeypatch):
    _Client.calls = []
    monkeypatch.setattr(cli, "_client", lambda ctx: _Client())
    result = runner.invoke(app, ["annotations", "update", "a1", "--color", "#FFD60A"])
    assert result.exit_code == 0, result.output
    assert _Client.calls == [("PATCH", "/api/annotations/a1", {"json": {"color": "#FFD60A"}})]


def test_update_with_nothing_to_change_is_refused(monkeypatch):
    monkeypatch.setattr(cli, "_client", lambda ctx: _Client())
    assert runner.invoke(app, ["annotations", "update", "a1"]).exit_code != 0


def test_export_writes_the_jsonld_page(monkeypatch, tmp_path):
    _Client.calls = []
    monkeypatch.setattr(cli, "_client", lambda ctx: _Client())
    out = tmp_path / "marks.jsonld"
    result = runner.invoke(app, ["annotations", "export", "d1", "-o", str(out)])
    assert result.exit_code == 0, result.output
    assert json.loads(out.read_text())["type"] == "AnnotationPage"
    assert _Client.calls[0][:2] == ("GET", "/api/documents/d1/annotations.jsonld")
