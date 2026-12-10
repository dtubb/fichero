"""#4617: a repair re-drop embeds only new or changed text; a row whose stored text and model match is skipped."""
from __future__ import annotations

from unittest.mock import MagicMock, patch

from fichero_server.db.embeddings import DatabaseEmbeddingMixin


class _Mixin(DatabaseEmbeddingMixin):
    def __init__(self, stored):
        self.save_vectors = MagicMock()
        self._stored = stored  # id -> (text, model_id)

    def _stored_text_and_model(self, table_name, ids):
        return {i: self._stored[i] for i in ids if i in self._stored}


def _entity(eid):
    e = MagicMock()
    e.id, e.canonical_name, e.aliases, e.description = eid, eid, [], ""
    e.entity_type = MagicMock(value="person")
    return e


def _run(stored, entities):
    mixin = _Mixin(stored)
    embedded = []
    def embed(texts, **_):
        embedded.extend(texts)
        return [[0.0] for _ in texts]
    with (
        patch.object(mixin, "entity_embedding_text", side_effect=lambda e: f"text {e.id}"),
        patch.object(mixin, "_embed_texts", side_effect=embed),
        patch.object(mixin, "_vector_model_metadata", return_value={"embedding_model_id": "m1"}),
    ):
        count = mixin.embed_entities(entities)
    return count, embedded, mixin


def test_unchanged_rows_are_not_re_embedded():
    count, embedded, mixin = _run({"a": ("text a", "m1")}, [_entity("a"), _entity("b")])
    assert embedded == ["text b"] and count == 1
    assert [r["id"] for r in mixin.save_vectors.call_args[0][1]] == ["b"]


def test_changed_text_or_model_is_embedded_again():
    _, embedded, _ = _run({"a": ("old text", "m1"), "b": ("text b", "other")}, [_entity("a"), _entity("b")])
    assert embedded == ["text a", "text b"]


def test_all_unchanged_writes_nothing():
    count, embedded, mixin = _run({"a": ("text a", "m1")}, [_entity("a")])
    assert count == 0 and embedded == []
    mixin.save_vectors.assert_not_called()


def test_re_embedding_changed_text_leaves_one_row_and_one_stored_version(tmp_path, monkeypatch):
    """The real vector table: an entity whose text changed is embedded again, and the table holds one row for it, one live
    version of the table, and the files of that version only (`importer.repair-redrop-no-reembed`)."""
    import pytest

    pytest.importorskip("lance")
    from datetime import timedelta

    import fichero_server.db as db_module
    from fichero_server.db import Database
    from fichero_server.db.embeddings import KG_ENTITY_EMBEDDINGS_TABLE

    monkeypatch.setattr(db_module, "_VECTOR_PRUNE_GRACE", timedelta(0))
    db = Database(tmp_path / "t.duckdb")
    try:
        for text in ("first text", "second text", "third text"):
            with (
                patch.object(db, "entity_embedding_text", return_value=text),
                patch.object(db, "_embed_texts", side_effect=lambda texts, **_: [[0.1, 0.2, 0.3] for _ in texts]),
                patch.object(db, "_vector_model_metadata", return_value={"embedding_model_id": "m1"}),
            ):
                assert db.embed_entities([_entity("a")]) == 1
        table = db.lance.open_table(KG_ENTITY_EMBEDDINGS_TABLE)
        assert [r["text"] for r in table.search().where("id = 'a'").limit(10).to_list()] == ["third text"]
        assert table.count_rows() == 1
        table_dir = tmp_path / "vectors" / f"{KG_ENTITY_EMBEDDINGS_TABLE}.lance"
        assert len(list((table_dir / "_versions").glob("*.manifest"))) == 1
    finally:
        db.close()
