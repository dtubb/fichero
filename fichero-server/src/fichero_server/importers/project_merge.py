"""Merge a cluster run's output into a Fichero library (`importer.merge-portable-library-output`, #1651).

A portable workflow project writes `out/library.duckdb` (the Fichero schema) and/or an IIIF + W3C folder. A DuckDB
output becomes a canonical manifest (its rows keep their ids as external ids) and goes through `manifest_import`, the
one importer that saves through the engine's routes and skips what a library already holds by those ids, so a second
run adds nothing. Each row is stamped with the project and the model that made it. An IIIF folder is read by
`iiif_import`, the one IIIF reader.
"""
from __future__ import annotations

import json
import shutil
import tempfile
from pathlib import Path
from typing import Any

from fichero_server.db import Database
from fichero_server.importers.manifest_import import CANONICAL_VERSION
from fichero_server.models import Document
from fichero_server.models.knowledge import KnowledgeClaim, KnowledgeEntity

_DUCKDB_NAME = "library.duckdb"
_FOLDER_TYPES = ("folder", "group")


def duckdb_path(path: Path) -> Path | None:
    """The cluster's DuckDB file for `path`: the file itself, or `out/library.duckdb` / `library.duckdb` in a folder."""
    if path.is_file():
        return path if path.suffix == ".duckdb" else None
    for candidate in (path / "out" / _DUCKDB_NAME, path / _DUCKDB_NAME):
        if candidate.is_file():
            return candidate
    return None


def iiif_folder(path: Path) -> Path:
    return path / "out" / "iiif" if (path / "out" / "iiif").is_dir() else path


def detect_kind(path: Path) -> str:
    """`duckdb` or `iiif`; anything else is refused."""
    if duckdb_path(path) is not None:
        return "duckdb"
    folder = iiif_folder(path)
    if folder.is_dir() and any(folder.rglob("*.json")):
        return "iiif"
    raise ValueError(f"{path} is neither a cluster DuckDB output nor an IIIF folder")


def _depth(doc: Document, by_id: dict[str, Document]) -> int:
    depth, seen = 0, {doc.id}
    while doc.parent_id in by_id and doc.parent_id not in seen:
        doc = by_id[doc.parent_id]
        seen.add(doc.id)
        depth += 1
    return depth


def duckdb_to_nodes(source: Path, *, source_project: str, source_model: str) -> list[dict[str, Any]]:
    """The manifest nodes of a cluster DuckDB, parents first, each row stamped with its project and model.

    An entity hangs on the first of its source documents that is in the file, a claim on its source document; a row
    with no such document hangs on the first node, so nothing is dropped.
    """
    if not source_project or not source_model:
        raise ValueError("a merge stamps its rows: source_project and source_model are both required")
    stamp = {"source_project": source_project, "source_model": source_model}
    with tempfile.TemporaryDirectory() as scratch:
        copy = Path(scratch) / _DUCKDB_NAME  # opening a database reconciles its schema; the cluster's file stays as it is
        shutil.copy2(source, copy)
        src = Database(copy)
        try:
            docs = src.query(Document)
            entities = src.query(KnowledgeEntity)
            claims = src.query(KnowledgeClaim)
        finally:
            src.close()
    if not docs:
        raise ValueError(f"{source} holds no documents")
    by_id = {d.id: d for d in docs}
    docs.sort(key=lambda d: (_depth(d, by_id), d.sequence or 0, d.id))
    nodes: dict[str, dict[str, Any]] = {}
    for d in docs:
        node_type = "folder" if d.doc_type.value in _FOLDER_TYPES else "page"
        nodes[d.id] = {
            "canonical_version": CANONICAL_VERSION,
            "external_id": d.id,
            "node_type": node_type,
            "name": d.name,
            "parent_external_id": d.parent_id if d.parent_id in by_id else None,
            "text": d.page_content,
            "sequence": d.sequence,
            "page_label": d.page_label,
            "metadata": {**(d.metadata or {}), **stamp},
            "entities": [],
            "claims": [],
        }
    first = nodes[docs[0].id]
    for e in entities:
        home = next((nodes[i] for i in e.source_document_ids if i in nodes), first)
        home["entities"].append({
            "external_id": e.id, "canonical_name": e.canonical_name, "entity_type": e.entity_type.value,
            "aliases": e.aliases, "description": e.description, "language": e.language,
            "metadata": {**(e.metadata or {}), **stamp},
        })
    for c in claims:
        home = nodes.get(c.source_document_id or "", first)
        home["claims"].append({
            "external_id": c.id, "text": c.text, "source_excerpt": c.source_excerpt, "source_ref": c.source_ref,
            "entity_refs": list(c.entity_ids), "confidence": c.confidence, "language": c.language,
            "claim_type": c.claim_type.value if c.claim_type else None,
            "subject_canonical": c.subject_canonical, "predicate_verb": c.predicate_verb,
            "object_phrase": c.object_phrase, "metadata": {**(c.metadata or {}), **stamp},
        })
    return list(nodes.values())


def write_manifest(nodes: list[dict[str, Any]], dest: Path) -> Path:
    dest.write_text("".join(json.dumps(n, default=str) + "\n" for n in nodes), encoding="utf-8")
    return dest


def project_identity(path: Path, project: str | None, model: str | None) -> tuple[str, str]:
    """The project name and model a merge stamps: as given, else the project folder's name and its `model.json`."""
    root = path if path.is_dir() else path.parent
    if root.name == "out":
        root = root.parent
    if not model:
        model_file = root / "model.json"
        if not model_file.is_file():
            raise ValueError(f"no model named: pass --model, or keep model.json in {root}")
        model = str(json.loads(model_file.read_text(encoding="utf-8")).get("model") or "")
        if not model:
            raise ValueError(f"{model_file} names no model: pass --model")
    return project or root.name, model


def import_project_via_http(*, source: Path, library_path: Path, client: Any, project: str | None = None,
                            model: str | None = None) -> Any:
    """Merge a cluster output into a library over the engine's routes; the summary is the importer's own."""
    from fichero_server.importers.manifest_import import CliManifestClient, import_manifest

    source = source.expanduser()
    kind = detect_kind(source)
    library = str(library_path.expanduser())
    if kind == "iiif":
        from fichero_server.importers.iiif_import import import_iiif_via_http

        return import_iiif_via_http(iiif_path=iiif_folder(source), library_path=library_path, client=client)
    name, model = project_identity(source, project, model)
    nodes = duckdb_to_nodes(duckdb_path(source), source_project=name, source_model=model)
    client.request("POST", "/api/library", json={"path": library})
    with tempfile.TemporaryDirectory() as scratch:
        manifest = write_manifest(nodes, Path(scratch) / "merge.jsonl")
        return import_manifest(CliManifestClient(client), manifest, library, link_in_place=True, warm_previews=False)
