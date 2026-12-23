"""Picking a disagreement candidate is reachable from the CLI (#8492,
`source.disagree.pick-a-candidate-with-its-origin-and-the-word-as-written`): `segments correct-line` carries the
readers that proposed the text as `proposed_by`, so the pick can be made and tested without the app."""

from __future__ import annotations

import pytest
from typer.testing import CliRunner

from fichero_cli import __main__ as cli_main

runner = CliRunner()


class _RecordingClient:
    calls: list[tuple[str, str, dict | None]] = []

    def __init__(self, **kwargs):
        self.base_url = kwargs.get("base_url") or "http://127.0.0.1:8765"

    def __enter__(self):
        return self

    def __exit__(self, *_exc):
        return None

    def request(self, method, path, params=None, json=None, **_kw):
        type(self).calls.append((method, path, json))
        return {"id": "r1"}


@pytest.fixture
def recording_client(monkeypatch):
    _RecordingClient.calls = []
    monkeypatch.setattr(cli_main, "FicheroClient", _RecordingClient)
    return _RecordingClient


def test_correct_line_sends_the_readers_that_proposed_the_text(recording_client):
    result = runner.invoke(cli_main.app, [
        "segments", "correct-line", "seg-1", "--text", "Marsilio FISCINI",
        "--proposed-by", "Gemini 3.1 Pro#run-1", "--proposed-by", "Gemini 3.1 Pro#run-2"])

    assert result.exit_code == 0, result.output
    method, path, body = recording_client.calls[0]
    assert (method, path) == ("POST", "/api/segments/seg-1/correct")
    assert body["text"] == "Marsilio FISCINI"
    assert body["proposed_by"] == ["Gemini 3.1 Pro#run-1", "Gemini 3.1 Pro#run-2"]


def test_a_typed_correction_sends_no_proposers(recording_client):
    result = runner.invoke(cli_main.app, ["segments", "correct-line", "seg-1", "--text", "Marsilio Ficino"])

    assert result.exit_code == 0, result.output
    assert recording_client.calls[0][2].get("proposed_by") is None
