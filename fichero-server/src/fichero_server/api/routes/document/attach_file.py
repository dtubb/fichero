"""Attach a file to a record that exists, or replace the one it has (#9374).

`POST /api/documents/{doc_id}/file` (the `import.upload_file` action with `attach_to`) puts the upload in the library and points the existing record at it. The
record keeps its id, so its name, metadata, note and links stay. Importing the file as a new document and
linking it with `copy_of` is a different act: it makes a second record.
"""

from __future__ import annotations

import logging
import tempfile
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from pydantic import BaseModel, Field

from fichero_server.actions.registry import ActionContext, ChangeSpec, registry
from fichero_server.api.auth import action_context
from fichero_server.api.errors import ErrorDetail
from fichero_server.api.main import get_library_database_for_write
from fichero_server.db import Database
from fichero_server.models import Document, DocType, FileType

# No prefix: `documents.router` includes this one, so the route is `/api/documents/{doc_id}/file`.
logger = logging.getLogger(__name__)
router = APIRouter()


class FileAttached(BaseModel):
    """The record as it is now, and the audit row the app takes back with Undo."""

    document: Document
    audit_id: str | None = Field(default=None, description="The audit row of the change; Undo takes it back.")


def upload_path_in_library(db: Database, ctx: ActionContext, raw_path: str) -> Path:
    """The file an upload action reads: inside the library package, or the route's own upload temp."""
    library_root = (Path(ctx.library_path) if ctx.library_path else Path(db.path).parent).resolve()
    file_path = Path(raw_path).expanduser()
    if not file_path.is_absolute():
        file_path = library_root / file_path
    try:
        file_path = file_path.resolve()
    except OSError as exc:
        raise HTTPException(status_code=400, detail=f"File not found: {raw_path}") from exc
    if not file_path.exists():
        raise HTTPException(status_code=400, detail=f"File not found: {raw_path}")
    if not file_path.is_file():
        raise HTTPException(status_code=400, detail=f"Not a file: {raw_path}")
    temp_root = Path(tempfile.gettempdir()).resolve()
    is_route_upload_temp = file_path.parent == temp_root and file_path.name.startswith("fichero_upload_")
    try:
        file_path.relative_to(library_root)
    except ValueError as exc:
        if not is_route_upload_temp:
            raise HTTPException(status_code=400, detail="Upload path must stay inside the library package") from exc
    return file_path


def attach_to_record(
    db: Database, doc: Document, file_path: Path, original_filename: str | None, package_path: Path
) -> tuple[dict, ChangeSpec]:
    """Copy `file_path` into the library and make it the record's file; a PDF's pages are made again from it.

    The pages of the file the record had are put in the Trash (Put Back returns them); the record's own
    fields are untouched except `path`, `file_type` and the file's keys in `metadata`.
    """
    from fichero_server.api.routes.document.documents import delete_document_impl
    from fichero_server.importers.ingest import (
        _TEXT_EXTRACTABLE, _copy_to_library, _create_pdf_page_children, _extract_file_metadata,
        _extract_text_content, detect_file_type,
    )

    if not original_filename:
        raise HTTPException(status_code=422, detail="the file needs a name")
    if doc.doc_type != DocType.file:
        raise HTTPException(status_code=422, detail=f"{doc.name!r} is a {doc.doc_type.value}, and only a file record holds a file")
    before = doc.model_dump(mode="json")
    dest = _copy_to_library(file_path, package_path)
    doc.file_type = detect_file_type(dest)
    try:
        doc.path = str(dest.relative_to(package_path))
    except ValueError:
        doc.path = str(dest)
    for key in ("file_size", "checksum", "mime_type", "text_extracted", "text_length", "text_extraction_error",
                "no_text_reason", "transcript_source", "source_path", "source_folder", "source_mtime"):
        doc.metadata.pop(key, None)
    doc.metadata.update({"ingest_mode": "copy", "source_filename": original_filename})
    _extract_file_metadata(doc, dest)
    for page in db.query(Document, parent_id=doc.id):
        if page.doc_type == DocType.page and page.deleted_at is None:
            delete_document_impl(db, page.id, actor="attach_file")
    if doc.file_type == FileType.pdf:
        _create_pdf_page_children(doc, dest, db)
    elif doc.file_type in _TEXT_EXTRACTABLE and not doc.page_content:
        try:
            _extract_text_content(doc, dest)
        except Exception as exc:  # noqa: BLE001 -- the file is attached; the failure is on the record, as an import keeps it
            logger.warning("Text extraction failed for %s: %s", dest, exc)
    db.save(doc)
    spec = ChangeSpec(
        domains=["document"],
        target_ids=[doc.id],
        before=before,
        after=doc.model_dump(mode="json"),
        emit_type="document.updated",
        document_ids=[doc.id],
    )
    return doc.model_dump(mode="json"), spec


@router.post(
    "/{doc_id}/file",
    summary="Attach a file to a record, or replace its file",
    response_model=FileAttached,
    responses={
        404: {"model": ErrorDetail, "description": "No such record."},
        422: {"model": ErrorDetail, "description": "The upload is empty or unnamed, or the record is a folder."},
    },
)
async def attach_document_file(
    doc_id: str,
    file: UploadFile = File(..., description="The file the record gets."),
    db: Database = Depends(get_library_database_for_write),
    ctx: ActionContext = Depends(action_context),
) -> Any:
    """`POST /api/documents/{doc_id}/file` — the record keeps its id, name, metadata, note and links; a
    PDF's pages are made again from the new file (the old pages go to the Trash)."""
    import asyncio

    from fichero_server.db.storage import UploadTooLargeError, save_uploaded_file

    name = Path(file.filename or "").name
    if not name or name.startswith("."):
        raise HTTPException(status_code=422, detail="the file needs a name")
    try:
        temp = await save_uploaded_file(file)
    except UploadTooLargeError as exc:
        raise HTTPException(status_code=413, detail=str(exc)) from exc
    try:
        if temp.stat().st_size == 0:
            raise HTTPException(status_code=422, detail=f"Empty upload refused: {name!r} contained no data")
        result = await asyncio.to_thread(
            registry.invoke, db, "import.upload_file",
            {"path": str(temp), "original_filename": name, "attach_to": doc_id}, ctx,
        )
        return FileAttached(document=Document.model_validate(result.result), audit_id=result.audit_id)
    finally:
        temp.unlink(missing_ok=True)
