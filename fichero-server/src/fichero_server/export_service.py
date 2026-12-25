"""Document export services."""

from __future__ import annotations

import csv
import io
import os
import re
import shutil
import tempfile
import zipfile
import json
import logging

from dataclasses import dataclass, field
from datetime import datetime
from fichero_server.core.timeutil import utc_now
from pathlib import Path
from typing import Any, Callable, Iterable, Literal

from fichero_server.db import Database
from fichero_server.models import (
    Artifact,
    DocType,
    Document,
    FileType,
    KnowledgeClaim,
    KnowledgeEntity,
    Segment,
)
from fichero_server.db.storage import resolve_edited_source
from fichero_server.knowledge._common import stated_confidence
from fichero_server.core.naturalsort import natural_key

logger = logging.getLogger(__name__)


def escape(text: str, entities: dict[str, str] | None = None) -> str:
    """`xml.sax.saxutils.escape`, imported when an export first writes XML: `xml.sax` is six modules of every app import (#7105)."""
    from xml.sax.saxutils import escape as sax_escape

    return sax_escape(text, entities or {})


IMAGE_SUFFIXES = {
    ".jpg",
    ".jpeg",
    ".png",
    ".gif",
    ".webp",
    ".tif",
    ".tiff",
    ".bmp",
    ".heic",
}


@dataclass
class ExportedFile:
    """A file written by an export operation."""

    path: str
    kind: str
    document_id: str | None = None


@dataclass
class MarkdownFolderExportResult:
    """Result metadata for a Markdown folder export."""

    output_path: str
    files: list[ExportedFile] = field(default_factory=list)
    assets: list[ExportedFile] = field(default_factory=list)
    document_count: int = 0


@dataclass
class WordExportResult:
    """Result metadata for a Word export."""

    output_path: str
    document_count: int
    bytes_written: int


@dataclass
class ExcelExportResult:
    """Result metadata for an Excel export."""

    output_path: str
    document_count: int
    entity_count: int
    claim_count: int
    bytes_written: int


@dataclass
class JsonlExportResult:
    """Result metadata for a JSON Lines export."""

    output_path: str
    document_count: int
    entity_count: int
    claim_count: int
    bytes_written: int


@dataclass
class ParquetExportResult:
    """Result metadata for a canonical Parquet bundle."""

    output_path: str
    files: list[str]
    manifest_path: str
    document_count: int
    entity_count: int
    claim_count: int
    bytes_written: int


@dataclass
class EleventySiteExportResult:
    """Result metadata for an 11ty/Netlify static-site export."""

    output_path: str
    document_count: int
    collection_count: int
    files: list[ExportedFile] = field(default_factory=list)
    assets: list[ExportedFile] = field(default_factory=list)


ExportGranularity = Literal["page", "expediente-folder", "box-collection"]


# ── The record, read once for every writer (#5603, `source.extract.exported`) ──────────────────────
#
# The record stream, TEI and the W3C annotation page read a mention, a claim's anchor and a document's
# date, attributes and readings through these helpers, so the three exports cannot disagree about where
# a name stands or who found it. Each reads the record where it lives today; none keeps a copy.


_ANCHOR_COLUMNS = {"segment_id": None, "reading_id": None, "segment_char_start": None, "segment_char_end": None}


def anchor_columns(anchor: Any) -> dict[str, Any]:
    """Where a record rests on its line, flat: the segment, the reading its span was measured on, and the
    span within that reading. All None when the anchor names no segment (a span on the page text only)."""
    on_segment = anchor is not None and getattr(anchor, "segment_id", None)
    return {
        "segment_id": anchor.segment_id if on_segment else None,
        "reading_id": anchor.representation_id if on_segment else None,
        "segment_char_start": anchor.char_start if on_segment else None,
        "segment_char_end": anchor.char_end if on_segment else None,
    }


def _made_by(attribution_chain: list[Any]) -> dict[str, Any] | None:
    """Who put a record in the graph, from its attribution chain: the newest run (`extractor`, its
    provider, model and run id) or person (`editor`). None when nothing says."""
    for step in reversed(attribution_chain or []):
        role = getattr(step.role, "value", step.role)
        extra = step.model_extra or {}
        if role == "extractor":
            return {"by": "machine", "provider": step.name, "model": step.label, "run_id": extra.get("run_id")}
        if role == "editor":
            return {"by": "person", "name": step.name}
    return None


def record_mentions(db: Database, document_ids: Iterable[str]) -> list[dict[str, Any]]:
    """Every mention of an entity on these documents (`source.extract.names-as-mentions`): each supporting
    source the entity has on the page, with its span in the page text, the line and reading it stands on
    when the page is tied, and why it has no place when it has none. Merged-away entities are left out:
    their names live on the entity they were merged into."""
    wanted = set(document_ids)
    out: list[dict[str, Any]] = []
    if not wanted:
        return out
    for entity in db.all(KnowledgeEntity):
        if entity.merged_into_id:
            continue
        made_by = _made_by(entity.attribution_chain)
        curation_state = getattr(entity.curation_state, "value", entity.curation_state)
        for support in entity.source_supports:
            if support.source_document_id not in wanted:
                continue
            extra = support.model_extra or {}
            start, end = support.source_char_start, support.source_char_end
            where = f"{start}-{end}" if start is not None else "unanchored"
            out.append({
                "mention_id": f"{entity.id}@{support.source_document_id}:{where}",
                "entity_id": entity.id,
                "entity_type": entity.entity_type.value,
                "canonical_name": entity.canonical_name,
                "document_id": support.source_document_id,
                "page_label": support.source_page_label,
                "excerpt": support.source_excerpt,
                "char_start": start,
                "char_end": end,
                **anchor_columns(support.source_anchor),
                "unanchored_reason": extra.get("mention_unanchored_reason"),
                "support_basis": getattr(support.support_basis, "value", support.support_basis),
                "made_by": made_by,
                "confidence": support.support_confidence,
                "score": extra.get("mention_score"),
                "curation_state": curation_state,
            })
    out.sort(key=lambda m: (m["document_id"], m["char_start"] is None, m["char_start"] or 0, m["entity_id"]))
    return out


def claim_record_columns(claim: KnowledgeClaim) -> dict[str, Any]:
    """A claim's place and date, flat: its span in the page text, its line and reading, the date it
    states (a date claim's words as written and normalised, its time scope), and who made it."""
    meta = claim.metadata or {}
    return {
        "source_char_start": claim.source_char_start,
        "source_char_end": claim.source_char_end,
        **anchor_columns(claim.source_anchor),
        "date_text": meta.get("date_text"),
        "date_normalized": meta.get("date_normalized") or None,
        "time_start": claim.time_start,
        "time_end": claim.time_end,
        "time_precision": claim.time_precision,
        "quotation_kind": getattr(claim.quotation_kind, "value", claim.quotation_kind),
        "speaker_entity_id": claim.speaker_entity_id,
        "provider": claim.provider,
        "model": claim.model,
        "made_by": _made_by(claim.attribution_chain),
        "confidence": stated_confidence(claim.confidence, claim.confidence_source),
        "curation_state": getattr(claim.curation_state, "value", claim.curation_state),
    }


def document_record_columns(db: Database, doc: Document) -> dict[str, Any]:
    """A document's date (its date columns, the one place it lives, `work-out-dates`), its prototype, its
    attribute values with who set each (`metadata.attribute_sources`, #5600), and its own readings by kind
    (a description, a translation, a regest ... made of the whole page, #5599). A line's readings are the
    page's text and its lines, not repeated here."""
    from fichero_server.models import ContentRepresentation

    date_meta = doc.date_meta or {}
    sources = (doc.metadata or {}).get("attribute_sources") or {}
    attributes = doc.attributes or {}
    attribute_values = []
    for key in sorted({*attributes, *sources}):
        if key == "prototype":
            value: Any = doc.prototype_key
        else:
            value = attributes.get(key)
        source = sources.get(key) or {}
        attribute_values.append({
            "key": key,
            "value": value if isinstance(value, str) or value is None else json.dumps(value, ensure_ascii=False),
            "by": source.get("by"),
            "tool": source.get("tool"),
            "run_id": source.get("run_id"),
            "provider": source.get("provider"),
            "model": source.get("model"),
            "cites": json.dumps(source["cites"], ensure_ascii=False) if source.get("cites") else None,
        })
    readings = sorted(
        (r for r in db.query(ContentRepresentation, document_id=doc.id)
         if r.segment_id is None and r.retracted_at is None),
        key=lambda r: (r.kind, r.created_at),
    )
    return {
        "date_original": doc.date_original,
        "date_jdn": doc.date_jdn,
        "date_jdn_end": doc.date_jdn_end,
        "date_status": date_meta.get("status"),
        "date_display": date_meta.get("display"),
        "date_precision": date_meta.get("precision"),
        "date_source": date_meta.get("source"),
        "prototype": doc.prototype_key,
        "attributes": attributes,
        "attribute_values": attribute_values,
        "readings": [
            {"reading_id": r.id, "kind": r.kind, "content": r.content, "language": r.language,
             "producer_tool": r.producer_tool, "producer_model": r.producer_model,
             "producer_run_id": r.producer_run_id, "created_by": r.created_by}
            for r in readings
        ],
    }


def iter_export_records(
    db: Database,
    target_id: str | None = None,
    recursive: bool = True,
    granularity: ExportGranularity = "page",
) -> Iterable[dict[str, Any]]:
    """Yield plain export records shared by static export emitters."""
    root, documents = _collect_documents(db, target_id=target_id, recursive=recursive)
    by_id = {d.id: d for d in db.all(Document)}
    root_id = root.id if root else None
    doc_ids = {doc.id for doc in documents}

    for doc in documents:
        provenance = _document_export_provenance(doc, by_id, root_id)
        scope = _scope_for_document(doc, by_id, root_id, granularity)
        yield {
            "record_type": "document",
            "granularity": granularity,
            **scope,
            **provenance,
            "id": doc.id,
            "document_id": doc.id,
            "name": doc.name,
            "doc_type": doc.doc_type.value,
            "file_type": doc.file_type.value if doc.file_type else None,
            "path": doc.path,
            "parent_id": doc.parent_id,
            "sequence": doc.sequence,
            "page_content": doc.page_content,
            "metadata": doc.metadata,
            "provenance_chain": doc.provenance_chain,
            "workflow_runs": doc.workflow_runs,
            **document_record_columns(db, doc),
        }

    # Each live segment of each page, in its document's scope: the one stream carries segments (#4943).
    for doc in documents:
        scope = _scope_for_document(doc, by_id, root_id, granularity)
        for segment in sorted(db.query(Segment, document_id=doc.id), key=lambda s: (s.pass_id, s.id)):
            if segment.deleted_at is not None:
                continue
            yield {
                "record_type": "segment",
                "granularity": granularity,
                **scope,
                **_document_export_provenance(doc, by_id, root_id),
                "id": segment.id,
                "segment_id": segment.id,
                "document_id": segment.document_id,
                "pass_id": segment.pass_id,
                "parent_segment_id": segment.parent_segment_id,
                "kind": segment.kind,
                "kind_raw": segment.kind_raw,
                "anchor": segment.anchor.model_dump(mode="json", exclude_none=True),
                "baseline": segment.baseline,
                "language": segment.language,
                "script": segment.script,
                "direction": segment.direction,
                "confidence": segment.confidence,
                "provenance_kind": getattr(segment.provenance_kind, "value", segment.provenance_kind),
                "metadata": segment.metadata or None,
            }

    entities, claims = _knowledge_graph_rows(
        db, documents, include_unsourced=target_id is None
    )
    for entity in entities:
        for scope in _knowledge_scope_records(
            entity.source_document_ids,
            by_id,
            root_id,
            granularity,
            allowed_doc_ids=doc_ids,
        ) or _library_scope_fallback(entity.source_document_ids, target_id):
            yield {
                "record_type": "entity",
                "granularity": granularity,
                **scope,
                "id": entity.id,
                "entity_id": entity.id,
                "canonical_name": entity.canonical_name,
                "entity_type": entity.entity_type.value,
                "aliases": entity.aliases,
                "description": entity.description,
                "metadata": entity.metadata,
                "source_document_ids": entity.source_document_ids,
                "curation_state": getattr(entity.curation_state, "value", entity.curation_state),
                "made_by": _made_by(entity.attribution_chain),
            }

    for claim in claims:
        source_ids = [
            doc_id
            for doc_id in [claim.source_document_id, *claim.source_ids]
            if isinstance(doc_id, str)
        ]
        for scope in _knowledge_scope_records(
            source_ids,
            by_id,
            root_id,
            granularity,
            allowed_doc_ids=doc_ids,
            page_label=claim.source_page_label,
            excerpt=claim.source_excerpt,
        ) or _library_scope_fallback(source_ids, target_id):
            yield {
                "record_type": "claim",
                "granularity": granularity,
                **scope,
                "id": claim.id,
                "claim_id": claim.id,
                "text": claim.text,
                "claim_type": claim.claim_type.value if claim.claim_type else None,
                "epistemic_status": (
                    claim.epistemic_status.value if claim.epistemic_status else None
                ),
                "entity_ids": claim.entity_ids,
                "metadata": claim.metadata,
                "source_document_id": claim.source_document_id,
                "source_page_label": claim.source_page_label,
                "source_excerpt": claim.source_excerpt,
                **claim_record_columns(claim),
            }

    # Each name where the page writes it (#5603): one record per mention, in its document's scope.
    for mention in record_mentions(db, doc_ids):
        for scope in _knowledge_scope_records(
            [mention["document_id"]],
            by_id,
            root_id,
            granularity,
            allowed_doc_ids=doc_ids,
            page_label=mention["page_label"],
        ):
            yield {
                "record_type": "mention",
                "granularity": granularity,
                **scope,
                "id": mention["mention_id"],
                "metadata": None,
                **mention,
            }


def export_eleventy_site(
    db: Database,
    output_path: str | Path,
    target_id: str | None = None,
    recursive: bool = True,
    overwrite: bool = False,
    package_path: str | Path | None = None,
    site_title: str | None = None,
    stop: Callable[[], bool] | None = None,
) -> EleventySiteExportResult:
    """Export a folder (or subfolder) as a buildable 11ty/Netlify static site.

    ``stop`` is asked before each document's page: true, the export ends there and the site is left unfinished
    (Stop on the recipe run that publishes it, #5609).

    The third export target alongside Markdown and Excel (#2535), reusing the
    same document-collection + asset-copy plumbing. Folder structure maps to
    11ty collections: each top-level folder under the export root becomes a
    collection, nested folders become subcollections, and each document is an
    item page (Markdown + YAML front matter with metadata, image copied in).

    Produces a self-contained project that builds with ``npx @11ty/eleventy``
    and deploys to Netlify (``netlify.toml`` publishes ``_site``). Assets are
    copied into the site so it is portable/publishable — a static bundle, not
    the running app (which renders via storage endpoints, not local paths).
    """
    output_dir = Path(output_path).expanduser()
    if output_dir.exists() and any(output_dir.iterdir()) and not overwrite:
        raise FileExistsError(
            f"Export folder already exists and is not empty: {output_dir}"
        )
    output_dir.mkdir(parents=True, exist_ok=True)
    src_dir = output_dir / "src"
    src_dir.mkdir(exist_ok=True)

    root, documents = _collect_documents(db, target_id=target_id, recursive=recursive)
    package = Path(package_path).expanduser() if package_path else None
    # by_id powers the ancestor walk that reconstructs each doc's collection
    # path. ponytail: db.all() is O(library); fine for a deliberate batch
    # export, swap to a parent-chain query if it ever needs to stream.
    by_id = {d.id: d for d in db.all(Document)}
    root_id = root.id if root else None

    title = site_title or (root.name if root else "Fichero Export")
    result = EleventySiteExportResult(
        output_path=str(output_dir),
        document_count=len(documents),
        collection_count=0,
    )

    collections: set[str] = set()
    skipped_images: list[tuple[str, str]] = []
    used_per_dir: dict[str, set[str]] = {}
    page_paths_by_id: dict[str, Path] = {}
    checks = _checks_by_target(db)
    _entities, site_claims = _knowledge_graph_rows(db, documents)
    claims_by_doc: dict[str, list[KnowledgeClaim]] = {}
    for claim in site_claims:
        for doc_id in dict.fromkeys([claim.source_document_id, *claim.source_ids]):
            if doc_id:
                claims_by_doc.setdefault(doc_id, []).append(claim)
    for doc in documents:
        if stop is not None and stop():
            return result
        rel_parts = _collection_path_for(doc, by_id, root_id)
        if rel_parts:
            collections.add(rel_parts[0])
        doc_dir = src_dir.joinpath(*rel_parts) if rel_parts else src_dir
        doc_dir.mkdir(parents=True, exist_ok=True)

        assets_dir = doc_dir / "assets"
        asset_refs: list[_AssetRef] = []
        if _is_image_document(doc):
            assets_dir.mkdir(exist_ok=True)
            asset_refs = _copy_document_assets(db, doc, assets_dir, package, skipped_images)

        used = used_per_dir.setdefault(str(doc_dir), set())
        filename = _unique_filename(_slugify(doc.name), used, ".md")
        page_path = doc_dir / filename
        page_path.write_text(
            _render_eleventy_item(db, doc, asset_refs, rel_parts, statements=claims_by_doc.get(doc.id, []),
                                  checks=checks),
            encoding="utf-8",
        )
        page_paths_by_id[doc.id] = page_path
        result.files.append(
            ExportedFile(path=str(page_path), kind="page", document_id=doc.id)
        )
        result.assets.extend(
            ExportedFile(path=str(a.path), kind="asset", document_id=doc.id)
            for a in asset_refs
        )

    _write_not_included(output_dir, skipped_images)
    result.collection_count = len(collections)
    page_records = list(
        iter_export_records(
            db,
            target_id=target_id,
            recursive=recursive,
            granularity="page",
        )
    )
    entity_count = len([r for r in page_records if r["record_type"] == "entity"])
    claim_count = len([r for r in page_records if r["record_type"] == "claim"])
    extra_links: dict[str, list[tuple[str, str]]] = {}
    if entity_count or claim_count:
        extra_links = _write_eleventy_knowledge_pages(
            db=db,
            src_dir=src_dir,
            target_id=target_id,
            recursive=recursive,
            page_records=page_records,
            page_paths_by_id=page_paths_by_id,
            result=result,
            checks=checks,
        )
    search_page = src_dir / "search.md"
    search_page.write_text(
        _render_eleventy_search_page(
            db=db,
            documents=documents,
            page_records=page_records,
            page_paths_by_id=page_paths_by_id,
            search_page=search_page,
            src_dir=src_dir,
        ),
        encoding="utf-8",
    )
    result.files.append(ExportedFile(path=str(search_page), kind="search"))
    extra_links["Search"] = [("Search", search_page.relative_to(src_dir).as_posix())]

    # Site scaffolding — a minimal but real, buildable 11ty + Netlify project.
    (src_dir / "index.md").write_text(
        _render_eleventy_index(
            title,
            sorted(collections),
            documents,
            entity_count=entity_count,
            claim_count=claim_count,
            extra_links=extra_links,
        ),
        encoding="utf-8",
    )
    for name, content in _eleventy_scaffold(title).items():
        (output_dir / name).write_text(content, encoding="utf-8")
        result.files.append(ExportedFile(path=str(output_dir / name), kind="scaffold"))

    return result


def _collection_path_for(
    doc: Document,
    by_id: dict[str, Document],
    root_id: str | None,
) -> list[str]:
    """Slugged folder names from the export root down to ``doc``'s parent."""
    parts: list[str] = []
    cur = by_id.get(doc.parent_id) if doc.parent_id else None
    seen: set[str] = set()
    while cur is not None and cur.id != root_id and cur.id not in seen:
        seen.add(cur.id)
        if cur.doc_type == DocType.folder:
            parts.append(_slugify(cur.name))
        cur = by_id.get(cur.parent_id) if cur.parent_id else None
    return list(reversed(parts))


def _folder_chain_for(
    doc: Document,
    by_id: dict[str, Document],
    root_id: str | None,
) -> list[Document]:
    chain: list[Document] = []
    cur = doc if doc.doc_type == DocType.folder else by_id.get(doc.parent_id or "")
    seen: set[str] = set()
    while cur is not None and cur.id not in seen:
        seen.add(cur.id)
        if cur.doc_type == DocType.folder:
            chain.append(cur)
        if cur.id == root_id:
            break
        cur = by_id.get(cur.parent_id or "")
    chain.reverse()
    if chain and root_id and chain[0].id == root_id:
        chain = chain[1:]
    return chain


def _document_export_provenance(
    doc: Document,
    by_id: dict[str, Document],
    root_id: str | None,
) -> dict[str, Any]:
    folders = _folder_chain_for(doc, by_id, root_id)
    box = folders[0] if folders else None
    expediente = folders[-1] if folders else None
    page_label = doc.page_label or doc.metadata.get("page_label") or (
        str(doc.sequence) if doc.sequence is not None else None
    )
    return {
        "found_in_document_id": doc.id,
        "found_in_document_name": doc.name,
        "found_in_page_id": doc.id,
        "found_in_page_label": page_label,
        "found_in_expediente_id": expediente.id if expediente else None,
        "found_in_expediente_name": expediente.name if expediente else None,
        "found_in_box_collection_id": box.id if box else None,
        "found_in_box_collection_name": box.name if box else None,
    }


def _scope_for_document(
    doc: Document,
    by_id: dict[str, Document],
    root_id: str | None,
    granularity: ExportGranularity,
) -> dict[str, Any]:
    provenance = _document_export_provenance(doc, by_id, root_id)
    if granularity == "page":
        return {
            "scope_id": doc.id,
            "scope_name": doc.name,
            "scope_kind": "page",
        }
    if granularity == "expediente-folder":
        return {
            "scope_id": provenance["found_in_expediente_id"] or doc.id,
            "scope_name": provenance["found_in_expediente_name"] or doc.name,
            "scope_kind": "expediente-folder",
        }
    return {
        "scope_id": provenance["found_in_box_collection_id"] or doc.id,
        "scope_name": provenance["found_in_box_collection_name"] or doc.name,
        "scope_kind": "box-collection",
    }


def _library_scope_fallback(
    source_document_ids: list[str],
    target_id: str | None,
) -> list[dict[str, Any]]:
    """Library-level scope for knowledge rows with NO source documents.

    A hand-created entity/claim (MCP `kg_entity_upsert`, agent chat) can carry
    an empty source list; before this fallback a whole-library export silently
    omitted it — an export claiming completeness while dropping rows. On a
    scoped (folder) export an unsourced row still exports nowhere: it cannot be
    placed inside any folder, and scoped exports promise only that folder's
    knowledge. Rows whose sources are merely OUTSIDE the scope keep the
    existing behavior (dropped from scoped exports) and are unaffected here.
    """
    if source_document_ids or target_id is not None:
        return []
    return [
        {
            "scope_id": None,
            "scope_name": None,
            "scope_kind": "library",
            "found_in_document_id": None,
            "found_in_document_name": None,
            "found_in_page_id": None,
            "found_in_page_label": None,
            "found_in_expediente_id": None,
            "found_in_expediente_name": None,
            "found_in_box_collection_id": None,
            "found_in_box_collection_name": None,
        }
    ]


def _knowledge_scope_records(
    source_document_ids: list[str],
    by_id: dict[str, Document],
    root_id: str | None,
    granularity: ExportGranularity,
    *,
    allowed_doc_ids: set[str],
    page_label: str | None = None,
    excerpt: str | None = None,
) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    seen_scope_ids: set[str] = set()
    for doc_id in source_document_ids:
        doc = by_id.get(doc_id)
        if doc is None:
            raise ValueError(f"Knowledge export source document not found: {doc_id}")
        if doc_id not in allowed_doc_ids:
            continue
        provenance = _document_export_provenance(doc, by_id, root_id)
        provenance["found_in_page_label"] = (
            page_label or provenance["found_in_page_label"]
        )
        if excerpt is not None:
            provenance["found_in_excerpt"] = excerpt
        scope = _scope_for_document(doc, by_id, root_id, granularity)
        if scope["scope_id"] in seen_scope_ids:
            continue
        seen_scope_ids.add(scope["scope_id"])
        records.append({**scope, **provenance})
    return records


def _write_eleventy_knowledge_pages(
    *,
    db: Database,
    src_dir: Path,
    target_id: str | None,
    recursive: bool,
    page_records: list[dict[str, Any]],
    page_paths_by_id: dict[str, Path],
    result: EleventySiteExportResult,
    checks: dict[str, list[Any]] | None = None,
) -> dict[str, list[tuple[str, str]]]:
    checks = checks or {}
    entities_dir = src_dir / "entities"
    claims_dir = src_dir / "claims"
    boxes_dir = src_dir / "box-collections"
    expedientes_dir = src_dir / "expedientes"
    for path in (entities_dir, claims_dir, boxes_dir, expedientes_dir):
        path.mkdir(exist_ok=True)

    page_claim_records = [r for r in page_records if r["record_type"] == "claim"]
    entity_links = _write_eleventy_entity_pages(
        entities_dir=entities_dir,
        page_records=page_records,
        page_claim_records=page_claim_records,
        page_paths_by_id=page_paths_by_id,
        src_dir=src_dir,
        result=result,
        checks=checks,
    )

    claim_index = claims_dir / "index.md"
    claim_index.write_text(
        _render_eleventy_claim_index(
            page_claim_records,
            page_path=claim_index,
            page_paths_by_id=page_paths_by_id,
            src_dir=src_dir,
            checks=checks,
        ),
        encoding="utf-8",
    )
    result.files.append(ExportedFile(path=str(claim_index), kind="claim-index"))

    return {
        "Entities": entity_links,
        "Claims": [("Claim Index", claim_index.relative_to(src_dir).as_posix())],
        "Box Collections": _write_eleventy_scope_indexes(
            db=db,
            granularity="box-collection",
            output_dir=boxes_dir,
            src_dir=src_dir,
            target_id=target_id,
            recursive=recursive,
            page_paths_by_id=page_paths_by_id,
            result=result,
        ),
        "Expedientes": _write_eleventy_scope_indexes(
            db=db,
            granularity="expediente-folder",
            output_dir=expedientes_dir,
            src_dir=src_dir,
            target_id=target_id,
            recursive=recursive,
            page_paths_by_id=page_paths_by_id,
            result=result,
        ),
    }


def _write_eleventy_entity_pages(
    *,
    entities_dir: Path,
    page_records: list[dict[str, Any]],
    page_claim_records: list[dict[str, Any]],
    page_paths_by_id: dict[str, Path],
    src_dir: Path,
    result: EleventySiteExportResult,
    checks: dict[str, list[Any]] | None = None,
) -> list[tuple[str, str]]:
    links: list[tuple[str, str]] = []
    grouped: dict[str, list[dict[str, Any]]] = {}
    for record in page_records:
        if record["record_type"] != "entity":
            continue
        grouped.setdefault(record["entity_id"], []).append(record)
    for entity_id, records in grouped.items():
        path = entities_dir / f"{_slugify(records[0]['canonical_name'])}.md"
        path.write_text(
            _render_eleventy_entity_page(
                records,
                page_claim_records=page_claim_records,
                page_path=path,
                page_paths_by_id=page_paths_by_id,
                src_dir=src_dir,
                checks=(checks or {}).get(entity_id, []),
            ),
            encoding="utf-8",
        )
        result.files.append(ExportedFile(path=str(path), kind="entity", document_id=entity_id))
        links.append((records[0]["canonical_name"], path.relative_to(src_dir).as_posix()))
    return links


def _write_eleventy_scope_indexes(
    *,
    db: Database,
    granularity: ExportGranularity,
    output_dir: Path,
    src_dir: Path,
    target_id: str | None,
    recursive: bool,
    page_paths_by_id: dict[str, Path],
    result: EleventySiteExportResult,
) -> list[tuple[str, str]]:
    links: list[tuple[str, str]] = []
    grouped: dict[str, list[dict[str, Any]]] = {}
    for record in iter_export_records(
        db,
        target_id=target_id,
        recursive=recursive,
        granularity=granularity,
    ):
        grouped.setdefault(record["scope_id"], []).append(record)
    for scope_id, records in grouped.items():
        if not scope_id:
            continue
        path = output_dir / f"{_slugify(records[0]['scope_name'])}.md"
        path.write_text(
            _render_eleventy_scope_index(
                records,
                page_path=path,
                page_paths_by_id=page_paths_by_id,
                src_dir=src_dir,
            ),
            encoding="utf-8",
        )
        result.files.append(ExportedFile(path=str(path), kind="index"))
        links.append((records[0]["scope_name"], path.relative_to(src_dir).as_posix()))
    return links


def _render_eleventy_entity_page(
    records: list[dict[str, Any]],
    *,
    page_claim_records: list[dict[str, Any]],
    page_path: Path,
    page_paths_by_id: dict[str, Path],
    src_dir: Path,
    checks: list[Any] | None = None,
) -> str:
    entity = records[0]
    lines = [
        "---",
        f"title: {_escape_frontmatter(entity['canonical_name'])}",
        "tags:\n  - entities",
        "---",
        "",
        f"# {entity['canonical_name']}",
        "",
        f"Type: {entity['entity_type']}",
        "",
        "## Found in",
        "",
    ]
    lines.extend(
        _eleventy_provenance_line(record, page_path, page_paths_by_id, src_dir)
        for record in records
    )
    related_claims = [
        claim
        for claim in page_claim_records
        if entity["entity_id"] in claim["entity_ids"]
    ]
    if related_claims:
        lines.extend(["", "## Claims", ""])
        lines.extend(
            f"- {claim['text']} ({_eleventy_page_link(claim, page_path, page_paths_by_id, src_dir)})"
            for claim in related_claims
        )
    if checks:
        lines.extend(["", "## Checks", ""])
        lines.extend(f"- {_check_words(check)}" for check in checks)
    return "\n".join(lines).rstrip() + "\n"


def _render_eleventy_claim_index(
    records: list[dict[str, Any]],
    *,
    page_path: Path,
    page_paths_by_id: dict[str, Path],
    src_dir: Path,
    checks: dict[str, list[Any]] | None = None,
) -> str:
    lines = ["---", 'title: "Claims"', "---", "", "# Claims", ""]
    if not records:
        lines.append("_No claims exported._")
        return "\n".join(lines).rstrip() + "\n"
    for record in records:
        lines.append(f"- {record['text']} ({_eleventy_page_link(record, page_path, page_paths_by_id, src_dir)})")
        lines.extend(f"  - {_check_words(check)}" for check in (checks or {}).get(record["claim_id"], []))
    return "\n".join(lines).rstrip() + "\n"


def _render_eleventy_scope_index(
    records: list[dict[str, Any]],
    *,
    page_path: Path,
    page_paths_by_id: dict[str, Path],
    src_dir: Path,
) -> str:
    scope = records[0]
    lines = [
        "---",
        f"title: {_escape_frontmatter(scope['scope_name'])}",
        "---",
        "",
        f"# {scope['scope_name']}",
        "",
    ]
    documents = [r for r in records if r["record_type"] == "document"]
    entities = [r for r in records if r["record_type"] == "entity"]
    claims = [r for r in records if r["record_type"] == "claim"]
    if documents:
        lines.extend(["## Documents", ""])
        lines.extend(
            f"- {_eleventy_page_link(record, page_path, page_paths_by_id, src_dir)}"
            for record in documents
        )
        lines.append("")
    if entities:
        lines.extend(["## Entities", ""])
        lines.extend(f"- {record['canonical_name']}" for record in entities)
        lines.append("")
    if claims:
        lines.extend(["## Claims", ""])
        lines.extend(
            f"- {record['text']} ({_eleventy_page_link(record, page_path, page_paths_by_id, src_dir)})"
            for record in claims
        )
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def _eleventy_provenance_line(
    record: dict[str, Any],
    page_path: Path,
    page_paths_by_id: dict[str, Path],
    src_dir: Path,
) -> str:
    parts = [f"- {_eleventy_page_link(record, page_path, page_paths_by_id, src_dir)}"]
    if record.get("found_in_expediente_name"):
        parts.append(record["found_in_expediente_name"])
    if record.get("found_in_box_collection_name"):
        parts.append(record["found_in_box_collection_name"])
    if record.get("found_in_page_label"):
        parts.append(f"page {record['found_in_page_label']}")
    return " - ".join(parts)


def _eleventy_page_link(
    record: dict[str, Any],
    page_path: Path,
    page_paths_by_id: dict[str, Path],
    src_dir: Path,
) -> str:
    if record.get("scope_kind") == "library" and record["found_in_page_id"] is None:
        # Unsourced knowledge row exported at library scope — there is no
        # source page to link to, and that absence is the honest statement.
        return "library-level (no source page)"
    target = page_paths_by_id.get(record["found_in_page_id"])
    if target is None:
        raise ValueError(
            "Export page path missing for "
            f"{record['found_in_page_id']} ({record['found_in_document_name']})"
        )
    return f"[{record['found_in_document_name']}]({_eleventy_href(page_path, target, src_dir)})"


def _render_eleventy_search_page(
    *,
    db: Database,
    documents: list[Document],
    page_records: list[dict[str, Any]],
    page_paths_by_id: dict[str, Path],
    search_page: Path,
    src_dir: Path,
) -> str:
    entries = _eleventy_search_entries(
        db=db,
        documents=documents,
        page_records=page_records,
        page_paths_by_id=page_paths_by_id,
        search_page=search_page,
        src_dir=src_dir,
    )
    return "\n".join(
        [
            "---",
            'title: "Search"',
            "---",
            "",
            "# Search",
            "",
            '<input id="search-box" type="search" placeholder="Search documents and entities" />',
            '<div id="search-results"></div>',
            "",
            '<script type="application/json" id="search-index">',
            json.dumps(entries, ensure_ascii=False),
            "</script>",
            "<script>",
            "const entries = JSON.parse(document.getElementById('search-index').textContent);",
            "const box = document.getElementById('search-box');",
            "const results = document.getElementById('search-results');",
            "function render(query) {",
            "  const q = query.trim().toLowerCase();",
            "  const matches = q ? entries.filter((entry) => (entry.title + ' ' + entry.text).toLowerCase().includes(q)) : [];",
            "  results.innerHTML = matches.length",
            "    ? '<ul>' + matches.map((entry) => `<li><a href=\"${entry.url}\">${entry.title}</a> <small>${entry.kind}</small></li>`).join('') + '</ul>'",
            "    : (q ? '<p>No matches.</p>' : '<p>Type to search this export.</p>');",
            "}",
            "box.addEventListener('input', (event) => render(event.target.value));",
            "render('');",
            "</script>",
            "",
        ]
    )


def _eleventy_search_entries(
    *,
    db: Database,
    documents: list[Document],
    page_records: list[dict[str, Any]],
    page_paths_by_id: dict[str, Path],
    search_page: Path,
    src_dir: Path,
) -> list[dict[str, str]]:
    entries: list[dict[str, str]] = []
    for doc in documents:
        page_path = page_paths_by_id.get(doc.id)
        if page_path is None:
            raise ValueError(f"Search export page path missing for document {doc.id} ({doc.name})")
        entries.append(
            {
                "title": doc.name,
                "kind": "document",
                "url": _eleventy_href(search_page, page_path, src_dir),
                "text": _document_text(db, doc),
            }
        )

    grouped: dict[str, list[dict[str, Any]]] = {}
    for record in page_records:
        if record["record_type"] != "entity":
            continue
        grouped.setdefault(record["entity_id"], []).append(record)
    claim_records = [r for r in page_records if r["record_type"] == "claim"]
    for records in grouped.values():
        entity = records[0]
        claims_text = " ".join(
            claim["text"]
            for claim in claim_records
            if entity["entity_id"] in claim["entity_ids"]
        )
        entries.append(
            {
                "title": entity["canonical_name"],
                "kind": "entity",
                "url": _eleventy_href(
                    search_page,
                    src_dir / "entities" / f"{_slugify(entity['canonical_name'])}.md",
                    src_dir,
                ),
                "text": " ".join(
                    part
                    for part in [entity["canonical_name"], entity["description"] or "", claims_text]
                    if part
                ),
            }
        )
    return entries


def _eleventy_href(from_source: Path, to_source: Path, src_dir: Path) -> str:
    from_output = _eleventy_output_path(from_source, src_dir)
    to_output = _eleventy_output_path(to_source, src_dir)
    relative = os.path.relpath(to_output.parent, start=from_output.parent)
    posix = Path(relative).as_posix()
    return "./" if posix == "." else f"{posix}/"


def _eleventy_output_path(source_path: Path, src_dir: Path) -> Path:
    rel = source_path.relative_to(src_dir)
    if rel.stem == "index":
        return rel.with_suffix(".html")
    return rel.with_suffix("") / "index.html"


def _render_eleventy_item(
    db: Database,
    doc: Document,
    assets: Iterable[_AssetRef],
    collection_path: list[str],
    *,
    statements: list[KnowledgeClaim] = (),
    checks: dict[str, list[Any]] | None = None,
) -> str:
    lines = [
        "---",
        f"title: {_escape_frontmatter(doc.name)}",
        f"id: {doc.id}",
        f"doc_type: {doc.doc_type.value}",
        f"file_type: {doc.file_type.value if doc.file_type else ''}",
    ]
    if collection_path:
        # 11ty groups pages by tag → the top-level folder is the collection.
        lines.append(f"tags:\n  - {_escape_frontmatter(collection_path[0])}")
        lines.append(f"collection_path: {_escape_frontmatter('/'.join(collection_path))}")
    lines.extend(["---", "", f"# {doc.name}", ""])

    for asset in assets:
        lines.extend([f"![{doc.name}]({asset.markdown_path})", ""])

    content = (doc.page_content or "").strip()
    if content:
        lines.extend([content, ""])
    artifacts = _text_artifacts(db, doc.id)
    if artifacts:
        lines.extend(["## Artifacts", ""])
        for artifact in artifacts:
            lines.extend(
                [f"### {artifact.artifact_type}", "", artifact.content.strip(), ""]
            )
    if not content and not artifacts and not list(assets):
        lines.extend(["_No text content available._", ""])
    if statements:
        # The statements found on this page, each with its checks where one has run (`source.check.on-the-site`).
        lines.extend(["## Statements", ""])
        for claim in sorted(statements, key=lambda c: c.text.lower()):
            lines.append(f"- {claim.text}")
            lines.extend(f"  - {_check_words(check)}" for check in (checks or {}).get(claim.id, []))
        lines.append("")

    return "\n".join(lines).rstrip() + "\n"


_VERDICT_WORDS = {"confirm": "confirmed", "correct": "corrected", "reject": "rejected"}


def _checks_by_target(db: Database) -> dict[str, list[Any]]:
    """Every check verdict, by the proposal it checked, oldest first (`source.check.on-the-site`)."""
    from fichero_server.models.checking import CheckVerdict

    out: dict[str, list[Any]] = {}
    for verdict in sorted(db.query(CheckVerdict), key=lambda v: (v.created_at, v.id)):
        out.setdefault(verdict.target_id, []).append(verdict)
    return out


def _check_words(verdict: Any) -> str:
    """One check in words: the verdict, by whom and at which trust level, why, and what a correction offers."""
    who = "a person" if verdict.trust == "person" else "a model"
    said = f"Checked: {_VERDICT_WORDS.get(verdict.verdict, verdict.verdict)} by {verdict.checker} ({who}): {verdict.reasons}"
    offered = (verdict.correction or {})
    shown = offered.get("text") or offered.get("name")
    if verdict.verdict == "correct" and shown:
        said += f" Offered instead: {shown}"
    return said


def _render_eleventy_index(
    title: str,
    collections: list[str],
    documents: list[Document],
    *,
    entity_count: int = 0,
    claim_count: int = 0,
    extra_links: dict[str, list[tuple[str, str]]] | None = None,
) -> str:
    lines = [
        "---",
        f"title: {_escape_frontmatter(title)}",
        "---",
        "",
        f"# {title}",
        "",
        f"Exported: {utc_now().isoformat(timespec='seconds')}",
        "",
        f"{len(documents)} item(s) across {len(collections)} collection(s).",
        "",
    ]
    if collections:
        lines.extend(["## Collections", ""])
        lines.extend(f"- {name}" for name in collections)
        lines.append("")
    if entity_count or claim_count:
        lines.extend(
            [
                "## Knowledge Graph",
                "",
                f"- {entity_count} entity page(s)",
                f"- {claim_count} claim listing item(s)",
                "",
            ]
        )
    for heading, links in (extra_links or {}).items():
        if not links:
            continue
        lines.extend([f"## {heading}", ""])
        lines.extend(f"- [{name}]({path})" for name, path in links)
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def _eleventy_scaffold(title: str) -> dict[str, str]:
    """The static-site project files that make the export buildable + deployable."""
    package_json = json.dumps(
        {
            "name": _slugify(title).lower() or "fichero-site",
            "version": "1.0.0",
            "private": True,
            "scripts": {"build": "eleventy", "serve": "eleventy --serve"},
            "devDependencies": {"@11ty/eleventy": "^3.0.0"},
        },
        indent=2,
    )
    eleventy_config = (
        "module.exports = function (eleventyConfig) {\n"
        '  eleventyConfig.addPassthroughCopy("src/**/assets");\n'
        "  return {\n"
        '    dir: { input: "src", output: "_site" },\n'
        '    markdownTemplateEngine: "njk",\n'
        "  };\n"
        "};\n"
    )
    netlify_toml = (
        "[build]\n"
        '  command = "npx @11ty/eleventy"\n'
        '  publish = "_site"\n'
    )
    readme = (
        f"# {title}\n\n"
        "Static site exported from Fichero (11ty + Netlify).\n\n"
        "## Build\n\n"
        "```sh\n"
        "npm install\n"
        "npm run build   # outputs _site/\n"
        "npm run serve   # local preview\n"
        "```\n\n"
        "Deploy `_site/` to Netlify (or run `netlify deploy`). "
        "Collections map to folders, item pages carry metadata front matter, "
        "and images are bundled under each folder's `assets/`.\n"
    )
    return {
        "package.json": package_json,
        ".eleventy.js": eleventy_config,
        "netlify.toml": netlify_toml,
        "README.md": readme,
    }


def export_markdown_folder(
    db: Database,
    output_path: str | Path,
    target_id: str | None = None,
    recursive: bool = True,
    include_assets: bool = True,
    overwrite: bool = False,
    package_path: str | Path | None = None,
) -> MarkdownFolderExportResult:
    """Export documents as a Markdown folder.

    The folder contains ``index.md``, one Markdown file per exported
    non-folder document, an ``assets/`` directory for copied image files, and a
    lightweight ``knowledge-graph.md`` placeholder. KG rendering is kept out of
    this service so the export backend stays disjoint from KG code.
    """

    output_dir = Path(output_path).expanduser()
    if output_dir.exists() and any(output_dir.iterdir()) and not overwrite:
        raise FileExistsError(
            f"Export folder already exists and is not empty: {output_dir}"
        )

    output_dir.mkdir(parents=True, exist_ok=True)
    assets_dir = output_dir / "assets"
    if include_assets:
        assets_dir.mkdir(exist_ok=True)

    root, documents = _collect_documents(db, target_id=target_id, recursive=recursive)
    package = Path(package_path).expanduser() if package_path else None

    result = MarkdownFolderExportResult(
        output_path=str(output_dir),
        document_count=len(documents),
    )
    used_names: set[str] = set()
    skipped_images: list[tuple[str, str]] = []
    index_links: list[tuple[str, str]] = []

    for doc in documents:
        filename = _unique_filename(_slugify(doc.name), used_names, ".md")
        doc_path = output_dir / filename
        asset_refs = (
            _copy_document_assets(db, doc, assets_dir, package, skipped_images) if include_assets else []
        )
        body = _render_document_markdown(db, doc, asset_refs)
        doc_path.write_text(body, encoding="utf-8")
        result.files.append(
            ExportedFile(path=str(doc_path), kind="markdown", document_id=doc.id)
        )
        result.assets.extend(
            ExportedFile(path=str(asset.path), kind="asset", document_id=doc.id)
            for asset in asset_refs
        )
        index_links.append((doc.name, filename))

    _write_not_included(output_dir, skipped_images)
    index_path = output_dir / "index.md"
    index_path.write_text(_render_index(root, index_links), encoding="utf-8")
    result.files.insert(0, ExportedFile(path=str(index_path), kind="index"))

    kg_path = output_dir / "knowledge-graph.md"
    kg_path.write_text(_render_kg_placeholder(), encoding="utf-8")
    result.files.append(ExportedFile(path=str(kg_path), kind="knowledge-graph"))

    return result


def export_word_docx(
    db: Database,
    output_path: str | Path,
    target_id: str | None = None,
    recursive: bool = True,
    overwrite: bool = False,
    package_path: str | Path | None = None,
    include_knowledge_graph: bool = True,
    documents: list[Document] | None = None,
    title: str | None = None,
    text_for: Callable[[Document], str] | None = None,
    skipped: list[tuple[str, str]] | None = None,
    include_images: bool = True,
    page_break_per_page: bool = False,
    blank_pages_listed_once: bool = False,
) -> WordExportResult:
    """Export documents as a minimal Word .docx file. `skipped` collects (page, why) for each image left out (#5966).

    The transcript's options (#6287, `catalogue.export.word-transcript-options`): `include_images=False` prints
    neither the image nor the "[Image not included…]" note (a page is its heading and its text);
    `page_break_per_page` breaks before each page's heading; `blank_pages_listed_once` prints no body for a page
    sorted blank and ends the file with one line, "Páginas en blanco: IMG_017–IMG_019, IMG_025".

    This intentionally avoids optional dependencies. It writes a valid Office
    Open XML package with text content and, for image documents, a simple
    two-column table containing the image and its transcription/content.

    A kept export (#5485, `kept_export.py`) hands its own pages (`documents`), the file's heading
    (`title`) and the page's text as the record has it (`text_for`, the derived text) instead of
    the target's documents and their cached text.
    """

    output_file = Path(output_path).expanduser()
    if output_file.suffix.lower() != ".docx":
        output_file = output_file.with_suffix(".docx")
    if output_file.exists() and not overwrite:
        raise FileExistsError(f"Export file already exists: {output_file}")
    output_file.parent.mkdir(parents=True, exist_ok=True)

    if documents is None:
        root, documents = _collect_documents(db, target_id=target_id, recursive=recursive)
        title = title or (root.name if root else "Library Export")
    package = Path(package_path).expanduser() if package_path else None

    media: list[tuple[str, Path, str]] = []
    body_parts: list[str] = [_docx_heading(title or "Library Export", 1)]

    from fichero_server import catalogue_sheet

    blank_ids = {d.id for d in catalogue_sheet.blank_pages(documents)} if blank_pages_listed_once else set()
    for index, doc in enumerate(documents, start=1):
        if doc.id in blank_ids:
            continue
        text = text_for(doc) if text_for is not None else _document_text(db, doc)
        if page_break_per_page:
            body_parts.append(_DOCX_PAGE_BREAK)
        try:
            image_source = _docx_image_source(db, doc, package) if include_images else None
        except ExportImageUnavailable as unavailable:
            logger.warning("Word export left out the image of %s: %s", doc.name, unavailable.why)
            if skipped is not None:
                skipped.append((doc.name, unavailable.why))
            image_source = None
            text = f"[Image not included: {unavailable.why}]\n\n{text}"
        if image_source:
            rel_id = f"rIdImage{index}"
            media_name = f"image{index}{image_source.suffix.lower() or '.jpg'}"
            media.append((rel_id, image_source, media_name))
            body_parts.append(_docx_image_text_table(doc.name, rel_id, text))
        else:
            body_parts.append(_docx_heading(doc.name, 2))
            body_parts.extend(_docx_paragraph(part) for part in _paragraphs(text))

    if blank_ids:
        stems = [catalogue_sheet.page_stem(d) for d in documents if d.id in blank_ids]
        body_parts.append(_docx_paragraph(f"Páginas en blanco: {catalogue_sheet.image_ranges(stems)}"))

    if include_knowledge_graph:
        appendix = _docx_knowledge_graph_appendix(
            db, documents, include_unsourced=target_id is None
        )
        if appendix:
            body_parts.extend(appendix)

    document_xml = _docx_document(body_parts)
    rels_xml = _docx_document_rels(media)
    content_types_xml = _docx_content_types(media)

    with zipfile.ZipFile(output_file, "w", compression=zipfile.ZIP_DEFLATED) as docx:
        docx.writestr(
            "mimetype",
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        )
        docx.writestr("_rels/.rels", _package_rels())
        docx.writestr("[Content_Types].xml", content_types_xml)
        docx.writestr("docProps/core.xml", _core_props())
        docx.writestr("docProps/app.xml", _app_props())
        docx.writestr("word/document.xml", document_xml)
        docx.writestr("word/_rels/document.xml.rels", rels_xml)
        docx.writestr("word/styles.xml", _docx_styles())
        for _, source, media_name in media:
            docx.write(source, f"word/media/{media_name}")

    return WordExportResult(
        output_path=str(output_file),
        document_count=len(documents),
        bytes_written=output_file.stat().st_size,
    )


@dataclass
class WordTranscriptsResult:
    """Result metadata for a per-folder Word transcript export."""

    output_path: str
    files: list[str]
    document_count: int
    bytes_written: int


def folder_transcript_name(folder_name: str, used: set[str]) -> str:
    """A folder's .docx name: its name made safe, ` 2`, ` 3` when two would share it (the kept export's rule)."""
    from fichero_server.kept_export import _stem

    stem = _stem(folder_name, "folder")
    filename, n = f"{stem}.docx", 2
    while filename.lower() in used:
        filename, n = f"{stem} {n}.docx", n + 1
    used.add(filename.lower())
    return filename


def export_word_transcripts(
    db: Database,
    output_path: str | Path,
    target_id: str | None = None,
    overwrite: bool = False,
    package_path: str | Path | None = None,
    text_for: Callable[[Document], str] | None = None,
) -> WordTranscriptsResult:
    """One .docx per folder of the scope that has pages, page by page, no images, a page break per page and the
    blank pages listed once (#6287, `catalogue.export.word-transcript-per-folder`); all in one zip. One folder is
    held at a time. A folder with subfolders is one file for its own pages; each subfolder is another."""
    output_file = Path(output_path).expanduser()
    if output_file.suffix.lower() != ".zip":
        output_file = output_file.with_suffix(".zip")
    if output_file.exists() and not overwrite:
        raise FileExistsError(f"Export file already exists: {output_file}")
    root = db.get(Document, target_id) if target_id else None
    if target_id and root is None:
        raise ValueError(f"Document not found: {target_id}")
    from fichero_server import catalogue_sheet

    if root is not None and root.doc_type != DocType.folder:
        raise ValueError(f"Not a folder: {root.name}")
    folders = catalogue_sheet.folders_under(db, root)
    output_file.parent.mkdir(parents=True, exist_ok=True)
    used: set[str] = set()
    files, pages_written = [], 0
    with zipfile.ZipFile(output_file, "w", compression=zipfile.ZIP_DEFLATED) as bundle:
        for folder in folders:
            pages = catalogue_sheet.pages_of(db, folder)
            if not pages:
                continue
            name = folder_transcript_name(folder.name, used)
            with tempfile.TemporaryDirectory(prefix="fichero-transcript-") as scratch:
                out = Path(scratch) / "folder.docx"
                export_word_docx(db, out, overwrite=True, package_path=package_path, include_knowledge_graph=False,
                                 documents=pages, title=folder.name, text_for=text_for, include_images=False,
                                 page_break_per_page=True, blank_pages_listed_once=True)
                bundle.write(out, name)
            files.append(name)
            pages_written += len(pages)
    return WordTranscriptsResult(str(output_file), files, pages_written, output_file.stat().st_size)


_NOT_CATALOGUE_KINDS = frozenset({"workflow", "workflow_container", "workspace", "alias"})


def export_excel_xlsx(
    db: Database,
    output_path: str | Path,
    target_id: str | None = None,
    recursive: bool = True,
    overwrite: bool = False,
) -> ExcelExportResult:
    """Export documents, entities, and claims as an .xlsx workbook."""

    output_file = Path(output_path).expanduser()
    if output_file.suffix.lower() != ".xlsx":
        output_file = output_file.with_suffix(".xlsx")
    if output_file.exists() and not overwrite:
        raise FileExistsError(f"Export file already exists: {output_file}")
    output_file.parent.mkdir(parents=True, exist_ok=True)

    root, documents = _collect_documents(db, target_id=target_id, recursive=recursive)
    entities, claims = _knowledge_graph_rows(
        db, documents, include_unsourced=target_id is None
    )
    # Folder rows too: the catalogue step describes folders, and their attributes are part of the sheet.
    # Not the workflow/workspace/alias nodes the documents filter drops: they are folders by doc_type only.
    folders = [
        doc for doc in (_descendants(db, root.id) if recursive else db.query(Document, parent_id=root.id))
        if doc.doc_type == DocType.folder and doc.deleted_at is None and doc.node_kind not in _NOT_CATALOGUE_KINDS
    ] if root is not None and root.doc_type == DocType.folder else (
        [doc for doc in db.all(Document)
         if doc.doc_type == DocType.folder and doc.deleted_at is None and doc.node_kind not in _NOT_CATALOGUE_KINDS]
        if root is None else []
    )
    folders.sort(key=lambda doc: (doc.parent_id or "", doc.sequence or 0, natural_key(doc.name)))

    document_rows = [
        {
            "id": doc.id,
            "name": doc.name,
            "parent_id": doc.parent_id,
            "doc_type": doc.doc_type.value,
            "file_type": doc.file_type.value if doc.file_type else "",
            "path": doc.path,
            "sequence": doc.sequence,
            "transcription": _document_text(db, doc, once=True),
            "metadata": doc.metadata,
            "created_at": doc.created_at,
            "updated_at": doc.updated_at,
            # one column per attribute key across the rows: the catalogue's fields (`attr:` keeps them apart from ours)
            **{f"attr:{key}": value for key, value in (doc.attributes or {}).items()},
        }
        for doc in [*folders, *documents]
    ]
    # An entity's documents are those it is sourced from and those whose claims name it; a claim's page label falls back
    # to its page's name (#6267).
    claim_docs: dict[str, set[str]] = {}
    for claim in claims:
        for entity_id in claim.entity_ids or []:
            if claim.source_document_id:
                claim_docs.setdefault(entity_id, set()).add(claim.source_document_id)
    source_names = {d.id: d.name for d in db.query_in(Document, "id", {c.source_document_id for c in claims if c.source_document_id})}
    entity_rows = [
        {
            "id": entity.id,
            "canonical_name": entity.canonical_name,
            "entity_type": entity.entity_type.value,
            "aliases": entity.aliases,
            "description": entity.description,
            "source_document_ids": [*entity.source_document_ids,
                                    *sorted(claim_docs.get(entity.id, set()) - set(entity.source_document_ids))],
            "metadata": entity.metadata,
            "created_at": entity.created_at,
            "updated_at": entity.updated_at,
        }
        for entity in entities
    ]
    claim_rows = [
        {
            "id": claim.id,
            "text": claim.text,
            "source_document_id": claim.source_document_id,
            "source_page_label": claim.source_page_label or source_names.get(claim.source_document_id, ""),
            "source_excerpt": claim.source_excerpt,
            "claim_type": claim.claim_type.value if claim.claim_type else "",
            "epistemic_status": (
                claim.epistemic_status.value if claim.epistemic_status else ""
            ),
            "subject_canonical": claim.subject_canonical,
            "predicate_verb": claim.predicate_verb,
            "object_phrase": claim.object_phrase,
            "entity_ids": claim.entity_ids,
            "confidence": stated_confidence(claim.confidence, claim.confidence_source),
            "metadata": claim.metadata,
            "created_at": claim.created_at,
            "updated_at": claim.updated_at,
        }
        for claim in claims
    ]

    _write_xlsx(
        output_file,
        {
            "Documents": document_rows,
            "Entities": entity_rows,
            "Claims": claim_rows,
        },
    )

    return ExcelExportResult(
        output_path=str(output_file),
        document_count=len(document_rows),
        entity_count=len(entity_rows),
        claim_count=len(claim_rows),
        bytes_written=output_file.stat().st_size,
    )


@dataclass
class CatalogueExportResult:
    """Result metadata for a catalogue workbook."""

    output_path: str
    sheets: list[str]
    row_count: int
    bytes_written: int


def _catalogue_scope(db: Database, target_id: str | None) -> Document | None:
    scope = db.get(Document, target_id) if target_id else None
    if target_id and scope is None:
        raise ValueError(f"Document not found: {target_id}")
    return scope


def _csv_bytes(rows: list[list[str]]) -> bytes:
    """UTF-8 with a byte-order mark (Excel on a Spanish Mac reads accents), every field quoted, CRLF. A cell Excel would read as a
    formula (it starts with `=`, `+`, `-`, `@`) gets a leading apostrophe, so page text cannot run as one."""
    out = io.StringIO()
    safe = [[f"'{cell}" if cell[:1] in ("=", "+", "-", "@", "\t", "\r") else cell for cell in row] for row in rows]
    csv.writer(out, quoting=csv.QUOTE_ALL, lineterminator="\r\n").writerows(safe)
    return b"\xef\xbb\xbf" + out.getvalue().encode("utf-8")


def export_catalogue_xlsx(
    db: Database,
    output_path: str | Path,
    target_id: str | None = None,
    prototype_key: str | None = None,
    overwrite: bool = False,
    proposals: str = "marked",
    file_format: str = "xlsx",
) -> CatalogueExportResult:
    """The catalogue workbook (`catalogue_sheet.workbook`): one catalogue sheet per collection in the scope (the columns of
    its folders' effective prototype, three frozen header rows, one row per folder), then the other sheets. `file_format`
    xlsx writes one workbook; csv writes one file per sheet in a zip (UTF-8 with a BOM, every field quoted, CRLF)."""
    from fichero_server import catalogue_sheet as sheet

    suffix = {"xlsx": ".xlsx", "csv": ".zip"}.get(file_format)
    if suffix is None:
        raise ValueError(f"A catalogue is written as xlsx or csv; not {file_format!r}")
    output_file = Path(output_path).expanduser()
    if output_file.suffix.lower() != suffix:
        output_file = output_file.with_suffix(suffix)
    if output_file.exists() and not overwrite:
        raise FileExistsError(f"Export file already exists: {output_file}")
    scope = _catalogue_scope(db, target_id)
    output_file.parent.mkdir(parents=True, exist_ok=True)

    built = sheet.workbook(db, scope, prototype_key, proposals)
    first = next(iter(built.values()))
    rows_written = len(first[0]) - first[1]
    if file_format == "csv":
        with zipfile.ZipFile(output_file, "w", compression=zipfile.ZIP_DEFLATED) as bundle:
            for name, (cells, _frozen) in built.items():
                bundle.writestr(f"{name}.csv", _csv_bytes(cells))
    else:
        _write_xlsx(output_file, {name: XlsxGrid(cells, frozen=frozen) for name, (cells, frozen) in built.items()})
    return CatalogueExportResult(str(output_file), list(built), rows_written, output_file.stat().st_size)


def export_jsonl(
    db: Database,
    output_path: str | Path,
    target_id: str | None = None,
    recursive: bool = True,
    overwrite: bool = False,
) -> JsonlExportResult:
    """Export canonical document, entity, and claim records as JSON Lines."""
    output_file = Path(output_path).expanduser()
    if output_file.suffix.lower() != ".jsonl":
        output_file = output_file.with_suffix(".jsonl")
    if output_file.exists() and not overwrite:
        raise FileExistsError(f"Export file already exists: {output_file}")
    output_file.parent.mkdir(parents=True, exist_ok=True)

    counts = {"document": 0, "entity": 0, "claim": 0, "mention": 0, "segment": 0}
    with output_file.open("w", encoding="utf-8") as export_file:
        for record in iter_export_records(db, target_id=target_id, recursive=recursive):
            export_file.write(json.dumps(record, ensure_ascii=False, default=str))
            export_file.write("\n")
            counts[record["record_type"]] += 1

    return JsonlExportResult(
        output_path=str(output_file),
        document_count=counts["document"],
        entity_count=counts["entity"],
        claim_count=counts["claim"],
        bytes_written=output_file.stat().st_size,
    )


def export_parquet(
    db: Database,
    output_path: str | Path,
    target_id: str | None = None,
    recursive: bool = True,
    overwrite: bool = False,
) -> ParquetExportResult:
    """Export canonical records as a typed Parquet bundle and manifest."""
    output_dir = Path(output_path).expanduser()
    if output_dir.exists() and any(output_dir.iterdir()) and not overwrite:
        raise FileExistsError(
            f"Export folder already exists and is not empty: {output_dir}"
        )
    output_dir.mkdir(parents=True, exist_ok=True)

    records_by_type = {"document": [], "entity": [], "claim": [], "mention": [], "segment": []}
    for record in iter_export_records(db, target_id=target_id, recursive=recursive):
        records_by_type[record["record_type"]].append(record)

    paths_by_type = {
        record_type: output_dir / f"{file_stem}.parquet"
        for record_type, file_stem in {
            "document": "documents",
            "entity": "entities",
            "claim": "claims",
            "mention": "mentions",
            "segment": "segments",
        }.items()
    }
    for record_type, records in records_by_type.items():
        _write_parquet_records(
            db,
            paths_by_type[record_type],
            records,
            record_type,
        )

    files = list(paths_by_type.values())

    manifest_path = output_dir / "manifest.json"
    manifest = {
        "format": "fichero-parquet",
        "schema_version": 1,
        "target_id": target_id,
        "recursive": recursive,
        "files": {
            path.stem: {
                "path": path.name,
                "record_count": len(records_by_type[record_type]),
                "bytes_written": path.stat().st_size,
            }
            for record_type, path in paths_by_type.items()
        },
    }
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    return ParquetExportResult(
        output_path=str(output_dir),
        files=[str(path) for path in files],
        manifest_path=str(manifest_path),
        document_count=len(records_by_type["document"]),
        entity_count=len(records_by_type["entity"]),
        claim_count=len(records_by_type["claim"]),
        bytes_written=sum(path.stat().st_size for path in [*files, manifest_path]),
    )


def _write_parquet_records(
    db: Database,
    output_file: Path,
    records: list[dict[str, Any]],
    record_type: str,
) -> None:
    """Write one homogeneous record type without requiring PyArrow."""
    common_fields = {
        "granularity": None,
        "scope_id": None,
        "scope_name": None,
        "scope_kind": None,
        "found_in_document_id": None,
        "found_in_document_name": None,
        "found_in_page_id": None,
        "found_in_page_label": None,
        "found_in_expediente_id": None,
        "found_in_expediente_name": None,
        "found_in_box_collection_id": None,
        "found_in_box_collection_name": None,
        "id": None,
        "metadata": None,
    }
    empty_records = {
        "document": {
            **common_fields,
            "record_type": "document",
            "document_id": None,
            "name": None,
            "doc_type": None,
            "file_type": None,
            "path": None,
            "parent_id": None,
            "sequence": None,
            "page_content": None,
            "provenance_chain": None,
            "workflow_runs": None,
            "date_original": None,
            "date_jdn": None,
            "date_jdn_end": None,
            "date_status": None,
            "date_display": None,
            "date_precision": None,
            "date_source": None,
            "prototype": None,
            "attributes": None,
            "attribute_values": None,
            "readings": None,
        },
        "entity": {
            **common_fields,
            "record_type": "entity",
            "entity_id": None,
            "canonical_name": None,
            "entity_type": None,
            "aliases": None,
            "description": None,
            "source_document_ids": None,
            "curation_state": None,
            "made_by": None,
        },
        "claim": {
            **common_fields,
            "record_type": "claim",
            "found_in_excerpt": None,
            "claim_id": None,
            "text": None,
            "claim_type": None,
            "epistemic_status": None,
            "entity_ids": None,
            "source_document_id": None,
            "source_page_label": None,
            "source_excerpt": None,
            **_ANCHOR_COLUMNS,
            "source_char_start": None,
            "source_char_end": None,
            "date_text": None,
            "date_normalized": None,
            "time_start": None,
            "time_end": None,
            "time_precision": None,
            "quotation_kind": None,
            "speaker_entity_id": None,
            "provider": None,
            "model": None,
            "made_by": None,
            "confidence": None,
            "curation_state": None,
        },
        "segment": {
            **common_fields,
            "record_type": "segment",
            "segment_id": None,
            "document_id": None,
            "pass_id": None,
            "parent_segment_id": None,
            "kind": None,
            "kind_raw": None,
            "anchor": None,
            "baseline": None,
            "language": None,
            "script": None,
            "direction": None,
            "confidence": None,
            "provenance_kind": None,
        },
        "mention": {
            **common_fields,
            "record_type": "mention",
            "mention_id": None,
            "entity_id": None,
            "entity_type": None,
            "canonical_name": None,
            "document_id": None,
            "page_label": None,
            "excerpt": None,
            "char_start": None,
            "char_end": None,
            **_ANCHOR_COLUMNS,
            "unanchored_reason": None,
            "support_basis": None,
            "made_by": None,
            "confidence": None,
            "score": None,
            "curation_state": None,
        },
    }
    with tempfile.NamedTemporaryFile(mode="w", suffix=".jsonl", encoding="utf-8") as source:
        for record in records or [empty_records[record_type]]:
            source.write(
                json.dumps(
                    {**empty_records[record_type], **record},
                    ensure_ascii=False,
                    default=str,
                )
            )
            source.write("\n")
        source.flush()
        db.export_jsonl_as_parquet(source.name, output_file, empty=not records)


@dataclass(frozen=True)
class _AssetRef:
    path: str
    markdown_path: str


def _collect_documents(
    db: Database,
    target_id: str | None,
    recursive: bool,
) -> tuple[Document | None, list[Document]]:
    root = db.get(Document, target_id) if target_id else None
    if target_id and root is None:
        raise ValueError(f"Document not found: {target_id}")

    if root is None:
        candidates = list(db.all(Document))
    elif root.doc_type == DocType.folder:
        candidates = (
            _descendants(db, root.id)
            if recursive
            else list(db.query(Document, parent_id=root.id))
        )
    else:
        candidates = [root]

    # Live documents only: a deleted one is not published (and a deleted DOCX-import stub, with
    # no file of its own, stopped a whole site export with "image source missing").
    # A workflow is stored as a node too (node_kind "workflow"); it is a method, not material.
    documents = [doc for doc in candidates if doc.doc_type != DocType.folder and doc.deleted_at is None
                 and doc.node_kind != "workflow"]
    documents.sort(
        key=lambda doc: (doc.parent_id or "", doc.sequence or 0, natural_key(doc.name))
    )
    return root, documents


def _descendants(db: Database, root_id: str) -> list[Document]:
    result: list[Document] = []
    queue = list(db.query(Document, parent_id=root_id))
    seen: set[str] = set()

    while queue:
        doc = queue.pop(0)
        if doc.id in seen:
            continue
        seen.add(doc.id)
        if doc.deleted_at is not None:  # a trashed folder takes what is under it: the same walk `folder_scope` makes (#6320)
            continue
        result.append(doc)
        queue.extend(db.query(Document, parent_id=doc.id))

    return result


def _render_document_markdown(
    db: Database,
    doc: Document,
    assets: Iterable[_AssetRef],
) -> str:
    lines = [
        "---",
        f"id: {doc.id}",
        f"title: {_escape_frontmatter(doc.name)}",
        f"doc_type: {doc.doc_type.value}",
        f"file_type: {doc.file_type.value if doc.file_type else ''}",
        "---",
        "",
        f"# {doc.name}",
        "",
    ]

    for asset in assets:
        lines.extend([f"![{doc.name}]({asset.markdown_path})", ""])

    content = (doc.page_content or "").strip() or _page_child_text(db, doc)
    if content:
        lines.extend([content, ""])

    artifacts = _text_artifacts(db, doc.id)
    if artifacts:
        lines.extend(["## Artifacts", ""])
        for artifact in artifacts:
            lines.extend(
                [f"### {artifact.artifact_type}", "", artifact.content.strip(), ""]
            )

    if not content and not artifacts and not assets:
        lines.extend(["_No text content available._", ""])

    return "\n".join(lines).rstrip() + "\n"


#: A line beginning like this would be read as Markdown's own heading, quote or list.
_MARKDOWN_BLOCK_MARK = re.compile(r"^(\s*)([#>+*-]|\d+[.)])(?=\s|$)")


def render_markdown_text(title: str, sections: list[tuple[str | None, str]]) -> str:
    """Markdown of a page, or of a document's pages, in reading order (a kept export, #5485).

    The title is the heading; with several pages each is a second-level heading of its name, its
    text below. The text is the page's as derived (`document_text`), line for line: a line that
    begins like a heading, quote or list is escaped, so the reading is never re-shaped.
    """
    lines = [f"# {title}", ""]
    for heading, text in sections:
        if heading is not None:
            lines.extend([f"## {heading}", ""])
        rows = text.strip().splitlines()
        # Two trailing spaces are CommonMark's hard break: without them a reader runs the lines together.
        lines.extend(_MARKDOWN_BLOCK_MARK.sub(r"\1\\\2", row) + ("  " if row.strip() and nxt.strip() else "")
                     for row, nxt in zip(rows, [*rows[1:], ""], strict=True))
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def _document_text(db: Database, doc: Document, *, once: bool = False) -> str:
    """`once` (the Excel export only): a promoted folder's `catalogue.*` artifacts are not printed beside its content."""
    parts = []
    if doc.page_content and doc.page_content.strip():
        parts.append(doc.page_content.strip())
    elif page_text := _page_child_text(db, doc):
        parts.append(page_text)
    promoted = once and "catalogue_content_from" in (doc.metadata or {})  # the description is already the content (#6267)
    artifacts = _text_artifacts(db, doc.id)
    latest = max((a for a in artifacts if a.artifact_type == "catalogue.narrative"),
                 key=lambda a: (a.version, a.created_at), default=None)
    for artifact in artifacts:
        if artifact.artifact_type == "catalogue.narrative" and artifact is not latest:
            continue  # a rerun's older description is not printed beside the latest
        if promoted and artifact.artifact_type.startswith("catalogue."):
            continue
        parts.append(f"{artifact.artifact_type}: {artifact.content.strip()}")
    return "\n\n".join(parts).strip() or "No text content available."


def _page_child_text(db: Database, doc: Document) -> str:
    pages = db.query(Document, parent_id=doc.id, doc_type=DocType.page)
    pages.sort(key=lambda page: (page.sequence or 0, natural_key(page.name)))
    return "\n\n".join(
        page.page_content.strip()
        for page in pages
        if page.page_content and page.page_content.strip()
    )


def _docx_knowledge_graph_appendix(
    db: Database,
    documents: list[Document],
    include_unsourced: bool = False,
) -> list[str]:
    entities, claims = _knowledge_graph_rows(
        db, documents, include_unsourced=include_unsourced
    )
    if not claims and not entities:
        return []

    parts = [_docx_heading("Knowledge Graph Appendix", 2)]

    if entities:
        parts.append(_docx_heading("Entities", 2))
        for entity in entities:
            label = f"{entity.canonical_name} ({entity.entity_type.value})"
            if entity.description:
                label = f"{label}: {entity.description}"
            parts.append(_docx_paragraph(label))

    if claims:
        parts.append(_docx_heading("Claims", 2))
        for claim in claims:
            source = claim.source_page_label or claim.source_document_id
            label = f"{claim.text} [source: {source}]"
            parts.append(_docx_paragraph(label))
            if claim.source_excerpt:
                parts.append(_docx_paragraph(f"Excerpt: {claim.source_excerpt}"))

    return parts


def _knowledge_graph_rows(
    db: Database,
    documents: list[Document],
    include_unsourced: bool = False,
) -> tuple[list[KnowledgeEntity], list[KnowledgeClaim]]:
    doc_ids = {doc.id for doc in documents}
    if not doc_ids and not include_unsourced:
        return [], []

    def _claim_unsourced(claim: KnowledgeClaim) -> bool:
        return claim.source_document_id is None and not claim.source_ids

    claims = [
        claim
        for claim in db.all(KnowledgeClaim)
        if claim.source_document_id in doc_ids
        or doc_ids.intersection(claim.source_ids)
        or (include_unsourced and _claim_unsourced(claim))
    ]
    claims.sort(key=lambda claim: (claim.source_document_id or "", claim.text.lower()))

    claim_entity_ids: set[str] = set()
    for claim in claims:
        claim_entity_ids.update(claim.entity_ids)
        for entity_id in (
            claim.subject_entity_id,
            claim.speaker_entity_id,
            claim.subject_of_inquiry_entity_id,
            claim.scribe_entity_id,
            claim.editor_entity_id,
        ):
            if entity_id:
                claim_entity_ids.add(entity_id)

    entities = [
        entity
        for entity in db.all(KnowledgeEntity)
        if entity.id in claim_entity_ids
        or doc_ids.intersection(entity.source_document_ids)
        or (include_unsourced and not entity.source_document_ids)
    ]
    entities.sort(key=lambda entity: entity.canonical_name.lower())
    return entities, claims


def _text_artifacts(db: Database, document_id: str) -> list[Artifact]:
    artifacts = [
        artifact
        for artifact in db.query(Artifact, document_id=document_id)
        if artifact.content and artifact.content.strip()
    ]
    artifacts.sort(key=lambda artifact: artifact.created_at)
    return artifacts


def _write_not_included(output_dir: Path, skipped: list[tuple[str, str]]) -> None:
    """List every page whose image an export left out, with why, at the export's root; nothing when none (#5966)."""
    if not skipped:
        return
    lines = ["# Images not included", "", "These pages were exported without their image:", ""]
    lines += [f"- {name}: {why}" for name, why in skipped]
    (output_dir / "NOT-INCLUDED.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    logger.warning("Export left out %d image(s); see %s", len(skipped), output_dir / "NOT-INCLUDED.md")


def _copy_document_assets(
    db: Database,
    doc: Document,
    assets_dir: Path,
    package_path: Path | None,
    skipped: list[tuple[str, str]] | None = None,
) -> list[_AssetRef]:
    if not _is_image_document(doc):
        return []

    try:
        source = _require_image_source(db, doc, package_path)
    except ExportImageUnavailable as unavailable:
        if skipped is None:
            raise
        skipped.append((unavailable.doc_name, unavailable.why))  # fails only this page; the export lists it
        return []

    suffix = source.suffix.lower() or ".jpg"
    # A photo's name usually ends in its own extension ("SM_NPQ_C01_005.jpg"): drop it before the
    # suffix goes back on, or the file is "….jpg.jpg".
    stem = Path(doc.name).stem if Path(doc.name).suffix.lower() == suffix else doc.name
    filename = _unique_filename(
        _slugify(stem), {p.name for p in assets_dir.iterdir()}, suffix
    )
    dest = assets_dir / filename
    if source.resolve() != dest.resolve():
        shutil.copy2(source, dest)
    return [_AssetRef(path=str(dest), markdown_path=f"assets/{filename}")]


def _docx_image_source(db: Database, doc: Document, package_path: Path | None) -> Path | None:
    if not _is_image_document(doc):
        return None
    return _require_image_source(db, doc, package_path)


class ExportImageUnavailable(ValueError):
    """An export's image could not be read; the message says which document and why (#5966)."""

    def __init__(self, doc: Document, why: str) -> None:
        super().__init__(f"Export image source missing for document {doc.id} ({doc.name}) path={doc.path!r}: {why}")
        self.doc_name = doc.name
        self.why = why


def _why_image_unavailable(doc: Document, package_path: Path | None = None) -> str:
    """The words of `media.image_reason.classify_image_unavailable`."""
    from fichero_server.media.image_reason import classify_image_unavailable

    return classify_image_unavailable(doc, package_path)[1]


def _require_image_source(db: Database, doc: Document, package_path: Path | None) -> Path:
    source = resolve_edited_source(doc, db)
    if source is not None and source.exists() and source.is_file():
        return source
    error = ExportImageUnavailable(doc, _why_image_unavailable(doc, package_path or db.path.parent))
    logger.error(str(error))
    raise error


def _is_image_document(doc: Document) -> bool:
    if doc.file_type == FileType.image:
        return True
    if doc.path and Path(doc.path).suffix.lower() in IMAGE_SUFFIXES:
        return True
    return False


def _render_index(root: Document | None, links: list[tuple[str, str]]) -> str:
    title = root.name if root else "Library Export"
    lines = [
        f"# {title}",
        "",
        f"Exported: {utc_now().isoformat(timespec='seconds')}",
        "",
        "## Documents",
        "",
    ]
    if links:
        lines.extend(f"- [{name}]({filename})" for name, filename in links)
    else:
        lines.append("_No documents exported._")
    return "\n".join(lines).rstrip() + "\n"


def _render_kg_placeholder() -> str:
    return (
        "# Knowledge Graph\n\n"
        "Knowledge graph export is intentionally not rendered by this backend "
        "pass; document Markdown and assets are exported independently.\n"
    )


def _slugify(value: str) -> str:
    slug = re.sub(r"[^A-Za-z0-9._-]+", "-", value.strip()).strip("-._")
    return slug or "document"


def _unique_filename(stem: str, used_names: set[str], suffix: str) -> str:
    candidate = f"{stem}{suffix}"
    index = 2
    while candidate in used_names:
        candidate = f"{stem}-{index}{suffix}"
        index += 1
    used_names.add(candidate)
    return candidate


@dataclass
class XlsxGrid:
    """A sheet of ready cells (the catalogue's): `frozen` leading rows are the header rows and stay in view."""

    rows: list[list[str]]
    frozen: int = 0


def _write_xlsx(output_file: Path, sheets: dict[str, list[dict[str, Any]] | XlsxGrid]) -> None:
    sheet_items = list(sheets.items())
    with zipfile.ZipFile(output_file, "w", compression=zipfile.ZIP_DEFLATED) as xlsx:
        xlsx.writestr("[Content_Types].xml", _xlsx_content_types(len(sheet_items)))
        xlsx.writestr("_rels/.rels", _xlsx_package_rels())
        xlsx.writestr("xl/workbook.xml", _xlsx_workbook(sheet_items))
        xlsx.writestr("xl/_rels/workbook.xml.rels", _xlsx_workbook_rels(sheet_items))
        for index, (_, rows) in enumerate(sheet_items, start=1):
            xlsx.writestr(
                f"xl/worksheets/sheet{index}.xml",
                _xlsx_sheet(rows),
            )


_XLSX_BAD_CHARS = re.compile("[\x00-\x08\x0b\x0c\x0e-\x1f\ufffe\uffff]")
_XLSX_CELL_LIMIT = 32767
_XLSX_CUT_NOTE = " [\u2026 cortado: la celda de Excel admite 32.767 caracteres]"


def _xlsx_text(value: str) -> str:
    """A cell's text as Excel opens it: control characters XML cannot hold (a form feed in OCR text) dropped, and a text over
    the 32,767-character cell limit cut with a note, so the workbook never reads as corrupt."""
    value = _XLSX_BAD_CHARS.sub("", value)
    if len(value) > _XLSX_CELL_LIMIT:
        value = value[: _XLSX_CELL_LIMIT - len(_XLSX_CUT_NOTE)] + _XLSX_CUT_NOTE
    return value


def _xlsx_sheet(rows: list[dict[str, Any]] | XlsxGrid) -> str:
    frozen = 0
    if isinstance(rows, XlsxGrid):
        values, frozen = rows.rows, rows.frozen
    else:
        headers = _xlsx_headers(rows)
        values = [headers] + [
            [_xlsx_cell_value(row.get(header)) for header in headers]
            for row in rows
        ]
    row_xml = []
    for row_index, row in enumerate(values, start=1):
        cells = []
        for col_index, value in enumerate(row, start=1):
            if value == "":
                continue
            ref = f"{_xlsx_col_letter(col_index)}{row_index}"
            cells.append(
                f'<c r="{ref}" t="inlineStr"><is><t>{escape(_xlsx_text(value))}</t></is></c>'
            )
        row_xml.append(f'<row r="{row_index}">{"".join(cells)}</row>')

    pane = (
        '<sheetViews><sheetView workbookViewId="0">'
        f'<pane ySplit="{frozen}" topLeftCell="A{frozen + 1}" activePane="bottomLeft" state="frozen"/>'
        "</sheetView></sheetViews>"
        if frozen else ""
    )
    return (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
        f'{pane}<sheetData>{"".join(row_xml)}</sheetData>'
        "</worksheet>"
    )


def _xlsx_headers(rows: list[dict[str, Any]]) -> list[str]:
    headers: list[str] = []
    for row in rows:
        for key in row:
            if key not in headers:
                headers.append(key)
    # the catalogue's `attr:<key>` columns follow the fixed ones, alphabetically (first-seen order depends on the rows)
    headers = [h for h in headers if not h.startswith("attr:")] + sorted(h for h in headers if h.startswith("attr:"))
    return headers or ["id"]


def _xlsx_cell_value(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, datetime):
        return value.isoformat(timespec="seconds")
    if hasattr(value, "value") and not isinstance(value, str):
        return str(value.value)
    if isinstance(value, (dict, list, tuple)):
        return json.dumps(value, ensure_ascii=False, default=str)
    return str(value)


def _xlsx_col_letter(index: int) -> str:
    letters = ""
    while index:
        index, remainder = divmod(index - 1, 26)
        letters = chr(ord("A") + remainder) + letters
    return letters


def _xlsx_content_types(sheet_count: int) -> str:
    sheets = "".join(
        f'<Override PartName="/xl/worksheets/sheet{index}.xml" '
        'ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
        for index in range(1, sheet_count + 1)
    )
    return f"""<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
  <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
  <Default Extension="xml" ContentType="application/xml"/>
  <Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>
  {sheets}
</Types>
"""


def _xlsx_package_rels() -> str:
    return """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/>
</Relationships>
"""


def _xlsx_workbook(sheet_items: list[tuple[str, Any]]) -> str:
    sheets = "".join(
        '<sheet name="{}" sheetId="{}" r:id="rId{}"/>'.format(
            escape(name, {'"': "&quot;"}), index, index
        )
        for index, (name, _) in enumerate(sheet_items, start=1)
    )
    return f"""<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"
    xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">
  <sheets>{sheets}</sheets>
</workbook>
"""


def _xlsx_workbook_rels(sheet_items: list[tuple[str, Any]]) -> str:
    relationships = "".join(
        f'<Relationship Id="rId{index}" '
        'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" '
        f'Target="worksheets/sheet{index}.xml"/>'
        for index, _ in enumerate(sheet_items, start=1)
    )
    return f"""<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  {relationships}
</Relationships>
"""


def _escape_frontmatter(value: str) -> str:
    return '"' + value.replace("\\", "\\\\").replace('"', '\\"') + '"'


def _paragraphs(text: str) -> list[str]:
    return [part.strip() for part in text.splitlines() if part.strip()]


def _docx_document(body_parts: list[str]) -> str:
    body = "\n".join(body_parts)
    return f"""<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"
    xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"
    xmlns:wp="http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing"
    xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main"
    xmlns:pic="http://schemas.openxmlformats.org/drawingml/2006/picture">
  <w:body>
    {body}
    <w:sectPr><w:pgSz w:w="12240" w:h="15840"/><w:pgMar w:top="1440" w:right="1440" w:bottom="1440" w:left="1440"/></w:sectPr>
  </w:body>
</w:document>
"""


def _docx_heading(text: str, level: int) -> str:
    style = "Title" if level == 1 else "Heading2"
    return f"""<w:p>
  <w:pPr><w:pStyle w:val="{style}"/></w:pPr>
  <w:r><w:t>{escape(text)}</w:t></w:r>
</w:p>"""


_DOCX_PAGE_BREAK = '<w:p><w:r><w:br w:type="page"/></w:r></w:p>'


def _docx_paragraph(text: str) -> str:
    return f"""<w:p><w:r><w:t xml:space="preserve">{escape(text)}</w:t></w:r></w:p>"""


def _docx_image_text_table(title: str, rel_id: str, text: str) -> str:
    paragraphs = "".join(_docx_paragraph(part) for part in _paragraphs(text))
    return f"""<w:p>
  <w:pPr><w:pStyle w:val="Heading2"/></w:pPr>
  <w:r><w:t>{escape(title)}</w:t></w:r>
</w:p>
<w:tbl>
  <w:tblPr><w:tblW w:w="0" w:type="auto"/></w:tblPr>
  <w:tr>
    <w:tc><w:p><w:r>{_docx_image_drawing(rel_id)}</w:r></w:p></w:tc>
    <w:tc>{paragraphs}</w:tc>
  </w:tr>
</w:tbl>"""


def _docx_image_drawing(rel_id: str) -> str:
    # 3.2" square: 1 inch = 914400 EMU.
    cx = cy = 2926080
    return f"""<w:drawing>
  <wp:inline distT="0" distB="0" distL="0" distR="0">
    <wp:extent cx="{cx}" cy="{cy}"/>
    <wp:docPr id="1" name="Picture"/>
    <a:graphic>
      <a:graphicData uri="http://schemas.openxmlformats.org/drawingml/2006/picture">
        <pic:pic>
          <pic:nvPicPr><pic:cNvPr id="0" name="image"/><pic:cNvPicPr/></pic:nvPicPr>
          <pic:blipFill><a:blip r:embed="{rel_id}"/><a:stretch><a:fillRect/></a:stretch></pic:blipFill>
          <pic:spPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="{cx}" cy="{cy}"/></a:xfrm><a:prstGeom prst="rect"/></pic:spPr>
        </pic:pic>
      </a:graphicData>
    </a:graphic>
  </wp:inline>
</w:drawing>"""


def _docx_document_rels(media: list[tuple[str, Path, str]]) -> str:
    relationships = [
        '<Relationship Id="rIdStyles" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>'
    ]
    relationships.extend(
        f'<Relationship Id="{rel_id}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/image" Target="media/{media_name}"/>'
        for rel_id, _, media_name in media
    )
    return f"""<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  {"".join(relationships)}
</Relationships>
"""


def _docx_content_types(media: list[tuple[str, Path, str]]) -> str:
    image_defaults = {
        _content_type_ext(path)
        for _, path, _ in media
        if _content_type_ext(path) not in {"jpg", "jpeg", "png"}
    }
    extras = "".join(
        f'<Default Extension="{ext}" ContentType="{_image_content_type(ext)}"/>'
        for ext in sorted(image_defaults)
    )
    return f"""<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
  <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
  <Default Extension="xml" ContentType="application/xml"/>
  <Default Extension="jpg" ContentType="image/jpeg"/>
  <Default Extension="jpeg" ContentType="image/jpeg"/>
  <Default Extension="png" ContentType="image/png"/>
  {extras}
  <Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>
  <Override PartName="/word/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.styles+xml"/>
  <Override PartName="/docProps/core.xml" ContentType="application/vnd.openxmlformats-package.core-properties+xml"/>
  <Override PartName="/docProps/app.xml" ContentType="application/vnd.openxmlformats-officedocument.extended-properties+xml"/>
</Types>
"""


def _content_type_ext(path: Path) -> str:
    ext = path.suffix.lower().lstrip(".")
    return "jpg" if ext == "jpe" else ext or "jpg"


def _image_content_type(ext: str) -> str:
    if ext in {"jpg", "jpeg"}:
        return "image/jpeg"
    if ext == "png":
        return "image/png"
    if ext in {"tif", "tiff"}:
        return "image/tiff"
    if ext == "gif":
        return "image/gif"
    if ext == "webp":
        return "image/webp"
    return "application/octet-stream"


def _package_rels() -> str:
    return """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>
  <Relationship Id="rId2" Type="http://schemas.openxmlformats.org/package/2006/relationships/metadata/core-properties" Target="docProps/core.xml"/>
  <Relationship Id="rId3" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/extended-properties" Target="docProps/app.xml"/>
</Relationships>
"""


def _docx_styles() -> str:
    return """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<w:styles xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">
  <w:style w:type="paragraph" w:styleId="Title">
    <w:name w:val="Title"/>
    <w:rPr><w:b/><w:sz w:val="40"/></w:rPr>
  </w:style>
  <w:style w:type="paragraph" w:styleId="Heading2">
    <w:name w:val="heading 2"/>
    <w:rPr><w:b/><w:sz w:val="28"/></w:rPr>
  </w:style>
</w:styles>
"""


def _core_props() -> str:
    now = utc_now().isoformat(timespec="seconds")
    return f"""<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<cp:coreProperties xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties"
    xmlns:dc="http://purl.org/dc/elements/1.1/"
    xmlns:dcterms="http://purl.org/dc/terms/"
    xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">
  <dc:creator>Fichero</dc:creator>
  <cp:lastModifiedBy>Fichero</cp:lastModifiedBy>
  <dcterms:created xsi:type="dcterms:W3CDTF">{now}</dcterms:created>
  <dcterms:modified xsi:type="dcterms:W3CDTF">{now}</dcterms:modified>
</cp:coreProperties>
"""


def _app_props() -> str:
    return """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Properties xmlns="http://schemas.openxmlformats.org/officeDocument/2006/extended-properties"
    xmlns:vt="http://schemas.openxmlformats.org/officeDocument/2006/docPropsVTypes">
  <Application>Fichero</Application>
</Properties>
"""
