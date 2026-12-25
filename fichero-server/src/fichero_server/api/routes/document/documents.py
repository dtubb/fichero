"""
Document Routes

CRUD operations for Document model.
"""

import asyncio
import logging
import tempfile
from datetime import datetime, timezone
from enum import Enum

from fichero_server.core.timeutil import ensure_utc, same_version, utc_now
from fichero_server.core.naturalsort import in_folder_order
from pathlib import Path
from typing import Any, Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request, UploadFile
from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator

from fichero_server.api.auth import action_context
from fichero_server.api.change_stream import emit_change
from fichero_server.api.main import get_library_database, get_library_database_for_write, readable_rows
from fichero_server.api.routes.ingest.iiif import build_document_annotation_page
from fichero_server.api.routes.document.trash import (
    EmptyTrashPreview,
    EmptyTrashResult,
    PutBackResponse,
    TrashListResponse,
    TrashMovedTo,
    empty_preview,
    empty_trash,
    put_back,
    trash_listing,
)
from fichero_server.db import Database
from fichero_server.db.node_levels import NodeLevel, containers_to_look_through, resolve_level
from fichero_server.models.knowledge import (
    Annotation,
    ClassificationDimension,
    ClassificationValue,
    DocumentCitation,
    KnowledgeClaim,
    KnowledgeEntity,
    Note,
)
from fichero_server.models import Artifact, DocType, Document, FileType, Status
from fichero_server.models import (
    DocumentListResponse,
    DocumentNote,
    RelatedDocumentListResponse,
    RelatedDocumentsResponse,
)
from fichero_server.security.path_security import validate_stored_document_path
from fichero_server.security import authz
from fichero_server.core.perf import perf_span
from fichero_server.db.storage import auto_snapshot_before_risky_operation, drop_edited_pictures
from fichero_server.db.storage_snapshots import SnapshotRefused
from fichero_server.db.storage import settings as storage_settings
from fichero_server.actions.registry import audit_with_digests, registry
from fichero_server.core.off_loop import off_loop

logger = logging.getLogger(__name__)
router = APIRouter()


def _emit_document_change_ctx(
    ctx: "ActionContext",
    *,
    event_type: str,
    document_ids: list[str],
) -> None:
    if not ctx.library_path or not document_ids:
        return
    emit_change(
        ctx.library_path,
        type=event_type,
        document_ids=document_ids,
        actor=ctx.actor,
        origin_window=ctx.origin_window,
        origin_user=ctx.actor,
        device=(ctx.device or {}).get("name"),
    )


def _emit_document_change_spec(ctx: "ActionContext", spec: "ChangeSpec") -> None:
    if spec.emit_type is None:
        return
    _emit_document_change_ctx(
        ctx,
        event_type=spec.emit_type,
        document_ids=list(spec.document_ids),
    )


# Bounded retry for DuckDB's optimistic-concurrency write conflicts (#4285/
# #4286): a content-pane save racing a workflow's document writes used to
# escape as an unclassified 500 — the client rendered it as "Unexpected
# response from the server" and the pasted edit was silently lost. The
# action-registry transaction rolls back cleanly on conflict, so replaying the
# whole invoke is safe; after the retries are exhausted the caller gets a
# typed 409 that names the operation and tells the client to retry.
_WRITE_CONFLICT_RETRIES = 3
_WRITE_CONFLICT_BACKOFF_SECONDS = 0.05


async def _run_document_write(func: Any, *args: Any, **kwargs: Any) -> Any:
    """Run synchronous document DB mutations off the FastAPI event loop.

    Retries transient DuckDB transaction conflicts (concurrent writer — e.g.
    a workflow saving artifacts while the user saves page content) and maps a
    persistent conflict to HTTP 409 instead of an unclassified 500.
    """
    import duckdb

    last_exc: Exception | None = None
    for attempt in range(_WRITE_CONFLICT_RETRIES):
        try:
            return await asyncio.to_thread(func, *args, **kwargs)
        except duckdb.TransactionException as exc:
            last_exc = exc
            logger.warning(
                "document write hit a transaction conflict (attempt %d/%d): %s",
                attempt + 1,
                _WRITE_CONFLICT_RETRIES,
                exc,
            )
            await asyncio.sleep(_WRITE_CONFLICT_BACKOFF_SECONDS * (2**attempt))
    raise HTTPException(
        status_code=409,
        detail=(
            "The document write conflicted with another writer (a workflow or "
            f"another window) and was rolled back after {_WRITE_CONFLICT_RETRIES} "
            f"attempts — nothing was saved; retry the save. ({last_exc})"
        ),
    )


# Request/Response models


class ReorderResponse(BaseModel):
    status: str
    count: int


class OrphanCleanupResponse(BaseModel):
    orphaned_documents_deleted: int
    artifacts_deleted: int


# RelatedDocumentsResponse moved to fichero_server.models (#4120) so the
# RelatedDocumentListResponse envelope is fully typed in the OpenAPI spec.


class WorkflowRunProvenanceResponse(BaseModel):
    """One recorded workflow run against a document."""

    thread_id: str | None = None
    batch_id: str | None = None
    item_index: int | None = None
    workflow_id: str
    workflow_name: str | None = None
    provider: str | None = None
    model: str | None = None
    result: dict[str, Any] | str | None = None
    started_at: str | None = None
    completed_at: str | None = None


class WorkflowRunProvenanceListResponse(BaseModel):
    """Response for a document's workflow provenance history."""

    document_id: str
    items: list[WorkflowRunProvenanceResponse]
    count: int


class PdfBackfillResponse(BaseModel):
    """Result of /pdfs/backfill-pages — how many PDFs needed pages
    created and how many pages were created in total.
    """

    pdfs_scanned: int
    pdfs_backfilled: int
    pages_created: int
    skipped: int


class DocumentCreate(BaseModel):
    """Request model for creating a document."""

    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, description="The new node's name.")
    parent_id: Optional[str] = Field(default=None, description='The folder to create it in; none puts it at the top of the project.')
    node_kind: Optional[str] = Field(default=None, description="The node's kind (folder, page, document, ...).")
    doc_type: DocType = Field(default=DocType.file, description='Whether the node is a file or a folder.')
    file_type: Optional[FileType] = Field(default=None, description="The file's type (pdf, image, text, ...).")
    path: Optional[str] = Field(default=None, description="The file's path inside the project's storage.")
    page_content: Optional[str] = Field(default=None, description="The page's text.")
    metadata: dict = Field(default={}, description='Free metadata, a JSON object.')
    prototype_key: Optional[str] = Field(default=None, description='The prototype (kind of record) the node takes its attributes from.')
    position_x: Optional[float] = Field(default=None, description='Its x on the canvas.')
    position_y: Optional[float] = Field(default=None, description='Its y on the canvas.')
    position_z: Optional[float] = Field(default=None, description='Its z on the canvas.')
    rotation_z: Optional[float] = Field(default=None, description='Its rotation on the canvas, in degrees.')
    scale: Optional[float] = Field(default=None, description='Its scale on the canvas.')
    z_index: Optional[int] = Field(default=None, description='Its stacking order on the canvas.')

    def audit_params(self) -> dict:
        """Every argument except the page's text, which the document row holds once (#5057, the
        rule in `registry._audit_params`); its digest stands in. Redo does not need the text: it
        restores the deleted row's own snapshot (`document.delete`'s redo)."""
        return audit_with_digests(self, "page_content")


class DocumentUpdate(BaseModel):
    """Request model for updating a document."""

    model_config = ConfigDict(extra="forbid")

    name: Optional[str] = Field(default=None, description="The node's new name.")
    parent_id: Optional[str] = Field(default=None, description='The folder to move it into.')
    node_kind: Optional[str] = Field(default=None, description="The node's new kind.")
    doc_type: Optional[DocType] = Field(default=None, description='Whether the node is a file or a folder.')
    file_type: Optional[FileType] = Field(default=None, description="The file's type.")
    path: Optional[str] = Field(default=None, description="The file's path inside the project's storage.")
    page_content: Optional[str] = Field(default=None, description="The page's new text.")
    status: Optional[Status] = Field(default=None, description="The node's processing status.")
    is_read: Optional[bool] = Field(default=None, description='Mark it read or unread.')
    is_starred: Optional[bool] = Field(default=None, description='Star or unstar it.')
    is_flagged: Optional[bool] = Field(default=None, description='Flag or unflag it.')
    exclude_from_processing: Optional[bool] = Field(default=None, description='Leave it out of runs.')
    exclude_from_search: Optional[bool] = Field(default=None, description='Leave it out of search.')
    metadata: Optional[dict] = Field(default=None, description='Free metadata, a JSON object; replaces the whole object.')
    prototype_key: Optional[str] = Field(default=None, description='The prototype (kind of record) the node takes its attributes from.')
    # Prototype-scoped node attribute VALUES (datasets Stage 1). Wholesale
    # replace, like metadata; a per-key patch arrives with the Stage 2 grid.
    attributes: Optional[dict] = Field(default=None, description="The prototype's attribute values, a JSON object; replaces the whole object.")
    position_x: Optional[float] = Field(default=None, description='Its x on the canvas.')
    position_y: Optional[float] = Field(default=None, description='Its y on the canvas.')
    position_z: Optional[float] = Field(default=None, description='Its z on the canvas.')
    rotation_z: Optional[float] = Field(default=None, description='Its rotation on the canvas, in degrees.')
    scale: Optional[float] = Field(default=None, description='Its scale on the canvas.')
    z_index: Optional[int] = Field(default=None, description='Its stacking order on the canvas.')
    expected_updated_at: Optional[datetime] = Field(default=None, description="The node's updated_at as the editor last read it. If it has changed since, nothing is written and the edit is refused 409 with the current text (#5348).")


class DocumentExclusionScope(str, Enum):
    """Which exclusion flag a batch-exclude toggles (#4580). A closed set —
    an enum, never a bare str, so the generated Swift client cannot drift."""

    processing = "processing"
    search = "search"


class DocumentBatchExcludeRequest(BaseModel):
    document_ids: list[str] = Field(description='The nodes to change.')
    excluded: bool = Field(description='True leaves them out; false brings them back.')
    reason: str | None = Field(default=None, description='Why, in a few words.')
    # Default keeps every existing caller's behaviour (#4580).
    scope: DocumentExclusionScope = Field(default=DocumentExclusionScope.processing, description='What they are left out of: processing (runs) or search.')


class DocumentBatchExcludeResponse(BaseModel):
    updated: int
    document_ids: list[str]


class DocumentLanguageScriptRequest(BaseModel):
    """docs.set-language-script (#8460): the documents to change, by id, folder or name prefix, and what to set.

    `language` is a BCP 47 tag (or a language name); `script` is an ISO 15924 code (or a script name). The
    stored values are the engine's own: the language's canonical name, the script's code. A person's setting,
    so it survives re-detection like `document.set_language` does."""

    model_config = ConfigDict(extra="forbid")

    document_ids: list[str] | None = Field(default=None, description='The documents to change, by id.')
    folder_id: str | None = Field(default=None, description='Every document inside this folder, at any depth.')
    name_prefix: str | None = Field(default=None, description="Every document whose name starts with this.")
    language: str | None = Field(default=None, description="The language, a BCP 47 tag (e.g. 'it') or a language name.")
    script: str | None = Field(default=None, description="The script, an ISO 15924 code (e.g. 'Latn') or a script name.")

    @model_validator(mode="after")
    def _selector_and_value(self) -> "DocumentLanguageScriptRequest":
        if not (self.document_ids or self.folder_id or self.name_prefix):
            raise ValueError("say which documents: document_ids, folder_id or name_prefix")
        if self.language is None and self.script is None:
            raise ValueError("say what to set: language, script or both")
        return self


class DocumentLanguageScriptResponse(BaseModel):
    updated: int
    document_ids: list[str]


class PrototypeAssignRequest(BaseModel):
    # None CLEARS the assignment — the picker's "None" must reach the
    # database, not stop at the UI (it silently no-opped before 2026-08-14).
    prototype_key: str | None = Field(default=None, description='The prototype to assign; null clears the assignment.')
    include_descendants: bool = Field(default=False, description='Assign it to every node inside as well.')
    page_start: int | None = Field(default=None, description='The first page of the range it applies to.')
    page_end: int | None = Field(default=None, description='The last page of the range it applies to.')


class PrototypeAssignResponse(BaseModel):
    source_document_id: str
    prototype_key: str | None = None
    updated_count: int


class PageRangeItem(BaseModel):
    id: str | None = None
    name: str
    page_start: int
    page_end: int
    prototype_key: str | None = None


class PageRangeUpsertRequest(BaseModel):
    items: list[PageRangeItem]


class PageRangeListResponse(BaseModel):
    items: list[PageRangeItem]
    count: int


class DocumentNoteUpsert(BaseModel):
    """Request body for per-document note upsert."""

    content: str


class WorkspaceCuratedItem(BaseModel):
    id: str
    target_type: str
    target_id: str
    role: str | None = None
    added_at: str | None = None
    x: float | None = None
    y: float | None = None
    notes: str | None = None
    node_class: str | None = None


class WorkspacePatchRequest(BaseModel):
    add: list[WorkspaceCuratedItem] = []
    remove_ids: list[str] = []
    reorder_ids: list[str] | None = None


class WorkspaceItemsResponse(BaseModel):
    document_id: str
    items: list[dict[str, Any]]
    count: int


def _normalize_document_id(doc_id: str) -> str:
    """Accept both bare ids and ``doc:``-prefixed sidebar ids."""
    return doc_id.removeprefix("doc:")


def _is_document_deleted(doc: Document | None) -> bool:
    return bool(doc and doc.deleted_at is not None)


def _filter_document_visibility(
    docs: list[Document],
    *,
    include_deleted: bool = False,
    only_deleted: bool = False,
) -> list[Document]:
    if only_deleted:
        return [doc for doc in docs if _is_document_deleted(doc)]
    if include_deleted:
        return docs
    return [doc for doc in docs if not _is_document_deleted(doc)]


def _list_documents_raw(db: Database, **filters: Any) -> list[Document]:
    # Committed reads (perf audit 2026-08-19, same medicine as #4523): the
    # gated query queued listings behind an import's embed transactions —
    # get_children stalled up to 12s. A browse wants last-committed state.
    return list(db.query_committed(Document, **filters))


def _list_documents(
    db: Database,
    *,
    include_deleted: bool = False,
    only_deleted: bool = False,
    **filters: Any,
) -> list[Document]:
    return _filter_document_visibility(
        _list_documents_raw(db, **filters),
        include_deleted=include_deleted,
        only_deleted=only_deleted,
    )


async def _child_counts_off_the_loop(db: Database, items: list[Document]) -> list[Document]:
    """`_with_child_counts` on a worker thread: it waits on the database's transaction gate behind a write, and held the
    event loop 2.5 s in the owner's run (the `get_children -> child_counts` stack)."""
    return await asyncio.to_thread(_with_child_counts, db, items)


def _with_child_counts(db: Database, items: list[Document]) -> list[Document]:
    """Populate each item's transient ``child_count`` (#3355).

    The sidebar draws a disclosure triangle from ``childCount > 0``. Without
    this the field decoded 0 for every unexpanded node, so a folder of folders
    and an empty folder looked identical until you clicked one — "not loaded
    yet" rendered as "has nothing".

    ONE grouped query for the whole page, not one per row: the listing routes
    are on the sidebar's hot path, and a per-item count is the N+1 the
    query-count ratchet exists to catch. Soft-deleted children are excluded so
    the count matches what the same endpoints would actually return.

    Counts live nowhere but this response — ``child_count`` is in
    ``Document.TRANSIENT_FIELDS``, so it is never written to a column where it
    could go stale.
    """
    if not items:
        return items
    counts = db.child_counts([item.id for item in items])
    from fichero_server.llm.read_guard import typed_read_flag

    for item in items:
        item.child_count = counts.get(item.id, 0)
        item.read_flag = typed_read_flag(item)
    # A diary entry on lines is listed with its text read from them (#5601).
    from fichero_server.workflows.tools.diary_entries import with_texts_read_from_lines

    return _with_group_dates(db, with_texts_read_from_lines(db, items))


#: A metadata value longer than this is left out of a lean list answer (#5695): a transcription, kept whole on the
#: record, made a folder's children ~60 KB for 8 pages.
_LEAN_METADATA_CHARS = 200


def _lean(items: list[Document]) -> list[Document]:
    """Each item without its bulk, for an agent's list (#5695, `openapi.mcp.answers-fit-an-agent`): no text, no
    workflow runs, no long metadata value. Names, kinds, counts, dates and ids are kept."""
    out = []
    for item in items:
        meta = item.metadata if isinstance(item.metadata, dict) else {}
        kept = {k: v for k, v in meta.items() if len(str(v)) <= _LEAN_METADATA_CHARS}
        out.append(item.model_copy(update={"page_content": None, "workflow_runs": [], "metadata": kept}))
    return out


def _list_answer(items: list[Document], *, count: int, withheld: int, summary: bool) -> Any:
    """A documents list as the route answers it. With `summary` (an agent's), each item lean (`_lean`) and every
    field still at its default left out (`openapi.mcp.onboarding-journey`: a folder's 15 pages answered 21 KB lean,
    most of it fields at null, 0 or false). The schema is the same: a field left out is its default."""
    answer = DocumentListResponse(items=_lean(items) if summary else items, count=count, withheld=withheld)
    if not summary:
        return answer
    from fastapi.responses import JSONResponse

    return JSONResponse(answer.model_dump(mode="json", exclude_defaults=True))


# A group's date when it has none of its own is the range of its pages'
# dates (#5569.2). Marked source "pages" so it is re-read from the pages on
# every listing and never taken for a date someone gave the group.
_PAGES_DATE_SOURCE = "pages"


def _group_has_own_date(group: Document) -> bool:
    meta = group.date_meta or {}
    if meta.get("source") == _PAGES_DATE_SOURCE:
        return False
    return meta.get("status") in ("dated", "undated_explicit")


def _apply_pages_date(group: Document, pages: list[Document]) -> None:
    """Set a group's date fields to the range of its dated pages, unless it has its own date."""
    if _group_has_own_date(group):
        return
    dated = [page for page in pages if page.date_jdn is not None]
    if not dated:
        if (group.date_meta or {}).get("source") == _PAGES_DATE_SOURCE:
            group.date_original = None
            group.date_jdn = None
            group.date_jdn_end = None
            group.date_meta = None
        return
    first = min(dated, key=lambda page: page.date_jdn)
    last = max(dated, key=lambda page: page.date_jdn_end or page.date_jdn)
    start, end = first.date_jdn, last.date_jdn_end or last.date_jdn

    def shown(page: Document) -> str:
        return str((page.date_meta or {}).get("display") or page.date_original or "")

    first_shown, last_shown = shown(first), shown(last)
    display = first_shown if first_shown == last_shown else f"{first_shown} – {last_shown}"
    group.date_original = display
    group.date_jdn = start
    group.date_jdn_end = end
    group.date_meta = {
        "status": "dated",
        "source": _PAGES_DATE_SOURCE,
        "precision": "range" if start != end else (first.date_meta or {}).get("precision", "day"),
        "calendar_system": (first.date_meta or {}).get("calendar_system", "gregorian"),
        "display": display,
        "dated_pages": len(dated),
    }


def _with_group_dates(db: Database, items: list[Document]) -> list[Document]:
    """Fill each listed group's date from its pages when it has none of its own (#5569.2).

    One IN-query for all listed groups' pages; nothing at all when the page of
    results holds no group, so a plain folder listing costs nothing more.
    """
    groups = [item for item in items if item.doc_type == DocType.group and not _group_has_own_date(item)]
    if not groups:
        return items
    pages_by_group: dict[str, list[Document]] = {group.id: [] for group in groups}
    for page in db.query_in_committed(Document, "parent_id", list(pages_by_group)):
        if page.deleted_at is None and page.parent_id in pages_by_group:
            pages_by_group[page.parent_id].append(page)
    for group in groups:
        _apply_pages_date(group, pages_by_group[group.id])
    return items


def _batched_children_of(db: Database, rows: list[Document], level: NodeLevel | str = NodeLevel.content):
    """One committed IN-query prefetches every listed container's children —
    resolve_level's per-container callable then answers from the dict.
    2026-08-24: the content tier for a 152-child folder ran ~75 sequential
    per-container queries and cost 2.4s of the sidebar-click wait.

    Only the containers `resolve_level` will look through are fetched (none at the stored tier): the sidebar's
    stored view of 66 folders read their 4,000 pages whole, and that was the read that failed at 256 MiB on the
    Air (2026-10-30).
    """
    wanted = containers_to_look_through(db, rows, level)
    prefetched: dict[str, list[Document]] = {row.id: [] for row in wanted}
    for child in db.query_in_committed(Document, "parent_id", [row.id for row in wanted]):
        if child.parent_id in prefetched:
            prefetched[child.parent_id].append(child)

    def children_of(doc: Document) -> list[Document]:
        kids = _filter_document_visibility(
            prefetched.get(doc.id, []), include_deleted=False, only_deleted=False
        )
        return _filter_resolvable_documents(db, kids, parent_id=doc.id)

    return children_of


def _get_document_row(
    db: Database, doc_id: str, *, include_deleted: bool = False
) -> Document | None:
    normalized_id = _normalize_document_id(doc_id)
    # Committed-read path (2026-08-12, same medicine as #4523's thumbnail
    # fix): the gated db.get queued behind a bulk import's write
    # transactions, so every change-stream hydration fetch during a
    # 400-file import rode to deadlineExceeded — the client's
    # 'granular patch fetch failed … deadlineExceeded' storm and the
    # engine looking wedged. MVCC last-committed reads answer immediately.
    doc = db.get_committed(Document, normalized_id)
    if doc is None:
        return None
    if not include_deleted and _is_document_deleted(doc):
        return None
    return doc


def _document_or_404(
    db: Database, doc_id: str, *, include_deleted: bool = False
) -> Document:
    doc = _get_document_row(db, doc_id, include_deleted=include_deleted)
    if not doc:
        raise HTTPException(status_code=404, detail=f"Document not found: {doc_id}")
    return doc


def _filter_resolvable_documents(
    db: Database,
    docs: list[Document],
    *,
    parent_id: str | None = None,
) -> list[Document]:
    """Drop rows that no longer round-trip through ``GET /documents/{id}``.

    Browsing does a child-list fetch and then follows up with single-document
    and media requests. If a child id no longer resolves, omit it from the
    list response so the client never gets an id that immediately 404s.
    """
    if not docs:
        return []

    # In-memory only (perf audit 2026-08-19): this used to re-fetch the very
    # rows the caller just read (`query_in` by id) — every listing hydrated
    # each row TWICE, including its full page_content. The rows come from one
    # committed snapshot in the same request, so a second read can't observe
    # a deletion the first one missed; the visibility rule applied to the
    # in-memory rows is the whole check.
    resolvable: list[Document] = []
    skipped_ids: list[str] = []
    for doc in docs:
        if _is_document_deleted(doc):
            skipped_ids.append(doc.id)
            continue
        resolvable.append(doc)
    if skipped_ids:
        logger.warning(
            "Skipping %d unresolvable child document(s) under %s: %s",
            len(skipped_ids),
            parent_id or "<unknown>",
            ", ".join(skipped_ids),
        )
    return resolvable


def _workspace_doc_or_404(db: Database, doc_id: str) -> Document:
    doc = _document_or_404(db, doc_id)
    if doc.doc_type != DocType.folder:
        raise HTTPException(status_code=400, detail="Document is not a folder")
    return doc


def _descendant_document_ids(
    db: Database, root_id: str, *, include_deleted: bool = True
) -> list[str]:
    stack = [root_id]
    descendants: list[str] = []
    while stack:
        current_id = stack.pop()
        descendants.append(current_id)
        children = _list_documents(
            db,
            parent_id=current_id,
            include_deleted=include_deleted,
        )
        stack.extend(child.id for child in children)
    return descendants


def _ordered_by_sort_order(docs: list[Document]) -> list[Document]:
    """Order documents by ``sort_order`` ASC, then ``name`` ASC (#572).

    The drag-drop reorder endpoint persists ``sort_order`` per document; list
    endpoints sort by it so the client doesn't have to re-sort and a dragged
    position survives a refresh. Reorder-unaware siblings tie at 0 and fall
    through to case-insensitive name order, preserving the old default.
    """
    return sorted(docs, key=in_folder_order)  # the one shared order (#5693)


def _normalize_curated_items(items: list[Any] | None) -> list[dict[str, Any]]:
    normalized: list[dict[str, Any]] = []
    for item in items or []:
        if not isinstance(item, dict):
            logger.warning("workspace curated item is not an object: %r", item)
            continue
        item_id = str(item.get("id") or "").strip()
        target_type = str(item.get("target_type") or "").strip()
        target_id = str(item.get("target_id") or "").strip()
        if not item_id or not target_type or not target_id:
            logger.warning("workspace curated item missing required fields: %r", item)
            continue
        normalized.append(
            {
                "id": item_id,
                "target_type": target_type,
                "target_id": target_id,
                "role": item.get("role"),
                "added_at": item.get("added_at"),
                "x": item.get("x"),
                "y": item.get("y"),
                "notes": item.get("notes"),
                "node_class": item.get("node_class"),
            }
        )
    return normalized


def _resolve_workspace_item_target(db: Database, item: dict[str, Any]) -> Any:
    target_type = str(item.get("target_type") or "").strip().lower()
    target_id = str(item.get("target_id") or "").strip()
    if not target_id:
        return None
    model_by_type = {
        "document": Document,
        "entity": KnowledgeEntity,
        "claim": KnowledgeClaim,
        "note": Note,
        "annotation": Annotation,
        "citation": DocumentCitation,
    }
    model = model_by_type.get(target_type)
    if model is None:
        return None
    target = (
        _get_document_row(db, target_id)
        if model is Document
        else db.get(model, target_id)
    )
    return target.model_dump() if target is not None else None


# Routes


#: An agent's tool lists a page of documents at a time (`openapi.mcp.answers-fit-an-agent`): a ten-page project with its
#: shipped workflows is 73 rows, 170 KB; the app, calling with no `limit`, keeps every row.
@router.get("", openapi_extra={"x-fichero-agent-defaults": {"limit": 25, "summary": True}})
async def list_documents(
    parent_id: Optional[str] = Query(None, description="Filter by parent ID"),
    ids: Optional[str] = Query(
        None,
        description=(
            "Comma-separated document ids — fetch exactly these rows in one "
            "round-trip. The client's change-stream patch flush used to issue "
            "one GET per id (measured 2026-08-19: 1,001 requests in a "
            "session). Combines with the other filters."
        ),
    ),
    doc_type: Optional[DocType] = Query(None, description="Filter by document type"),
    node_kind: Optional[str] = Query(None, description="Filter by node kind"),
    file_type: Optional[FileType] = Query(None, description="Filter by file type"),
    status: Optional[Status] = Query(None, description="Filter by status"),
    include_deleted: bool = Query(
        False, description="Include soft-deleted rows in the response"
    ),
    limit: Optional[int] = Query(
        None, ge=1, description="Max results (no limit if not specified)"
    ),
    offset: int = Query(0, ge=0, description="Offset for pagination"),
    summary: bool = Query(False, description=(
        "a lean answer for an agent: each item without its text (page_content), its workflow runs or long "
        "metadata values such as a transcription; the whole record is one GET away (openapi.mcp.answers-fit-an-agent)")),
    db: Database = Depends(get_library_database),
    readable=Depends(readable_rows),
) -> DocumentListResponse:
    """List documents with optional filters from the current library."""
    with perf_span(
        "library.list_documents",
        logger=logger,
        parent_id=parent_id,
        doc_type=doc_type.value if doc_type else None,
        node_kind=node_kind,
        file_type=file_type.value if file_type else None,
        status=status.value if status else None,
        limit=limit,
        offset=offset,
    ) as perf:
        filters = {}
        normalized_parent_id: str | None = None
        if parent_id is not None:
            normalized_parent_id = _normalize_document_id(parent_id)
            filters["parent_id"] = normalized_parent_id
        if doc_type is not None:
            filters["doc_type"] = doc_type
        if node_kind is not None:
            filters["node_kind"] = node_kind
        if file_type is not None:
            filters["file_type"] = file_type
        if status is not None:
            filters["status"] = status

        # OFF THE LOOP (perf audit 2026-08-19, same medicine as the write
        # path's _run_document_write): the fetch+hydrate is synchronous DuckDB
        # work, and running it inline serialized every concurrent GET on the
        # one event-loop thread.
        requested_ids: list[str] | None = None
        if ids:
            requested_ids = [
                _normalize_document_id(part)
                for part in ids.split(",")
                if part.strip()
            ]

        def _fetch() -> list[Document]:
            if requested_ids is not None:
                rows = _filter_document_visibility(
                    db.query_in(Document, "id", requested_ids),
                    include_deleted=include_deleted,
                )
                for k, v in filters.items():
                    value = v.value if hasattr(v, "value") else v
                    rows = [r for r in rows if getattr(r, k, None) == value
                            or getattr(getattr(r, k, None), "value", None) == value]
            else:
                rows = _list_documents(db, include_deleted=include_deleted, **filters)
            if normalized_parent_id is not None:
                rows = _filter_resolvable_documents(
                    db, rows, parent_id=normalized_parent_id
                )
            # Order by user-defined sort_order before paginating so drag-drop
            # positions survive a refresh and clients don't re-sort (#572).
            return _ordered_by_sort_order(rows)

        docs, withheld = readable(await asyncio.to_thread(_fetch))

        if limit is not None:
            items = docs[offset : offset + limit]
        else:
            items = docs[offset:]
        # The plain list carried child_count 0 for every folder while /roots and
        # /{id}/children filled it (#5399): an agent read the notebooks as empty.
        # One query for the returned page only.
        items = await asyncio.to_thread(_with_child_counts, db, items)

        perf["matched_rows"] = len(docs)
        perf["returned_rows"] = len(items)
        perf["filters"] = ",".join(sorted(filters.keys())) or "none"
        return _list_answer(items, count=len(items), withheld=withheld, summary=summary)


@router.get("/collections")
async def list_collections(
    db: Database = Depends(get_library_database),
    readable=Depends(readable_rows),
) -> DocumentListResponse:
    """List all root-level items (documents without parents)."""
    items, withheld = readable(_ordered_by_sort_order(_list_documents(db, parent_id=None)))
    return DocumentListResponse(items=items, count=len(items), withheld=withheld)


def _apply_listing_sort(
    items: list, sort_by: str | None, sort_direction: str
) -> list:
    """Optional server-side ordering for listing routes (#3322).

    Absent ``sort_by`` = exactly the pre-existing behaviour (sort_order),
    zero added work on the hot path. The ONLY server-side value is
    ``document_date``: its precision tie-breaking and created_at->JDN
    fallback live in ``histdate.document_date_sort_key`` — the same key
    Database.search uses, so search and the library can never order the
    same corpus differently. Client-computable orderings (name, size,
    import date) deliberately stay client-side; accepting them here would
    duplicate what the app already does. A wrong value is a loud 400, not
    a silent insertion-order list.
    """
    if sort_by is None:
        return items
    if sort_by != "document_date":
        raise HTTPException(
            status_code=400,
            detail=(
                "Invalid sort_by. Listing routes support only "
                "'document_date' (server-side historical-date ordering); "
                "other orderings are client-side."
            ),
        )
    if sort_direction not in ("asc", "desc"):
        raise HTTPException(
            status_code=400, detail="Invalid sort_direction. Must be 'asc' or 'desc'"
        )
    from fichero_server.histdate import document_date_sort_key

    # Stable sort: within equal (jdn, precision) keys the incoming
    # sort_order arrangement is preserved.
    return sorted(
        items, key=document_date_sort_key, reverse=(sort_direction == "desc")
    )


@router.get("/roots")
async def list_roots(
    db: Database = Depends(get_library_database),
    sort_by: Optional[str] = Query(
        None, description="Optional server-side ordering; only 'document_date'."
    ),
    sort_direction: str = Query("asc", description="'asc' or 'desc'"),
    readable=Depends(readable_rows),
) -> DocumentListResponse:
    """List root documents (no parent)."""
    # Both sides of this are load-bearing and neither replaces the other:
    # `_apply_listing_sort` decides the ORDER (#3322), `_with_child_counts`
    # fills the transient count the sidebar's disclosure triangle reads
    # (#3355). Counts last because it mutates in place and preserves order,
    # so sorting after it would be the same list — but doing it in this order
    # says which step owns the ordering. Mirrors /{doc_id}/children.
    items, withheld = readable(_ordered_by_sort_order(_list_documents(db, parent_id=None)))
    items = _apply_listing_sort(items, sort_by, sort_direction)
    items = _with_child_counts(db, items)
    return DocumentListResponse(items=items, count=len(items), withheld=withheld)


@router.get("/workspaces")
async def list_workspaces(
    db: Database = Depends(get_library_database),
    readable=Depends(readable_rows),
) -> DocumentListResponse:
    """List document workspaces, excluding agent-session workspaces.

    Surfaces curated-items workspaces so the UI can show a "Workspaces" section
    and let the user open / create them (#1617). Declared before the `/{doc_id}`
    route so the literal path isn't captured as a document id.
    """
    items = _ordered_by_sort_order(
        document
        for document in _list_documents(db, is_workspace=True)
        if not isinstance(document.metadata, dict)
        or document.metadata.get("workspace_kind") != "research"
    )
    items, withheld = readable(items)
    return DocumentListResponse(items=items, count=len(items), withheld=withheld)


@router.get("/trash", response_model=TrashListResponse)
async def list_deleted_documents(
    db: Database = Depends(get_library_database),
    limit: Optional[int] = Query(
        None, ge=1, description="Max results (no limit if not specified)"
    ),
    offset: int = Query(0, ge=0, description="Offset for pagination"),
    readable=Depends(readable_rows),
) -> TrashListResponse:
    """This project's Trash (`safety.trash.lists-what-and-why`): each thing deleted listed once,
    newest first, with how many things inside it went with it, when, by whom, where it was, and
    why (deleted, or moved to another project on a date)."""
    return trash_listing(db, readable, limit=limit, offset=offset)


from fichero_server.actions.registry import ActionContext, ChangeSpec, action  # noqa: E402


class InIcloud(BaseModel):
    """Pages whose linked originals are in iCloud and not on this Mac, and the offer to copy them in (#5669)."""

    pages: int
    of: Optional[int] = Field(default=None, description="the pages the plan covers, for '34 of 92 pages'")
    bytes: int = Field(description="what they come to")
    sentence: str = Field(description="e.g. '34 of 92 pages are in iCloud and not on this Mac.'")
    room: bool = Field(description="false: this disk cannot hold them while keeping its floor free")
    refusal: Optional[str] = Field(default=None, description="when there is no room, why, with the numbers")
    offer: str = Field(description="the primary action's words: 'Copy them into the project (1.2 GB, then they "
                       "stay here)'")
    action: str = Field(description="document.copy_into_project")
    params: dict[str, Any] = Field(description="the action's params: the pages' ids")


class CopyIntoProjectParams(BaseModel):
    ids: list[str] = Field(min_length=1, description="pages whose linked originals are copied into the project")


class CopiedIntoProject(BaseModel):
    copied: dict[str, dict[str, str]] = Field(description="each page copied: its original (from) and copy (to)")
    not_copied: dict[str, str] = Field(description="each page not copied, and why in words")


class UncopyParams(BaseModel):
    copied: dict[str, dict[str, str]]


def _invert_copy_into_project(before: dict | None, after: dict | None, ctx: "ActionContext"):
    copied = (after or {}).get("copied") or {}
    return ("document.uncopy_from_project", {"copied": copied}) if copied else None


@action("document.copy_into_project", CopyIntoProjectParams, domains=["document"], undoable=True,
        invert=_invert_copy_into_project, atomic=False)  # files first, then one transaction for the pages
def _action_copy_into_project(db: Database, params: CopyIntoProjectParams, ctx: "ActionContext"):
    """Bring this project's own pages' linked originals into its package (#5669), each brought down from iCloud first,
    bounded; the same pages then point at their copy. Not a copy between projects (that is `document.transfer`)."""
    from fichero_server.importers.keep_a_copy import copy_into_project

    done = copy_into_project(db, params.ids)
    spec = ChangeSpec(domains=["document"], target_ids=list(done["copied"]), after=done,
                      emit_type="document.updated", document_ids=list(done["copied"]),
                      emit_fn=_emit_document_change_spec)
    return done, spec


@action("document.uncopy_from_project", UncopyParams, domains=["document"])
def _action_uncopy_from_project(db: Database, params: UncopyParams, ctx: "ActionContext"):
    """Undo a copy into the project: the pages point at their originals again, and the copies made are removed."""
    from fichero_server.importers.keep_a_copy import undo_copy_into_project

    back = undo_copy_into_project(db, params.copied)
    return {"put_back_on_originals": back}, ChangeSpec(domains=["document"], target_ids=back,
                                                       emit_type="document.updated", document_ids=back,
                                                       emit_fn=_emit_document_change_spec)


@router.get("/in-icloud", response_model=Optional[InIcloud])
async def pages_in_icloud(
    db: Database = Depends(get_library_database),
    folder_id: Optional[str] = Query(None, description="only this folder's pages"),
) -> Optional[InIcloud]:
    """The project's pages (or one folder's) whose linked originals are in iCloud and not on this Mac, with the
    offer to copy them into the project (#5669): what Ready and an import's answer warn of. Null when none."""
    from fichero_server.importers.keep_a_copy import summary
    from fichero_server.recipes import runner

    try:
        within = runner.folder_scope(db, folder_id) if folder_id else None
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    said = await asyncio.to_thread(summary, db, within)
    return InIcloud(**said) if said else None


@router.post("/copy-into-project", response_model=CopiedIntoProject)
async def copy_pages_into_project(
    body: CopyIntoProjectParams,
    db: Database = Depends(get_library_database_for_write),
    ctx: "ActionContext" = Depends(action_context),
) -> CopiedIntoProject:
    """Bring THIS project's own pages' linked originals into this project's package (#5669, ruled: the primary answer to
    pages in iCloud). It is NOT a copy between projects: it acts only on pages of the project the call is made on (the
    library header), copies each page's linked original FILE into that project's package (brought down from iCloud
    first, bounded), and repoints those same pages at their copy, so the project never depends on iCloud or the original
    folder again. A page id of another project is answered "no such page in this project" and nothing is written. To copy
    pages into another project, use `document.transfer` (`POST /api/documents/transfer`). Audited; undo puts the pages
    back on their originals and removes the copies. A page that did not come down is not copied, and says why."""
    invoked = await asyncio.to_thread(registry.invoke, db, "document.copy_into_project", body.model_dump(), ctx)
    return CopiedIntoProject(**invoked.result)


# --- Locate Originals (#5672) ------------------------------------------------------------------------------------


class MissingOriginals(BaseModel):
    """Linked pages whose originals are not where the project says, said once (#5672)."""

    pages: int
    folders: list[str] = Field(description="where the project thinks they are (up to 20 folders)")
    ids: list[str]
    sentence: str


class RelinkRequest(BaseModel):
    new_root: str = Field(description="the folder the originals are in now (the app holds its bookmark)")
    folder_id: Optional[str] = Field(default=None, description="only this folder's pages; absent: the project")


class RelinkEntry(BaseModel):
    id: str
    name: str
    path_from: str = Field(alias="from")
    to: Optional[str] = None
    by: Optional[str] = Field(default=None, description="how it matched: path, name and size, name")
    why: Optional[str] = None
    candidates: list[str] = Field(default_factory=list)

    model_config = {"populate_by_name": True}


class RelinkPlan(BaseModel):
    new_root: str
    matched: list[RelinkEntry]
    not_found: list[RelinkEntry]
    ambiguous: list[RelinkEntry]
    folders: list[RelinkEntry] = Field(description="folders whose source root moves with their pages")
    sentence: str = Field(description="e.g. '88 matched, 3 not found, 1 ambiguous.'")
    relinked: list[str] = Field(default_factory=list, description="after the action: the pages and folders repointed")


class RelinkParams(BaseModel):
    new_root: str
    folder_id: Optional[str] = None


class UnrelinkParams(BaseModel):
    moved: dict[str, dict[str, Any]]


def _relink_scope(db: Database, folder_id: Optional[str]) -> Optional[set[str]]:
    from fichero_server.recipes import runner

    try:
        return runner.folder_scope(db, folder_id) if folder_id else None
    except LookupError as exc:
        raise ValueError(str(exc)) from exc


def _invert_relink(before: dict | None, after: dict | None, ctx: "ActionContext"):
    moved = (after or {}).get("moved") or {}
    return ("document.unrelink_originals", {"moved": moved}) if moved else None


@action("document.relink_originals", RelinkParams, domains=["document"], undoable=True, invert=_invert_relink, owner_only=True, owner_scope="app")
def _action_relink_originals(db: Database, params: RelinkParams, ctx: "ActionContext"):
    """Point the project's missing originals at where they are now (#5672): planned again here, never trusted from
    the caller, and only the matched pages and their folders are changed."""
    from fichero_server.importers import relink

    plan = relink.relink_plan(db, params.new_root, _relink_scope(db, params.folder_id))
    moved = relink.apply(db, plan)
    result = {**plan, "relinked": list(moved)}
    spec = ChangeSpec(domains=["document"], target_ids=list(moved), after={"moved": moved},
                      emit_type="document.updated", document_ids=list(moved), emit_fn=_emit_document_change_spec)
    return result, spec


@action("document.unrelink_originals", UnrelinkParams, domains=["document"], owner_only=True, owner_scope="app")
def _action_unrelink_originals(db: Database, params: UnrelinkParams, ctx: "ActionContext"):
    """Undo Locate Originals: each page and folder points where it pointed before."""
    from fichero_server.importers import relink

    back = relink.undo(db, params.moved)
    return {"put_back": back}, ChangeSpec(domains=["document"], target_ids=back, emit_type="document.updated",
                                          document_ids=back, emit_fn=_emit_document_change_spec)


class PromoteCatalogueParams(BaseModel):
    folder_id: Optional[str] = Field(default=None, description="the folder to promote; none: every folder in the project")
    recursive: bool = Field(default=True, description="the folders below it too")


class UnpromoteCatalogueParams(BaseModel):
    before: dict[str, dict[str, Any]] = Field(description="each folder's content and the metadata and attribute keys promote changed, as they were")


def _invert_promote_catalogue(before: dict | None, after: dict | None, ctx: "ActionContext"):
    return ("folder.unpromote_catalogue", {"before": before}) if before else None


@action("folder.promote_catalogue", PromoteCatalogueParams, domains=["document"], undoable=True,
        invert=_invert_promote_catalogue)
def _action_promote_catalogue(db: Database, params: PromoteCatalogueParams, ctx: "ActionContext"):
    """Put each folder's latest saved catalogue description in its content and attributes again (#6267), with no model
    call: for folders described before the scope and arrangement fields existed. Idempotent; undoable."""
    from fichero_server.recipes import catalogue_step

    if params.folder_id is None:
        folders = [d for d in db.query(Document, doc_type=DocType.folder) if not d.deleted_at]
    else:
        top = db.get(Document, params.folder_id)
        if top is None:
            raise ValueError(f"No folder {params.folder_id}")
        folders = [top, *(catalogue_step.folders_below(db, top.id) if params.recursive else [])]
    before: dict[str, dict] = {}
    for folder in folders:
        was = catalogue_step.promote_folder(db, folder)
        if was is not None:
            before[folder.id] = was
    return ({"promoted": list(before)},
            ChangeSpec(domains=["document"], target_ids=list(before), before=before, emit_type="document.updated",
                       document_ids=list(before), emit_fn=_emit_document_change_spec))


@action("folder.unpromote_catalogue", UnpromoteCatalogueParams, domains=["document"])
def _action_unpromote_catalogue(db: Database, params: UnpromoteCatalogueParams, ctx: "ActionContext"):
    """Undo promoting the catalogue: each folder's content, metadata and attributes are what they were."""
    from fichero_server.actions.page_text_cache import queue_reembed
    from fichero_server.core import failure_ledger
    from fichero_server.recipes import catalogue_step
    from fichero_server.workflows.attribute_sources import BY_PERSON, SOURCES

    for folder_id, was in params.before.items():
        folder = db.get(Document, folder_id)
        if folder is None:
            continue
        # content a person (or anything) changed since promote is theirs: it stays, and so do the keys that go with it
        content_ours = "page_content" not in was or folder.page_content == was.get("page_content_after")
        meta, attrs = dict(folder.metadata or {}), dict(folder.attributes or {})
        sources = dict(meta.get(SOURCES) or {})
        if content_ours:
            meta.update(was.get("metadata") or {})
            for key in was.get("metadata_added") or []:
                meta.pop(key, None)
        after = was.get("attributes_after") or {}
        promoted = {*(was.get("attributes") or {}), *(was.get("attributes_added") or {}), *(was.get("sources") or {}),
                    *(was.get("sources_added") or [])}
        held_by_person = {k for k in promoted if (sources.get(k) or {}).get("by") == BY_PERSON or (sources.get(k) or {}).get("accepted_by")}
        edited = {k for k in promoted - held_by_person if k in after and attrs.get(k) != after[k]}
        keep = held_by_person | edited
        if keep & set(catalogue_step.DATE_KEYS):  # the dates are read together: keeping one keeps them all
            keep |= promoted & set(catalogue_step.DATE_KEYS)
        for key in promoted:
            if key in keep:
                if key in edited:  # a plain edit carries a person's source, not promote's; kept siblings keep promote's
                    sources[key] = {"by": BY_PERSON}
                continue
            for held, name in ((attrs, "attributes"), (sources, "sources")):
                held.update({key: v for k, v in (was.get(name) or {}).items() if k == key})
                if key in (was.get(f"{name}_added") or []):
                    held.pop(key, None)
        if sources or SOURCES in meta:
            meta[SOURCES] = sources
        folder.metadata, folder.attributes = meta, attrs
        if "page_content" in was and content_ours:
            folder.page_content = was["page_content"]
        db.save(folder)
        if "page_content" in was and content_ours:
            try:
                queue_reembed(db, [folder_id])  # search reads the content, as after put_in_content
            except Exception as exc:  # noqa: BLE001 -- the content is back; search catches up on the next re-embed
                logger.exception("could not queue the re-embed of folder %s", folder_id)
                failure_ledger.note("search", "reembed", type(exc).__name__,
                                    sentence="Search is not indexing the pages an undo put back: the re-index could not be queued")
    ids = list(params.before)
    return {"put_back": ids}, ChangeSpec(domains=["document"], target_ids=ids, emit_type="document.updated",
                                         document_ids=ids, emit_fn=_emit_document_change_spec)


def _checked_root(request: Request, db: Database, new_root: str) -> None:
    """The folder picked is a real folder this engine may read, picked by someone who may read server paths."""
    from fichero_server.api.routes.ingest.core import _require_ingest_owner, _validate_ingest_path

    _require_ingest_owner(request)
    _validate_ingest_path(new_root)
    root = Path(new_root)
    if root.is_symlink() or not root.is_dir():
        raise HTTPException(status_code=400, detail=f"Not a folder: {new_root}")


@router.get("/missing-originals", response_model=Optional[MissingOriginals])
async def missing_originals(
    db: Database = Depends(get_library_database),
    folder_id: Optional[str] = Query(None, description="only this folder's pages"),
) -> Optional[MissingOriginals]:
    """Linked pages whose originals are not where the project says, with the folders they were in (#5672): what
    the app shows with a Locate… button. None missing: `pages` 0 and how many were found; null when none is linked."""
    from fichero_server.importers import relink

    try:
        within = _relink_scope(db, folder_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    said = await asyncio.to_thread(relink.originals_answer, db, within)
    return MissingOriginals(**said) if said else None


@router.post("/relink-originals/plan", response_model=RelinkPlan, response_model_by_alias=True)
async def plan_relink_originals(request: Request, body: RelinkRequest,
                                db: Database = Depends(get_library_database_for_write)) -> RelinkPlan:
    """What Locate Originals would do with this folder, writing nothing: each missing original matched by its path
    below the old root (the longest tail), ties broken by size and checksum, never by name alone; the ones not
    found and the ambiguous ones listed; the folders whose root moves with them."""
    from fichero_server.importers import relink

    _checked_root(request, db, body.new_root)
    try:
        within = _relink_scope(db, body.folder_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return RelinkPlan(**await asyncio.to_thread(relink.relink_plan, db, body.new_root, within))


@router.post("/relink-originals", response_model=RelinkPlan, response_model_by_alias=True)
async def relink_originals(request: Request, body: RelinkRequest,
                           db: Database = Depends(get_library_database_for_write),
                           ctx: "ActionContext" = Depends(action_context)) -> RelinkPlan:
    """Locate Originals (#5672): repoint the matched pages' and folders' paths to where they are now, as one audited,
    undoable action, `document.relink_originals`. The ones not found or ambiguous are listed and left alone."""
    _checked_root(request, db, body.new_root)
    try:
        invoked = await asyncio.to_thread(registry.invoke, db, "document.relink_originals", body.model_dump(), ctx)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return RelinkPlan(**invoked.result)


@router.get("/trash/empty", response_model=EmptyTrashPreview)
async def preview_empty_trash(
    db: Database = Depends(get_library_database),
) -> EmptyTrashPreview:
    """What Empty Trash would remove, in numbers, and the moves it would make permanent
    (`safety.trash.empty-names-moved-items`). Changes nothing."""
    return empty_preview(db)


@router.post("/trash/empty", response_model=EmptyTrashResult)
async def empty_the_trash(
    db: Database = Depends(get_library_database_for_write),
    ctx: "ActionContext" = Depends(action_context),
) -> EmptyTrashResult:
    """Remove everything in this project's Trash for good: one recorded step, a snapshot first,
    refused if the snapshot cannot be made (`safety.trash.empty-is-one-step`). Cannot be undone."""
    result = await _run_document_write(registry.invoke, db, "document.empty_trash", {}, ctx)
    return EmptyTrashResult.model_validate(result.result)


class RunHistoryEntry(BaseModel):
    """One thing run on a document, as recorded when it ran (`activity.document.what-has-been-run`)."""

    document_id: str
    source: Literal["job", "workflow_run"] = Field(
        description="job: a row of the job queue named after the document; workflow_run: a run recorded on it")
    kind: str = Field(description="the job kind (thumbnail, embed, nlp-draft, find-lines, read-a-page, …) or 'workflow'")
    name: str = Field(description="what it was, in words")
    state: str = Field(description="its outcome or where it is: done, failed, cancelled, waiting, running, paused")
    reason: str | None = None
    model: str | None = Field(None, description="the model as recorded when it ran")
    provider: str | None = Field(None, description="the provider as recorded when it ran")
    cost: float | None = Field(None, description="null unless priced")
    at: datetime | None = Field(None, description="when it finished, else started, else was asked for (UTC)")
    job_id: str | None = None
    parent_id: str | None = Field(None, description="the job it ran under (a step, a run)")
    workflow_id: str | None = None
    thread_id: str | None = None


class RunHistoryResponse(BaseModel):
    """What has been run on each asked-for document, newest first."""

    items: dict[str, list[RunHistoryEntry]]
    withheld: int = 0


def _when(value: Any) -> datetime | None:
    if value is None or isinstance(value, datetime):
        return ensure_utc(value) if value is not None else None
    try:
        return ensure_utc(datetime.fromisoformat(str(value)))
    except ValueError:
        return None


@router.get("/run-history", response_model=RunHistoryResponse)
async def get_run_history(
    ids: list[str] = Query(..., description="the documents to read, e.g. a table's visible rows"),
    db: Database = Depends(get_library_database),
    readable=Depends(readable_rows),
) -> RunHistoryResponse:
    """What has been run on each document (#5434): its job rows (thumbnails, embeddings, names, line
    finding, page reads, …) and the workflow runs recorded on it, newest first, with the model and
    provider as recorded, the outcome and an absolute time. One call for many documents."""
    from fichero_server.execution import jobs

    found = [doc for doc in (db.get(Document, i) for i in dict.fromkeys(ids)) if doc is not None]
    docs, withheld = readable(found)
    items: dict[str, list[RunHistoryEntry]] = {doc.id: [] for doc in docs}
    for row in await asyncio.to_thread(jobs.jobs_on_subjects, db, list(items)):
        items[row["subject"]].append(RunHistoryEntry(
            document_id=row["subject"], source="job", kind=row["kind"], name=jobs.kind_name(row["kind"]),
            state=row["state"], reason=row["reason"], model=row["model"],
            at=_when(row["finished_at"] or row["started_at"] or row["created_at"]),
            job_id=row["id"], parent_id=row["parent_id"]))
    from fichero_server.workflows.completion import outcome

    for doc in docs:
        for run in doc.workflow_runs or []:
            if not isinstance(run, dict) or not run.get("workflow_id"):
                continue
            # How it ended, as recorded (#5615): a failed run is not "done", and its reason is words.
            state, why = outcome(run)
            items[doc.id].append(RunHistoryEntry(
                document_id=doc.id, source="workflow_run", kind="workflow",
                name=run.get("workflow_name") or run["workflow_id"], state=state, reason=why,
                model=run.get("model"), provider=run.get("provider"),
                at=_when(run.get("completed_at") or run.get("started_at")),
                workflow_id=run["workflow_id"], thread_id=run.get("thread_id")))
    never = datetime.min.replace(tzinfo=timezone.utc)
    for entries in items.values():
        entries.sort(key=lambda e: e.at or never, reverse=True)
    return RunHistoryResponse(items=items, withheld=withheld)


@router.get("/{doc_id}")
async def get_document(
    doc_id: str, db: Database = Depends(get_library_database)
) -> Document:
    """Get a single document by ID."""
    # With its child count, and a group's pages' date when it has none of its own (#5569).
    return _with_child_counts(db, [_document_or_404(db, doc_id)])[0]


class DocGeoPoint(BaseModel):
    """One geocoded point contributing to a document's map/globe view (#2266)."""

    lat: float
    lon: float
    place_name: str | None = None
    precision_m: float | None = None
    source: str  # "metadata" | "claim" | "place_value"


class DocGeoResponse(BaseModel):
    document_id: str
    points: list[DocGeoPoint]
    count: int


def _points_from_metadata(metadata: dict | None, *, place_default: str | None = None) -> list[DocGeoPoint]:
    """Pull geo points out of a document's metadata (geo_points list or flat lat/lon)."""
    points: list[DocGeoPoint] = []
    if not isinstance(metadata, dict):
        return points
    raw = metadata.get("geo_points")
    if isinstance(raw, list):
        for item in raw:
            if not isinstance(item, dict):
                logger.warning("document geo_points entry is not an object: %r", item)
                continue
            lat, lon = item.get("lat"), item.get("lon")
            if lat is None or lon is None:
                logger.warning("document geo_points entry missing lat/lon: %r", item)
                continue
            try:
                points.append(
                    DocGeoPoint(
                        lat=float(lat),
                        lon=float(lon),
                        place_name=item.get("place_name") or place_default,
                        precision_m=item.get("precision_m"),
                        source="metadata",
                    )
                )
            except (TypeError, ValueError):
                logger.warning("document geo_points entry has invalid lat/lon: %r", item)
    # Legacy flat lat/lon (latitude/longitude or lat/lon) — one point per doc.
    lat = metadata.get("latitude", metadata.get("lat"))
    lon = metadata.get("longitude", metadata.get("lon"))
    if lat is not None and lon is not None:
        try:
            points.append(
                DocGeoPoint(
                    lat=float(lat),
                    lon=float(lon),
                    place_name=place_default,
                    source="metadata",
                )
            )
        except (TypeError, ValueError):
            logger.warning(
                "document legacy geo metadata has invalid lat/lon: %r",
                {"latitude": lat, "longitude": lon},
            )
    return points


@router.get(
    "/{doc_id}/geo",
    response_model=DocGeoResponse,
    summary="List geocoded points for a document",
)
async def list_document_geo(
    doc_id: str, db: Database = Depends(get_library_database)
) -> DocGeoResponse:
    """Aggregate a document's geo points for the world-map / globe representations.

    Sources, in order: the document's own ``metadata['geo_points']`` (written by
    the ``extract_geo`` tool #2266), its page children's metadata, and the
    ``claim_geo`` / ``place_values`` of knowledge claims sourced from this
    document. Duplicate coordinates collapse to one point.
    """
    doc = _document_or_404(db, doc_id)

    points: list[DocGeoPoint] = []
    points.extend(_points_from_metadata(doc.metadata, place_default=doc.name))
    points.extend(_points_from_metadata(doc.source_metadata, place_default=doc.name))

    for child in db.query(Document, parent_id=doc_id):
        points.extend(_points_from_metadata(child.metadata, place_default=child.name))

    for claim in db.query(KnowledgeClaim, source_document_id=doc_id):
        if claim.claim_geo is not None:
            points.append(
                DocGeoPoint(
                    lat=claim.claim_geo.lat,
                    lon=claim.claim_geo.lon,
                    place_name=claim.claim_geo.place_name or claim.claim_location,
                    precision_m=claim.claim_geo.precision_m,
                    source="claim",
                )
            )
        for place in claim.place_values:
            if place.lat is not None and place.lon is not None:
                points.append(
                    DocGeoPoint(
                        lat=place.lat,
                        lon=place.lon,
                        place_name=place.label,
                        precision_m=place.precision_m,
                        source="place_value",
                    )
                )

    # Collapse points that land on the same coordinate (6dp ≈ 0.1m).
    seen: set[tuple[float, float]] = set()
    unique: list[DocGeoPoint] = []
    for p in points:
        key = (round(p.lat, 6), round(p.lon, 6))
        if key in seen:
            continue
        seen.add(key)
        unique.append(p)

    return DocGeoResponse(document_id=doc_id, points=unique, count=len(unique))


@router.get(
    "/{doc_id}/workflow-runs",
    response_model=WorkflowRunProvenanceListResponse,
    summary="Get workflow provenance for a document",
)
async def get_document_workflow_runs(
    doc_id: str, db: Database = Depends(get_library_database)
) -> WorkflowRunProvenanceListResponse:
    """Return the recorded workflow runs for a single document."""
    doc = _document_or_404(db, doc_id)

    from fichero_server.workflows.completion import reason_in_words

    items: list[WorkflowRunProvenanceResponse] = []
    for index, run in enumerate(doc.workflow_runs):
        if isinstance(run, dict) and isinstance(run.get("result"), dict) and "reason" in run["result"]:
            # An old row's internal code, in words (#5615).
            run = {**run, "result": {**run["result"], "reason": reason_in_words(run["result"]["reason"])}}
        try:
            items.append(WorkflowRunProvenanceResponse.model_validate(run))
        except ValidationError as exc:
            logger.warning(
                "Skipping malformed workflow_runs[%d] for document %s: %s",
                index,
                doc_id,
                exc,
            )
    return WorkflowRunProvenanceListResponse(
        document_id=doc_id,
        items=items,
        count=len(items),
    )


@router.get("/{doc_id}/notes")
async def get_document_note(
    doc_id: str, db: Database = Depends(get_library_database)
) -> DocumentNote:
    """Get the user note for a document: an empty note when it has none (an absence, not an error); 404 only for a
    document that is not there (`openapi.mcp.refusals-in-words`)."""
    normalized_id = _normalize_document_id(doc_id)
    _document_or_404(db, normalized_id)

    notes = list(db.query(DocumentNote, document_id=normalized_id))
    return notes[0] if notes else DocumentNote(document_id=normalized_id, content="")


def put_document_note_impl(
    db: Database, doc_id: str, request: "DocumentNoteUpsert"
) -> DocumentNote:
    """Create or replace a document note using the synchronous DB layer."""
    normalized_id = _normalize_document_id(doc_id)
    _document_or_404(db, normalized_id)

    notes = list(db.query(DocumentNote, document_id=normalized_id))
    if notes:
        note = notes[0]
        note.content = request.content
        note.updated_at = utc_now()
    else:
        note = DocumentNote(document_id=normalized_id, content=request.content)

    db.save(note)
    return note


@router.put("/{doc_id}/notes")
async def put_document_note(
    doc_id: str,
    request: DocumentNoteUpsert,
    db: Database = Depends(get_library_database_for_write),
    ctx: "ActionContext" = Depends(action_context),
) -> DocumentNote:
    """Create or replace a document's user note."""
    result = await _run_document_write(
        registry.invoke,
        db,
        "document.note_upsert",
        {"doc_id": doc_id, "request": request.model_dump(mode="json")},
        ctx,
    )
    return DocumentNote.model_validate(result.result)


def delete_document_note_impl(db: Database, doc_id: str) -> str:
    """Delete a document note and return the normalized document id."""
    normalized_id = _normalize_document_id(doc_id)
    _document_or_404(db, normalized_id)

    notes = list(db.query(DocumentNote, document_id=normalized_id))
    if not notes:
        raise HTTPException(
            status_code=404, detail=f"Document note not found: {doc_id}"
        )
    db.delete(notes[0])
    return normalized_id


@router.delete("/{doc_id}/notes", status_code=204)
async def delete_document_note(
    doc_id: str,
    db: Database = Depends(get_library_database_for_write),
    ctx: "ActionContext" = Depends(action_context),
) -> None:
    """Delete the user note for a document."""
    await _run_document_write(
        registry.invoke,
        db,
        "document.note_delete",
        {"doc_id": doc_id},
        ctx,
    )


@router.patch("/{doc_id}/workspace", response_model=WorkspaceItemsResponse)
async def patch_workspace_items(
    doc_id: str,
    request: WorkspacePatchRequest,
    db: Database = Depends(get_library_database_for_write),
    ctx: "ActionContext" = Depends(action_context),
) -> WorkspaceItemsResponse:
    """Atomically add/remove/reorder workspace curated items."""
    result = await _run_document_write(
        registry.invoke,
        db,
        "document.patch_workspace",
        {"doc_id": doc_id, "patch": request.model_dump(mode="json")},
        ctx,
    )
    return WorkspaceItemsResponse.model_validate(result.result)


@router.get("/{doc_id}/workspace/items", response_model=WorkspaceItemsResponse)
async def get_workspace_items(
    doc_id: str,
    db: Database = Depends(get_library_database),
) -> WorkspaceItemsResponse:
    """List curated workspace items with alias resolution to full targets."""
    doc = _workspace_doc_or_404(db, doc_id)
    items = _normalize_curated_items(doc.curated_items)
    resolved = []
    for item in items:
        resolved.append(
            {
                **item,
                "target": _resolve_workspace_item_target(db, item),
            }
        )
    return WorkspaceItemsResponse(
        document_id=doc.id, items=resolved, count=len(resolved)
    )


#: An agent's tool lists children lean (#5695): 8 pages with their transcriptions were ~60 KB, 92 pages ~700 KB.
@router.get("/{doc_id}/children", openapi_extra={"x-fichero-agent-defaults": {"summary": True}})
async def get_children(
    doc_id: str,
    limit: Optional[int] = Query(
        None, ge=1, description="Max results (no limit if not specified)"
    ),
    sort_by: Optional[str] = Query(
        None, description="Optional server-side ordering; only 'document_date'."
    ),
    sort_direction: str = Query("asc", description="'asc' or 'desc'"),
    level: NodeLevel = Query(
        NodeLevel.stored,
        description=(
            "Which tier to return. 'stored' (default) is the tree as held — "
            "openings AND whole pages side by side. 'content' looks THROUGH "
            "containers to their pages, passing un-split pages through "
            "unchanged."
        ),
    ),
    summary: bool = Query(False, description=(
        "a lean answer for an agent: each item without its text (page_content), its workflow runs or long "
        "metadata values such as a transcription; the whole record is one GET away (openapi.mcp.answers-fit-an-agent)")),
    db: Database = Depends(get_library_database),
    readable=Depends(readable_rows),
) -> DocumentListResponse:
    """Get child documents.

    A diary folder legitimately holds two kinds of thing: openings (spreads
    whose pages moved beneath them) and whole pages that were never split. So
    "the folder's children" is an ambiguous question and only the caller knows
    which tier it means (Daniel, 2026-08-22: "I want to be able to show
    spreads, or show single pages").

    `level` defaults to `stored`, so every existing caller sees exactly what it
    saw before.
    """
    with perf_span(
        "library.get_children",
        logger=logger,
        doc_id=doc_id,
        limit=limit,
    ) as perf:
        # Callers (e.g. the catalogue workflow) sometimes pass a doc:-prefixed id
        # (e.g. "doc:abc123"). Documents are stored with bare hex ids, so strip
        # the prefix before every DB lookup so both forms resolve correctly (#1345).
        normalized_id = _normalize_document_id(doc_id)

        # OFF THE LOOP (perf audit 2026-08-19): synchronous DuckDB work ran
        # inline in this async route, serializing every concurrent GET on the
        # event-loop thread.
        def _fetch() -> list[Document]:
            rows = _filter_resolvable_documents(
                db,
                _list_documents(db, parent_id=normalized_id),
                parent_id=normalized_id,
            )
            rows = _ordered_by_sort_order(rows)
            rows = _apply_listing_sort(rows, sort_by, sort_direction)
            # Resolved AFTER sorting so a container is replaced in place and
            # the folder keeps the order the user was just looking at.
            return resolve_level(
                db, rows, level,
                children_of=_batched_children_of(db, rows, level),
            )

        children = await asyncio.to_thread(_fetch)
        perf["normalized_id"] = normalized_id
        perf["matched_rows"] = len(children)

        if not children:
            # Verify parent exists only when there are no children to return.
            # During long-running workflows, a transient parent lookup miss can
            # race with reads; if children exist, prefer returning them over 404.
            parent = _get_document_row(db, normalized_id)
            perf["parent_found"] = parent is not None
            if not parent:
                raise HTTPException(
                    status_code=404, detail=f"Document not found: {doc_id}"
                )
        children, withheld = readable(children)
        if limit is not None:
            children = children[:limit]
        perf["returned_rows"] = len(children)
        items = await _child_counts_off_the_loop(db, children)
        return _list_answer(items, count=len(children), withheld=withheld, summary=summary)


@router.get("/{doc_id}/ancestors")
async def get_ancestors(
    doc_id: str, db: Database = Depends(get_library_database), readable=Depends(readable_rows),
) -> DocumentListResponse:
    """Get all ancestors (parent chain) of a document."""
    ancestors = []
    current = _get_document_row(db, doc_id)

    if not current:
        raise HTTPException(status_code=404, detail=f"Document not found: {doc_id}")

    # A malformed parent cycle would walk forever and grow `ancestors`
    # without bound — the move endpoint guards against creating cycles,
    # but this read path must survive data that already has one. Record
    # the REQUESTED id before fetching: guarding on returned rows' ids is
    # not enough when a lookup answers with a row other than the one asked
    # for (exactly what a careless test mock does).
    seen = {current.id}
    while current and current.parent_id and current.parent_id not in seen:
        seen.add(current.parent_id)
        parent = _get_document_row(db, current.parent_id)
        if parent:
            ancestors.append(parent)
            seen.add(parent.id)
            current = parent
        else:
            break

    # A folder this caller may not read is left out of the chain and counted (#5180) -- a grant on a
    # page inside a denied folder does not hand over the folder.
    ancestors, withheld = readable(ancestors)
    return DocumentListResponse(items=ancestors, count=len(ancestors), withheld=withheld)


class EffectiveAttributesResponse(BaseModel):
    """A node's structured data, resolved (datasets Stage 1).

    ``declarations`` come from the prototype chain (typed, with renderer
    roles); ``values`` are the declarations' defaults overlaid with the
    node's OWN ``attributes`` — what a grid cell or inspector row shows.
    """

    prototype_key: str | None
    declarations: dict[str, Any]
    values: dict[str, Any]
    #: How ``prototype_key`` was found: ``own`` | ``inherited`` | ``none``; ``kind_from`` is the ancestor's id.
    effective_prototype_key: str | None = None
    kind_rule: str = "none"
    kind_from: str | None = None
    #: Per key where the value came from: ``{origin: here|inherited|default|empty, from, source}``.
    origins: dict[str, dict[str, Any]] = {}


@router.get("/{doc_id}/effective-attributes")
async def get_effective_attributes(
    doc_id: str, db: Database = Depends(get_library_database)
) -> EffectiveAttributesResponse:
    """Resolve a node's prototype attributes and overlay its own values.

    422 (not partial data) when the prototype chain cannot be resolved —
    the resolver prefers raising, and this endpoint keeps that promise at
    the API surface.
    """
    from fichero_server.models.node_prototypes import (
        PrototypeResolutionError,
        effective_node_attributes,
        resolve_node_prototype,
        resolve_prototype_attributes,
    )
    from fichero_server.models.prototype_schema import attribute_declarations

    doc = _document_or_404(db, doc_id)

    kind = resolve_node_prototype(db, doc)
    declarations: dict[str, Any] = {}
    values: dict[str, Any] = {}
    origins: dict[str, dict[str, Any]] = {}
    try:
        if kind.key:
            decls = attribute_declarations(resolve_prototype_attributes(db, kind.key))
            declarations = {name: decl.model_dump(mode="json") for name, decl in decls.items()}
        for name, found in effective_node_attributes(db, doc).items():
            values[name] = found["value"]
            origins[name] = {k: found[k] for k in ("origin", "from", "source")}
    except (PrototypeResolutionError, ValueError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    own = doc.attributes if isinstance(doc.attributes, dict) else {}
    values.update(own)
    return EffectiveAttributesResponse(
        prototype_key=doc.prototype_key,
        effective_prototype_key=kind.key,
        declarations=declarations,
        values=values,
        kind_rule=kind.rule,
        kind_from=kind.from_id,
        origins=origins,
    )


@router.get("/{doc_id}/parent")
async def get_document_parent(
    doc_id: str, db: Database = Depends(get_library_database)
) -> Document:
    """Get the immediate parent of a document."""
    doc = _get_document_row(db, doc_id)
    if not doc:
        raise HTTPException(status_code=404, detail=f"Document not found: {doc_id}")

    if not doc.parent_id:
        raise HTTPException(status_code=404, detail=f"Document {doc_id} has no parent")

    parent = _get_document_row(db, doc.parent_id)
    if not parent:
        raise HTTPException(
            status_code=404, detail=f"Parent document not found: {doc.parent_id}"
        )

    return parent


@router.post("", status_code=201)
async def create_document(
    doc: DocumentCreate,
    db: Database = Depends(get_library_database_for_write),
    ctx: "ActionContext" = Depends(action_context),
) -> Document:
    """Create a new document."""
    result = await _run_document_write(
        registry.invoke,
        db,
        "document.create",
        doc.model_dump(mode="json"),
        ctx,
    )
    new_doc = Document.model_validate(result.result)
    logger.info(f"Created document: {new_doc.id} ({new_doc.name})")
    return new_doc


class DocumentBulkCreateRequest(BaseModel):
    documents: list[DocumentCreate]


class DocumentBulkCreateResponse(BaseModel):
    document_ids: list[str]


@router.post("/bulk", status_code=201)
async def bulk_create_documents(
    request: DocumentBulkCreateRequest,
    db: Database = Depends(get_library_database_for_write),
    ctx: "ActionContext" = Depends(action_context),
) -> DocumentBulkCreateResponse:
    """Create a batch of documents in ONE audited action (#1848 pattern).

    The manifest importer's page phase ran one route round-trip per page —
    registry/audit/emit overhead per row was the measured ~1s/page on a live
    import (2026-08-19 ledger). Order is preserved; parents must already
    exist (the importer creates containers first).
    """
    result = await _run_document_write(
        registry.invoke,
        db,
        "document.bulk_create",
        request.model_dump(mode="json"),
        ctx,
    )
    return DocumentBulkCreateResponse.model_validate(result.result)


@router.put("/{doc_id}")
async def update_document(
    doc_id: str,
    update: DocumentUpdate,
    db: Database = Depends(get_library_database_for_write),
    ctx: "ActionContext" = Depends(action_context),
) -> Document:
    """Update an existing document."""
    result = await _run_document_write(
        registry.invoke,
        db,
        "document.update",
        {"doc_id": doc_id, "update": update.model_dump(mode="json", exclude_unset=True)},
        ctx,
    )
    doc = Document.model_validate(result.result)
    logger.info(f"Updated document: {doc_id}")
    return doc


@router.get(
    "/{doc_id}/annotations.jsonld",
    summary="Export a document's annotations as W3C AnnotationPage",
)
async def export_document_annotations_jsonld(
    doc_id: str,
    db: Database = Depends(get_library_database),
) -> dict[str, Any]:
    doc = _get_document_row(db, doc_id)
    return build_document_annotation_page(db, doc)


@router.patch("/batch-exclude", response_model=DocumentBatchExcludeResponse)
async def batch_exclude_documents(
    request: DocumentBatchExcludeRequest,
    db: Database = Depends(get_library_database_for_write),
    ctx: "ActionContext" = Depends(action_context),
) -> DocumentBatchExcludeResponse:
    """Toggle exclude-from-processing on multiple documents with audit logging."""
    result = await _run_document_write(
        registry.invoke,
        db,
        "document.batch_exclude",
        request.model_dump(mode="json"),
        ctx,
    )
    return DocumentBatchExcludeResponse.model_validate(result.result)


@router.patch("/language-script", response_model=DocumentLanguageScriptResponse)
async def set_language_script_documents(
    request: DocumentLanguageScriptRequest,
    db: Database = Depends(get_library_database_for_write),
    ctx: "ActionContext" = Depends(action_context),
) -> DocumentLanguageScriptResponse:
    """Set the language (BCP 47) and/or script (ISO 15924) of documents, by id, folder or name prefix (#8460)."""
    result = await _run_document_write(
        registry.invoke,
        db,
        "document.set_language_script",
        request.model_dump(mode="json"),
        ctx,
    )
    return DocumentLanguageScriptResponse.model_validate(result.result)


def assign_document_prototype_impl(
    db: Database, doc_id: str, request: "PrototypeAssignRequest", *, source: dict | None = None
) -> tuple[PrototypeAssignResponse, list[str]]:
    """Assign a prototype key to a document scope using the synchronous DB layer.

    Each node assigned records who chose its kind (`metadata.attribute_sources.prototype`, #5600):
    `source` when it is a run's kind a person accepted (the run, with ``accepted_by``), a person
    otherwise; a run never replaces a person's choice (`workflows.attribute_sources.machine_may_set`).
    A person's choice answers a run's proposed kind waiting on the node.
    """
    from fichero_server.workflows import attribute_sources

    chosen_by = source or {"by": attribute_sources.BY_PERSON}
    _document_or_404(db, doc_id)
    if (
        request.page_start is not None
        and request.page_end is not None
        and request.page_start > request.page_end
    ):
        raise HTTPException(status_code=422, detail="page_start must be <= page_end")

    known_values = {
        v.key
        for v in db.query(ClassificationValue)
        if v.dimension
        in {
            ClassificationDimension.document_prototype,
            ClassificationDimension.node_class,
        }
    }
    if (
        request.prototype_key is not None
        and known_values
        and request.prototype_key not in known_values
    ):
        raise HTTPException(
            status_code=404,
            detail=f"Unknown prototype key: {request.prototype_key}",
        )

    scoped_ids: set[str] = {doc_id}
    if request.include_descendants:
        frontier = [doc_id]
        while frontier:
            next_frontier: list[str] = []
            for parent_id in frontier:
                children = _list_documents(db, parent_id=parent_id) or []
                for child in children:
                    if child.id not in scoped_ids:
                        scoped_ids.add(child.id)
                        next_frontier.append(child.id)
            frontier = next_frontier

    updated = 0
    for candidate in _list_documents(db):
        if candidate.id not in scoped_ids:
            continue
        if request.page_start is not None or request.page_end is not None:
            if candidate.doc_type != DocType.page or candidate.sequence is None:
                continue
            if (
                request.page_start is not None
                and candidate.sequence < request.page_start
            ):
                continue
            if request.page_end is not None and candidate.sequence > request.page_end:
                continue
        candidate.prototype_key = request.prototype_key
        candidate.metadata = attribute_sources.with_sources(
            candidate.metadata, {attribute_sources.PROTOTYPE: chosen_by}
        )
        proposed = attribute_sources.pending(candidate, attribute_sources.PROTOTYPE)
        by_a_person = chosen_by.get("by") == attribute_sources.BY_PERSON or chosen_by.get("accepted_by")
        if candidate.id == doc_id and proposed and by_a_person:
            # A person's choice of kind answers the run's proposal waiting on this node (#5600):
            # accepted when it is the proposed kind, set aside otherwise.
            candidate.metadata = attribute_sources.answered(
                candidate.metadata,
                attribute_sources.PROTOTYPE,
                attribute_sources.ACCEPTED
                if proposed.get("value") == request.prototype_key
                else attribute_sources.REJECTED,
                by=chosen_by.get("accepted_by"),
            )
        candidate.updated_at = utc_now()
        db.save(candidate)
        updated += 1

    return (
        PrototypeAssignResponse(
            source_document_id=doc_id,
            prototype_key=request.prototype_key,
            updated_count=updated,
        ),
        sorted(scoped_ids),
    )


@router.put("/{doc_id}/prototype", response_model=PrototypeAssignResponse)
async def assign_document_prototype(
    doc_id: str,
    request: PrototypeAssignRequest,
    db: Database = Depends(get_library_database_for_write),
    ctx: "ActionContext" = Depends(action_context),
) -> PrototypeAssignResponse:
    result = await _run_document_write(
        registry.invoke,
        db,
        "document.assign_prototype",
        {"doc_id": doc_id, "request": request.model_dump(mode="json")},
        ctx,
    )
    return PrototypeAssignResponse.model_validate(result.result)


class ProposedKindAnswer(BaseModel):
    """A run's proposed kind for a node, answered by a person (#5600,
    `source.extract.kinds-proposed-as-prototypes`). The proposal itself is on the node, under
    `metadata.proposed_attributes.prototype` of `GET /api/documents/{id}`."""

    document_id: str
    prototype_key: str | None = Field(None, description="The node's kind after the answer.")
    state: str = Field(description="`accepted` or `rejected`.")
    audit_id: str | None = Field(None, description="The audited action: undoing it puts the proposal back.")


def _accepted_kind_params(db: Database, doc_id: str, ctx: "ActionContext") -> dict:
    """`document.assign_prototype`'s params for accepting the kind waiting on `doc_id` (its prototype
    made first when the project has none of that name)."""
    from fichero_server.workflows import attribute_sources

    proposed = attribute_sources.pending(_document_or_404(db, doc_id), attribute_sources.PROTOTYPE)
    if not proposed:
        raise HTTPException(status_code=404, detail=f"No proposed kind is waiting on {doc_id}")
    key = proposed["value"]
    known = {v.key for v in db.query(ClassificationValue)
             if v.dimension in {ClassificationDimension.document_prototype, ClassificationDimension.node_class}}
    if key not in known:
        import fichero_server.api.routes.document.classifications  # noqa: F401  (classification.create)

        registry.invoke(db, "classification.create", {
            "dimension": ClassificationDimension.document_prototype.value, "key": key,
            "label": proposed.get("label") or key,
            "description": f"Proposed by {(proposed.get('source') or {}).get('tool') or 'a run'}"}, ctx)
    # The existing audited assignment; its source is the run, accepted by this person.
    return {"doc_id": doc_id, "request": {"prototype_key": key},
            "source": {**(proposed.get("source") or {}), "accepted_by": ctx.actor or "owner"}}


@router.post("/{doc_id}/proposed-kind/accept", response_model=ProposedKindAnswer,
             summary="Accept the kind a run proposed for this node")
async def accept_proposed_kind(
    doc_id: str,
    db: Database = Depends(get_library_database_for_write),
    ctx: "ActionContext" = Depends(action_context),
) -> ProposedKindAnswer:
    """Assign the run's proposed kind as the node's prototype (made first when the project has none of that
    name), through the audited `document.assign_prototype`: its source stays the run (its record and what
    the model said), accepted by the caller, so no later run replaces it. 404 when no kind is waiting."""
    params = await _run_document_write(_accepted_kind_params, db, doc_id, ctx)
    result = await _run_document_write(registry.invoke, db, "document.assign_prototype", params, ctx)
    return ProposedKindAnswer(document_id=doc_id, prototype_key=result.result.get("prototype_key"),
                              state="accepted", audit_id=result.audit_id)


@router.post("/{doc_id}/proposed-kind/reject", response_model=ProposedKindAnswer,
             summary="Reject the kind a run proposed for this node")
async def reject_proposed_kind(
    doc_id: str,
    db: Database = Depends(get_library_database_for_write),
    ctx: "ActionContext" = Depends(action_context),
) -> ProposedKindAnswer:
    """Dismiss the run's proposed kind (kept, marked rejected, so the same kind is not proposed again); the
    node's kind is unchanged. One audited action, `document.reject_proposed_kind`. 404 when none is waiting."""
    result = await _run_document_write(
        registry.invoke, db, "document.reject_proposed_kind", {"doc_id": doc_id}, ctx
    )
    return ProposedKindAnswer(document_id=doc_id, prototype_key=result.result.get("prototype_key"),
                              state="rejected", audit_id=result.audit_id)


@router.get("/{doc_id}/page-ranges", response_model=PageRangeListResponse)
async def list_page_ranges(
    doc_id: str, db: Database = Depends(get_library_database)
) -> PageRangeListResponse:
    doc = _document_or_404(db, doc_id)
    ranges = [PageRangeItem(**item) for item in (doc.structure or [])]
    return PageRangeListResponse(items=ranges, count=len(ranges))


def upsert_page_ranges_impl(
    db: Database, doc_id: str, request: "PageRangeUpsertRequest"
) -> PageRangeListResponse:
    """Persist document page ranges using the synchronous DB layer."""
    doc = _document_or_404(db, doc_id)
    normalized: list[dict[str, Any]] = []
    for idx, item in enumerate(request.items):
        if item.page_start > item.page_end:
            raise HTTPException(
                status_code=422, detail="page_start must be <= page_end"
            )
        row = item.model_dump()
        row["id"] = row.get("id") or f"range-{idx + 1}"
        normalized.append(row)
    doc.structure = normalized
    doc.updated_at = utc_now()
    db.save(doc)
    return PageRangeListResponse(
        items=[PageRangeItem(**row) for row in normalized],
        count=len(normalized),
    )


@router.put("/{doc_id}/page-ranges", response_model=PageRangeListResponse)
async def upsert_page_ranges(
    doc_id: str,
    request: PageRangeUpsertRequest,
    db: Database = Depends(get_library_database_for_write),
    ctx: "ActionContext" = Depends(action_context),
) -> PageRangeListResponse:
    result = await _run_document_write(
        registry.invoke,
        db,
        "document.upsert_page_ranges",
        {"doc_id": doc_id, "request": request.model_dump(mode="json")},
        ctx,
    )
    return PageRangeListResponse.model_validate(result.result)


@router.get("/{doc_id}/page-ranges/at/{page}", response_model=PageRangeItem)
async def page_range_for_page(
    doc_id: str,
    page: int,
    db: Database = Depends(get_library_database),
) -> PageRangeItem:
    doc = _document_or_404(db, doc_id)
    for item in doc.structure or []:
        start = int(item.get("page_start", 0))
        end = int(item.get("page_end", 0))
        if start <= page <= end:
            return PageRangeItem(**item)
    raise HTTPException(status_code=404, detail=f"No page-range for page {page}")


def _cascade_delete_kg_rows(db: Database, doc_ids: set[str]) -> tuple[int, int]:
    """Delete KG claims sourced from any of ``doc_ids`` and prune entities
    left with no remaining claims.

    Without this, deleting a source document leaves orphaned
    ``KnowledgeClaim`` rows pointing at a ``source_document_id`` that
    404s, and ``KnowledgeEntity`` rows with nothing behind them (#1021).

    Writes no log of its own: the registered ``document.purge`` /
    ``document.delete`` action that calls it records the one ``ActionAudit`` row.

    Returns ``(claims_deleted, entities_pruned)``.
    """
    from fichero_server.models.knowledge import (
        KnowledgeClaim,
        KnowledgeEntity,
    )

    all_claims = db.query(KnowledgeClaim)
    orphaned = [
        c
        for c in all_claims
        if c.source_document_id in doc_ids
        or any(sid in doc_ids for sid in (c.source_ids or []))
    ]
    if not orphaned:
        return (0, 0)

    orphaned_ids = {c.id for c in orphaned}
    touched_entity_ids: set[str] = set()
    for claim in orphaned:
        touched_entity_ids.update(claim.entity_ids or [])
        db.delete(claim)

    # Prune entities whose only claims were the ones we just deleted.
    # An entity referenced by a claim sourced from a *different* document
    # survives — we only drop the genuinely-orphaned ones.
    remaining_entity_ids: set[str] = set()
    for claim in all_claims:
        if claim.id in orphaned_ids:
            continue
        remaining_entity_ids.update(claim.entity_ids or [])

    entities_pruned = 0
    for entity_id in touched_entity_ids - remaining_entity_ids:
        entity = db.get(KnowledgeEntity, entity_id)
        if entity is None:
            continue
        db.delete(entity)
        entities_pruned += 1

    return (len(orphaned), entities_pruned)


def restore_document_subtree_impl(db: Database, doc_id: str) -> list[str]:
    """Restore a soft-deleted document subtree using the synchronous DB layer."""
    target = _document_or_404(db, doc_id, include_deleted=True)
    to_restore_ids = _descendant_document_ids(db, target.id, include_deleted=True)
    return restore_documents_impl(db, doc_ids=to_restore_ids)


@router.delete("/{doc_id}", status_code=204)
async def delete_document(
    doc_id: str,
    db: Database = Depends(get_library_database_for_write),
    ctx: "ActionContext" = Depends(action_context),
):
    """Soft-delete a document and all descendants."""
    result = await _run_document_write(
        registry.invoke,
        db,
        "document.delete",
        {"doc_id": doc_id},
        ctx,
    )
    to_delete_ids = result.result["deleted_document_ids"]

    logger.info(
        "Soft-deleted document subtree: root=%s total=%s actor=%s",
        doc_id,
        len(to_delete_ids),
        ctx.actor,
    )


@router.post("/{doc_id}/restore", response_model=PutBackResponse)
async def restore_document(
    doc_id: str,
    db: Database = Depends(get_library_database_for_write),
    ctx: "ActionContext" = Depends(action_context),
) -> PutBackResponse:
    """Put Back (`safety.trash.put-back`): the item and what was deleted with it return to its
    old folder, or to the project's Sources folder when that folder is in the Trash or gone. The
    answer says where, in words."""
    result = await _run_document_write(
        registry.invoke,
        db,
        "document.restore",
        {"doc_id": doc_id},
        ctx,
    )
    return PutBackResponse.model_validate(result.result["put_back"])


@router.delete("/{doc_id}/purge", status_code=204)
async def purge_document(
    doc_id: str,
    db: Database = Depends(get_library_database_for_write),
    ctx: "ActionContext" = Depends(action_context),
):
    """Permanently delete a document subtree.

    Routed through the audited action layer like its four siblings — move,
    duplicate, delete, restore (#4488). It was the only one calling its impl
    directly and hand-rolling an emit, which left the write surface audited in
    INVERSE proportion to consequence: delete is soft and has a tested undo
    path, purge is permanent destruction of a subtree, and purge was the one
    operation leaving no row saying who did it. For an archive, "who
    permanently destroyed this and when" is the question an audit log exists
    to answer.

    The `document.purge` action already existed and simply had no caller, so
    this is wiring, not new capability. The hand-rolled emit is DELETED rather
    than left beside the audited one: the action's ChangeSpec emits the same
    `document.deleted` for the same ids, and two emit paths for one operation
    is the defect class this codebase keeps hitting.
    """
    result = await _run_document_write(
        registry.invoke,
        db,
        "document.purge",
        {"doc_id": doc_id},
        ctx,
    )
    payload = getattr(result, "result", result) or {}
    logger.info(
        "Purged document subtree: root=%s total=%s kg_claims_deleted=%s kg_entities_pruned=%s actor=%s",
        doc_id,
        len(payload.get("deleted_document_ids") or []),
        payload.get("kg_claims_deleted"),
        payload.get("kg_entities_pruned"),
        ctx.actor,
    )


@router.get("/{doc_id}/related", response_model=RelatedDocumentListResponse)
@off_loop
def related_documents(
    doc_id: str,
    limit: int = 20,
    db: Database = Depends(get_library_database),
) -> RelatedDocumentListResponse:
    """Documents related to this one, via two merged legs (#4120).

    Entity leg: aggregates entities across this doc's claims, then asks
    which OTHER docs have claims involving any of those same entities.
    Semantic leg: embedding neighbors of the doc's own stored vectors —
    works even before any knowledge extraction has run.

    Powers the 'Related' tab on the document inspector — useful for
    field notes and archival research where the user wants to follow
    a name or place across documents without manual searching.
    """
    _document_or_404(db, doc_id)

    import json as _json
    from collections import Counter

    # Step 1: gather distinct entity_ids from this doc's claims.
    try:
        raw_entity_id_values = db.knowledge_claim_entity_id_values(
            source_document_id=doc_id
        )
    except Exception as exc:  # noqa: BLE001
        logger.warning("related-documents claim lookup failed: %s", exc)
        raw_entity_id_values = []

    seed_entity_ids: set[str] = set()
    for raw in raw_entity_id_values:
        if not raw:
            continue
        try:
            ids = _json.loads(raw) if isinstance(raw, str) else raw
        except (TypeError, ValueError):
            logger.warning(
                "related-documents malformed entity_ids payload for %s: %r",
                doc_id,
                raw,
            )
            continue
        if isinstance(ids, list):
            for eid in ids:
                if isinstance(eid, str) and eid:
                    seed_entity_ids.add(eid)

    # Step 2: find docs whose claims reference ANY of those entities.
    # JSON-LIKE per-id is fine at this scale; for large entity sets we
    # could batch into a single regex but that's premature.
    counter: Counter[str] = Counter()
    sample_per_doc: dict[str, set[str]] = {}
    for entity_id in seed_entity_ids:
        try:
            related_doc_ids = db.knowledge_claim_source_document_ids_for_entity(
                entity_id
            )
        except Exception:
            continue
        seen_ids_for_entity: set[str] = set()
        for other_doc_id in related_doc_ids:
            if (
                not other_doc_id
                or other_doc_id == doc_id
                or other_doc_id in seen_ids_for_entity
            ):
                continue
            seen_ids_for_entity.add(other_doc_id)
            counter[other_doc_id] += 1
            sample_per_doc.setdefault(other_doc_id, set()).add(entity_id)

    # Step 3: semantic neighbors from the doc's own stored embeddings —
    # the leg that works before any claims exist. Failure degrades to the
    # entity leg (logged), never a 500: relatedness is best-effort context.
    similarity_by_doc: dict[str, float] = {}
    try:
        similarity_by_doc = dict(db.semantic_related_documents(doc_id, limit=limit))
    except Exception as exc:  # noqa: BLE001
        logger.warning("related-documents semantic lookup failed: %s", exc)

    if not counter and not similarity_by_doc:
        return RelatedDocumentListResponse(items=[], count=0)

    # Merge: cosine similarity is [0, 1]; each shared entity adds 0.05
    # (capped at 5) so both signals stack without either drowning the
    # other. ponytail: heuristic weights — tune when #4119 calibration lands.
    def _combined(other_id: str) -> float:
        return similarity_by_doc.get(other_id, 0.0) + 0.05 * min(
            counter.get(other_id, 0), 5
        )

    candidate_ids = set(counter) | set(similarity_by_doc)
    top_ids = sorted(candidate_ids, key=_combined, reverse=True)[:limit]
    out: list[RelatedDocumentsResponse] = []
    for other_id in top_ids:
        overlap_count = counter.get(other_id, 0)
        other = _get_document_row(db, other_id)
        if other is None:
            continue
        # #4580: a search-excluded document must not resurface as "related".
        if getattr(other, "exclude_from_search", False):
            continue
        # Resolve up to 3 sample entity names per related doc.
        sample_names: list[str] = []
        for sample_eid in list(sample_per_doc.get(other_id, set()))[:3]:
            try:
                name = db.knowledge_entity_canonical_name(sample_eid)
            except Exception:
                name = None
            if name:
                sample_names.append(name)
        doc_type_str = (
            other.doc_type.value
            if hasattr(other.doc_type, "value")
            else (str(other.doc_type) if other.doc_type else None)
        )
        file_type_str = (
            other.file_type.value
            if hasattr(other.file_type, "value") and other.file_type
            else (str(other.file_type) if other.file_type else None)
        )
        out.append(
            RelatedDocumentsResponse(
                document_id=other_id,
                name=other.name,
                doc_type=doc_type_str,
                file_type=file_type_str,
                shared_entities=overlap_count,
                sample_entity_names=sample_names,
                similarity=similarity_by_doc.get(other_id),
            )
        )
    return RelatedDocumentListResponse(items=out, count=len(out))


def backfill_pdf_pages_impl(db: Database) -> tuple[PdfBackfillResponse, list[str]]:
    """Create missing PDF page documents using the synchronous ingest helpers."""
    from fichero_server.importers.ingest import _create_pdf_page_children

    pdfs = _list_documents(db, file_type=FileType.pdf)
    pdfs_scanned = len(pdfs)
    pdfs_backfilled = 0
    pages_created = 0
    skipped = 0
    created_page_ids: list[str] = []

    for pdf in pdfs:
        if not pdf.path:
            skipped += 1
            continue
        try:
            existing_pages = _list_documents(db, parent_id=pdf.id, doc_type=DocType.page)
        except Exception:
            existing_pages = []
        if existing_pages:
            continue
        path = Path(pdf.path)
        if not path.exists():
            skipped += 1
            continue
        try:
            new_pages = _create_pdf_page_children(pdf, path, db, auto_embed=True)
            if new_pages:
                pdfs_backfilled += 1
                pages_created += len(new_pages)
                created_page_ids.extend([page.id for page in new_pages if page.id])
        except Exception as exc:  # noqa: BLE001
            logger.warning("PDF backfill failed for %s: %s", pdf.id, exc)
            skipped += 1

    return (
        PdfBackfillResponse(
            pdfs_scanned=pdfs_scanned,
            pdfs_backfilled=pdfs_backfilled,
            pages_created=pages_created,
            skipped=skipped,
        ),
        created_page_ids,
    )


@router.post("/pdfs/backfill-pages")
async def backfill_pdf_pages(
    db: Database = Depends(get_library_database_for_write),
    ctx: "ActionContext" = Depends(action_context),
) -> PdfBackfillResponse:
    """Find PDFs without page children and create the page Documents.

    This affects PDFs ingested before _create_pdf_page_children
    landed (or where Kreuzberg silently failed at ingest time): the
    sidebar shows the PDF as a leaf with no expandable child pages.

    For each PDF in the library, check whether it already has child
    documents with doc_type=page. If not, run the same _create_pdf_page_children
    helper that ingest uses now. Idempotent — re-running on a fully
    backfilled library is a no-op.
    """
    result = await _run_document_write(
        registry.invoke,
        db,
        "document.backfill_pdf_pages",
        {},
        ctx,
    )
    return PdfBackfillResponse.model_validate(result.result)


@router.post("/reorder")
async def reorder_documents(
    doc_ids: list[str],
    folder_path: str = "/",
    db: Database = Depends(get_library_database_for_write),
    ctx: "ActionContext" = Depends(action_context),
) -> ReorderResponse:
    """Reorder documents within a folder."""
    result = await _run_document_write(
        registry.invoke,
        db,
        "document.reorder",
        {"doc_ids": doc_ids, "folder_path": folder_path},
        ctx,
    )
    return ReorderResponse.model_validate(result.result)


class ImportBatchResponse(BaseModel):
    """What a dropped set became: its documents, and what happened to each layout file."""

    documents: list[Document]
    #: layout files that became a pass on their image
    imported_as_passes: list[str] = []
    #: layout file -> why its pass was not written
    not_imported: dict[str, str] = {}
    #: layout file -> why it paired with no image (it was imported as an ordinary file)
    unpaired: dict[str, str] = {}
    #: file -> why it was refused
    failed: dict[str, str] = {}
    #: the folder row, when the parts carried folder paths (`Top/sub/a.jpg`)
    folder_id: Optional[str] = None


def _stage_uploads(staging: Path, uploads: list[tuple[Path, str]]) -> tuple[list[Path], dict[Path, Path], dict[Path, int]]:
    """Lay uploads out under `staging` as a folder drop would be, each under the name the person's file had.

    Returns the listed paths, listed path -> upload temp, and the listed first image of each name
    carried by more than one upload -> that count. Files of one name (case aside) are each a page
    of their own: the first stands in `staging`, where pairing looks; the others are staged in a
    folder each, where they pair with nothing. Pairing reads the layout files only, so those are
    copied to their listed path; an image is only LISTED and imported from its upload temp.
    """
    import shutil

    from fichero_server.importers.interchange_pairing import IMAGE_SUFFIXES

    listed: list[Path] = []
    temp_for: dict[Path, Path] = {}
    first_of: dict[str, Path] = {}
    for index, (temp, name) in enumerate(uploads):
        if name.casefold() in first_of:
            folder = staging / f"same-name-{index}"
            folder.mkdir()
            named = folder / name
        else:
            named = staging / name
            first_of[name.casefold()] = named
        if named.suffix.lower() not in IMAGE_SUFFIXES:
            shutil.copyfile(temp, named)
        listed.append(named)
        temp_for[named] = temp
    counts = {key: sum(n.casefold() == key for _, n in uploads) for key in first_of}
    same_named = {first: counts[key] for key, first in first_of.items() if counts[key] > 1}
    return sorted(listed), temp_for, same_named


def _import_uploaded_set(
    db: Database, uploads: list[tuple[Path, str]], parent_id: str | None, ctx: "ActionContext"
) -> ImportBatchResponse:
    """Stage the uploads and hand them to `import_file_set`, the set importer a folder drop uses."""
    import shutil

    from fichero_server.api.routes.ingest.core import import_file_set

    staging = Path(tempfile.mkdtemp(prefix="fichero_drop_")).resolve()
    try:
        listed, staged, same_named = _stage_uploads(staging, uploads)
        docs, report = import_file_set(db, listed, ctx, parent_id=parent_id, staged=staged, same_named=same_named)
        return ImportBatchResponse(documents=docs, **report)
    finally:
        shutil.rmtree(staging, ignore_errors=True)


@router.post("/import-batch")
async def import_files_together(
    files: list[UploadFile],
    parent_id: Optional[str] = None,
    db: Database = Depends(get_library_database_for_write),
    ctx: "ActionContext" = Depends(action_context),
) -> ImportBatchResponse:
    """Import files dropped together (multipart, one `files` part each): images and their
    PAGE/ALTO/hOCR/TEI/.box/.txt pair exactly as when their folder is dropped. One file sent
    alone cannot pair -- its layout file is not in the request -- so a drop of several files
    comes here, one file or many. When every part's filename is a path inside one folder
    (`Top/sub/a.jpg`) the folder is rebuilt and imported as a local folder drop is (#4579)."""
    from fichero_server.db.storage import UploadTooLargeError, save_uploaded_file

    raw_names = [f.filename or "" for f in files]
    in_folders = [("/" in n or "\\" in n) for n in raw_names]
    if any(in_folders) and not all(in_folders):
        raise HTTPException(status_code=422, detail="send loose files, or the files of one folder, not both")
    if files and all(in_folders):
        return await _import_folder_parts(files, raw_names, parent_id, db, ctx)
    names = [Path(n).name for n in raw_names]
    if not files or any(not n or n.startswith(".") for n in names):
        raise HTTPException(status_code=422, detail="every file needs a name")
    uploads: list[tuple[Path, str]] = []
    # A file that is empty or over the upload limit is refused by its name in `failed` and the rest of the set is
    # imported; when no file is left, the request is refused with the first refusal's status and every reason.
    refused: dict[str, str] = {}
    status = 0
    try:
        for file, name in zip(files, names):
            try:
                temp = await save_uploaded_file(file)
            except UploadTooLargeError as exc:
                refused[name] = f"{name}: {exc}"
                status = status or 413
                continue
            if temp.stat().st_size == 0:
                temp.unlink(missing_ok=True)
                refused[name] = f"Empty upload refused: {name!r} contained no data"
                status = status or 422
                continue
            uploads.append((temp, name))
        if not uploads:
            raise HTTPException(status_code=status, detail="; ".join(refused.values()))
        report = await asyncio.to_thread(_import_uploaded_set, db, uploads, parent_id, ctx)
        report.failed = refused | report.failed
        return report
    finally:
        for temp, _name in uploads:
            temp.unlink(missing_ok=True)


async def _import_folder_parts(
    files: list[UploadFile], raw_names: list[str], parent_id: str | None, db: Database, ctx: "ActionContext"
) -> ImportBatchResponse:
    """The parts' filenames are paths inside one folder (`Top/sub/a.jpg`): rebuild the tree under a temp
    folder, so files of one name in different folders do not collide, and import it as a folder drop is."""
    from fichero_server.db.storage import UploadTooLargeError, save_uploaded_file

    paths = [_relative_upload_parts(n) for n in raw_names]
    if len({p[0] for p in paths}) != 1:
        raise HTTPException(status_code=422, detail="send the files of one folder, each named by its path inside it")
    uploads: list[tuple[Path, tuple[str, ...]]] = []
    try:
        for file, parts in zip(files, paths):
            try:
                temp = await save_uploaded_file(file)
            except UploadTooLargeError as exc:
                raise HTTPException(status_code=413, detail=f"{'/'.join(parts)}: {exc}") from exc
            uploads.append((temp, parts))
        return await asyncio.to_thread(_import_uploaded_folder, db, uploads, parent_id, ctx)
    finally:
        for temp, _parts in uploads:
            temp.unlink(missing_ok=True)


def _relative_upload_parts(raw: str) -> tuple[str, ...]:
    """The folder-relative path an upload carries as its filename, as parts; a part that climbs, is
    hidden or is empty, or an absolute path, is refused."""
    parts = tuple(p for p in raw.replace("\\", "/").split("/"))
    if raw.startswith(("/", "\\")) or len(parts) < 2 or any(p in ("", ".", "..") or p.startswith(".") for p in parts):
        raise HTTPException(status_code=422, detail=f"{raw!r} is not a path inside one folder")
    return parts


def _import_uploaded_folder(
    db: Database, uploads: list[tuple[Path, tuple[str, ...]]], parent_id: str | None, ctx: "ActionContext"
) -> ImportBatchResponse:
    """Lay the uploads out under one temp folder with their relative paths, then run `import.folder`
    (copy mode) on it, the action a local folder drop runs."""
    import shutil

    staging = Path(tempfile.mkdtemp(prefix="fichero_folder_")).resolve()
    try:
        for temp, parts in uploads:
            target = staging.joinpath(*parts)
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(temp, target)
        result = registry.invoke(
            db, "import.folder", {"path": str(staging / uploads[0][1][0]), "parent_id": parent_id, "mode": "copy"}, ctx
        )
        docs = [d for d in (db.get(Document, i) for i in result.result["document_ids"]) if d is not None]
        return ImportBatchResponse(documents=docs, folder_id=result.result.get("folder_id"))
    finally:
        shutil.rmtree(staging, ignore_errors=True)


@router.put("/{doc_id}/move")
async def move_document(
    doc_id: str,
    parent_id: Optional[str] = Query(None),
    request: Request = None,
    db: Database = Depends(get_library_database_for_write),
    ctx: "ActionContext" = Depends(action_context),
) -> Document:
    """Move a document to a new parent location.

    Accepts parent_id as either a query parameter or in the request body for flexibility.
    """
    if request is not None:
        unexpected_query_keys = sorted(set(request.query_params.keys()) - {"parent_id"})
        if unexpected_query_keys:
            raise HTTPException(
                status_code=422,
                detail=f"Unexpected query parameter(s): {', '.join(unexpected_query_keys)}",
            )
    result = await _run_document_write(
        registry.invoke,
        db,
        "document.move",
        {"doc_id": doc_id, "parent_id": parent_id},
        ctx,
    )
    doc = Document.model_validate(result.result)
    logger.info(f"Moved document: {doc_id} to parent: {parent_id}")

    return doc


@router.post("/{doc_id}/duplicate")
async def duplicate_document(
    doc_id: str,
    parent_id: Optional[str] = Query(None),
    db: Database = Depends(get_library_database_for_write),
    ctx: "ActionContext" = Depends(action_context),
) -> Document:
    """Deep-copy a document (subtree included) — beside the original, or
    into ``parent_id`` when given (Option-drag copy)."""
    result = await _run_document_write(
        registry.invoke,
        db,
        "document.duplicate",
        {"doc_id": doc_id, "parent_id": parent_id},
        ctx,
    )
    doc = Document.model_validate(result.result)
    logger.info(f"Duplicated document: {doc_id} -> {doc.id}")
    return doc


def cleanup_orphan_documents_impl(
    db: Database, *, library_path: str
) -> tuple[OrphanCleanupResponse, list[str]]:
    """Remove unreachable document rows using the synchronous DB layer."""
    all_docs = _list_documents(db)
    if not all_docs:
        return OrphanCleanupResponse(orphaned_documents_deleted=0, artifacts_deleted=0), []

    docs_by_parent: dict[str | None, list[Document]] = {}
    for item in all_docs:
        docs_by_parent.setdefault(item.parent_id, []).append(item)

    reachable: set[str] = set()
    stack = [item.id for item in docs_by_parent.get(None, [])]

    while stack:
        doc_id = stack.pop()
        if doc_id in reachable:
            continue
        reachable.add(doc_id)
        for child in docs_by_parent.get(doc_id, []):
            stack.append(child.id)

    orphaned = [item for item in all_docs if item.id not in reachable]
    artifacts_deleted = 0

    if orphaned:
        # #5070: no snapshot, no cleanup. This used to ignore the result, so on
        # an open library — which is any library in use — it deleted orphans with
        # no way back and only a log line to say so.
        try:
            auto_snapshot_before_risky_operation(
                library_path,
                reason=f"Before cleanup of {len(orphaned)} orphan document(s)",
            )
        except SnapshotRefused as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from exc

    for orphan in orphaned:
        artifacts = db.query(Artifact, document_id=orphan.id)
        artifacts_deleted += len(artifacts)
        for artifact in artifacts:
            db.delete(artifact)
        db.delete_embedding(orphan.id)
        db.delete(orphan)

    if orphaned:
        logger.info(
            "Cleanup removed %s orphan documents and %s artifacts",
            len(orphaned),
            artifacts_deleted,
        )

    return (
        OrphanCleanupResponse(
            orphaned_documents_deleted=len(orphaned),
            artifacts_deleted=artifacts_deleted,
        ),
        [item.id for item in orphaned],
    )


@router.post("/cleanup-orphans")
async def cleanup_orphan_documents(
    db: Database = Depends(get_library_database_for_write),
    ctx: "ActionContext" = Depends(action_context),
) -> OrphanCleanupResponse:
    """Remove unreachable/orphan document rows.

    A document is considered orphaned when it is not reachable from any root
    document (parent_id is None). This catches records left behind by past
    non-cascading deletes and malformed parent chains.
    """
    result = await _run_document_write(
        registry.invoke,
        db,
        "document.cleanup_orphans",
        {},
        ctx,
    )
    return OrphanCleanupResponse.model_validate(result.result)


# =============================================================================
# Document mutation impls — the proven business logic, extracted so BOTH the
# route handler and the audited action (EPIC #1848 / #2014) drive the SAME code
# (iterate-not-replace: wrapped, never re-derived). Emission to the observable
# layer stays with the caller (route OR registry.invoke). Each raises
# HTTPException on bad input exactly as the route did.
# =============================================================================


def create_document_impl(db: Database, doc: "DocumentCreate") -> Document:
    """Create + persist a new document (validating the parent if specified)."""
    try:
        validate_stored_document_path(
            doc.path,
            Path(db.path).parent,
            storage_base=storage_settings.base_path,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    if doc.path and doc.doc_type == DocType.file:
        stored = Path(doc.path).expanduser()
        stored = stored if stored.is_absolute() else Path(db.path).parent / stored
        if stored.is_dir():  # `importer.a-folder-is-never-one-file`
            from fichero_server.api.routes.ingest.core import folder_is_not_a_file

            raise HTTPException(status_code=400, detail=folder_is_not_a_file(stored.name))
    new_doc = Document(
        name=doc.name,
        parent_id=doc.parent_id,
        node_kind=doc.node_kind,
        doc_type=doc.doc_type,
        file_type=doc.file_type,
        path=doc.path,
        page_content=doc.page_content,
        metadata=doc.metadata,
        prototype_key=doc.prototype_key,
        position_x=doc.position_x,
        position_y=doc.position_y,
        position_z=doc.position_z,
        rotation_z=doc.rotation_z,
        scale=doc.scale,
        z_index=doc.z_index or 0,
    )
    if doc.parent_id:
        parent = _get_document_row(db, doc.parent_id)
        if not parent:
            raise HTTPException(
                status_code=400, detail=f"Parent not found: {doc.parent_id}"
            )
    db.save(new_doc)
    return new_doc


def update_document_impl(
    db: Database, doc_id: str, update: "DocumentUpdate"
) -> tuple[Document, dict[str, Any], list[str]]:
    """Apply a partial update to a document.

    Returns ``(doc, before_snapshot, changed_fields)``. ``before_snapshot`` is
    the full pre-mutation row — the undo payload the action inverts to
    ``document.restore``.
    """
    doc = _document_or_404(db, doc_id)
    _reject_if_document_read_only(doc, "edited")

    before = doc.model_dump(mode="json")

    # Apply updates
    # exclude_unset filters fields the client didn't provide. exclude_none
    # ALSO filters fields the client sent as JSON null. The Swift OpenAPI
    # client serializes every optional argument as a JSON null when the
    # caller omits it — so a routine page_content edit arrives here as
    # `{page_content: "...", name: null, parent_id: null, ...}`. Without
    # exclude_none, those nulls would clobber existing values. Combined,
    # the only fields that mutate are ones the client explicitly set to a
    # non-null value. (#774 + audit on 2026-05-03.)
    update_data = update.model_dump(exclude_unset=True, exclude_none=True)
    expected = update_data.pop("expected_updated_at", None)
    if expected is not None and not same_version(expected, doc.updated_at):
        raise HTTPException(status_code=409, detail={
            "reason": "stale",
            "message": ("this was changed since you opened it; nothing was written. "
                        "Keep yours (save again against the current version), take theirs, or compare."),
            "document_id": doc.id,
            "expected_updated_at": ensure_utc(expected).isoformat(),
            "updated_at": ensure_utc(doc.updated_at).isoformat(),
            "current_page_content": doc.page_content,
            "current_name": doc.name,
        })
    if "path" in update_data:
        try:
            validate_stored_document_path(
                update_data.get("path"),
                Path(db.path).parent,
                storage_base=storage_settings.base_path,
            )
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    # parent_id is NEVER mutated by this endpoint even if the client sends
    # a non-null value — reparenting must go through the dedicated
    # PUT /api/documents/{doc_id}/move endpoint to keep hierarchy mutations
    # explicit and auditable.
    update_data.pop("parent_id", None)

    # Mark user edits to page_content BEFORE applying field updates, so
    # downstream workflows (transcription, etc.) can detect and avoid
    # silently overwriting what the user typed. Stored in metadata so no
    # schema migration is needed. See issue #672.
    if "page_content" in update_data:
        existing_metadata = doc.metadata if isinstance(doc.metadata, dict) else {}
        incoming_metadata = update_data.get("metadata")
        if isinstance(incoming_metadata, dict):
            merged_metadata = {**existing_metadata, **incoming_metadata}
        else:
            merged_metadata = dict(existing_metadata)
        merged_metadata["page_content_user_edited_at"] = utc_now().isoformat()
        # A person's own text answers the repair's "read this page again" (#6002).
        from fichero_server.maintenance.page_text_repair import without_needs_rereading

        update_data["metadata"] = without_needs_rereading(merged_metadata)

    # A page's kind changed here is a person's correction: the sorting job never overwrites it (#5578).
    from fichero_server.recipes import sorting

    incoming_attrs = update_data.get("attributes")
    existing_attrs = doc.attributes if isinstance(doc.attributes, dict) else {}
    if isinstance(incoming_attrs, dict) and incoming_attrs.get(sorting.KIND) not in (
        None, existing_attrs.get(sorting.KIND)
    ):
        update_data["attributes"] = {**incoming_attrs, sorting.SET_BY: sorting.BY_PERSON}

    # Any attribute (or kind) a person adds, changes or removes here is theirs: it cites nothing and a
    # later run never overwrites it (#5600, `source.extract.attributes-cite`).
    from fichero_server.workflows import attribute_sources

    person_keys: dict[str, dict] = {}
    if isinstance(incoming_attrs, dict):
        person_keys.update(attribute_sources.person_changed(existing_attrs, update_data["attributes"]))
        person_keys.pop(sorting.SET_BY, None)
    if "prototype_key" in update_data and update_data["prototype_key"] != doc.prototype_key:
        person_keys[attribute_sources.PROTOTYPE] = {"by": attribute_sources.BY_PERSON}
    if person_keys:
        update_data["metadata"] = attribute_sources.with_sources(
            update_data.get("metadata", doc.metadata), person_keys
        )

    for field, value in update_data.items():
        setattr(doc, field, value)

    # Update timestamp
    doc.updated_at = utc_now()

    db.save(doc)

    # Re-embed when page_content changed so search reflects the user's edit, as a queued job
    # (`activity.auto.reembed-on-change`, #5360): the embed is seconds a request must not pay, and
    # the job shows in Activity. It reads the page's current text when it runs. (#481 follow-up)
    if "page_content" in update_data and doc.page_content:
        from fichero_server.actions.page_text_cache import queue_reembed

        queue_reembed(db, [doc_id])

    return doc, before, list(update_data.keys())


def _reject_if_document_read_only(doc: Document, operation: str) -> None:
    """Raise 403 when ``doc`` is a locked node (#11 Phase 1 enforcement).

    The Default Workflows container and its preset mirrors carry
    ``attributes.read_only=True`` (see ``Database._save_workflow_document``).
    The workflow routes already enforce this via ``_reject_if_read_only``;
    this closes the document-tree side, where move/rename/delete previously
    succeeded — a moved container even persisted across reopens. Seeding
    itself uses ``db.save`` directly, so re-seeds are unaffected.
    """
    attrs = doc.attributes if isinstance(doc.attributes, dict) else {}
    if attrs.get("read_only"):
        raise HTTPException(
            status_code=403,
            detail=f"{doc.name or doc.id} is read-only and cannot be {operation}",
        )


def _move_would_create_cycle(
    db: Database, doc_id: str, parent_id: str, *, include_deleted: bool = False
) -> bool:
    """True when re-parenting ``doc_id`` under ``parent_id`` forms a cycle.

    Walks the target parent's ancestor chain; if ``doc_id`` appears, the target
    sits inside the document being moved and the move would detach the subtree
    from the root — after which orphan cleanup would silently delete it. The
    walk is bounded so a pre-existing malformed (cyclic) chain terminates.
    ``include_deleted`` walks through ancestors in the Trash too (Put Back: the
    document being placed is itself in the Trash).
    """
    current: str | None = parent_id
    guard = 0
    while current is not None and guard <= 10_000:
        if current == doc_id:
            return True
        row = _get_document_row(db, current, include_deleted=include_deleted)
        current = row.parent_id if row is not None else None
        guard += 1
    return False


def move_document_impl(
    db: Database, doc_id: str, parent_id: str | None
) -> tuple[Document, dict[str, Any]]:
    """Re-parent a document. Returns ``(doc, before_snapshot)``."""
    doc = _document_or_404(db, doc_id)
    _reject_if_document_read_only(doc, "moved")

    # Verify new parent exists if specified
    if parent_id:
        parent = _get_document_row(db, parent_id)
        if not parent:
            raise HTTPException(
                status_code=400, detail=f"Parent not found: {parent_id}"
            )
        # Locked containers don't accept new children either — nothing may
        # be filed into Default Workflows except the seeder (db.save path).
        _reject_if_document_read_only(parent, "added to")
        # Reject self/descendant parents: the UI's SidebarMovePolicy guards
        # its own drags, but the API must hold the no-cycle invariant for
        # every client — a cycled subtree becomes unreachable and orphan
        # cleanup then deletes it.
        if _move_would_create_cycle(db, doc_id, parent_id):
            raise HTTPException(
                status_code=400,
                detail=(
                    f"Cannot move {doc_id} into itself or its own descendant "
                    f"({parent_id})"
                ),
            )

    before = doc.model_dump(mode="json")
    doc.parent_id = parent_id
    doc.updated_at = utc_now()
    db.save(doc)
    return doc, before


def duplicate_document_impl(
    db: Database,
    doc_id: str,
    parent_id: str | None = None,
    to_root: bool = False,
) -> tuple[Document, list[str]]:
    """Deep-copy a document subtree. Returns ``(root copy, all new ids)``.

    Finder semantics: with no ``parent_id`` the root copy lands beside the
    original named "<name> copy"; with a ``parent_id`` (Option-drag copy) it
    lands in that folder keeping its name — Finder only suffixes same-folder
    copies. Descendants keep their names. Copies get fresh ids and
    timestamps; ``page_content``/metadata/attributes ride along, but derived
    artifact rows are NOT copied (they regenerate on demand) and copies are
    not re-embedded here — a reindex covers search. Locked nodes (Default
    Workflows container/mirrors) refuse — duplicate the workflow via the
    workflow route instead — and locked targets accept no copies.
    """
    src = _document_or_404(db, doc_id)
    _reject_if_document_read_only(src, "duplicated")

    if parent_id is not None:
        parent = _get_document_row(db, parent_id)
        if not parent:
            raise HTTPException(
                status_code=400, detail=f"Parent not found: {parent_id}"
            )
        _reject_if_document_read_only(parent, "added to")
        # A target inside the source subtree would make the recursion copy
        # its own output (runaway growth) — same ancestor walk as move.
        if _move_would_create_cycle(db, doc_id, parent_id):
            raise HTTPException(
                status_code=400,
                detail=(
                    f"Cannot copy {doc_id} into itself or its own descendant "
                    f"({parent_id})"
                ),
            )

    # ``parent_id=None`` is ambiguous between "beside the original" and
    # "into the library root" — ``to_root`` disambiguates (Option-drop on a
    # root insertion line copies to root explicitly).
    if to_root:
        target_parent_id: str | None = None
    elif parent_id is not None:
        target_parent_id = parent_id
    else:
        target_parent_id = src.parent_id
    lands_beside_original = target_parent_id == src.parent_id
    root_name = f"{src.name} copy" if lands_beside_original else src.name

    new_ids: list[str] = []

    def copy_one(node: Document, parent_id: str | None, name: str | None) -> Document:
        data = node.model_dump(mode="json")
        for field in ("id", "created_at", "updated_at"):
            data.pop(field, None)
        dup = Document(**data)
        dup.parent_id = parent_id
        if name is not None:
            dup.name = name
        now = utc_now()
        dup.created_at = now
        dup.updated_at = now
        db.save(dup)
        new_ids.append(dup.id)
        return dup

    # Iterative walk (explicit stack): a pathologically deep tree must not
    # blow Python's recursion limit mid-copy and strand partial rows
    # (review suggestion). Order within a level doesn't matter — children
    # keep their own sort_order values.
    root_copy = copy_one(src, target_parent_id, root_name)
    stack: list[tuple[str, str]] = [(src.id, root_copy.id)]
    while stack:
        source_id, copy_parent_id = stack.pop()
        for child in _list_documents(db, parent_id=source_id, include_deleted=False):
            child_copy = copy_one(child, copy_parent_id, None)
            stack.append((child.id, child_copy.id))
    return root_copy, new_ids


def reorder_documents_impl(
    db: Database, doc_ids: list[str], folder_path: str = "/"
) -> list[dict[str, Any]]:
    """Persist ``sort_order`` per document by list position.

    Returns the pre-mutation snapshots (in input order) so undo can restore the
    exact prior ``sort_order`` values — re-running reorder with the old list is
    NOT a faithful inverse because it re-bases every value to ``0..n-1`` and
    loses any prior non-contiguous ordering.
    """
    before_snapshots: list[dict[str, Any]] = []
    for i, doc_id in enumerate(doc_ids):
        doc = _document_or_404(db, doc_id)

        # For now, only update documents in the specified folder path
        # In a more complex system, we'd verify the document is in the right folder
        before_snapshots.append(doc.model_dump(mode="json"))
        doc.sort_order = i
        db.save(doc)
    return before_snapshots


def patch_workspace_items_impl(
    db: Database, doc_id: str, request: "WorkspacePatchRequest"
) -> tuple[Document, dict[str, Any]]:
    """Atomically add/remove/reorder workspace curated items.

    Returns ``(doc, before_snapshot)``. The before-snapshot is the full
    pre-mutation document so undo restores the prior ``curated_items`` exactly.
    """
    doc = _workspace_doc_or_404(db, doc_id)
    before = doc.model_dump(mode="json")
    current_items = _normalize_curated_items(doc.curated_items)
    by_id = {item["id"]: item for item in current_items}

    for remove_id in request.remove_ids:
        by_id.pop(remove_id, None)

    now_iso = utc_now().isoformat()
    for incoming in request.add:
        payload = incoming.model_dump()
        payload["added_at"] = payload.get("added_at") or now_iso
        by_id[payload["id"]] = payload

    ordered_ids: list[str]
    if request.reorder_ids is not None:
        seen = set()
        ordered_ids = []
        for item_id in request.reorder_ids:
            if item_id in by_id and item_id not in seen:
                ordered_ids.append(item_id)
                seen.add(item_id)
        for item in current_items:
            item_id = item["id"]
            if item_id in by_id and item_id not in seen:
                ordered_ids.append(item_id)
                seen.add(item_id)
        for item_id in by_id:
            if item_id not in seen:
                ordered_ids.append(item_id)
                seen.add(item_id)
    else:
        ordered_ids = [item["id"] for item in current_items if item["id"] in by_id]
        for item_id in by_id:
            if item_id not in ordered_ids:
                ordered_ids.append(item_id)

    doc.is_workspace = True
    doc.curated_items = [by_id[item_id] for item_id in ordered_ids]
    doc.updated_at = utc_now()
    db.save(doc)
    return doc, before


def batch_exclude_documents_impl(
    db: Database, request: "DocumentBatchExcludeRequest"
) -> tuple[list[str], list[dict[str, Any]]]:
    """Toggle exclude-from-processing on multiple documents.

    Returns ``(updated_ids, before_snapshots)``. De-duplicates input ids; raises
    404 on the first unknown id (matching the route). Returns before-snapshots
    for action undo. Writes NO ``MutationLog`` row: #4864
    (audit.one-operation-has-one-undo) -- ``document.batch_exclude``'s own
    ActionAudit is the one trail, its inverse the one undo.
    """
    seen: set[str] = set()
    updated_ids: list[str] = []
    before_snapshots: list[dict[str, Any]] = []
    for document_id in request.document_ids:
        normalized_id = str(document_id).strip()
        if not normalized_id or normalized_id in seen:
            continue
        seen.add(normalized_id)

        doc = _document_or_404(db, normalized_id)

        before = doc.model_dump(mode="json")
        before_snapshots.append(before)
        if request.scope == DocumentExclusionScope.search:
            doc.exclude_from_search = request.excluded
        else:
            doc.exclude_from_processing = request.excluded
        doc.updated_at = utc_now()
        db.save(doc)
        updated_ids.append(doc.id)
    return updated_ids, before_snapshots


def _strict_language_name(value: str) -> str:
    """A BCP 47 tag or a language name, as the canonical name the engine stores; 422 when no language answers."""
    from fichero_server.recipes.names import language_name, resolve_language

    try:
        tag = resolve_language(value.strip())
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return language_name(tag)


def _strict_script_code(value: str) -> str:
    """An ISO 15924 code or a script name, as the code; 422 when no script answers."""
    from fichero_server.recipes.names import resolve_script

    try:
        return resolve_script(value)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


def set_language_script_impl(
    db: Database, request: "DocumentLanguageScriptRequest"
) -> tuple[list[str], list[dict[str, Any]]]:
    """Set a person's language and/or script on the documents a request selects (#8460).

    Values are resolved before anything is written, so an unknown language or script writes nothing. The
    selection is the union of the given ids, the folder's documents at any depth, and the documents whose
    name starts with the prefix; each is changed once. Returns ``(updated_ids, before_snapshots)``.
    """
    from fichero_server.llm.language_policy import (
        SOURCE_USER,
        STATUS_KNOWN,
        build_language_meta,
        set_user_language,
    )

    language = _strict_language_name(request.language) if request.language is not None else None
    script = _strict_script_code(request.script) if request.script is not None else None

    selected: list[str] = []
    seen: set[str] = set()

    def select(document_id: str) -> None:
        if document_id not in seen:
            seen.add(document_id)
            selected.append(document_id)

    for raw_id in request.document_ids or []:
        normalized = str(raw_id).strip()
        if normalized:
            select(_document_or_404(db, normalized).id)
    if request.folder_id:
        _document_or_404(db, request.folder_id)
        for descendant_id in _descendant_document_ids(db, request.folder_id, include_deleted=False):
            select(descendant_id)
    if request.name_prefix:
        for row in _list_documents(db):
            if (row.name or "").startswith(request.name_prefix):
                select(row.id)

    updated_ids: list[str] = []
    before_snapshots: list[dict[str, Any]] = []
    for document_id in selected:
        doc = _document_or_404(db, document_id)
        before_snapshots.append(doc.model_dump(mode="json"))
        if language is not None:
            set_user_language(doc, language)
        if script is not None:
            doc.script = script
            doc.script_meta = build_language_meta(
                status=STATUS_KNOWN, source=SOURCE_USER, basis="asserted by a user",
            )
        doc.updated_at = utc_now()
        db.save(doc)
        updated_ids.append(doc.id)
    return updated_ids, before_snapshots


def delete_document_impl(
    db: Database, doc_id: str, *, actor: str
) -> tuple[list[str], list[dict[str, Any]]]:
    """Soft-delete a document subtree, preserving rows for trash / restore."""
    doc = _document_or_404(db, doc_id)
    # 403 (not a silent skip): a delete aimed at a locked node — the Default
    # Workflows container or a preset mirror — must fail loudly. Deleting the
    # container would soft-delete every mirror inside it in one call.
    _reject_if_document_read_only(doc, "deleted")
    deleted_at = utc_now()
    before_snapshots: list[dict[str, Any]] = []
    to_delete_ids: list[str] = []
    for current_id in _descendant_document_ids(db, doc.id, include_deleted=True):
        current_doc = _get_document_row(db, current_id, include_deleted=True)
        if current_doc is None:
            continue
        if current_doc.deleted_at is not None:
            # Already in the Trash on its own: it keeps its own when and who, and stays its own
            # item there (`safety.trash.lists-what-and-why`); Put Back of this folder leaves it.
            continue
        to_delete_ids.append(current_id)
        before_snapshots.append(current_doc.model_dump(mode="json"))
        current_doc.deleted_at = deleted_at
        current_doc.deleted_by = actor
        current_doc.updated_at = deleted_at
        db.save(current_doc)
        drop_edited_pictures(db.path.parent, current_id)  # made again from the edit chain if the page is put back

    return to_delete_ids, before_snapshots


def purge_document_impl(
    db: Database, doc_id: str, *, library_path: str | None = None
) -> tuple[list[str], int, int, list[dict[str, Any]], list[dict[str, Any]]]:
    """Hard-delete a document + all descendants, returning everything undo needs.

    Returns ``(to_delete_ids, claims_deleted, entities_pruned, document_snapshots,
    artifact_snapshots)``. The document + artifact snapshots are captured BEFORE
    deletion so the audited action can invert to ``document.restore``. The KG
    cascade has no undo — ``document.restore`` restores only the document
    + artifact rows.
    """
    doc = _document_or_404(db, doc_id, include_deleted=True)
    to_delete_ids = _descendant_document_ids(db, doc.id, include_deleted=True)

    if library_path:
        # #5070: NO SNAPSHOT, NO DELETE. This is a permanent removal of a
        # document and every descendant — the most destructive thing the app
        # does — and it is written to snapshot first. On an open library the
        # snapshot silently never happened, so the subtree went for good with a
        # warning in a log nobody reads. Refusing is the only honest answer.
        try:
            auto_snapshot_before_risky_operation(
                library_path,
                reason=(
                    f"Before deleting document subtree {doc_id} "
                    f"({len(to_delete_ids)} document(s))"
                ),
            )
        except SnapshotRefused as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from exc

    # Snapshot documents BEFORE deletion so undo can restore them verbatim.
    document_snapshots: list[dict[str, Any]] = []
    for current_id in to_delete_ids:
        snap_doc = _get_document_row(db, current_id, include_deleted=True)
        if snap_doc is not None:
            document_snapshots.append(snap_doc.model_dump(mode="json"))

    artifact_snapshots: list[dict[str, Any]] = []
    for current_id in to_delete_ids:
        artifacts = db.query(Artifact, document_id=current_id)
        for artifact in artifacts:
            artifact_snapshots.append(artifact.model_dump(mode="json"))
            db.delete(artifact)
        db.delete_embedding(current_id)
        drop_edited_pictures(db.path.parent, current_id)

    # Cascade KG cleanup before the documents go — claims reference docs
    # by id string, so order doesn't matter, but doing it here keeps the
    # teardown in one place.
    claims_deleted, entities_pruned = _cascade_delete_kg_rows(db, set(to_delete_ids))

    # Delete children first for clean hierarchical teardown.
    for current_id in reversed(to_delete_ids):
        current_doc = _get_document_row(db, current_id, include_deleted=True)
        if current_doc:
            db.delete(current_doc)

    return (
        to_delete_ids,
        claims_deleted,
        entities_pruned,
        document_snapshots,
        artifact_snapshots,
    )


def restore_documents_impl(
    db: Database,
    *,
    doc_ids: list[str] | None = None,
    documents: list[dict[str, Any]] | None = None,
    artifacts: list[dict[str, Any]] | None = None,
) -> list[str]:
    """Restore soft-deleted docs by id, or re-create rows from snapshots.

    The single inverse used by every undoable document action: it reuses the
    proven ``model_validate`` round-trip so undo restores the exact pre-mutation
    rows rather than re-deriving a field diff.
    """
    restored_ids: list[str] = []
    seen_doc_ids: set[str] = set()

    for document_id in doc_ids or []:
        doc = _get_document_row(db, document_id, include_deleted=True)
        if doc is None:
            continue
        doc.deleted_at = None
        doc.deleted_by = None
        doc.updated_at = utc_now()
        db.save(doc)
        restored_ids.append(doc.id)
        seen_doc_ids.add(doc.id)

    for snapshot in documents or []:
        restored = Document.model_validate(snapshot)
        db.save(restored)
        if restored.id not in seen_doc_ids:
            restored_ids.append(restored.id)
            seen_doc_ids.add(restored.id)
    for snapshot in artifacts or []:
        # #4924, the same rule as `artifacts.py::_restore_artifact_impl`:
        # the marker is read from the STORE and a converted artifact's kept
        # block is never rewritten. A recorded dump is a picture of the
        # past; whether this artifact's boxes are segment rows now, and
        # what the machine originally produced, are facts about the
        # present. A bulk restore cannot refuse a whole document over one
        # artifact, so it keeps the block and restores everything else.
        from fichero_server.api.routes.document.segment_conversion import (
            restored_artifact_row,
        )

        db.save(restored_artifact_row(db, snapshot, refuse_different_boxes=False))
    return restored_ids


# =============================================================================
# Action layer registration (EPIC #1848 / #2014) — DOCUMENT domain sweep
# =============================================================================
#
# Each action WRAPS the proven ``*_impl`` above (iterate-not-replace) and routes
# through ``registry.invoke`` so chat tools / App Intents / tests / the audit
# log all drive the SAME code the UI routes do (the routes call the same
# ``*_impl`` directly and emit), matching the entity.merge / claim.* pattern.
#
# Undo is data, not code: ``ChangeSpec.before/after`` becomes the ActionAudit
# undo payload, and every undoable verb inverts to ``document.restore`` (or
# ``document.delete`` for create). The inverse chain:
#   * document.create          -> document.delete
#   * document.update          -> document.restore (before snapshot)
#   * document.move            -> document.restore (before snapshot)
#   * document.reorder         -> document.restore (prior sort_order snapshots)
#   * document.patch_workspace -> document.restore (before snapshot)
#   * document.batch_exclude   -> document.restore (before snapshots)
#   * document.delete          -> document.restore (doc + artifact snapshots)



class DocumentUpdateActionParams(BaseModel):
    """Params for document.update — the path doc_id + the partial update body.

    ``update`` is a nested :class:`DocumentUpdate` so the registry's
    ``model_validate`` preserves exclude-unset semantics: only fields actually
    present are applied.
    """

    doc_id: str = Field(description="Document id to update")
    update: DocumentUpdate = Field(description="Partial document update")


class DocumentDeleteParams(BaseModel):
    """Params for document.delete — also the inverse of document.create."""

    doc_id: str = Field(description="Document id to delete (cascades to subtree)")
    moved_to: TrashMovedTo | None = Field(
        default=None,
        description=(
            "Set by a move between projects: the target project's name and the transfer's id. The "
            "Trash then lists the item as 'moved to <project> on <date>' (`safety.trash.lists-what-and-why`)."
        ),
    )


class DocumentMoveParams(BaseModel):
    """Params for document.move."""

    doc_id: str = Field(description="Document id to re-parent")
    parent_id: str | None = Field(
        default=None, description="New parent id (None moves to root)"
    )


class DocumentDuplicateParams(BaseModel):
    """Params for document.duplicate."""

    doc_id: str = Field(description="Document id to deep-copy (subtree included)")
    parent_id: str | None = Field(
        default=None,
        description=(
            "Folder the copy lands in (Option-drag copy). Omitted: beside "
            "the original with a ' copy' name suffix."
        ),
    )
    to_root: bool = Field(
        default=False,
        description=(
            "Copy to the library root (Option-drop on a root insertion "
            "line) — disambiguates from the beside-the-original default."
        ),
    )


class DocumentReorderParams(BaseModel):
    """Params for document.reorder."""

    doc_ids: list[str] = Field(description="Document ids in their new order")
    folder_path: str = Field(default="/", description="Folder path scope")


class WorkspacePatchActionParams(BaseModel):
    """Params for document.patch_workspace — the path doc_id + the patch body."""

    doc_id: str = Field(description="Workspace (folder) document id")
    patch: WorkspacePatchRequest = Field(description="Add/remove/reorder spec")


class DocumentNoteUpsertActionParams(BaseModel):
    doc_id: str = Field(description="Document id that owns the note")
    request: DocumentNoteUpsert = Field(description="Replacement note body")


class DocumentNoteDeleteParams(BaseModel):
    doc_id: str = Field(description="Document id that owns the note")


class PrototypeAssignActionParams(BaseModel):
    doc_id: str = Field(description="Document id to assign a prototype to")
    request: PrototypeAssignRequest = Field(description="Prototype assignment spec")
    source: dict | None = Field(
        default=None,
        description="A run's citation for the kind it proposes (#5600); None = a person's choice",
    )


class PageRangeUpsertActionParams(BaseModel):
    doc_id: str = Field(description="Document id whose page ranges are being replaced")
    request: PageRangeUpsertRequest = Field(description="Full page-range replacement")


class PdfBackfillActionParams(BaseModel):
    model_config = ConfigDict(extra="forbid")


class DocumentCleanupOrphansParams(BaseModel):
    model_config = ConfigDict(extra="forbid")


class DocumentRestoreParams(BaseModel):
    """Params for document.restore.

    Supports BOTH user-facing undelete-by-id and audit undo-by-snapshot.
    """

    doc_id: str | None = Field(
        default=None,
        description="Single document id to restore (restores its subtree).",
    )
    to_folder_id: str | None = Field(
        default=None,
        description="With doc_id: the folder the item was dragged onto; it is put back there, not where it came from.",
    )
    doc_ids: list[str] = Field(
        default_factory=list,
        description="Explicit document ids to restore.",
    )

    documents: list[dict[str, Any]] = Field(
        default_factory=list, description="Document.model_dump snapshots"
    )
    artifacts: list[dict[str, Any]] = Field(
        default_factory=list,
        description="Artifact snapshots deleted alongside the documents.",
    )


class DocumentEmptyTrashParams(BaseModel):
    """Empty Trash takes nothing: it is always the whole Trash of the project the request names."""


class DocumentTrashListParams(BaseModel):
    limit: int | None = Field(default=None, ge=1)
    offset: int = Field(default=0, ge=0)


def _invert_create_document(
    before: dict | None, after: dict | None, ctx: ActionContext
) -> tuple[str, dict] | None:
    if not after:
        return None
    document_id = after.get("document_id")
    if not document_id:
        return None
    return ("document.delete", {"doc_id": document_id})


def _invert_restore_from_snapshot(
    before: dict | None, after: dict | None, ctx: ActionContext
) -> tuple[str, dict] | None:
    """Inverse for update / move / patch_workspace: ``before`` is a single full
    document snapshot, restored verbatim."""
    if not before:
        return None
    return ("document.restore", {"documents": [before]})


def _invert_reorder_documents(
    before: dict | None, after: dict | None, ctx: ActionContext
) -> tuple[str, dict] | None:
    if not before:
        return None
    return ("document.restore", {"documents": before.get("documents", [])})


def _invert_batch_exclude(
    before: dict | None, after: dict | None, ctx: ActionContext
) -> tuple[str, dict] | None:
    if not before:
        return None
    return ("document.restore", {"documents": before.get("documents", [])})


def _invert_document_note_snapshot(
    before: dict | None, after: dict | None, ctx: ActionContext
) -> tuple[str, dict] | None:
    if before:
        return ("document.note_upsert", before)
    if after:
        return ("document.note_delete", {"doc_id": after.get("document_id")})
    return None


def _invert_document_prototype_snapshot(
    before: dict | None, after: dict | None, ctx: ActionContext
) -> tuple[str, dict] | None:
    if not before:
        return None
    return ("document.restore", {"documents": before.get("documents", [])})


def _invert_delete_document(
    before: dict | None, after: dict | None, ctx: ActionContext
) -> tuple[str, dict] | None:
    if not before:
        return None
    return (
        "document.restore",
        {
            "doc_ids": [snapshot["id"] for snapshot in before.get("documents", []) if snapshot.get("id")],
            "documents": before.get("documents", []),
            "artifacts": before.get("artifacts", []),
        },
    )


@action(
    "document.create",
    DocumentCreate,
    domains=["document"],
    undoable=True,
    invert=_invert_create_document,
)
def _action_create_document(
    db: Database, params: DocumentCreate, ctx: ActionContext
) -> tuple[dict, ChangeSpec]:
    new_doc = create_document_impl(db, params)
    spec = ChangeSpec(
        domains=["document"],
        target_ids=[new_doc.id],
        after={"document_id": new_doc.id},
        emit_type="document.created",
        document_ids=[new_doc.id],
        emit_fn=_emit_document_change_spec,
    )
    return new_doc.model_dump(mode="json"), spec


@action(
    "document.bulk_create",
    DocumentBulkCreateRequest,
    domains=["document"],
    # ponytail: undoable=False like entity.bulk_upsert — a corpus import is
    # not a gesture anyone undoes row by row; delete handles regret.
    undoable=False,
)
def _action_bulk_create_documents(
    db: Database, params: DocumentBulkCreateRequest, ctx: ActionContext
) -> tuple[dict, ChangeSpec]:
    """Create N documents through the SAME single-create impl, one audit,
    one trailing bulk ``document.created`` event (with parents, #4205)."""
    created: list[Document] = []
    for doc in params.documents:
        created.append(create_document_impl(db, doc))
    ids = [d.id for d in created]
    spec = ChangeSpec(
        domains=["document"],
        target_ids=ids,
        after={"document_ids": ids},
        emit_type="document.created" if ids else None,
        document_ids=ids,
        document_parents={d.id: d.parent_id for d in created if d.parent_id},
        emit_fn=_emit_document_change_spec,
    )
    return {"document_ids": ids}, spec


@action(
    "document.update",
    DocumentUpdateActionParams,
    domains=["document"],
    undoable=True,
    invert=_invert_restore_from_snapshot,
)
def _action_update_document(
    db: Database, params: DocumentUpdateActionParams, ctx: ActionContext
) -> tuple[dict, ChangeSpec]:
    doc, before, _changed = update_document_impl(db, params.doc_id, params.update)
    spec = ChangeSpec(
        domains=["document"],
        target_ids=[doc.id],
        before=before,
        after=doc.model_dump(mode="json"),
        emit_type="document.updated",
        document_ids=[doc.id],
    )
    return doc.model_dump(mode="json"), spec


class DocumentSetDateParams(BaseModel):
    """Params for document.set_date — the user's date override (#3322).

    ``date_original`` is parsed through ``histdate``; unparseable input is a
    422, never a silent store of half a date. ``explicitly_undated`` records
    the archival fact "this document says n.d." — distinct from clearing.
    ``date_original=None`` with ``explicitly_undated=False`` clears the date
    entirely (back to never-extracted).
    """

    doc_id: str = Field(description="Document id to date")
    date_original: str | None = Field(
        default=None, description="The date as written, e.g. '17 de abril de 1893'."
    )
    explicitly_undated: bool = Field(
        default=False, description="The document itself says it is undated (n.d./s.f.)."
    )
    year_start_march: bool = Field(
        default=False, description="Old Style parsing: pre-1752 English double years."
    )
    assume_julian: bool = Field(
        default=False, description="Treat plain dates as Julian-calendar dates."
    )


@action(
    "document.set_date",
    DocumentSetDateParams,
    domains=["document"],
    undoable=True,
    invert=_invert_restore_from_snapshot,
)
def _action_set_document_date(
    db: Database, params: DocumentSetDateParams, ctx: ActionContext
) -> tuple[dict, ChangeSpec]:
    """User curation of a document's historical date — audited + undoable.

    Persistent like other curation: ``source: user`` on the row IS the rule.
    ``date_extract`` consults it and may not overwrite — it still runs, and a
    disagreeing new extraction is RECORDED as ``date_meta.extraction_conflict``
    (candidate preserved, nothing silently discarded). Re-asserting here
    clears any recorded conflict by construction (fresh meta dict).
    """
    from fichero_server.core.timeutil import utc_now as _utc_now
    from fichero_server.histdate import (
        STATUS_UNDATED_EXPLICIT,
        parse_historical_date,
    )

    doc = db.get(Document, params.doc_id)
    if doc is None:
        raise HTTPException(status_code=404, detail=f"Document not found: {params.doc_id}")
    before = doc.model_dump(mode="json")

    if params.explicitly_undated:
        doc.date_original = None
        doc.date_jdn = None
        doc.date_jdn_end = None
        doc.date_meta = {
            "status": STATUS_UNDATED_EXPLICIT,
            "source": "user",
            "set_at": _utc_now().isoformat(),
        }
    elif params.date_original is None:
        doc.date_original = None
        doc.date_jdn = None
        doc.date_jdn_end = None
        doc.date_meta = None
    else:
        parsed = parse_historical_date(
            params.date_original,
            year_start_march=params.year_start_march,
            assume_julian=params.assume_julian,
        )
        if parsed is None:
            raise HTTPException(
                status_code=422,
                detail=(
                    f"Could not parse date: {params.date_original!r}. "
                    "Supported forms include '17 de abril de 1893', "
                    "'March 1791', '1791', '12 Thermidor An II', "
                    "'10 Feb 1723/4' (with year_start_march)."
                ),
            )
        doc.date_original = parsed.original
        doc.date_jdn = parsed.jdn
        doc.date_jdn_end = parsed.jdn_end
        meta = parsed.as_meta()
        meta["source"] = "user"
        meta["confidence"] = 1.0
        doc.date_meta = meta

    doc.updated_at = _utc_now()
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


#: The four columns a page's date is kept in; what a machine writes and what taking it back restores.
DATE_FIELDS = ("date_original", "date_jdn", "date_jdn_end", "date_meta")


def date_fields(doc: Document) -> dict:
    return {name: getattr(doc, name) for name in DATE_FIELDS}


class DocumentWriteExtractedDateParams(BaseModel):
    """Params for document.write_extracted_date — a run's write to a page's date columns (#5597).

    ``expected`` is what the four columns must hold for the write to happen: a run passes what it
    read, and taking the run back passes what the run left, so a date changed since (by a person or
    a later run) is kept, never written over."""

    doc_id: str = Field(description="Document id whose date columns are written")
    date_original: str | None = None
    date_jdn: int | None = None
    date_jdn_end: int | None = None
    date_meta: dict | None = None
    expected: dict | None = Field(
        default=None, description="The date columns this write replaces; a page holding anything else is kept."
    )


def _invert_write_extracted_date(
    before: dict | None, after: dict | None, ctx: ActionContext
) -> tuple[str, dict] | None:
    """Taking the write back puts the page's previous date columns back (an empty date included),
    through the same action, expecting what the write left."""
    if not before or not after:
        return None
    return (
        "document.write_extracted_date",
        {"doc_id": before["doc_id"], **before["date"], "expected": after["date"]},
    )


@action(
    "document.write_extracted_date",
    DocumentWriteExtractedDateParams,
    domains=["document"],
    undoable=True,
    invert=_invert_write_extracted_date,
    # Its inverse passes `expected`, so a date changed since is kept, never written over (#5597).
    undo_keeps_later_work=True,
)
def _action_write_extracted_date(
    db: Database, params: DocumentWriteExtractedDateParams, ctx: ActionContext
) -> tuple[dict, ChangeSpec]:
    """Work Out Dates' one write to a page's date (`source.extract.date-run-taken-back`, #5597):
    recorded under the run, so taking the run back restores each page's previous date.

    A person's date wins (`date_meta.source == "user"`, set by ``document.set_date``): a write
    that would change its columns, or claim it was not a person's, is refused and the page kept
    (Work Out Dates records a disagreement as ``extraction_conflict`` beside the person's date,
    which keeps both). A page whose columns no longer hold ``expected`` is kept the same way. A
    kept page is said so in the result (``kept``), and its audit row has nothing to take back."""
    from fichero_server.core.timeutil import utc_now as _utc_now

    doc = db.get(Document, params.doc_id)
    if doc is None:
        raise HTTPException(status_code=404, detail=f"Document not found: {params.doc_id}")
    current = date_fields(doc)
    wanted = {name: getattr(params, name) for name in DATE_FIELDS}
    kept = None
    if params.expected is not None and {n: params.expected.get(n) for n in DATE_FIELDS} != current:
        kept = "the page's date changed since; it is kept"
    elif (current["date_meta"] or {}).get("source") == "user" and (
        (wanted["date_meta"] or {}).get("source") != "user"
        or any(wanted[n] != current[n] for n in ("date_original", "date_jdn", "date_jdn_end"))
    ):
        kept = "a person set this page's date; it is kept"
    if kept is not None:
        spec = ChangeSpec(domains=["document"], target_ids=[doc.id])
        return {"document_id": doc.id, "written": False, "kept": kept, **current}, spec

    for name, value in wanted.items():
        setattr(doc, name, value)
    doc.updated_at = _utc_now()
    db.save(doc)
    spec = ChangeSpec(
        domains=["document"],
        target_ids=[doc.id],
        before={"doc_id": doc.id, "date": current},
        after={"doc_id": doc.id, "date": wanted},
        emit_type="document.updated",
        document_ids=[doc.id],
    )
    return {"document_id": doc.id, "written": True, "kept": None, **wanted}, spec


class DocumentSetLanguageParams(BaseModel):
    """Params for document.set_language — the user's language override (#2092).

    Three distinct assertions, deliberately not collapsed:

    - ``language="Spanish"`` — this document is in Spanish.
    - ``undeterminable=True`` — "I looked and I cannot tell". A real finding,
      and one that must survive re-extraction like any other correction.
    - both omitted — clear the user's assertion, back to whatever detection
      last found (or to never-determined).
    """

    doc_id: str = Field(description="Document id to set the language of")
    language: str | None = Field(
        default=None, description="Canonical language name, e.g. 'Spanish'."
    )
    undeterminable: bool = Field(
        default=False,
        description="The language cannot be determined from this document.",
    )


@action(
    "document.set_language",
    DocumentSetLanguageParams,
    domains=["document"],
    undoable=True,
    invert=_invert_restore_from_snapshot,
)
def _action_set_document_language(
    db: Database, params: DocumentSetLanguageParams, ctx: ActionContext
) -> tuple[dict, ChangeSpec]:
    """User curation of a document's language — audited + undoable.

    Persistent like the other curation: ``source: user`` on the row IS the
    rule. ``language_identification`` still runs and still detects, but may not
    overwrite this; a disagreeing detection is reported in that tool's result
    rather than silently applied. Same mechanism as ``document.set_date``, not
    a second one.
    """
    from fichero_server.core.timeutil import utc_now as _utc_now
    from fichero_server.llm.language_policy import set_user_language

    doc = db.get(Document, params.doc_id)
    if doc is None:
        raise HTTPException(status_code=404, detail=f"Document not found: {params.doc_id}")
    before = doc.model_dump(mode="json")

    if params.undeterminable:
        set_user_language(doc, None)
    elif params.language is None:
        # Clearing the assertion, not asserting that it is unknown. Back to
        # never-determined so detection is free to run again.
        doc.language = None
        doc.language_meta = None
    else:
        language = params.language.strip()
        if not language:
            raise HTTPException(
                status_code=422,
                detail=(
                    "language must be a language name, or omit it with "
                    "undeterminable=true to record that it cannot be told."
                ),
            )
        set_user_language(doc, language)

    doc.updated_at = _utc_now()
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


@action(
    "document.move",
    DocumentMoveParams,
    domains=["document"],
    undoable=True,
    invert=_invert_restore_from_snapshot,
)
def _action_move_document(
    db: Database, params: DocumentMoveParams, ctx: ActionContext
) -> tuple[dict, ChangeSpec]:
    doc, before = move_document_impl(db, params.doc_id, params.parent_id)
    # A move changes BOTH parents' child_count, and the sidebar's disclosure
    # chevron/spinner read that count. Emitting only the moved doc left the
    # old parent lying (Ann, 2026-08-24: folder moved out of Inbox → Inbox
    # kept child_count ≥ 1 with no children → permanent spinner + phantom
    # row). Name both parents so every window re-fetches them. Same shape as
    # the #4205 parents work.
    affected_ids = [doc.id]
    old_parent_id = (before or {}).get("parent_id")
    for parent_id in (old_parent_id, params.parent_id):
        if parent_id and parent_id not in affected_ids:
            affected_ids.append(parent_id)
    spec = ChangeSpec(
        domains=["document"],
        target_ids=[doc.id],
        before=before,
        after=doc.model_dump(mode="json"),
        emit_type="document.updated",
        document_ids=affected_ids,
        emit_fn=_emit_document_change_spec,
    )
    return doc.model_dump(mode="json"), spec


def _invert_duplicate_document(
    before: dict | None, after: dict | None, ctx: ActionContext
) -> tuple[str, dict] | None:
    # Undo of a duplicate deletes the root copy — document.delete cascades
    # to the copied subtree.
    if not after:
        return None
    root_id = after.get("document_id")
    if not root_id:
        return None
    return ("document.delete", {"doc_id": root_id})


@action(
    "document.duplicate",
    DocumentDuplicateParams,
    domains=["document"],
    undoable=True,
    invert=_invert_duplicate_document,
)
def _action_duplicate_document(
    db: Database, params: DocumentDuplicateParams, ctx: ActionContext
) -> tuple[dict, ChangeSpec]:
    root_copy, new_ids = duplicate_document_impl(
        db, params.doc_id, parent_id=params.parent_id, to_root=params.to_root
    )
    spec = ChangeSpec(
        domains=["document"],
        target_ids=new_ids,
        after={"document_id": root_copy.id, "duplicated_ids": new_ids},
        emit_type="document.created",
        document_ids=new_ids,
        emit_fn=_emit_document_change_spec,
    )
    return root_copy.model_dump(mode="json"), spec


@action(
    "document.reorder",
    DocumentReorderParams,
    domains=["document"],
    undoable=True,
    invert=_invert_reorder_documents,
)
def _action_reorder_documents(
    db: Database, params: DocumentReorderParams, ctx: ActionContext
) -> tuple[dict, ChangeSpec]:
    before_snapshots = reorder_documents_impl(db, params.doc_ids, params.folder_path)
    spec = ChangeSpec(
        domains=["document"],
        target_ids=list(params.doc_ids),
        before={"documents": before_snapshots},
        after=None,
        emit_type="document.updated" if params.doc_ids else None,
        document_ids=list(params.doc_ids),
    )
    return {"status": "reordered", "count": len(params.doc_ids)}, spec


@action(
    "document.patch_workspace",
    WorkspacePatchActionParams,
    domains=["document"],
    undoable=True,
    invert=_invert_restore_from_snapshot,
)
def _action_patch_workspace(
    db: Database, params: WorkspacePatchActionParams, ctx: ActionContext
) -> tuple[dict, ChangeSpec]:
    doc, before = patch_workspace_items_impl(db, params.doc_id, params.patch)
    spec = ChangeSpec(
        domains=["document"],
        target_ids=[doc.id],
        before=before,
        after=doc.model_dump(mode="json"),
        emit_type="document.updated",
        document_ids=[doc.id],
    )
    return {
        "document_id": doc.id,
        "items": doc.curated_items,
        "count": len(doc.curated_items),
    }, spec


@action(
    "document.note_upsert",
    DocumentNoteUpsertActionParams,
    domains=["document"],
    undoable=True,
    invert=_invert_document_note_snapshot,
)
def _action_document_note_upsert(
    db: Database, params: DocumentNoteUpsertActionParams, ctx: ActionContext
) -> tuple[dict, ChangeSpec]:
    normalized_id = _normalize_document_id(params.doc_id)
    existing = list(db.query(DocumentNote, document_id=normalized_id))
    before = (
        {
            "doc_id": normalized_id,
            "request": {"content": existing[0].content},
        }
        if existing
        else None
    )
    note = put_document_note_impl(db, params.doc_id, params.request)
    spec = ChangeSpec(
        domains=["document"],
        target_ids=[note.document_id],
        before=before,
        after={"document_id": note.document_id},
        emit_type="document.updated",
        document_ids=[note.document_id],
    )
    return note.model_dump(mode="json"), spec


@action(
    "document.note_delete",
    DocumentNoteDeleteParams,
    domains=["document"],
    undoable=True,
    invert=_invert_document_note_snapshot,
)
def _action_document_note_delete(
    db: Database, params: DocumentNoteDeleteParams, ctx: ActionContext
) -> tuple[dict, ChangeSpec]:
    normalized_id = _normalize_document_id(params.doc_id)
    existing = list(db.query(DocumentNote, document_id=normalized_id))
    before = (
        {
            "doc_id": normalized_id,
            "request": {"content": existing[0].content},
        }
        if existing
        else None
    )
    deleted_id = delete_document_note_impl(db, params.doc_id)
    spec = ChangeSpec(
        domains=["document"],
        target_ids=[deleted_id],
        before=before,
        after={"document_id": deleted_id},
        emit_type="document.updated",
        document_ids=[deleted_id],
    )
    return {"document_id": deleted_id}, spec


@action(
    "document.batch_exclude",
    DocumentBatchExcludeRequest,
    domains=["document"],
    undoable=True,
    invert=_invert_batch_exclude,
)
def _action_batch_exclude(
    db: Database, params: DocumentBatchExcludeRequest, ctx: ActionContext
) -> tuple[dict, ChangeSpec]:
    updated_ids, before_snapshots = batch_exclude_documents_impl(db, params)
    spec = ChangeSpec(
        domains=["document"],
        target_ids=updated_ids,
        before={"documents": before_snapshots},
        after={"document_ids": updated_ids},
        emit_type="document.updated" if updated_ids else None,
        document_ids=updated_ids,
    )
    return {"updated": len(updated_ids), "document_ids": updated_ids}, spec


@action(
    "document.set_language_script",
    DocumentLanguageScriptRequest,
    domains=["document"],
    undoable=True,
    invert=_invert_batch_exclude,
)
def _action_set_language_script(
    db: Database, params: DocumentLanguageScriptRequest, ctx: ActionContext
) -> tuple[dict, ChangeSpec]:
    updated_ids, before_snapshots = set_language_script_impl(db, params)
    spec = ChangeSpec(
        domains=["document"],
        target_ids=updated_ids,
        before={"documents": before_snapshots},
        after={"document_ids": updated_ids},
        emit_type="document.updated" if updated_ids else None,
        document_ids=updated_ids,
    )
    return {"updated": len(updated_ids), "document_ids": updated_ids}, spec


@action(
    "document.assign_prototype",
    PrototypeAssignActionParams,
    domains=["document"],
    undoable=True,
    invert=_invert_document_prototype_snapshot,
)
def _action_assign_document_prototype(
    db: Database, params: PrototypeAssignActionParams, ctx: ActionContext
) -> tuple[dict, ChangeSpec]:
    before_by_id = {
        candidate.id: candidate.model_dump(mode="json")
        for candidate in _list_documents(db, include_deleted=True)
    }
    response, scoped_ids = assign_document_prototype_impl(
        db, params.doc_id, params.request, source=params.source
    )
    before_docs = [before_by_id[candidate_id] for candidate_id in scoped_ids if candidate_id in before_by_id]
    spec = ChangeSpec(
        domains=["document"],
        target_ids=scoped_ids,
        before={"documents": before_docs},
        after={"document_ids": scoped_ids},
        emit_type="document.updated" if response.updated_count > 0 else None,
        document_ids=scoped_ids,
    )
    return response.model_dump(mode="json"), spec


class ProposedKindRejectParams(BaseModel):
    doc_id: str = Field(description="The node whose proposed kind is rejected")


@action(
    "document.reject_proposed_kind",
    ProposedKindRejectParams,
    domains=["document"],
    undoable=True,
    invert=_invert_document_prototype_snapshot,
)
def _action_reject_proposed_kind(
    db: Database, params: ProposedKindRejectParams, ctx: ActionContext
) -> tuple[dict, ChangeSpec]:
    """A run's proposed kind dismissed by a person (#5600): kept, marked rejected; the kind is unchanged.
    Undone by restoring the node as it was (the proposal waiting again)."""
    from fichero_server.workflows import attribute_sources

    doc = _document_or_404(db, params.doc_id)
    if not attribute_sources.pending(doc, attribute_sources.PROTOTYPE):
        raise HTTPException(status_code=404, detail=f"No proposed kind is waiting on {params.doc_id}")
    before = doc.model_dump(mode="json")
    doc.metadata = attribute_sources.answered(
        doc.metadata, attribute_sources.PROTOTYPE, attribute_sources.REJECTED, by=ctx.actor or "owner"
    )
    doc.updated_at = utc_now()
    db.save(doc)
    spec = ChangeSpec(
        domains=["document"],
        target_ids=[doc.id],
        before={"documents": [before]},
        after={"document_ids": [doc.id]},
        emit_type="document.updated",
        document_ids=[doc.id],
    )
    return {"doc_id": doc.id, "prototype_key": doc.prototype_key}, spec


@action(
    "document.delete",
    DocumentDeleteParams,
    domains=["document"],
    undoable=True,
    invert=_invert_delete_document,
    # Redo of an undone `document.create` (whose inverse is this delete) restores the deleted
    # snapshot: the same id, its text intact. Replaying the create's AUDITED params would make a
    # new document with no text, since they carry a digest in its place (#5057).
    redo_via_own_invert=True,
)
def _action_delete_document(
    db: Database, params: DocumentDeleteParams, ctx: ActionContext
) -> tuple[dict, ChangeSpec]:
    to_delete_ids, document_snapshots = delete_document_impl(
        db, params.doc_id, actor=ctx.actor
    )
    spec = ChangeSpec(
        domains=["document"],
        target_ids=to_delete_ids,
        before={"documents": document_snapshots},
        after={"document_ids": to_delete_ids},
        emit_type="document.deleted",
        document_ids=to_delete_ids,
        emit_fn=_emit_document_change_spec,
    )
    return {
        "deleted_document_ids": to_delete_ids,
    }, spec


@action(
    "document.upsert_page_ranges",
    PageRangeUpsertActionParams,
    domains=["document"],
    undoable=True,
    invert=_invert_restore_from_snapshot,
)
def _action_upsert_page_ranges(
    db: Database, params: PageRangeUpsertActionParams, ctx: ActionContext
) -> tuple[dict, ChangeSpec]:
    doc = _document_or_404(db, params.doc_id)
    before = doc.model_dump(mode="json")
    response = upsert_page_ranges_impl(db, params.doc_id, params.request)
    updated = _document_or_404(db, params.doc_id)
    spec = ChangeSpec(
        domains=["document"],
        target_ids=[params.doc_id],
        before=before,
        after=updated.model_dump(mode="json"),
        emit_type="document.updated",
        document_ids=[params.doc_id],
    )
    return response.model_dump(mode="json"), spec


def _invert_put_back(
    before: dict | None, after: dict | None, ctx: ActionContext
) -> tuple[str, dict] | None:
    """A Put Back is taken back by sending the same item to the Trash again."""
    root_id = (after or {}).get("root_id")
    return ("document.delete", {"doc_id": root_id}) if root_id else None


@action(
    "document.restore",
    DocumentRestoreParams,
    domains=["document"],
    undoable=True,
    invert=_invert_put_back,
)
def _action_restore_documents(
    db: Database, params: DocumentRestoreParams, ctx: ActionContext
) -> tuple[dict, ChangeSpec]:
    answer = None
    put_back_before: dict[str, Any] | None = None
    restored_ids: list[str] = []
    if params.to_folder_id and not params.doc_id:
        raise ValueError("to_folder_id names where doc_id is put back; it needs doc_id")
    if params.doc_id:
        answer, put_back_before = put_back(db, params.doc_id, params.to_folder_id)
        restored_ids.extend(answer.restored_document_ids)
    if params.doc_ids or params.documents or params.artifacts:
        for doc_id in restore_documents_impl(
            db,
            doc_ids=list(params.doc_ids),
            documents=params.documents,
            artifacts=params.artifacts,
        ):
            if doc_id not in restored_ids:
                restored_ids.append(doc_id)
    after: dict[str, Any] = {"document_ids": restored_ids}
    if answer is not None and put_back_before is not None:
        after["root_id"] = put_back_before["root_id"]
        after["folder_id"] = answer.folder_id
    spec = ChangeSpec(
        domains=["document"],
        target_ids=restored_ids,
        before={"put_back": put_back_before} if put_back_before else None,
        after=after,
        emit_type="document.updated",
        document_ids=restored_ids,
    )
    result: dict[str, Any] = {"restored_document_ids": restored_ids}
    if answer is not None:
        result["put_back"] = answer.model_dump(mode="json")
    return result, spec


@action(
    "document.backfill_pdf_pages",
    PdfBackfillActionParams,
    domains=["document"],
    undoable=False,
)
def _action_backfill_pdf_pages(
    db: Database, params: PdfBackfillActionParams, ctx: ActionContext
) -> tuple[dict, ChangeSpec]:
    response, created_page_ids = backfill_pdf_pages_impl(db)
    spec = ChangeSpec(
        domains=["document"],
        target_ids=created_page_ids,
        after={"document_ids": created_page_ids},
        emit_type="document.created" if created_page_ids else None,
        document_ids=created_page_ids,
    )
    return response.model_dump(mode="json"), spec


@action(
    "document.purge",
    DocumentDeleteParams,
    domains=["document"],
    undoable=False,
)
def _action_purge_document(
    db: Database, params: DocumentDeleteParams, ctx: ActionContext
) -> tuple[dict, ChangeSpec]:
    (
        to_delete_ids,
        claims_deleted,
        entities_pruned,
        _document_snapshots,
        _artifact_snapshots,
    ) = purge_document_impl(db, params.doc_id, library_path=ctx.library_path)
    spec = ChangeSpec(
        domains=["document"],
        target_ids=to_delete_ids,
        after={"document_ids": to_delete_ids},
        emit_type="document.deleted",
        document_ids=to_delete_ids,
    )
    return {
        "deleted_document_ids": to_delete_ids,
        "kg_claims_deleted": claims_deleted,
        "kg_entities_pruned": entities_pruned,
    }, spec


@action(
    "document.cleanup_orphans",
    DocumentCleanupOrphansParams,
    domains=["document"],
    undoable=False,
)
def _action_cleanup_orphans(
    db: Database, params: DocumentCleanupOrphansParams, ctx: ActionContext
) -> tuple[dict, ChangeSpec]:
    response, orphaned_ids = cleanup_orphan_documents_impl(
        db,
        library_path=ctx.library_path or Path(db.path).parent.as_posix(),
    )
    spec = ChangeSpec(
        domains=["document"],
        target_ids=orphaned_ids,
        after={"document_ids": orphaned_ids},
        emit_type="document.deleted" if orphaned_ids else None,
        document_ids=orphaned_ids,
    )
    return response.model_dump(mode="json"), spec


@action(
    "document.empty_trash",
    DocumentEmptyTrashParams,
    domains=["document"],
    undoable=False,
)
def _action_empty_trash(
    db: Database, params: DocumentEmptyTrashParams, ctx: ActionContext
) -> tuple[dict, ChangeSpec]:
    """Empty Trash: everything in this project's Trash, removed for good in one recorded step.
    A snapshot first; no snapshot, nothing removed (#5070's rule, once for the whole Trash).

    Only the library's owner empties it when accounts are on (`safety.trash.who-may-empty`, manager ruling 2026-11-05);
    in a personal library, or for the owner's own key, the caller is the owner."""
    if not ctx.is_bootstrap and authz.multiuser_enabled():
        authz.require_owner(ctx.actor, ctx.library_path)
    if ctx.library_path:
        try:
            auto_snapshot_before_risky_operation(ctx.library_path, reason="Before emptying the Trash")
        except SnapshotRefused as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from exc
    result = empty_trash(db)
    spec = ChangeSpec(
        domains=["document"],
        target_ids=result.deleted_document_ids,
        after={
            "document_ids": result.deleted_document_ids,
            "moved": [group.model_dump(mode="json") for group in result.moved],
        },
        emit_type="document.deleted" if result.deleted_document_ids else None,
        document_ids=result.deleted_document_ids,
    )
    return result.model_dump(mode="json"), spec


@action(
    "document.list_trash",
    DocumentTrashListParams,
    domains=["document"],
    undoable=False,
)
def _action_list_document_trash(
    db: Database, params: DocumentTrashListParams, ctx: ActionContext
) -> tuple[dict, ChangeSpec]:
    listing = trash_listing(db, lambda rows: (rows, 0), limit=params.limit, offset=params.offset)
    return listing.model_dump(mode="json"), ChangeSpec(domains=["document"])


# ---------------------------------------------------------------------------
# import.upload_file (EPIC #1848 / #2014) — the IMPORT-domain action for the
# multipart ``POST /import`` route. The file/folder/xlsx import actions live in
# ``api/routes/ingest.py``; this one lives here because it calls the
# shared ``import_file_impl``. Creates ONE document, so — like
# ``document.create`` and ``import.file`` — it inverts to ``document.delete``.


class UploadFileImportParams(BaseModel):
    """Params for import.upload_file — a server-accessible path to ingest.

    Unlike the route (which is handed a multipart upload it saves to a temp
    file), the action receives a path the engine can already read and does NOT
    delete it — the caller owns the file's lifecycle.
    """

    path: str = Field(description="Server-accessible path of the file to import")
    parent_id: str | None = Field(
        default=None, description="Parent collection id (None imports to root)"
    )
    original_filename: str | None = Field(
        default=None,
        description="Display name to preserve (overrides the on-disk filename).",
    )


def _invert_import_upload_to_delete(
    before: dict | None, after: dict | None, ctx: ActionContext
) -> tuple[str, dict] | None:
    if not after:
        return None
    document_id = after.get("document_id")
    if not document_id:
        return None
    return ("document.delete", {"doc_id": document_id})


@action(
    "import.upload_file",
    UploadFileImportParams,
    domains=["document"],
    undoable=True,
    invert=_invert_import_upload_to_delete,
)
def _action_import_upload_file(
    db: Database, params: UploadFileImportParams, ctx: ActionContext
) -> tuple[dict, ChangeSpec]:
    library_root = (Path(ctx.library_path) if ctx.library_path else Path(db.path).parent).resolve()
    file_path = Path(params.path).expanduser()
    if not file_path.is_absolute():
        file_path = library_root / file_path
    try:
        file_path = file_path.resolve()
    except OSError as exc:
        raise HTTPException(status_code=400, detail=f"File not found: {params.path}") from exc
    if not file_path.exists():
        raise HTTPException(status_code=400, detail=f"File not found: {params.path}")
    if not file_path.is_file():
        raise HTTPException(status_code=400, detail=f"Not a file: {params.path}")
    temp_root = Path(tempfile.gettempdir()).resolve()
    is_route_upload_temp = (
        file_path.parent == temp_root and file_path.name.startswith("fichero_upload_")
    )
    try:
        file_path.relative_to(library_root)
    except ValueError as exc:
        if not is_route_upload_temp:
            raise HTTPException(
                status_code=400,
                detail="Upload path must stay inside the library package",
            ) from exc
    from fichero_server.api.routes.ingest.core import IngestFileRequest, import_file_impl, import_parent_id
    from fichero_server.importers.derivatives import queue_derivatives
    from fichero_server.importers.ingest import _file_checksum

    checksum = None
    if params.original_filename:
        # An upload sent again (its answer was lost, so the sender retried) is the document it already made:
        # same name, same bytes, same parent, with no new document, run or undo (#7685; a path's rule is #6225).
        checksum = _file_checksum(file_path)
        kept = db.unchanged_import(
            params.original_filename, checksum, import_parent_id(db, params.parent_id), uploaded=True
        )
        if kept:
            return db.get(Document, kept).model_dump(mode="json"), ChangeSpec(domains=["document"])
    package_path = Path(db.path).parent
    doc = import_file_impl(
        db,
        IngestFileRequest(path=str(file_path), parent_id=params.parent_id, mode="copy"),
        package_path,
        known_checksum=checksum,
        original_filename=params.original_filename,
    )
    queue_derivatives([doc], library_path=package_path, db=db)
    # A TEI, PAGE or ALTO file on its own is a document of its pages (#5143).
    from fichero_server.api.routes.document.format_import import import_file_as_pages

    import_file_as_pages(db, doc, file_path, ctx)
    spec = ChangeSpec(
        domains=["document"],
        target_ids=[doc.id],
        after={"document_id": doc.id},
        emit_type="document.created",
        document_ids=[doc.id],
    )
    return doc.model_dump(mode="json"), spec


class DocumentGroupRequest(BaseModel):
    name: str = Field(min_length=1, description="The new group's name.")
    child_ids: list[str] = Field(min_length=2, description='The nodes to put in the group (two or more).')


class DocumentGroupParams(DocumentGroupRequest):
    """Params for document.group."""

    group_id: str | None = Field(
        default=None,
        description="Id for the group node; set by the undo of an ungroup so the letter comes back under the id everything points at",
    )


class DocumentUngroupParams(BaseModel):
    """Params for document.ungroup."""

    group_id: str


def group_documents_impl(db: Database, params: DocumentGroupParams) -> Document:
    """Make one reversible group node (a letter that holds its pages) without touching the pages."""
    child_ids = list(dict.fromkeys(params.child_ids))
    if len(child_ids) < 2:
        raise HTTPException(status_code=422, detail="A group requires two distinct children")
    children = [db.get(Document, child_id) for child_id in child_ids]
    if any(child is None for child in children):
        raise HTTPException(status_code=404, detail="One or more group children were not found")
    _settle_sibling_order(db, children[0].parent_id, children)
    group = Document(
        **({"id": params.group_id} if params.group_id else {}),
        name=params.name,
        doc_type=DocType.group,
        node_kind="group",
        # The stack takes the children's place (user, live 2026-08-19): it
        # inherits the first child's parent and slot — a group with no parent
        # landed at the library root while its children vanished from the
        # browsed folder.
        parent_id=children[0].parent_id,
        sort_order=children[0].sort_order,
        metadata={
            "group_members": [
                {"id": child.id, "parent_id": child.parent_id, "sort_order": child.sort_order}
                for child in children
            ]
        },
    )
    # The group's date is its pages' range until it is given one of its own (#5569.2).
    _apply_pages_date(group, children)
    db.save(group)
    # Inside the group the pages keep the order they were given in (#5570): the
    # group is read first page to last, never by name.
    for index, child in enumerate(children):
        child.parent_id = group.id
        child.sort_order = index
        db.save(child)
    # The answer says what the group now holds (#5569.3): it answered 0 while
    # the pages had already moved in.
    group.child_count = len(children)
    return group


def _settle_sibling_order(db: Database, parent_id: str | None, members: list[Document]) -> None:
    """Give the first member's folder an explicit order before a group takes a place in it (#5569.1).

    A folder nobody has reordered holds every item at sort_order 0 and lists by
    name, so "the first page's place" was no place at all: the new group tied at
    0 and listed by its own name. When the folder's order has ties, every item
    is given its current listed position (sort_order ASC, then name), so the
    group can take the first page's slot and the other members leave gaps that
    ungroup fills again. A folder already in a strict order is left alone.
    """
    siblings = _ordered_by_sort_order(_list_documents(db, parent_id=parent_id))
    orders = [sibling.sort_order for sibling in siblings]
    if len(set(orders)) == len(orders):
        return
    by_id = {member.id: member for member in members}
    for position, sibling in enumerate(siblings):
        target = by_id.get(sibling.id, sibling)
        if target.sort_order != position:
            target.sort_order = position
            if target is sibling:
                db.save(sibling)


def ungroup_document_impl(db: Database, group_id: str) -> tuple[Document, list[Document]]:
    """Return every member to its original parent and order, and remove the group node."""
    group = db.get(Document, group_id)
    if group is None or group.doc_type != DocType.group:
        raise HTTPException(status_code=404, detail=f"Document group not found: {group_id}")
    members = (group.metadata or {}).get("group_members") or []
    restored: list[Document] = []
    for member in members:
        child = db.get(Document, member.get("id"))
        if child is None:
            continue
        child.parent_id = member.get("parent_id")
        child.sort_order = member.get("sort_order", child.sort_order)
        db.save(child)
        restored.append(child)
    db.delete(group)
    return group, restored


def _invert_group(before: dict | None, after: dict | None, ctx: ActionContext) -> tuple[str, dict] | None:
    group_id = (after or {}).get("id")
    return ("document.ungroup", {"group_id": group_id}) if group_id else None


def _invert_ungroup(before: dict | None, after: dict | None, ctx: ActionContext) -> tuple[str, dict] | None:
    # Re-group the same members, in the same order, under the SAME id.
    if not before or not before.get("member_ids"):
        return None
    return (
        "document.group",
        {"name": before["name"], "child_ids": before["member_ids"], "group_id": before["id"]},
    )


@action(
    "document.group",
    DocumentGroupParams,
    domains=["document"],
    undoable=True,
    invert=_invert_group,
)
def _action_group_documents(
    db: Database, params: DocumentGroupParams, ctx: ActionContext
) -> tuple[dict, ChangeSpec]:
    """Group selected items into one node, a letter of several pages (#3535, #5303)."""
    group = group_documents_impl(db, params)
    member_ids = [member["id"] for member in (group.metadata or {}).get("group_members", [])]
    spec = ChangeSpec(
        domains=["document"],
        target_ids=[group.id, *member_ids],
        after=group.model_dump(mode="json"),
        emit_type="document.updated",
        document_ids=[group.id, *member_ids],
        emit_fn=_emit_document_change_spec,
    )
    return group.model_dump(mode="json"), spec


@action(
    "document.ungroup",
    DocumentUngroupParams,
    domains=["document"],
    undoable=True,
    invert=_invert_ungroup,
)
def _action_ungroup_document(
    db: Database, params: DocumentUngroupParams, ctx: ActionContext
) -> tuple[dict, ChangeSpec]:
    """Return a group's members to where they were (#3535, #5303)."""
    group, restored = ungroup_document_impl(db, params.group_id)
    member_ids = [member["id"] for member in (group.metadata or {}).get("group_members", [])]
    spec = ChangeSpec(
        domains=["document"],
        target_ids=[group.id, *member_ids],
        before={"id": group.id, "name": group.name, "member_ids": member_ids},
        after={"restored_ids": [child.id for child in restored]},
        emit_type="document.updated",
        document_ids=[group.id, *(child.id for child in restored)],
        emit_fn=_emit_document_change_spec,
    )
    return {"restored": [child.model_dump(mode="json") for child in restored]}, spec


@router.post("/groups", response_model=Document)
async def create_document_group(
    payload: DocumentGroupRequest,
    db: Database = Depends(get_library_database_for_write),
    ctx: "ActionContext" = Depends(action_context),
) -> Document:
    """Create a reversible logical stack without modifying source children (audited, undoable)."""
    result = await _run_document_write(
        registry.invoke, db, "document.group", payload.model_dump(mode="json"), ctx
    )
    return Document.model_validate(result.result)


@router.post("/groups/{group_id}/ungroup", response_model=list[Document])
async def ungroup_document(
    group_id: str,
    db: Database = Depends(get_library_database_for_write),
    ctx: "ActionContext" = Depends(action_context),
) -> list[Document]:
    """Restore every stack member to its original parent and order (audited, undoable)."""
    result = await _run_document_write(
        registry.invoke, db, "document.ungroup", {"group_id": group_id}, ctx
    )
    return [Document.model_validate(child) for child in result.result["restored"]]
