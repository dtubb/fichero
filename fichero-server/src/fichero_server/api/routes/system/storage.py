"""
Storage Routes

Thumbnail and file serving endpoints.
"""

import asyncio
import threading
import logging
import os
from fichero_server.api.routes.auth.accounts import _require_owner_or_bootstrap  # an app-wide or whole-library act: the owner's (#6320)
from fichero_server.core.timeutil import utc_now
from pathlib import Path
from urllib.parse import quote

from fastapi import APIRouter, BackgroundTasks, HTTPException, Depends, Query
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel

from fichero_server.db import Database
from fichero_server.db.app import get_app_db
from fichero_server.api.change_stream import emit_change
from fichero_server.api.library_header import require_library_path
from fichero_server.api.main import get_library_database, get_library_database_for_write
from fichero_server.models import (
    ActionAudit,
    Document,
    LibrarySnapshot,
    SnapshotInitiatorType,
)
from fichero_server.core.perf import perf_span
from fichero_server.db.storage import (
    snapshot_library,
    list_snapshots,
    restore_snapshot,
    delete_snapshot,
)
from fichero_server.db.storage_snapshots import SnapshotBusy  # after `storage`: it imports this module

logger = logging.getLogger(__name__)
router = APIRouter()


class DocumentDebugResponse(BaseModel):
    doc_id: str
    doc_name: str
    doc_path: str | None
    doc_path_exists: bool
    package_path: str
    package_exists: bool
    resolved_source: str | None
    source_exists: bool
    expected_thumb_path: str
    thumb_exists: bool
    cwd: str
    metadata: dict


class NotFoundResponse(BaseModel):
    detail: str
    reason: str | None = None  # the image routes: why the original cannot be read (`media.image_reason`)


NOT_GENERATED_YET = "not_generated_yet"
NO_PICTURE = "no_picture"
_NO_PICTURE_WORDS = (NO_PICTURE, "the original can be read but no picture could be made from it")


def _original_unavailable(
    doc: Document, bare: str, db: Database, when_readable: tuple[str, str] | None = None
) -> JSONResponse:
    """The 404 for a picture that could not be served. Blocking (file system calls): call it with `asyncio.to_thread`.
    When `resolve_source` finds the document's source (or, for a PDF page, its parent's) the cause is not the original
    and the 404 is bare, or carries `when_readable` (code, words) if given; otherwise `detail` adds the words and
    `reason` the code (`media.image_reason`)."""
    from fichero_server.db.storage import resolve_source
    from fichero_server.media import image_reason

    try:
        found = resolve_source(image_reason.owner_of_source(doc, db), library_root=db.path.parent)
    except (OSError, ValueError, RuntimeError):
        found = None
    if found:
        if when_readable:
            code, words = when_readable
            return JSONResponse(status_code=404, content={"detail": f"{bare}: {words}", "reason": code})
        return JSONResponse(status_code=404, content={"detail": bare})
    code, words = image_reason.classify_image_unavailable(doc, db.path.parent, db)
    return JSONResponse(status_code=404, content={"detail": f"{bare}: {words}", "reason": code})


def _record_snapshot_audit(
    *,
    action_name: str,
    actor: str,
    library_path: str,
    params: dict,
    after: dict | None = None,
) -> ActionAudit:
    audit = ActionAudit(
        action_name=action_name,
        actor=actor,
        target_ids=[library_path],
        params=params,
        after=after,
        created_at=utc_now(),
    )
    get_app_db().save_action_audit(audit)
    return audit


def _emit_snapshot_change(library_path: str, *, event_type: str, actor: str) -> None:
    emit_change(
        library_path,
        type=event_type,
        actor=actor,
        origin_user=actor,
    )


def _normalize_document_id(doc_id: str) -> str:
    """Accept both bare ids and ``doc:``-prefixed sidebar ids."""
    return doc_id.removeprefix("doc:")


def _document_or_404(db: Database, doc_id: str) -> Document:
    normalized_id = _normalize_document_id(doc_id)
    # get_committed, not get (#4523): these GET paths must answer while an
    # ingest writer holds the transaction gate — to_thread moved the 2026-08-09
    # block off the event loop, but the thread still QUEUED on the gate, and a
    # long import turned cached-thumbnail requests into deadlineExceeded. The
    # committed snapshot is exactly what a visual-asset lookup wants; a doc
    # mid-ingest (uncommitted) 404s now and loads on the client's retry.
    doc = db.get_committed(Document, normalized_id)
    if not doc:
        raise HTTPException(status_code=404, detail=f"Document not found: {doc_id}")
    return doc


def _picture_document_or_404(db: Database, doc_id: str) -> Document:
    """The document whose picture stands for ``doc_id``: itself, or a group's first page (#5570).

    A group (``DocType.group``, a letter of several pages) has no file of its own, so its
    thumbnail and display image 404'd and every surface drew a broken image. Its picture is its
    first page, by the group's order (sort_order, then name), followed down through nested groups.
    """
    from fichero_server.models import DocType
    from fichero_server.core.naturalsort import natural_key

    doc = _document_or_404(db, doc_id)
    seen = {doc.id}
    while doc.doc_type == DocType.group:
        pages = [
            page
            for page in db.query_committed(Document, parent_id=doc.id)
            if page.deleted_at is None and page.id not in seen
        ]
        if not pages:
            break
        doc = min(pages, key=lambda page: (page.sort_order, natural_key(page.name)))
        seen.add(doc.id)
    return doc


#: Permits for generate-on-miss thumbnail work on request threads. Two keeps
#: interactive single requests instant while an import's miss-storm is shed to
#: the derivative stage (perf audit 2026-08-19).
_inline_thumbnail_permits = threading.BoundedSemaphore(2)


def _refresh_thumbnail_then_release(doc, package_path, db) -> None:
    """Make the current thumbnail after a stale one was served. The inline permit is taken here, without waiting, so a
    request dropped before this runs cannot lose one; with none free the refresh is skipped and the next request tries again."""
    from fichero_server.db.storage import ensure_thumbnail

    if not _inline_thumbnail_permits.acquire(blocking=False):
        return
    try:
        ensure_thumbnail(doc, package_path=package_path, db=db)
    finally:
        _inline_thumbnail_permits.release()


def _inline_content_disposition(filename: str) -> str:
    """Build a Content-Disposition header safe for non-ASCII filenames."""
    ascii_fallback = (
        filename.encode("ascii", "replace").decode("ascii").replace('"', "")
    )
    encoded_filename = quote(filename, safe="")
    return f"inline; filename=\"{ascii_fallback}\"; filename*=UTF-8''{encoded_filename}"


@router.get(
    "/thumbnail/{doc_id}",
    responses={
        200: {
            "content": {
                "image/jpeg": {"schema": {"type": "string", "format": "binary"}}
            },
            "description": "Thumbnail image bytes",
        },
        404: {"model": NotFoundResponse, "description": "Document or thumbnail not found"},
    },
)
async def get_thumbnail(
    doc_id: str,
    background_tasks: BackgroundTasks,
    db: Database = Depends(get_library_database),
    x_fichero_library_path: str = Depends(require_library_path),
):
    """
    Get thumbnail image for a document.

    Returns 404 if document not found or no thumbnail available.
    On a cache miss, also schedules generation of the companion display image
    so both formats exist after the first access (#2217).
    """
    with perf_span(
        "library.thumbnail.endpoint",
        logger=logger,
        doc_id=doc_id,
    ) as perf:
        package_path = Path(x_fichero_library_path)
        # OFF THE LOOP (2026-08-09): this sync `db.get` blocked the EVENT
        # LOOP on the DuckDB transaction gate whenever an ingest held it —
        # and a blocked loop stops /api/ingest/status (which touches no DB)
        # from answering at all. The measured 'engine frozen during import'
        # was THIS await-less read, not the ingest itself.
        doc = await asyncio.to_thread(_picture_document_or_404, db, doc_id)

        from fichero_server.db.storage import get_thumbnail, ensure_thumbnail, get_display, ensure_display

        thumb_path = await asyncio.to_thread(
            get_thumbnail, doc, package_path=package_path, db=db
        )
        perf["cache_state"] = "hit" if thumb_path else "miss"

        if not thumb_path:
            # A thumbnail request never waits on a run (#7117): when the current revision has none (an edit or a run moved
            # it) the last good one is served now and the current one is made after; a document whose thumbnail is being
            # made right now is shed like a storm, not queued behind the lock.
            from fichero_server.db.storage import last_good_thumbnail, thumbnail_is_being_made

            stale = await asyncio.to_thread(last_good_thumbnail, doc, package_path)
            being_made = await asyncio.to_thread(thumbnail_is_being_made, doc.id)
            if stale is not None:
                # The refresh (a background task) takes an inline permit itself, so a grid of stale pages cannot queue N jobs.
                if not being_made:
                    background_tasks.add_task(_refresh_thumbnail_then_release, doc, package_path, db)
                perf["cache_state"] = "stale"
                return FileResponse(stale, media_type="image/jpeg", headers={"Cache-Control": "no-cache"})
            if being_made:
                perf["cache_state"] = "shed"
                return JSONResponse(
                    status_code=404,
                    content={
                        "detail": "Thumbnail not yet generated: try again in a moment",
                        "reason": NOT_GENERATED_YET,
                    },
                )
        if not thumb_path:
            # BOUNDED inline generation (perf audit 2026-08-19): during an
            # import, thousands of concurrent misses each generated inline on
            # a request thread and starved the pool (avg 784ms, worst 60s).
            # A few permits keep the lazy generate-on-miss contract alive for
            # interactive singles; beyond them the storm fails fast — the
            # derivative stage announces each image and the clients retry.
            if _inline_thumbnail_permits.acquire(blocking=False):
                try:
                    thumb_path = await asyncio.to_thread(
                        ensure_thumbnail, doc, package_path=package_path, db=db
                    )
                finally:
                    _inline_thumbnail_permits.release()
            else:
                perf["cache_state"] = "shed"
                return JSONResponse(
                    status_code=404,
                    content={
                        "detail": "Thumbnail not yet generated: try again in a moment",
                        "reason": NOT_GENERATED_YET,
                    },
                )
            perf["cache_state"] = "generated" if thumb_path else "unavailable"
            # Warm the companion display image so both formats exist after the
            # first access — avoids the asymmetry where only the requested format
            # is created lazily (#2216/#2217).
            if thumb_path and not await asyncio.to_thread(get_display, doc, package_path, db=db):
                background_tasks.add_task(
                    asyncio.to_thread, ensure_display, doc,
                    package_path=package_path, db=db,
                )

        if not thumb_path or not thumb_path.exists():
            return await asyncio.to_thread(_original_unavailable, doc, "Thumbnail not available", db, _NO_PICTURE_WORDS)

        perf["thumbnail_path"] = thumb_path.name
        return FileResponse(
            thumb_path,
            media_type="image/jpeg",
            headers={"Cache-Control": "max-age=86400"},
        )


@router.get(
    "/display/{doc_id}",
    responses={
        200: {
            "content": {
                "image/jpeg": {"schema": {"type": "string", "format": "binary"}}
            },
            "description": "Display image bytes",
        },
        404: {"model": NotFoundResponse, "description": "Document or display image not found"},
    },
)
async def get_display_image(
    doc_id: str,
    background_tasks: BackgroundTasks,
    db: Database = Depends(get_library_database),
    x_fichero_library_path: str = Depends(require_library_path),
):
    """
    Get display-size image for a document.

    Larger than thumbnail, suitable for preview display.
    On a cache miss, also schedules generation of the companion thumbnail
    so both formats exist after the first access (#2216).
    """
    package_path = Path(x_fichero_library_path)
    # OFF THE LOOP — same event-loop-blocking read as the thumbnail route.
    doc = await asyncio.to_thread(_picture_document_or_404, db, doc_id)

    from fichero_server.db.storage import get_display, ensure_display, get_thumbnail, ensure_thumbnail

    # Try to get existing display image (with package path for library isolation)
    display_path = await asyncio.to_thread(get_display, doc, package_path, db=db)

    # If no display image, try to generate one
    if not display_path:
        display_path = await asyncio.to_thread(
            ensure_display, doc, package_path=package_path, db=db
        )
        # Warm the companion thumbnail so both formats exist after the first
        # access — avoids the asymmetry where only the requested format is
        # created lazily (#2216/#2217).
        if display_path and not await asyncio.to_thread(
            get_thumbnail, doc, package_path=package_path, db=db
        ):
            background_tasks.add_task(
                asyncio.to_thread, ensure_thumbnail, doc,
                package_path=package_path, db=db,
            )

    if not display_path or not display_path.exists():
        return await asyncio.to_thread(_original_unavailable, doc, "Display image not available", db, _NO_PICTURE_WORDS)

    return FileResponse(
        display_path,
        media_type="image/jpeg",
        headers={"Cache-Control": "max-age=86400"},
    )


@router.get(
    "/source/{doc_id}",
    responses={
        200: {
            "content": {
                "*/*": {"schema": {"type": "string", "format": "binary"}}
            },
            "description": "Original source file bytes",
            # Declared so the GENERATED client can read it (#3726). The handler has
            # always sent this header, but an undeclared response header is dropped
            # by swift-openapi-generator — which is why the Swift preview download
            # had to stay on raw URLSession to learn the file's real name.
            "headers": {
                "Content-Disposition": {
                    "description": (
                        "inline; filename=... (RFC 5987 filename* when non-ASCII). "
                        "The client names the cached preview file from this, and the "
                        "extension selects the QuickLook renderer."
                    ),
                    "schema": {"type": "string"},
                }
            },
        },
        404: {"model": NotFoundResponse, "description": "Document or source file not found"},
    },
)
async def get_source_file(
    doc_id: str,
    db: Database = Depends(get_library_database),
    x_fichero_library_path: str = Depends(require_library_path),
):
    """
    Get the original source file for a document.

    Returns 404 if source is not accessible (e.g., external file moved).
    """
    doc = _document_or_404(db, doc_id)

    from fichero_server.db.storage import resolve_source

    source_path = resolve_source(doc, library_root=db.path.parent)

    if not source_path:
        logger.warning(
            f"resolve_source returned None for doc {doc_id}: path={doc.path}, has_bookmark={bool(doc.metadata.get('bookmark'))}"
        )
        return await asyncio.to_thread(_original_unavailable, doc, "Source file not available", db)

    if not source_path.exists():
        logger.warning(f"Source path resolved but doesn't exist: {source_path}")
        return await asyncio.to_thread(_original_unavailable, doc, "Source file not available", db)

    # Determine media type from file extension
    suffix = source_path.suffix.lower()
    media_types = {
        # Images
        ".jpg": "image/jpeg",
        ".jpeg": "image/jpeg",
        ".png": "image/png",
        ".gif": "image/gif",
        ".webp": "image/webp",
        ".tiff": "image/tiff",
        ".tif": "image/tiff",
        ".bmp": "image/bmp",
        ".heic": "image/heic",
        ".svg": "image/svg+xml",
        # Documents
        ".pdf": "application/pdf",
        ".txt": "text/plain",
        ".md": "text/markdown",
        ".rtf": "application/rtf",
        ".html": "text/html",
        ".htm": "text/html",
        # Office
        ".doc": "application/msword",
        ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        ".xls": "application/vnd.ms-excel",
        ".xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        ".ppt": "application/vnd.ms-powerpoint",
        ".pptx": "application/vnd.openxmlformats-officedocument.presentationml.presentation",
        # Audio
        ".mp3": "audio/mpeg",
        ".wav": "audio/wav",
        ".aac": "audio/aac",
        ".m4a": "audio/mp4",
        ".flac": "audio/flac",
        ".ogg": "audio/ogg",
        # Video
        ".mp4": "video/mp4",
        ".mov": "video/quicktime",
        ".avi": "video/x-msvideo",
        ".mkv": "video/x-matroska",
        ".webm": "video/webm",
        # Ebooks
        ".epub": "application/epub+zip",
        ".mobi": "application/x-mobipocket-ebook",
    }
    media_type = media_types.get(suffix, "application/octet-stream")

    # Include RFC 5987 filename* to support Unicode names while keeping ASCII fallback.
    content_disposition = _inline_content_disposition(source_path.name)
    return FileResponse(
        source_path,
        media_type=media_type,
        headers={"Content-Disposition": content_disposition},
    )


@router.get("/stats")
async def storage_stats(
    x_fichero_library_path: str = Depends(require_library_path),
):
    """Get storage statistics for a library."""
    from fichero_server.db.storage import stats

    package_path = Path(x_fichero_library_path)
    return stats(package_path)


class RegenerateMissingResponse(BaseModel):
    generated: int
    skipped: int
    failed: int
    doc_ids: list[str]


@router.post("/regenerate-missing", response_model=RegenerateMissingResponse)
async def regenerate_missing_thumbnails(
    db: Database = Depends(get_library_database_for_write),
    x_fichero_library_path: str = Depends(require_library_path),
) -> RegenerateMissingResponse:
    """Regenerate thumbnails for all documents that are missing one.

    Scans the library for docs without a cached thumbnail and renders each
    one synchronously. Idempotent — already-cached thumbs are skipped.
    Returns counts of generated / skipped / failed docs (#2218).
    """
    from fichero_server.db.storage import get_thumbnail, ensure_thumbnail
    from fichero_server.models import Document

    package_path = Path(x_fichero_library_path)
    docs: list[Document] = await asyncio.to_thread(db.all, Document)

    generated_ids: list[str] = []
    skipped = 0
    failed = 0

    for doc in docs:
        if get_thumbnail(doc, package_path=package_path, db=db):
            skipped += 1
            continue
        try:
            result = await asyncio.to_thread(
                ensure_thumbnail, doc, package_path=package_path, db=db
            )
            if result:
                generated_ids.append(doc.id)
            else:
                skipped += 1
        except Exception:
            logger.exception("regenerate-missing: failed for doc %s", doc.id)
            failed += 1

    return RegenerateMissingResponse(
        generated=len(generated_ids),
        skipped=skipped,
        failed=failed,
        doc_ids=generated_ids,
    )


@router.get("/debug/{doc_id}")
async def debug_document_paths(
    doc_id: str,
    db: Database = Depends(get_library_database),
    x_fichero_library_path: str = Depends(require_library_path),
) -> DocumentDebugResponse:
    """Debug endpoint to check document paths and file access."""
    from fichero_server.db.storage import resolve_source, _thumb_path

    package_path = Path(x_fichero_library_path)
    doc = _document_or_404(db, doc_id)

    source_path = resolve_source(doc, library_root=db.path.parent)
    thumb_path = _thumb_path(doc.id, package_path)

    return DocumentDebugResponse(
        doc_id=doc.id,
        doc_name=doc.name,
        doc_path=doc.path,
        doc_path_exists=Path(doc.path).exists() if doc.path else False,
        package_path=str(package_path),
        package_exists=package_path.exists(),
        resolved_source=str(source_path) if source_path else None,
        source_exists=source_path.exists() if source_path else False,
        expected_thumb_path=str(thumb_path),
        thumb_exists=thumb_path.exists(),
        cwd=os.getcwd(),
        metadata=doc.metadata,
    )


# =============================================================================
# Library Snapshots
# =============================================================================


class SnapshotCreateResponse(BaseModel):
    snapshot: LibrarySnapshot


class SnapshotRestoreResponse(BaseModel):
    snapshot_id: str
    library_path: str
    duckdb_restored_path: str | None
    lance_restored_path: str | None
    before_restore_snapshot_id: str
    note: str


class SnapshotDeleteResponse(BaseModel):
    deleted: bool
    snapshot_id: str


class SnapshotListResponse(BaseModel):
    snapshots: list[LibrarySnapshot]
    total: int


def _stop_the_workers(library_path: str) -> int:
    """Stop every open job of the library a restore is about to overwrite; nothing is restarted
    (`safety.net.restore-stops-the-workers-first`, #5246). A library not open has no workers."""
    from fichero_server.db.manager import db_manager
    from fichero_server.execution import jobs

    if not db_manager.is_open(library_path):
        return 0
    return jobs.stop_everything(db_manager.get_database(library_path))


@router.post("/snapshots", dependencies=[Depends(_require_owner_or_bootstrap)], response_model=LibrarySnapshot, tags=["snapshots"])
async def create_snapshot(
    library_path: str = Query(..., description="Path to the .fichero package"),
    reason: str = Query(default="", description="Reason for the snapshot"),
    initiator: SnapshotInitiatorType = Query(default=SnapshotInitiatorType.user),
    initiator_id: str | None = Query(default=None),
    run_id: str | None = Query(default=None),
    auto_expire_days: int | None = Query(default=None),
) -> LibrarySnapshot:
    """Create a point-in-time snapshot of a library.

    Exports the DuckDB database to Parquet files and copies the LanceDB
    vector directory. Snapshot data is stored in:
        ~/Library/Application Support/com.fichero.fichero/snapshots/{library_name}/{snapshot_id}/

    Use after bulk AI operations or before schema changes.
    """
    actor = initiator.value
    params = {
        "library_path": library_path,
        "reason": reason,
        "initiator": actor,
        "initiator_id": initiator_id,
        "run_id": run_id,
        "auto_expire_days": auto_expire_days,
    }
    try:
        _record_snapshot_audit(
            action_name="snapshot.create.intent",
            actor=actor,
            library_path=library_path,
            params=params,
        )
        _emit_snapshot_change(library_path, event_type="snapshot.create.intent", actor=actor)
        snapshot = snapshot_library(
            library_path=library_path,
            reason=reason,
            initiator=initiator.value,
            initiator_id=initiator_id,
            run_id=run_id,
            auto_expire_days=auto_expire_days,
        )
        _record_snapshot_audit(
            action_name="snapshot.create.outcome",
            actor=actor,
            library_path=library_path,
            params=params,
            after=snapshot.model_dump(mode="json"),
        )
        _emit_snapshot_change(library_path, event_type="snapshot.created", actor=actor)
        return snapshot
    except FileNotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except SnapshotBusy as e:
        # #5185: a write held the library past the wait -- a refusal with its reason, not a 500.
        raise HTTPException(status_code=409, detail={"reason": "library_busy", "detail": str(e)})
    except RuntimeError as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/snapshots", response_model=SnapshotListResponse, tags=["snapshots"])
async def get_snapshots(
    library_name: str | None = Query(default=None),
    include_expired: bool = Query(default=False),
) -> SnapshotListResponse:
    """List snapshots, newest first. Expired snapshots excluded by default."""
    snapshots = list_snapshots(
        library_name=library_name,
        include_expired=include_expired,
    )
    return SnapshotListResponse(snapshots=snapshots, total=len(snapshots))


@router.get(
    "/snapshots/{snapshot_id}", response_model=LibrarySnapshot, tags=["snapshots"]
)
async def get_snapshot(snapshot_id: str) -> LibrarySnapshot:
    """Get a single snapshot by ID."""
    snapshots = list_snapshots(include_expired=True)
    snapshot = next((s for s in snapshots if s.id == snapshot_id), None)
    if not snapshot:
        raise HTTPException(
            status_code=404, detail=f"Snapshot not found: {snapshot_id}"
        )
    return snapshot


@router.post(
    "/snapshots/{snapshot_id}/restore", dependencies=[Depends(_require_owner_or_bootstrap)],
    response_model=SnapshotRestoreResponse,
    tags=["snapshots"],
)
async def restore_library_snapshot(snapshot_id: str) -> SnapshotRestoreResponse:
    """Restore a library from a snapshot.

    Restoration swaps the captured database and vector files back into the
    original library package. A snapshot of the state before it is taken
    first and listed as "before restoring"; restoring that snapshot goes back.
    """
    try:
        snapshot = next(
            (row for row in list_snapshots(include_expired=True) if row.id == snapshot_id),
            None,
        )
        if snapshot is None:
            raise FileNotFoundError(f"Snapshot not found: {snapshot_id}")
        actor = snapshot.initiator.value
        params = {"snapshot_id": snapshot_id, "library_path": snapshot.library_path}
        _record_snapshot_audit(
            action_name="snapshot.restore.intent",
            actor=actor,
            library_path=snapshot.library_path,
            params=params,
        )
        _emit_snapshot_change(
            snapshot.library_path,
            event_type="snapshot.restore.intent",
            actor=actor,
        )
        stopped = _stop_the_workers(snapshot.library_path)  # restore-stops-the-workers-first (#5246)
        result = restore_snapshot(snapshot_id)
        if stopped:
            result["note"] = f"{stopped} job(s) stopped first; start them again when you want. {result.get('note', '')}".strip()
        _record_snapshot_audit(
            action_name="snapshot.restore.outcome",
            actor=actor,
            library_path=snapshot.library_path,
            params=params,
            after=result,
        )
        _emit_snapshot_change(
            snapshot.library_path,
            event_type="snapshot.restored",
            actor=actor,
        )
        return SnapshotRestoreResponse(**result)
    except FileNotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except RuntimeError as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.delete(
    "/snapshots/{snapshot_id}", dependencies=[Depends(_require_owner_or_bootstrap)],
    response_model=SnapshotDeleteResponse,
    tags=["snapshots"],
)
async def remove_snapshot(snapshot_id: str) -> SnapshotDeleteResponse:
    """Delete a snapshot and its data files."""
    deleted = delete_snapshot(snapshot_id)
    if not deleted:
        raise HTTPException(
            status_code=404, detail=f"Snapshot not found: {snapshot_id}"
        )
    return SnapshotDeleteResponse(deleted=True, snapshot_id=snapshot_id)


@router.patch(
    "/snapshots/{snapshot_id}/pin", dependencies=[Depends(_require_owner_or_bootstrap)], response_model=LibrarySnapshot, tags=["snapshots"]
)
async def pin_snapshot(
    snapshot_id: str,
    pinned: bool = True,
) -> LibrarySnapshot:
    """Toggle pinned status. Pinned snapshots are not auto-deleted."""
    from fichero_server.db.storage import _load_all_snapshot_records, _save_snapshot_record

    snapshots = _load_all_snapshot_records()
    snapshot = next((s for s in snapshots if s.id == snapshot_id), None)
    if not snapshot:
        raise HTTPException(
            status_code=404, detail=f"Snapshot not found: {snapshot_id}"
        )

    snapshot.is_pinned = pinned
    _save_snapshot_record(snapshot)
    return snapshot
