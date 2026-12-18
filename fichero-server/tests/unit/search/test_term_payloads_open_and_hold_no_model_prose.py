"""`counts.open.every-count-opens-to-its-lines` (#7017): a guard over the view payloads of the terms routes. Each count
carries the query that returns what it counts, and no field holds text that is not a word of the lines, an id, or one of
the engine's own fixed labels."""
from __future__ import annotations

import pytest

from fichero_server.search import terms
from tests.unit.search._terms_planted import PAGES, plant

pytestmark = pytest.mark.source_model


def _strings(value, path=""):
    if isinstance(value, dict):
        for key, item in value.items():
            yield from _strings(item, f"{path}.{key}")
    elif isinstance(value, list):
        for i, item in enumerate(value):
            yield from _strings(item, f"{path}[{i}]")
    elif isinstance(value, str):
        yield path, value


def _walk_counts(value):
    """Every dict that has a `count`."""
    if isinstance(value, dict):
        if "count" in value:
            yield value
        for item in value.values():
            yield from _walk_counts(item)
    elif isinstance(value, list):
        for item in value:
            yield from _walk_counts(item)


def test_every_count_carries_a_query_that_returns_its_lines_and_no_field_is_prose(db, client, tmp_path):
    folder_id, ids = plant(db, tmp_path)
    vocabulary = client.get("/api/terms/vocabulary", params={"folder_id": folder_id}).json()
    concordance = client.get("/api/terms/concordance", params={"folder_id": folder_id, "term": "viuda"}).json()

    words = {token for _jdn, lines in PAGES.values() for line in lines for token in line.split()}
    words |= {terms.normalise(w) for w in words}
    segment_ids = {row["segment_id"] for row in concordance["rows"]}
    known = words | set(ids.values()) | segment_ids | {folder_id, "transcription", "viuda"} | set(terms.WAITS_FOR) | {
        "the writer field (sort by writer)"}

    for payload in (vocabulary, concordance):
        for path, text in _strings(payload):
            assert text in known, f"{path} holds {text!r}: not a word of the lines, an id or a fixed label"

    counted = [row for row in _walk_counts(vocabulary) if "term" in row]
    assert counted, "the vocabulary has rows"
    for row in counted:
        assert row["lines"] == {"term": row["term"]}, "a count opens to its lines by the term's concordance query"
        opened = client.get("/api/terms/concordance", params={"folder_id": folder_id, **row["lines"]}).json()
        assert opened["count"] == row["count"]
        for line in opened["rows"]:
            assert line["segment_id"] and line["document_id"], "and each line opens to its page"
    assert concordance["count"] == len(concordance["rows"]) and all(r["segment_id"] for r in concordance["rows"])


def test_no_field_is_named_for_importance_or_meaning(db, client, tmp_path):
    folder_id, _ids = plant(db, tmp_path)
    vocabulary = client.get("/api/terms/vocabulary", params={"folder_id": folder_id}).json()

    def keys(value):
        if isinstance(value, dict):
            for key, item in value.items():
                yield key
                yield from keys(item)
        elif isinstance(value, list):
            for item in value:
                yield from keys(item)

    banned = {"key", "keyterm", "important", "importance", "meaning", "summary", "category", "topic", "score"}
    assert not {k for k in keys(vocabulary) if any(b in k.lower().replace("_", "") for b in banned)}
