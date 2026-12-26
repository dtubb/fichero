"""Known library registry persistence (#1131, #1661).

Endpoints for managing the backend's registry of known .fichero libraries.
The registry enables CLI operations like listing available libraries and
switching between them, and the SwiftUI sidebar's "Close Library" action.

The registry is GLOBAL — it records every .fichero package the app/CLI has
opened, independent of which library is currently active. It is therefore
stored in the engine's global library database (``settings.global_library_path``)
and these endpoints do NOT require an ``X-Fichero-Library-Path`` header.

Endpoints:
  GET /api/registry                 — List all known libraries
  GET /api/registry/open            — List live backend library handles
  POST /api/registry/release        — Release a project: close + stop its work, keep it registered
  POST /api/registry/add            — Add a library path to registry
  POST /api/registry/update-access  — Mark library as accessed (for sorting)
  DELETE /api/registry/{path}       — Remove from registry (idempotent)
"""

from __future__ import annotations

import hashlib
import json
import logging
import os
import shutil
import threading
from collections import defaultdict
from datetime import datetime
from fichero_server.api.routes.auth.accounts import _require_owner_for_writes, _require_owner_or_bootstrap  # an app-wide or whole-library act: the owner's (#6320)
from fichero_server.core.timeutil import utc_now
from fichero_server.db import owner_grants
from pathlib import Path
from urllib.parse import unquote
from uuid import uuid4


from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel

from fichero_server.actions.registry import ActionContext, ChangeSpec, action, registry
from fichero_server.api.auth import actor_from_request
from fichero_server.db import Database
from fichero_server.db.manager import db_manager
from fichero_server.models.knowledge import Annotation, KnowledgeEntity, Note
from fichero_server.db.library_paths import nfc_path
from fichero_server.security.synced_host import host_to_ask
from fichero_server.security.path_security import (
    OwnerFolderGrantRefused,
    forget_owner_opened_package,
    note_owner_granted_folder,
    note_owner_opened_package,
    owner_folder_grant_key,
    set_owner_grant_loader,
)
from fichero_server.models import (
    DocType,
    Document,
    KnownLibrary,
    LibraryRegistryResponse,
    OpenLibraryHandle,
    OpenLibraryHandlesResponse,
    ReleaseLibraryParams,
    ReleaseLibraryResponse,
    UnicodeLibraryCollision,
    UnicodeLibraryCollisionIdentity,
    UnicodeLibraryCollisionResponse,
)
from fichero_server.db.storage import snapshot_library, settings

logger = logging.getLogger(__name__)
router = APIRouter(dependencies=[Depends(_require_owner_for_writes)])  # the Mac's list of libraries is the owner's


def _escape_visible(value: str) -> str:
    return value.encode("unicode_escape").decode("ascii")


def _dir_size(path: Path) -> int:
    if not path.exists():
        return 0
    return sum(entry.stat().st_size for entry in path.rglob("*") if entry.is_file())


def _document_count(package_path: Path) -> tuple[int | None, str | None]:
    from fichero_server.models import Document

    db_path = package_path / "fichero.duckdb"
    if not db_path.exists():
        message = f"Unicode collision document count unavailable for {package_path}: missing {db_path.name}"
        logger.warning(message)
        return None, message
    try:
        db = db_manager.get_database(package_path)
        return sum(
            1
            for doc in db.all(Document)
            if getattr(doc, "deleted_at", None) is None
        ), None
    except Exception as exc:
        message = (
            f"Unicode collision document count unavailable for {package_path}: {exc}"
        )
        logger.exception(message)
        return None, message


def _identity_report(raw_path: str) -> UnicodeLibraryCollisionIdentity:
    package_path = Path(raw_path).expanduser()
    resolved_name = package_path.name
    modified_at = None
    document_count, document_count_error = _document_count(package_path)
    try:
        stat = os.stat(package_path)
        modified_at = datetime.fromtimestamp(stat.st_mtime)
    except OSError:
        pass
    return UnicodeLibraryCollisionIdentity(
        raw_path=raw_path,
        raw_path_escaped=_escape_visible(raw_path),
        name=resolved_name,
        name_escaped=_escape_visible(resolved_name),
        document_count=document_count,
        document_count_error=document_count_error,
        duckdb_size_bytes=(package_path / "fichero.duckdb").stat().st_size
        if (package_path / "fichero.duckdb").exists()
        else 0,
        files_size_bytes=_dir_size(package_path / "files"),
        modified_at=modified_at,
    )


def _same_inode(left: str, right: str) -> bool:
    try:
        left_stat = os.stat(Path(left).expanduser())
        right_stat = os.stat(Path(right).expanduser())
    except OSError:
        return False
    return (
        left_stat.st_dev == right_stat.st_dev
        and left_stat.st_ino == right_stat.st_ino
    )


def _collision_key(path: str | Path) -> str:
    """The one spelling two library paths share when they are one name written two ways: NFC, with a name whose
    bytes were read in the wrong encoding ("ChocÃ³") read back as the text it was ("Chocó")
    (`storage.mojibake-surface-only`, #3077)."""
    import ftfy  # lazy: ftfy pulls ~38 modules (wcwidth, codecs) the app import budget counts

    return nfc_path(ftfy.fix_encoding(nfc_path(path)))


def _build_collision(left: str, right: str) -> UnicodeLibraryCollision:
    left_identity = _identity_report(left)
    right_identity = _identity_report(right)
    left_path = Path(left).expanduser()
    if nfc_path(left) != nfc_path(right):
        collision_case = "case_c_mojibake"
    elif _same_inode(left, right):
        collision_case = "case_a_same_inode"
    else:
        collision_case = "case_b_distinct_packages"
    return UnicodeLibraryCollision(
        left=left_identity,
        right=right_identity,
        nfc_path=_collision_key(left),
        nfc_name=_collision_key(left_path.name),
        collision_case=collision_case,
    )


def _registry_collision_paths(libraries: list[KnownLibrary]) -> list[tuple[str, str]]:
    grouped: dict[str, list[str]] = defaultdict(list)
    for library in libraries:
        grouped[_collision_key(library.path)].append(library.path)
    pairs: list[tuple[str, str]] = []
    for paths in grouped.values():
        unique = sorted({path for path in paths if path})
        if len(unique) < 2:
            continue
        for index, left in enumerate(unique):
            for right in unique[index + 1 :]:
                pairs.append((left, right))
    return pairs


def _sibling_collision_paths(libraries: list[KnownLibrary]) -> list[tuple[str, str]]:
    pairs: list[tuple[str, str]] = []
    seen_parents: set[Path] = set()
    for library in libraries:
        package_path = Path(library.path).expanduser()
        parent = package_path.parent
        if parent in seen_parents or not parent.exists():
            continue
        seen_parents.add(parent)
        grouped: dict[str, list[str]] = defaultdict(list)
        for sibling in parent.glob("*.fichero"):
            grouped[_collision_key(sibling.name)].append(str(sibling))
        for siblings in grouped.values():
            unique = sorted({path for path in siblings if path})
            if len(unique) < 2:
                continue
            for index, left in enumerate(unique):
                for right in unique[index + 1 :]:
                    pairs.append((left, right))
    return pairs


def _detect_unicode_library_collisions(libraries: list[KnownLibrary]) -> list[UnicodeLibraryCollision]:
    collisions: list[UnicodeLibraryCollision] = []
    seen_pairs: set[tuple[str, str]] = set()
    for left, right in _registry_collision_paths(libraries) + _sibling_collision_paths(libraries):
        if left == right or _collision_key(left) != _collision_key(right):
            continue
        pair = tuple(sorted((left, right)))
        if pair in seen_pairs:
            continue
        seen_pairs.add(pair)
        collisions.append(_build_collision(left, right))
    collisions.sort(key=lambda collision: (collision.nfc_name, collision.left.raw_path))
    return collisions


def _package_size_bytes(path: Path) -> int:
    if not path.exists():
        return 0
    return sum(entry.stat().st_size for entry in path.rglob("*") if entry.is_file())


def _choose_merge_winner(left: Path, right: Path) -> tuple[Path, Path]:
    left_nfc = nfc_path(str(left))
    right_nfc = nfc_path(str(right))
    if str(left) == left_nfc and str(right) != right_nfc:
        return left, right
    if str(right) == right_nfc and str(left) != left_nfc:
        return right, left
    if _package_size_bytes(left) >= _package_size_bytes(right):
        return left, right
    return right, left


def _document_depth(doc: Document, docs_by_id: dict[str, Document]) -> int:
    depth = 0
    parent_id = doc.parent_id
    while parent_id:
        depth += 1
        parent = docs_by_id.get(parent_id)
        if parent is None:
            break
        parent_id = parent.parent_id
    return depth


def _relative_file_path(doc: Document) -> str | None:
    if not doc.path:
        return None
    raw = nfc_path(doc.path)
    if raw.startswith("files/"):
        return raw
    marker = "/files/"
    if marker in raw:
        return "files/" + raw.split(marker, 1)[1]
    return None


def _provenance_original_rel_path(doc: Document) -> str | None:
    provenance = getattr(doc, "metadata", None) or {}
    merge_provenance = provenance.get("merge_provenance") or {}
    original = merge_provenance.get("original_relative_path")
    if not isinstance(original, str) or not original:
        return None
    return nfc_path(original)


def _file_checksum(doc: Document, library_path: Path) -> str | None:
    if doc.checksum:
        return str(doc.checksum)
    rel_path = _relative_file_path(doc)
    if rel_path is None:
        return None
    source = library_path / rel_path
    if not source.exists():
        return None
    digest = hashlib.sha256()
    with source.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _folder_match(
    winner_docs: list[Document],
    doc: Document,
    mapped_parent_id: str | None,
) -> Document | None:
    if doc.doc_type != DocType.folder:
        return None
    for candidate in winner_docs:
        if (
            candidate.doc_type == doc.doc_type
            and candidate.name == doc.name
            and candidate.parent_id == mapped_parent_id
        ):
            return candidate
    return None


def _unique_destination_rel_path(
    winner_root: Path,
    rel_path: str,
    loser_label: str,
) -> str:
    original = Path(rel_path)
    stem = original.stem
    suffix = original.suffix
    counter = 0
    while True:
        suffix_part = f".from-{loser_label}" if counter == 0 else f".from-{loser_label}-{counter}"
        candidate = original.with_name(f"{stem}{suffix_part}{suffix}")
        if not (winner_root / candidate).exists():
            return nfc_path(candidate.as_posix())
        counter += 1


def _copy_file_between_libraries(
    loser_root: Path,
    winner_root: Path,
    source_rel_path: str,
    target_rel_path: str,
) -> None:
    source = loser_root / source_rel_path
    if not source.exists():
        raise FileNotFoundError(f"merge source file missing: {source}")
    target = winner_root / target_rel_path
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(source, target)


def _unique_premerge_path(loser: Path) -> Path:
    ts = utc_now().strftime("%Y%m%d_%H%M%S")
    base = loser.with_name(f"{loser.name}.premerge-{ts}")
    candidate = base
    counter = 1
    while candidate.exists():
        candidate = loser.with_name(f"{loser.name}.premerge-{ts}-{counter}")
        counter += 1
    return candidate


class UnicodeLibraryMergeParams(BaseModel):
    left_path: str
    right_path: str


def _write_merge_journal(
    winner_path: Path,
    *,
    winner_original: Path,
    loser_original: Path,
    loser_renamed: Path,
    winner_snapshot_id: str,
    loser_snapshot_id: str,
    dispositions: list[dict],
) -> str:
    journal_dir = winner_path / "storage" / "merge-journals"
    journal_dir.mkdir(parents=True, exist_ok=True)
    journal_path = journal_dir / f"{utc_now().strftime('%Y%m%d_%H%M%S')}-{uuid4().hex[:8]}.json"
    journal_path.write_text(
        json.dumps(
            {
                "winner_original_path": str(winner_original),
                "winner_path": str(winner_path),
                "loser_original_path": str(loser_original),
                "loser_renamed_path": str(loser_renamed),
                "winner_snapshot_id": winner_snapshot_id,
                "loser_snapshot_id": loser_snapshot_id,
                "dispositions": dispositions,
            },
            indent=2,
            sort_keys=True,
        ),
        encoding="utf-8",
    )
    return str(journal_path)


def _snapshot_initiator_for_actor(actor: str | None) -> str:
    return actor if actor in {"user", "ai", "system"} else "system"


def _fingerprint_payload(payload: dict[str, object]) -> str:
    return json.dumps(payload, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def _mapped_unique_ids(values: list[str], id_map: dict[str, str]) -> list[str]:
    mapped: list[str] = []
    for value in values:
        target = id_map.get(value, value)
        if target not in mapped:
            mapped.append(target)
    return mapped


def _annotation_scope_matches_document(
    annotation: Annotation,
    document_ids: set[str],
) -> bool:
    return any(
        value in document_ids
        for value in (annotation.document_id, annotation.page_id, annotation.folder_id)
        if value
    )


def _note_scope_matches_document(note: Note, document_ids: set[str]) -> bool:
    return any(
        value in document_ids
        for value in [note.page_id, note.folder_id, *(note.linked_document_ids or [])]
        if value
    )


def _normalized_entity_payload(
    entity: KnowledgeEntity,
    *,
    document_id_map: dict[str, str],
) -> dict[str, object]:
    payload = entity.model_dump(mode="json")
    payload.pop("id", None)
    payload.pop("created_at", None)
    payload.pop("updated_at", None)
    payload["parent_id"] = document_id_map.get(entity.parent_id, entity.parent_id)
    payload["source_document_ids"] = _mapped_unique_ids(
        payload.get("source_document_ids") or [],
        document_id_map,
    )
    return payload


def _normalized_note_payload(
    note: Note,
    *,
    document_id_map: dict[str, str],
    entity_id_map: dict[str, str],
    note_id_map: dict[str, str],
) -> dict[str, object]:
    payload = note.model_dump(mode="json")
    payload.pop("id", None)
    payload.pop("created_at", None)
    payload.pop("updated_at", None)
    payload["page_id"] = document_id_map.get(note.page_id, note.page_id)
    payload["folder_id"] = document_id_map.get(note.folder_id, note.folder_id)
    payload["linked_document_ids"] = _mapped_unique_ids(
        payload.get("linked_document_ids") or [],
        document_id_map,
    )
    payload["linked_entity_ids"] = _mapped_unique_ids(
        payload.get("linked_entity_ids") or [],
        entity_id_map,
    )
    payload["linked_note_ids"] = _mapped_unique_ids(
        payload.get("linked_note_ids") or [],
        note_id_map,
    )
    return payload


def _normalized_annotation_payload(
    annotation: Annotation,
    *,
    document_id_map: dict[str, str],
    entity_id_map: dict[str, str],
    note_id_map: dict[str, str],
) -> dict[str, object]:
    payload = annotation.model_dump(mode="json")
    payload.pop("id", None)
    payload.pop("created_at", None)
    payload.pop("updated_at", None)
    payload["document_id"] = document_id_map.get(annotation.document_id, annotation.document_id)
    payload["page_id"] = document_id_map.get(annotation.page_id, annotation.page_id)
    payload["folder_id"] = document_id_map.get(annotation.folder_id, annotation.folder_id)
    payload["linked_entity_ids"] = _mapped_unique_ids(
        payload.get("linked_entity_ids") or [],
        entity_id_map,
    )
    payload["linked_note_ids"] = _mapped_unique_ids(
        payload.get("linked_note_ids") or [],
        note_id_map,
    )
    return payload


def _merge_library_documents_and_files(
    *,
    winner_path: Path,
    loser_path: Path,
) -> tuple[list[dict], dict[str, str]]:
    winner_db = Database(winner_path / "fichero.duckdb")
    loser_db = Database(loser_path / "fichero.duckdb")
    dispositions: list[dict] = []
    try:
        winner_docs = winner_db.all(Document)
        loser_docs = loser_db.all(Document)
        winner_docs_by_id = {doc.id: doc for doc in winner_docs}
        identity_index: dict[tuple[str, str], Document] = {}
        for doc in winner_docs:
            checksum = _file_checksum(doc, winner_path)
            rel_path = _relative_file_path(doc)
            if checksum is None or rel_path is None:
                continue
            identity_index[(checksum, rel_path)] = doc
            original_rel_path = _provenance_original_rel_path(doc)
            if original_rel_path is not None:
                identity_index[(checksum, original_rel_path)] = doc
        path_index: dict[str, list[Document]] = defaultdict(list)
        for doc in winner_docs:
            rel_path = _relative_file_path(doc)
            if rel_path is not None:
                path_index[rel_path].append(doc)

        loser_docs_by_id = {doc.id: doc for doc in loser_docs}
        id_map: dict[str, str] = {}
        for doc in sorted(loser_docs, key=lambda row: _document_depth(row, loser_docs_by_id)):
            mapped_parent_id = id_map.get(doc.parent_id) if doc.parent_id else None
            folder_match = _folder_match(winner_docs, doc, mapped_parent_id)
            if folder_match is not None:
                id_map[doc.id] = folder_match.id
                dispositions.append(
                    {
                        "source_document_id": doc.id,
                        "result_document_id": folder_match.id,
                        "disposition": "dedup_folder",
                    }
                )
                continue

            rel_path = _relative_file_path(doc)
            checksum = _file_checksum(doc, loser_path)
            if rel_path is not None and checksum is not None:
                identical = identity_index.get((checksum, rel_path))
                if identical is not None:
                    id_map[doc.id] = identical.id
                    dispositions.append(
                        {
                            "source_document_id": doc.id,
                            "result_document_id": identical.id,
                            "disposition": "dedupe_identical",
                            "relative_path": rel_path,
                            "checksum": checksum,
                        }
                    )
                    continue

            copied = doc.model_copy(deep=True)
            copied.id = uuid4().hex
            copied.parent_id = mapped_parent_id
            copied.metadata = dict(copied.metadata or {})
            disposition = "copy_document_only"

            if rel_path is not None and checksum is not None:
                target_rel_path = rel_path
                if path_index.get(rel_path):
                    target_rel_path = _unique_destination_rel_path(
                        winner_path,
                        rel_path,
                        loser_path.stem.replace(".fichero", ""),
                    )
                    disposition = "keep_both_conflicting_path"
                else:
                    disposition = "copy_with_file"
                _copy_file_between_libraries(
                    loser_path,
                    winner_path,
                    rel_path,
                    target_rel_path,
                )
                copied.path = target_rel_path
                copied.metadata["merge_provenance"] = {
                    "merged_from_library": str(loser_path),
                    "original_relative_path": rel_path,
                    "merged_relative_path": target_rel_path,
                }
                identity_index[(checksum, target_rel_path)] = copied
                identity_index[(checksum, rel_path)] = copied
                path_index[target_rel_path].append(copied)

            winner_db.save(copied)
            winner_docs.append(copied)
            winner_docs_by_id[copied.id] = copied
            id_map[doc.id] = copied.id
            dispositions.append(
                {
                    "source_document_id": doc.id,
                    "result_document_id": copied.id,
                    "disposition": disposition,
                    "relative_path": copied.path,
                    "checksum": checksum,
                }
            )
        return dispositions, id_map
    finally:
        winner_db.close()
        loser_db.close()


def _merge_library_knowledge_sidecars(
    *,
    winner_path: Path,
    loser_path: Path,
    document_id_map: dict[str, str],
) -> list[dict]:
    winner_db = Database(winner_path / "fichero.duckdb")
    loser_db = Database(loser_path / "fichero.duckdb")
    dispositions: list[dict] = []
    try:
        carried_document_ids = set(document_id_map)

        winner_entities = winner_db.all(KnowledgeEntity)
        winner_entity_index = {
            _fingerprint_payload(
                _normalized_entity_payload(
                    entity,
                    document_id_map={},
                )
            ): entity
            for entity in winner_entities
        }
        loser_entities = [
            entity
            for entity in loser_db.all(KnowledgeEntity)
            if any(doc_id in carried_document_ids for doc_id in (entity.source_document_ids or []))
        ]
        entity_id_map: dict[str, str] = {}
        for entity in loser_entities:
            payload = _normalized_entity_payload(
                entity,
                document_id_map=document_id_map,
            )
            if not payload["source_document_ids"]:
                continue
            existing = winner_entity_index.get(_fingerprint_payload(payload))
            if existing is not None:
                entity_id_map[entity.id] = existing.id
                dispositions.append(
                    {
                        "record_type": "entity",
                        "source_entity_id": entity.id,
                        "result_entity_id": existing.id,
                        "disposition": "dedupe_identical",
                    }
                )
                continue
            copied = entity.model_copy(deep=True)
            copied.id = uuid4().hex
            copied.parent_id = payload["parent_id"]
            copied.source_document_ids = payload["source_document_ids"]
            winner_db.save(copied)
            entity_id_map[entity.id] = copied.id
            winner_entity_index[_fingerprint_payload(payload)] = copied
            dispositions.append(
                {
                    "record_type": "entity",
                    "source_entity_id": entity.id,
                    "result_entity_id": copied.id,
                    "disposition": "copy_entity",
                }
            )

        winner_notes = winner_db.all(Note)
        winner_note_index = {
            _fingerprint_payload(
                _normalized_note_payload(
                    note,
                    document_id_map={},
                    entity_id_map={},
                    note_id_map={},
                )
            ): note
            for note in winner_notes
        }
        loser_notes = [
            note
            for note in loser_db.all(Note)
            if _note_scope_matches_document(note, carried_document_ids)
        ]
        provisional_note_ids = {note.id: uuid4().hex for note in loser_notes}
        note_id_map: dict[str, str] = {}
        notes_to_copy: list[tuple[Note, str]] = []
        for note in loser_notes:
            payload = _normalized_note_payload(
                note,
                document_id_map=document_id_map,
                entity_id_map=entity_id_map,
                note_id_map={**provisional_note_ids, **note_id_map},
            )
            existing = winner_note_index.get(_fingerprint_payload(payload))
            if existing is not None:
                note_id_map[note.id] = existing.id
                dispositions.append(
                    {
                        "record_type": "note",
                        "source_note_id": note.id,
                        "result_note_id": existing.id,
                        "disposition": "dedupe_identical",
                    }
                )
                continue
            note_id_map[note.id] = provisional_note_ids[note.id]
            notes_to_copy.append((note, provisional_note_ids[note.id]))

        for note, target_id in notes_to_copy:
            payload = _normalized_note_payload(
                note,
                document_id_map=document_id_map,
                entity_id_map=entity_id_map,
                note_id_map=note_id_map,
            )
            copied = note.model_copy(deep=True)
            copied.id = target_id
            copied.page_id = payload["page_id"]
            copied.folder_id = payload["folder_id"]
            copied.linked_document_ids = payload["linked_document_ids"]
            copied.linked_entity_ids = payload["linked_entity_ids"]
            copied.linked_note_ids = payload["linked_note_ids"]
            winner_db.save(copied)
            winner_note_index[_fingerprint_payload(payload)] = copied
            dispositions.append(
                {
                    "record_type": "note",
                    "source_note_id": note.id,
                    "result_note_id": copied.id,
                    "disposition": "copy_note",
                }
            )

        winner_annotations = winner_db.all(Annotation)
        winner_annotation_index = {
            _fingerprint_payload(
                _normalized_annotation_payload(
                    annotation,
                    document_id_map={},
                    entity_id_map={},
                    note_id_map={},
                )
            ): annotation
            for annotation in winner_annotations
        }
        for annotation in loser_db.all(Annotation):
            if not _annotation_scope_matches_document(annotation, carried_document_ids):
                continue
            payload = _normalized_annotation_payload(
                annotation,
                document_id_map=document_id_map,
                entity_id_map=entity_id_map,
                note_id_map=note_id_map,
            )
            existing = winner_annotation_index.get(_fingerprint_payload(payload))
            if existing is not None:
                dispositions.append(
                    {
                        "record_type": "annotation",
                        "source_annotation_id": annotation.id,
                        "result_annotation_id": existing.id,
                        "disposition": "dedupe_identical",
                    }
                )
                continue
            copied = annotation.model_copy(deep=True)
            copied.id = uuid4().hex
            copied.document_id = payload["document_id"]
            copied.page_id = payload["page_id"]
            copied.folder_id = payload["folder_id"]
            copied.linked_entity_ids = payload["linked_entity_ids"]
            copied.linked_note_ids = payload["linked_note_ids"]
            winner_db.save(copied)
            winner_annotation_index[_fingerprint_payload(payload)] = copied
            dispositions.append(
                {
                    "record_type": "annotation",
                    "source_annotation_id": annotation.id,
                    "result_annotation_id": copied.id,
                    "disposition": "copy_annotation",
                }
            )

        return dispositions
    finally:
        winner_db.close()
        loser_db.close()


@action(
    "library.unicode_merge",
    UnicodeLibraryMergeParams,
    domains=["library"],
    atomic=False,
    owner_only=True,
    owner_scope="app",
)
def _action_unicode_merge_library(
    db: Database,
    params: UnicodeLibraryMergeParams,
    ctx: ActionContext,
) -> tuple[dict[str, object], ChangeSpec]:
    left = Path(params.left_path).expanduser()
    right = Path(params.right_path).expanduser()
    if left == right or not left.exists() or not right.exists():
        result = {
            "status": "noop",
            "reason": "library pair is no longer mergeable",
            "left_path": str(left),
            "right_path": str(right),
        }
        return result, ChangeSpec(
            domains=["library"],
            target_ids=[str(left), str(right)],
            before={"status": "mergeable-check"},
            after=result,
            emit_type=None,
        )

    winner_path, loser_path = _choose_merge_winner(left, right)
    winner_snapshot = snapshot_library(
        str(winner_path),
        reason=f"pre-merge snapshot vs {loser_path.name}",
        initiator=_snapshot_initiator_for_actor(ctx.actor),
        include_files=True,
    )
    loser_snapshot = snapshot_library(
        str(loser_path),
        reason=f"pre-merge snapshot into {winner_path.name}",
        initiator=_snapshot_initiator_for_actor(ctx.actor),
        include_files=True,
    )

    document_dispositions, document_id_map = _merge_library_documents_and_files(
        winner_path=winner_path,
        loser_path=loser_path,
    )
    sidecar_dispositions = _merge_library_knowledge_sidecars(
        winner_path=winner_path,
        loser_path=loser_path,
        document_id_map=document_id_map,
    )
    dispositions = [*document_dispositions, *sidecar_dispositions]
    db_manager.close_database(str(winner_path))
    db_manager.close_database(str(loser_path))

    loser_renamed = _unique_premerge_path(loser_path)
    os.replace(loser_path, loser_renamed)
    loser_registry_path = str(Path(nfc_path(str(loser_path))).resolve())
    for row in db.query(KnownLibrary, path=loser_registry_path):
        db.delete(row)

    journal_path = _write_merge_journal(
        winner_path,
        winner_original=winner_path,
        loser_original=loser_path,
        loser_renamed=loser_renamed,
        winner_snapshot_id=winner_snapshot.id,
        loser_snapshot_id=loser_snapshot.id,
        dispositions=dispositions,
    )
    result = {
        "status": "merged",
        "winner_path": str(winner_path),
        "loser_original_path": str(loser_path),
        "loser_renamed_path": str(loser_renamed),
        "winner_snapshot_id": winner_snapshot.id,
        "loser_snapshot_id": loser_snapshot.id,
        "journal_path": journal_path,
        "dispositions": dispositions,
    }
    return result, ChangeSpec(
        domains=["library"],
        target_ids=[str(winner_path), str(loser_path)],
        before={
            "left_path": str(left),
            "right_path": str(right),
        },
        after=result,
        emit_type=None,
    )


def get_global_database() -> Database:
    """FastAPI dependency: return the engine's GLOBAL library database.

    The known-library registry is app-wide, not scoped to any one library,
    so it lives in the global library package (``global.fichero``) and is
    reachable with no ``X-Fichero-Library-Path`` header. The package and its
    DuckDB file are created on first access by the DatabaseManager.
    """
    return db_manager.get_database(str(settings.global_library_path), create=True)


def _caller_is_engine_owner(request: Request) -> bool:
    """Loopback + the bootstrap token -- the owner, ruled (#5464). With auth disabled (tests only)
    a loopback caller stands in. A paired device or a remote session is never this."""
    if getattr(request.state, "bootstrap_auth", False) is True:
        return True
    from fichero_server.api.auth import _is_loopback_request
    from fichero_server.api.main import _auth_enabled

    try:
        return not _auth_enabled() and _is_loopback_request(request)
    except AttributeError:
        return False  # fail closed: a request whose origin can't be read is never the owner


# #5464: the owner's allowance survives an engine restart. The app does not always register its
# open projects again after a restart, so the in-memory allowance alone left an open project
# refused (403 failed_check=roots) on every poll. Persisted in the global DB's
# `owner_opened_packages` table, written ONLY by the owner branch of `add_known_library`; a plain
# `known_libraries` row (a legacy one, a paired device's) never counts.
_OWNER_OPENED_LOADED = False
_OWNER_OPENED_LOAD_LOCK = threading.Lock()


def _persist_owner_opened_package(db: Database, stored_path: str) -> None:
    try:
        owner_grants.add_opened_package(db, stored_path)
    except Exception as exc:  # still allowed for this process; just not after a restart
        logger.warning("Could not persist owner-opened package %s: %s", stored_path, exc)


def load_owner_opened_packages(db: Database) -> int:
    """Note every persisted owner-opened package that is still registered. Returns how many.

    Fail closed: a row whose package no longer resolves to exactly its stored path (moved, deleted,
    replaced by a symlink) or is no ``.fichero`` directory is skipped by ``note_owner_opened_package``
    or the exact-path check here; a package no longer in the registry is skipped too.
    """
    noted = 0
    for stored_path in owner_grants.opened_packages(db):
        if not db.query(KnownLibrary, path=stored_path):
            continue
        try:
            exact = nfc_path(str(Path(stored_path).resolve())) == stored_path
        except (OSError, RuntimeError, ValueError):
            exact = False
        if not exact:
            continue
        noted += note_owner_opened_package(stored_path)
    return noted


def ensure_owner_opened_packages_loaded() -> None:
    """Load the persisted owner allowance once per process, on the first roots-check miss."""
    global _OWNER_OPENED_LOADED
    if _OWNER_OPENED_LOADED:
        return
    with _OWNER_OPENED_LOAD_LOCK:
        if _OWNER_OPENED_LOADED:
            return
        try:
            db = get_global_database()
            count = load_owner_opened_packages(db)
            folders = load_owner_granted_folders(db)
        except Exception as exc:  # fail closed: nothing loaded, retried on the next miss
            logger.warning("Could not load owner-opened packages: %s", exc)
            return
        _OWNER_OPENED_LOADED = True
        logger.info(
            "Loaded %d owner-opened package(s) and %d owner-granted folder(s) from the global registry",
            count, folders,
        )


# #5484: a folder the owner picked in the app's own panel (setup › Add a Folder…, File › Import…)
# is allowed, with everything under it, and stays allowed after a restart. Same mechanism as the
# owner-opened packages above: written only for the owner (by POST /api/sandbox/security-scoped-
# access on an unsandboxed engine), loaded back once per process by the loader above.


def persist_owner_granted_folder(db: Database, key: str) -> None:
    """Remember one folder the owner picked (``key`` is its resolved path)."""
    try:
        owner_grants.add_granted_folder(db, key)
    except Exception as exc:  # still allowed for this process; just not after a restart
        logger.warning("Could not persist owner-granted folder %s: %s", key, exc)


def load_owner_granted_folders(db: Database) -> int:
    """Note every persisted owner-granted folder that still resolves to exactly itself.

    Fail closed: a folder since deleted, moved, replaced by a symlink, or that the system-folder
    rule now refuses is skipped.
    """
    noted = 0
    for stored_path in owner_grants.granted_folders(db):
        try:
            if owner_folder_grant_key(stored_path) != stored_path:
                continue  # it now resolves elsewhere (moved, or a symlink planted in its place)
            note_owner_granted_folder(stored_path)
        except (OwnerFolderGrantRefused, OSError, RuntimeError, ValueError):
            continue
        noted += 1
    return noted


set_owner_grant_loader(ensure_owner_opened_packages_loaded)


@router.get("/registry", response_model=LibraryRegistryResponse)
def list_known_libraries(
    db: Database = Depends(get_global_database),
) -> LibraryRegistryResponse:
    """List all known libraries in the global registry.

    Returns libraries sorted by last_accessed descending, with most
    recently accessed libraries first for CLI "recent" list UX.
    """
    try:
        libraries = db.all(KnownLibrary)
        # Sort by last_accessed descending (most recent first)
        libraries = sorted(
            libraries,
            key=lambda lib: lib.last_accessed or utc_now(),
            reverse=True,
        )
        return LibraryRegistryResponse(libraries=libraries, count=len(libraries))
    except Exception as e:
        logger.error("Failed to list known libraries: %s", e)
        raise HTTPException(status_code=500, detail=str(e)) from e


def _library_display_name(library: KnownLibrary) -> str:
    """The name the sidebar shows: the registered name, else the package's name without `.fichero`."""
    # A name kept with its package's extension ("Test 14.fichero", owner 2026-10-24) is shown, and matched, without it.
    stem = library.name.strip() if library.name and library.name.strip() else Path(library.path).name
    return stem[: -len(".fichero")] if stem.lower().endswith(".fichero") else stem


@router.get(
    "/registry/resolve",
    response_model=KnownLibrary,
    summary="Resolve Known Library",
)
def resolve_known_library(
    name: str,
    db: Database = Depends(get_global_database),
) -> KnownLibrary:
    """The one known project called `name`, so a client can open a project by the name a person sees
    rather than its .fichero path (#5567).

    Matches a registered path exactly first, then the shown name ignoring case. No match is a 404
    naming the known projects; two projects with that name is a 409 naming their paths.
    """
    wanted = nfc_path(name.strip())
    libraries = db.all(KnownLibrary)
    by_path = [lib for lib in libraries if nfc_path(lib.path) == nfc_path(str(Path(wanted).expanduser()))]
    if by_path:
        return by_path[0]
    matches = [lib for lib in libraries if nfc_path(_library_display_name(lib)).casefold() == wanted.casefold()]
    if len(matches) == 1:
        return matches[0]
    if not matches:
        known = sorted(_library_display_name(lib) for lib in libraries)
        raise HTTPException(status_code=404, detail=f"No known project is called {name!r}. Known: {known}")
    raise HTTPException(
        status_code=409,
        detail=f"{len(matches)} known projects are called {name!r}; open one by its path: "
        f"{sorted(lib.path for lib in matches)}",
    )


@router.get("/registry/open", response_model=OpenLibraryHandlesResponse)
def list_open_libraries() -> OpenLibraryHandlesResponse:
    """List the library connections currently open in the backend.

    Unlike ``GET /registry``, this is not persisted state: it is a lock-safe
    snapshot of the handles currently held by ``DatabaseManager``.
    """
    from fichero_server.db.volume_kind import volume_kind  # lazy: off the app import (#8119)
    libraries = []
    for path in db_manager.open_library_paths():
        kind, warning = volume_kind(path)
        libraries.append(
            OpenLibraryHandle(
                id=path, path=path, synced_host=host_to_ask(Path(path)), volume_kind=kind, volume_warning=warning
            )
        )
    return OpenLibraryHandlesResponse(libraries=libraries, count=len(libraries))


class ReleaseRefused(Exception):
    """A project cannot be released now; the message says why, in words (#5563)."""


@action("library.release", ReleaseLibraryParams, domains=["library"], atomic=False, owner_only=True, owner_scope="app")
def _action_release_library(
    db: Database,
    params: ReleaseLibraryParams,
    ctx: ActionContext,
) -> tuple[dict[str, object], ChangeSpec]:
    """Release a project (#5563): close the engine's connection to it and stop its background work
    (its job threads, its conversion), and leave it REGISTERED -- it stays in the app's sidebar and in
    `GET /api/registry`, and any later request naming it opens it again as before (its waiting jobs
    carry on). Unlike `DELETE /api/registry/{path}`, nothing is unregistered and no owner allowance
    is withdrawn.

    Never OPENS the project to release it: a project with no connection is `not_open`, nothing
    stopped. Opening it would start the very work a release stops (the conversion, the job resume,
    #5562). Refused while a workflow run or batch is live in it: a run has no stop at a page
    boundary and would reopen the project to record its next step."""
    from fichero_server.db.paths import is_global_library_package
    from fichero_server.maintenance import conversion_on_open

    stored_path = nfc_path(str(Path(nfc_path(params.path)).expanduser().resolve()))
    if is_global_library_package(stored_path):
        raise ReleaseRefused("The engine's global library is not a project; it is never released.")
    key = db_manager._cache_key(stored_path)
    registered = bool(db.query(KnownLibrary, path=stored_path))

    project = db_manager.open_database(key)  # a dict read: never opens
    if project is None:
        result = {"status": "not_open", "path": stored_path, "registered": registered,
                  "jobs_stopped": 0, "jobs_waiting": 0, "conversion_stopped": False}
    else:
        from fichero_server.execution import jobs

        runs, running, waiting = jobs.live_work(project)
        if runs:
            raise ReleaseRefused(
                f"{len(runs)} workflow run(s) are going in this project ({', '.join(runs[:3])}); "
                "stop them or let them finish, then release it."
            )
        conversion = conversion_on_open.running(key)
        db_manager.close_database(stored_path)  # stops the conversion, then the job threads, then closes
        result = {"status": "released", "path": stored_path, "registered": registered,
                  "jobs_stopped": running, "jobs_waiting": waiting, "conversion_stopped": conversion}
        logger.info("Released project %s: %d job(s) stopped, %d waiting, conversion stopped: %s",
                    stored_path, running, waiting, conversion)
    return result, ChangeSpec(
        domains=["library"],
        target_ids=[stored_path],
        before={"open": project is not None},
        after=result,
        emit_type=None,
    )


@router.post("/registry/release", response_model=ReleaseLibraryResponse)
def release_library(
    request: Request,
    body: ReleaseLibraryParams,
    db: Database = Depends(get_global_database),
) -> ReleaseLibraryResponse:
    """Release a project: close its connection and stop its background work; it stays registered.

    The engine closes its database connection for the project and stops the work it runs for it
    (derivative, embedding and other page jobs stop after the page in hand and wait for the next
    open; the background conversion stops at a page boundary). The project stays in the registry,
    so the app's sidebar keeps it, and opening it again works as before. Releasing a project with
    no open connection does nothing (`not_open`) and never opens it. Refused (409) while a workflow
    run or batch is going in it. Audited as `library.release` (#5563)."""
    try:
        result = registry.invoke(
            db,
            "library.release",
            body.model_dump(),
            ActionContext(actor=actor_from_request(request)),
        )
    except ReleaseRefused as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    return ReleaseLibraryResponse.model_validate(result.result)


@router.get("/registry/unicode-collisions", response_model=UnicodeLibraryCollisionResponse)
def list_unicode_library_collisions(
    db: Database = Depends(get_global_database),
) -> UnicodeLibraryCollisionResponse:
    """Report Unicode-normalization collisions across known libraries."""
    try:
        libraries = db.all(KnownLibrary)
        collisions = _detect_unicode_library_collisions(libraries)
        return UnicodeLibraryCollisionResponse(collisions=collisions, count=len(collisions))
    except Exception as e:
        logger.error("Failed to scan library Unicode collisions: %s", e)
        raise HTTPException(status_code=500, detail=str(e)) from e


@router.post("/registry/unicode-collisions/merge")
def confirm_unicode_library_merge(
    request: Request,
    body: UnicodeLibraryMergeParams,
    db: Database = Depends(get_global_database),
) -> dict[str, object]:
    """Explicit-confirm merge for a detected Unicode-collision pair."""
    if request.client and request.client.host not in {"127.0.0.1", "::1", "localhost", "testclient", "testserver"}:
        raise HTTPException(status_code=403, detail="loopback only")
    params = UnicodeLibraryMergeParams.model_validate(body)
    result = registry.invoke(
        db,
        "library.unicode_merge",
        params.model_dump(),
        ActionContext(actor=actor_from_request(request)),
    )
    return result.result


@router.post("/registry/add", response_model=KnownLibrary)
def add_known_library(
    request: Request,
    path: str,
    name: str | None = None,
    db: Database = Depends(get_global_database),
) -> KnownLibrary:
    """Add a library path to the global known-libraries registry.

    Args:
        path: Absolute path to the .fichero package (must be expanded already)
        name: Optional display name (defaults to package basename)
        db: Global registry database injected by FastAPI

    Returns:
        The KnownLibrary record that was created or updated.

    Raises:
        400: If path is invalid or not a .fichero package
        500: If database operation fails
    """
    # Validate path
    normalized_path = nfc_path(path)
    pkg_path = Path(normalized_path).expanduser().resolve()
    if not pkg_path.exists():
        raise HTTPException(status_code=400, detail=f"Path does not exist: {normalized_path}")

    # Verify it's a .fichero package
    if not pkg_path.name.endswith(".fichero"):
        raise HTTPException(
            status_code=400,
            detail="Path must be a .fichero package (directory ending in .fichero)",
        )
    # #6588: a dev engine neither registers nor opens the owner's real projects, whoever asks.
    from fichero_server.security.real_data_guard import library_refusal

    refused = library_refusal(pkg_path)
    if refused:
        raise HTTPException(status_code=403, detail=refused)

    try:
        # Check if already registered
        stored_path = nfc_path(str(pkg_path))
        existing = db.query(KnownLibrary, path=stored_path)
        if existing:
            # Update last_accessed
            lib = existing[0]
            lib.last_accessed = utc_now()
            db.save(lib)
            library = lib
        else:
            # Create new registration
            if name is None:
                name = Path(stored_path).name

            library = KnownLibrary(
                path=stored_path,
                name=nfc_path(name),
                added_at=utc_now(),
                last_accessed=utc_now(),
            )
            db.save(library)

        try:
            db_manager.get_database(stored_path)
        except Exception as exc:
            logger.warning("Library database open failed for %s: %s", pkg_path, exc)

        if _caller_is_engine_owner(request):
            # #5464: the app notes every project it opens here; its own engine must then serve it
            # wherever it lives. Owner only, exact package only (see note_owner_opened_package).
            if note_owner_opened_package(stored_path):
                _persist_owner_opened_package(db, stored_path)

        return library
    except Exception as e:
        logger.error("Failed to add known library: %s", e)
        raise HTTPException(status_code=500, detail=str(e)) from e


@router.post("/registry/update-access")
def update_library_access(
    path: str,
    db: Database = Depends(get_global_database),
) -> KnownLibrary:
    """Mark a library as accessed (update last_accessed timestamp).

    Used by CLI to track which libraries the user works with, enabling
    sorting by recency in list operations.

    Args:
        path: Absolute path to the .fichero package
        db: Global registry database injected by FastAPI

    Returns:
        The updated KnownLibrary record

    Raises:
        404: If the library is not in the registry
        500: If database operation fails
    """
    normalized_path = nfc_path(path)
    pkg_path = Path(normalized_path).expanduser().resolve()
    stored_path = nfc_path(str(pkg_path))

    try:
        # Close even for an already-removed row: close is the idempotent
        # lifecycle operation, while the registry is its persisted projection.
        db_manager.close_database(stored_path)
        existing = db.query(KnownLibrary, path=stored_path)
        if not existing:
            raise HTTPException(
                status_code=404,
                detail=f"Library not in registry: {normalized_path}",
            )

        library = existing[0]
        library.last_accessed = utc_now()
        db.save(library)
        return library
    except HTTPException:
        raise
    except Exception as e:
        logger.error("Failed to update library access: %s", e)
        raise HTTPException(status_code=500, detail=str(e)) from e


@router.delete("/registry/{library_path:path}", dependencies=[Depends(_require_owner_or_bootstrap)])
def remove_known_library(
    request: Request,
    library_path: str,
    db: Database = Depends(get_global_database),
) -> dict:
    """Remove a library from the global known-libraries registry.

    The library path is URL-encoded in the route param (handles spaces).
    Idempotent: removing a path that isn't registered is a no-op that still
    returns 200, so the SwiftUI "Close Library" action and the CLI can close
    a library without worrying about stale state.

    Args:
        library_path: URL-encoded absolute path to the .fichero package
        db: Global registry database injected by FastAPI

    Raises:
        500: If the database operation fails
    """
    # Decode the URL-encoded path (handles spaces and other reserved chars)
    path = nfc_path(unquote(library_path))
    pkg_path = Path(path).expanduser().resolve()
    stored_path = nfc_path(str(pkg_path))

    if _caller_is_engine_owner(request):
        forget_owner_opened_package(stored_path)

    try:
        if _caller_is_engine_owner(request):
            # Withdraw the persisted allowance too, so a restart does not bring it back. (Any
            # caller's removal of the registry row also withdraws it: loading needs both rows.)
            owner_grants.remove_opened_package(db, stored_path)
        db_manager.close_database(stored_path)
        existing = db.query(KnownLibrary, path=stored_path)
        if not existing:
            # Idempotent no-op — the library is already absent from the registry.
            logger.info("Library not in registry (no-op remove): %s", pkg_path)
            return {"status": "not_registered", "path": stored_path}

        for library in existing:
            db.delete(library)
        return {"status": "removed", "path": stored_path}
    except Exception as e:
        logger.error("Failed to remove known library: %s", e)
        raise HTTPException(status_code=500, detail=str(e)) from e
