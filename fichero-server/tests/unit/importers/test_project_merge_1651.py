"""#1651: a cluster run's output merges into the project it came from (`importer.merge-portable-library-output`).

A DuckDB output (`out/library.duckdb`, the Fichero schema) merges through the engine's routes: documents,
entities and claims by their ids, a second run adds nothing, and each row says which project and model made it.
"""
from __future__ import annotations

import json

import pytest

from fichero_server.db import Database
from fichero_server.importers import project_merge
from fichero_server.importers.manifest_import import import_manifest
from fichero_server.models import Document
from fichero_server.models.knowledge import KnowledgeClaim, KnowledgeEntity
from tests.unit.importers.test_manifest_import import _TestClientAdapter


def _cluster_output(tmp_path):
    out = tmp_path / "proj" / "out"
    out.mkdir(parents=True)
    src = Database(out / "library.duckdb")
    try:
        src.save(Document(id="d1", name="p1", page_content="Juan vendió una casa"))
        src.save(KnowledgeEntity(id="e1", canonical_name="Juan", source_document_ids=["d1"]))
        src.save(KnowledgeClaim(id="c1", text="Juan vendió una casa", source_document_id="d1", entity_ids=["e1"]))
    finally:
        src.close()
    return out / "library.duckdb"


def _merge(client, source, tmp_path, project="proj", model="qwen2-vl"):
    nodes = project_merge.duckdb_to_nodes(source, source_project=project, source_model=model)
    manifest = project_merge.write_manifest(nodes, tmp_path / "merge.jsonl")
    return import_manifest(_TestClientAdapter(client), manifest, str(tmp_path / "lib.fichero"))


def test_a_duckdb_output_merges_and_a_second_run_adds_nothing(client, tmp_path):
    source = _cluster_output(tmp_path)
    first = _merge(client, source, tmp_path)
    assert (first.documents_created, first.entities_created, first.claims_created) == (1, 1, 1)
    second = _merge(client, source, tmp_path)
    assert (second.documents_created, second.entities_created, second.claims_created) == (0, 0, 0)
    assert second.claims_skipped == 1
    docs = client.get("/api/documents?limit=500").json()["items"]
    assert [d["name"] for d in docs] == ["p1"]
    claims = client.get("/api/claims?limit=500").json()["items"]
    assert len(claims) == 1
    assert claims[0]["source_document_id"] == docs[0]["id"], "the reading stays on its page"
    assert claims[0]["entity_ids"], "and keeps its entity"


def test_each_row_says_which_project_and_model_made_it(client, tmp_path):
    _merge(client, _cluster_output(tmp_path), tmp_path)
    doc = client.get("/api/documents?limit=500").json()["items"][0]
    entity = client.get("/api/entities?limit=500").json()["items"][0]
    claim = client.get("/api/claims?limit=500").json()["items"][0]
    for row in (doc, entity, claim):
        assert row["metadata"]["source_project"] == "proj"
        assert row["metadata"]["source_model"] == "qwen2-vl"


def test_a_missing_source_model_is_refused(tmp_path):
    with pytest.raises(ValueError, match="source_model"):
        project_merge.duckdb_to_nodes(_cluster_output(tmp_path), source_project="proj", source_model="")


def test_it_tells_a_duckdb_output_from_an_iiif_folder(tmp_path):
    source = _cluster_output(tmp_path)
    assert project_merge.detect_kind(source) == "duckdb"
    assert project_merge.detect_kind(source.parent.parent) == "duckdb", "a project folder holds out/library.duckdb"
    iiif = tmp_path / "iiif"
    iiif.mkdir()
    (iiif / "m1.json").write_text(json.dumps({"type": "Manifest"}), encoding="utf-8")
    assert project_merge.detect_kind(iiif) == "iiif"
    with pytest.raises(ValueError, match="neither"):
        project_merge.detect_kind(tmp_path / "nothing")
