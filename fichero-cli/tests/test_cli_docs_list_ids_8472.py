"""`fichero docs list` prints each document's id on its row, so the output can feed `docs get` and `--documents` (#8472).

WHY: the rows read `filename [type] - description`, so a scripted run had no id to pass on; the id was only in --json.
"""

from __future__ import annotations

import json

from typer.testing import CliRunner

from fichero_cli import __main__ as cli

DOCS = [
    {"id": "doc-7f3a", "filename": "letter.pdf", "doc_type": "file", "description": "1852 letter"},
    {"id": "doc-91bc", "filename": "ledger.csv", "doc_type": "file", "description": ""},
]


class _Client:
    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def list_documents(self, **kw):
        return DOCS


def _run(monkeypatch, *global_args):
    monkeypatch.setattr(cli, "_client", lambda ctx: _Client())
    return CliRunner().invoke(cli.app, [*global_args, "docs", "list"])


def test_every_row_prints_its_document_id(monkeypatch):
    result = _run(monkeypatch)
    assert result.exit_code == 0, result.output
    lines = result.output.strip().splitlines()
    assert len(lines) == 2
    assert lines[0].startswith("doc-7f3a  ") and "letter.pdf [file]" in lines[0]
    assert lines[1].startswith("doc-91bc  ") and "ledger.csv [file]" in lines[1]


def test_the_json_output_carries_the_id(monkeypatch):
    result = _run(monkeypatch, "--json")  # --json is a root option, before the subcommand
    assert result.exit_code == 0, result.output
    assert [d["id"] for d in json.loads(result.output)] == ["doc-7f3a", "doc-91bc"]
