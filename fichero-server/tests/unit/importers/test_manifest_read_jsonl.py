"""Pins `manifest_import.read_manifest`: a canonical JSONL manifest is read into one dict per non-blank line, and a
line that is not JSON stops the read with a ValueError that names the file and the line.

Every file is written under `tmp_path`.
"""

from __future__ import annotations

import json
import re

import pytest

from fichero_server.importers.manifest_import import read_manifest


def test_each_line_becomes_one_node_in_order(tmp_path):
    """Normal input: two JSON objects, one per line, come back as two dicts in file order."""
    path = tmp_path / "manifest.jsonl"
    path.write_text(
        json.dumps({"external_id": "doc-1", "name": "Letter"})
        + "\n"
        + json.dumps({"external_id": "doc-2", "name": "Diary"})
        + "\n",
        encoding="utf-8",
    )

    assert read_manifest(path) == [
        {"external_id": "doc-1", "name": "Letter"},
        {"external_id": "doc-2", "name": "Diary"},
    ]


def test_blank_lines_are_skipped(tmp_path):
    """Edge: empty and whitespace-only lines produce no node; an empty file reads as an empty list."""
    path = tmp_path / "manifest.jsonl"
    path.write_text('\n   \n{"external_id": "doc-1"}\n\n', encoding="utf-8")

    assert read_manifest(path) == [{"external_id": "doc-1"}]

    empty = tmp_path / "empty.jsonl"
    empty.write_text("", encoding="utf-8")

    assert read_manifest(empty) == []


def test_a_line_that_is_not_json_names_the_file_and_line(tmp_path):
    """Error: a malformed line raises ValueError with the path and the 1-based line number, chained to the
    JSONDecodeError."""
    path = tmp_path / "manifest.jsonl"
    path.write_text('{"external_id": "doc-1"}\n{not json}\n', encoding="utf-8")

    with pytest.raises(ValueError, match=re.escape(f"Invalid JSONL at {path}:2:")):
        read_manifest(path)
