"""
Artifact Routes

API endpoints for accessing processing artifacts (transcriptions, summaries, entities, etc.)
"""

import logging
from enum import StrEnum
from typing import Any, Optional

from fastapi import APIRouter, Depends, Header, HTTPException, Query
from fichero_server.actions.registry import (
    ActionContext,
    ChangeSpec,
    action,
    audit_with_digests,
    registry,
)
from fichero_server.api.library_header import optional_library_path
from fichero_server.api.auth import request_actor
from pydantic import BaseModel, Field

from fichero_server.api.main import get_library_database, get_library_database_for_write
from fichero_server.db import Database
# NOTE: fichero_server.llm is imported inside the one handler that translates (#3950).
# It pulls langchain_core -> transformers. Every other endpoint in this module
# is plain artifact CRUD and paid that cost for nothing.
from fichero_server.models.segments import (
    ProvisionalSegmentIdError,
    assert_not_provisional,
)
from fichero_server.api.routes.document.segment_conversion import (
    ConversionRefusal,
    SegmentConvertAndEditParams,
    is_converted,
    live_box_count,
    live_geometry,
    restored_artifact_row,
)
from fichero_server.media.ocr_geometry import (
    GEOMETRY_REASON_KEY,
    OCRGeometryBox,
    OCRGeometryLevel,
    OCRGeometryResult,
    OCRGeometryStatus,
    SpanRegion,
    geometry_status,
    region_for_line,
    reading_order,
    region_for_span,
    union_bbox,
)
from fichero_server.media.transcript_alignment import (
    BASELINE_COUNT_KEY,
    STATUS_KEY,
    TRANSCRIPT_LINE_COUNT_KEY,
)
from fichero_server.media.transcript_alignment_service import (
    align_and_build_artifact,
    resolve_transcript,
)
from fichero_server.models import Artifact, ArtifactTypeListResponse, Document
from fichero_server.core.off_loop import off_loop

logger = logging.getLogger(__name__)
router = APIRouter()


# Response models
class ArtifactResponse(BaseModel):
    """Artifact response with formatted data."""

    id: str
    document_id: str
    artifact_type: str
    content: Optional[str] = None
    data: Optional[dict] = None
    # Typed OCR/transcription geometry (word/line boxes + text spans, #4309).
    # None for artifacts whose producing pass had no geometry.
    ocr_geometry: Optional[OCRGeometryResult] = None
    #: How many boxes this artifact holds, and WHICH PICTURE they belong to —
    #: always present, even on list responses where `ocr_geometry` is omitted
    #: for size (#4309). Without them the client cannot say "12 regions" or
    #: decide whether it may draw them, so clicking a Detect Regions artifact
    #: could only ever select it.
    #:
    #: A count is not derivable from a null geometry, and "null" is exactly
    #: what a list response carries — so the count has to be computed here or
    #: the client must fetch every artifact to learn there was nothing to show.
    region_count: int = 0
    #: Mirrors `ocr_geometry.rendition_id`. Lifted to the top level so the list
    #: can be filtered and labelled by frame without shipping the boxes.
    #: None means the document's own image.
    geometry_rendition_id: Optional[str] = None
    version: int
    provider: Optional[str] = None
    model: Optional[str] = None
    confidence: Optional[float] = None
    reviewed: bool
    source_artifact_id: Optional[str] = None
    source_document_id: Optional[str] = None
    run_id: Optional[str] = None
    step_name: Optional[str] = None
    workflow_id: Optional[str] = None
    sequence: Optional[int] = None
    created_at: str


class ArtifactListResponse(BaseModel):
    """Standardized {items, count} envelope for listing artifacts."""

    items: list[ArtifactResponse]
    count: int


class ArtifactCreateRequest(BaseModel):
    """Create a processing artifact for a document.

    This is the public API counterpart to workflow tools saving
    ``Artifact`` rows internally. Importers use it so imported, already
    processed corpora materialize the same transcription/entity/catalogue
    artifacts SwiftUI reads after an in-app workflow run.
    """

    document_id: str
    artifact_type: str
    content: Optional[str] = None
    data: Optional[dict] = None
    source_artifact_id: Optional[str] = None
    version: int = 1
    source_document_id: Optional[str] = None
    run_id: Optional[str] = None
    provider: Optional[str] = None
    model: Optional[str] = None
    step_name: Optional[str] = None
    confidence: Optional[float] = None
    reviewed: bool = False

    def audit_params(self) -> dict:
        """Every argument except the artifact's body, which the artifact row already holds once
        (#5057, the rule `registry._audit_params` states): a whole page's OCR or transcription
        copied into the audit chain is a second, un-editable edition growing without limit. A
        digest of each stands in, so the row still proves what this call wrote. Redo does not need
        them: it restores the deleted row's own snapshot (`artifact.delete`'s redo)."""
        return audit_with_digests(self, "content", "data")


class ArtifactUpdateActionParams(BaseModel):
    artifact_id: str
    patch: "ArtifactUpdate"


class ArtifactMoveActionParams(BaseModel):
    artifact_id: str
    document_id: str = Field(description="The document the artifact moves to")


class ArtifactDeleteActionParams(BaseModel):
    artifact_id: str


class ArtifactRestoreActionParams(BaseModel):
    payload: dict[str, Any]


def _stored_rendition_id(artifact: Artifact) -> str | None:
    """Which picture this artifact's boxes were measured on.

    Read from the block rather than the projection: the rendition is a
    property of the MACHINE'S RUN -- which image it looked at -- and moving
    a box does not change it. So the lean list responses can have it
    without building a projection at all.
    """
    block = artifact.ocr_geometry  # raw-geometry-ok: the run's frame, which conversion never changes
    return block.rendition_id if block else None


def _artifact_response(
    db: Database, artifact: Artifact, *, include_geometry: bool = False
) -> ArtifactResponse:
    # Geometry rides only on the single-artifact GET (#4309): a page's word
    # boxes can run to hundreds of records, so list endpoints stay lean and
    # the preview overlay fetches the one artifact it renders.
    #
    # `db` is REQUIRED, not optional, and that is deliberate (#4924): once an
    # artifact has been converted its stored block is frozen at the state
    # BEFORE its owner's first edit, and only `live_geometry` knows that. An
    # optional `db` would let a future call site quietly serve a page as it
    # looked before somebody curated it, with nothing raising anywhere. Every
    # caller has a `db`; making them pass it is how they are made to decide.
    # The FULL projection is built only when the boxes are actually asked
    # for (#4924 review). A list response wants two small facts -- how many
    # boxes, and which picture they were measured on -- and building the
    # whole projection for every artifact in every list meant loading and
    # sorting every row and copying every box to answer them. The document
    # view is the hottest route there is.
    #
    # The count is live (`live_box_count`, which asks the database to count
    # rows rather than hydrating them), because a person who deleted three
    # boxes must not still be told there are twenty. The RENDITION comes
    # from the block, and correctly: it says which picture the boxes were
    # measured on, which is a property of the machine's run and does not
    # change when somebody moves a box.
    geometry = live_geometry(db, artifact) if include_geometry else None
    return ArtifactResponse(
        id=artifact.id,
        document_id=artifact.document_id,
        artifact_type=artifact.artifact_type,
        content=artifact.content,
        data=artifact.data,
        ocr_geometry=geometry,
        # Counted from the LIVE geometry, NOT from the field above: that one
        # is deliberately None on list responses, and reading the count off it
        # would report 0 regions for every artifact in the list. Live, because
        # a person who deleted three boxes must not still be told there are
        # twenty in the library list (#4924).
        region_count=(
            len(geometry.boxes) if geometry is not None else live_box_count(db, artifact)
        ),
        geometry_rendition_id=(
            geometry.rendition_id
            if geometry is not None
            else _stored_rendition_id(artifact)
        ),
        version=artifact.version,
        provider=artifact.provider,
        model=artifact.model,
        confidence=artifact.confidence,
        reviewed=artifact.reviewed,
        source_artifact_id=artifact.source_artifact_id,
        source_document_id=artifact.source_document_id,
        run_id=artifact.run_id,
        step_name=artifact.step_name,
        workflow_id=artifact.workflow_id,
        sequence=artifact.sequence,
        created_at=artifact.created_at.isoformat() if artifact.created_at else "",
    )


def _resolve_action_ctx(
    *,
    actor: str,
    library_path: str | None,
    origin_window: str | None,
    db: Database,
) -> ActionContext:
    return ActionContext(
        actor=actor,
        library_path=library_path or str(db.path.parent),
        origin_window=origin_window,
    )


def _create_artifact_impl(db: Database, request: ArtifactCreateRequest) -> Artifact:
    doc = db.get(Document, request.document_id)
    if not doc:
        raise HTTPException(
            status_code=404,
            detail=f"Document not found: {request.document_id}",
        )
    artifact_type = request.artifact_type.strip()
    if not artifact_type:
        raise HTTPException(status_code=422, detail="artifact_type is required")
    artifact = Artifact(
        document_id=request.document_id,
        artifact_type=artifact_type,
        content=request.content,
        data=request.data,
        source_artifact_id=request.source_artifact_id,
        version=request.version,
        source_document_id=request.source_document_id,
        run_id=request.run_id,
        provider=request.provider,
        model=request.model,
        step_name=request.step_name,
        confidence=request.confidence,
        reviewed=request.reviewed,
    )
    db.save(artifact)
    return artifact


def _update_artifact_impl(
    db: Database, artifact_id: str, update: "ArtifactUpdate"
) -> tuple[Artifact, dict[str, Any]]:
    artifact = db.get(Artifact, artifact_id)
    if not artifact:
        raise HTTPException(
            status_code=404, detail=f"Artifact not found: {artifact_id}"
        )
    before = artifact.model_dump(mode="json")
    if update.content is not None:
        if update.content != artifact.content:
            from fichero_server.recipes import chain

            chain.corrected(db, artifact, update.content)  # what was made from it is out of date, never silently redone
        artifact.content = update.content
    if update.reviewed is not None:
        artifact.reviewed = update.reviewed
    db.save(artifact)
    return artifact, before


class ArtifactHoldsTheOnlyWords(ConversionRefusal, ValueError):
    """Deleting this converted result would lose something only it still holds.

    A converted result's block once did two jobs, and a delete has to settle both first
    (`source.convert.a-converted-result-can-be-deleted`, #5066):

    1. THE WORDS. Conversion writes each box's words as a reading on its segment (slice 8b), but a
       page converted by an EARLIER version has segments with no readings of their own.
    2. WHERE EACH BOX WAS, which marks drawn before conversion are resolved through. That is its
       own record now (`ConvertedBoxOrigin`), written at conversion, and recorded once for results
       converted before it existed, by the running engine at the next open.

    Until every box with words has its reading and every segment its origin, the delete is refused
    with which one is missing. "Prefer raising over silent loss" is the rule for research data.
    """

    status_code = 409

    def __init__(self, artifact_id: str, pass_id: str, reason: str | None = None) -> None:
        self.artifact_id = artifact_id
        self.pass_id = pass_id
        super().__init__(
            f"Artifact {artifact_id} cannot be deleted yet: its boxes became the segments of pass "
            f"{pass_id}, and "
            + (reason or "this result still holds what they need")
            + ". Delete the segments you do not want, or delete the page itself (#4924, #5066)."
        )


def _what_only_this_result_holds(db: Database, artifact: Artifact) -> str | None:
    """Why a converted result cannot go yet, or None when nothing depends on it (#5066)."""
    from fichero_server.models import ContentRepresentation, ConvertedBoxOrigin, Segment
    from fichero_server.models.segments import converted_segment_id

    pass_id = artifact.geometry_superseded_by_pass_id
    rows = {r.id for r in db.query(Segment, pass_id=pass_id)}
    recorded = {o.id for o in db.query(ConvertedBoxOrigin, artifact_id=artifact.id)}
    if rows - recorded:
        return (
            f"{len(rows - recorded)} of them have no record yet of where their box was (it is "
            "written the next time the library opens)"
        )
    with_words = {
        converted_segment_id(artifact.id, i)
        for i, box in enumerate(artifact.ocr_geometry.boxes if artifact.ocr_geometry else [])  # raw-geometry-ok: which boxes had words is the block's to say
        if (box.text or "").strip()
    } & rows
    read = {r.segment_id for r in db.query_in(ContentRepresentation, "segment_id", sorted(with_words))} if with_words else set()
    if with_words - read:
        return (
            f"{len(with_words - read)} of them have no reading of their own, so this result is "
            "still the only home of their words"
        )
    # A correction made before conversion names the result it corrects
    # (`ContentRepresentation.derived_from_artifact_id`, the only link between the two stores). The
    # conversion's own readings name it too, as where their words came from: those are the machine's
    # readings on this pass's segments, and they are exactly what makes the result redundant.
    from fichero_server.models.knowledge import ProvenanceKind

    corrections = [
        r for r in db.query(ContentRepresentation, derived_from_artifact_id=artifact.id)
        if not (r.segment_id in rows and r.provenance_kind != ProvenanceKind.human)
    ]
    if corrections:
        return (
            f"{len(corrections)} correction(s) of its text still point at it as what they correct"
        )
    return None


def _keep_on_the_pass_what_ranking_reads(db: Database, artifact: Artifact) -> None:
    """Before a converted result goes, its pass keeps the two facts the page's working-pass choice
    and the pass's label read from it: its type, and whether a person made, reviewed or corrected
    it (#5066, the SACRED signals of #5222). Without them a person's corrected pass would rank as a
    machine's once the result is gone, and the page's text would change."""
    from fichero_server.api.routes.document.segment_readings import artifacts_a_person_worked_on
    from fichero_server.models import SegmentPass

    pass_row = db.get(SegmentPass, artifact.geometry_superseded_by_pass_id)
    if pass_row is None:
        return
    pass_row.source_artifact_type = artifact.artifact_type
    pass_row.source_holds_a_persons_work = artifact.id in artifacts_a_person_worked_on(db, [artifact.id])
    db.save(pass_row)


def _delete_artifact_impl(db: Database, artifact_id: str) -> dict[str, Any]:
    artifact = db.get(Artifact, artifact_id)
    if not artifact:
        raise HTTPException(
            status_code=404, detail=f"Artifact not found: {artifact_id}"
        )
    # #4924: the third door. Nothing is written before this. A converted result goes only when
    # nothing depends on it any more (#5066, see the class docstring).
    if is_converted(artifact):
        reason = _what_only_this_result_holds(db, artifact)
        if reason is not None:
            raise ArtifactHoldsTheOnlyWords(
                artifact.id, artifact.geometry_superseded_by_pass_id or "", reason
            )
        _keep_on_the_pass_what_ranking_reads(db, artifact)
    before = artifact.model_dump(mode="json")
    # Translation and other artifact-scope embeddings must be removed when the
    # artifact is deleted so stale vectors don't linger in search results.
    if artifact.artifact_type == "translation":
        try:
            db.delete_artifact_embeddings(artifact_id, embedding_scope="translation")
        except Exception:
            logger.debug("No translation embedding rows for %s (expected on first delete)", artifact_id)
    elif artifact.artifact_type == "translation_review":
        try:
            db.delete_artifact_embeddings(artifact_id, embedding_scope="translation")
        except Exception:
            logger.debug("No translation embedding rows for %s (expected on first delete)", artifact_id)
    db.delete(artifact)
    logger.info(f"Deleted artifact {artifact_id}")
    return before


def _restore_artifact_impl(db: Database, payload: dict[str, Any]) -> Artifact:
    # #4924: never from the payload -- see `restored_artifact_row`. A single
    # artifact undo REFUSES a snapshot whose boxes disagree with the kept
    # block, so the person is told rather than silently given a page that
    # forked into two stores.
    artifact = restored_artifact_row(db, payload, refuse_different_boxes=True)
    db.save(artifact)
    return artifact


def _invert_artifact_to_restore(
    before: dict | None, after: dict | None, ctx: ActionContext
) -> tuple[str, dict] | None:
    if not before:
        return None
    return ("artifact.restore", {"payload": before})


def _invert_artifact_create(
    before: dict | None, after: dict | None, ctx: ActionContext
) -> tuple[str, dict] | None:
    if not after:
        return None
    artifact_id = after.get("artifact_id")
    if not artifact_id:
        return None
    return ("artifact.delete", {"artifact_id": artifact_id})


from fichero_server.api.routes.document.format_import import ErrorDetail as _ErrorDetail  # noqa: E402

# Routes


@router.post("/", response_model=ArtifactResponse)
async def create_artifact(
    request: ArtifactCreateRequest,
    db: Database = Depends(get_library_database_for_write),
    x_fichero_library_path: str | None = Depends(optional_library_path),
    x_fichero_origin_window: str | None = Header(
        default=None,
        alias="X-Fichero-Origin-Window",
    ),
    actor: str = Depends(request_actor),
) -> ArtifactResponse:
    ctx = _resolve_action_ctx(
        actor=actor,
        library_path=x_fichero_library_path,
        origin_window=x_fichero_origin_window,
        db=db,
    )
    result = registry.invoke(
        db,
        "artifact.create",
        request.model_dump(mode="json"),
        ctx,
    )
    return ArtifactResponse.model_validate(result.result)


@router.get("/")
async def list_all_artifacts(
    artifact_type: Optional[str] = Query(None, description="Filter by artifact type"),
    run_id: Optional[str] = Query(
        None, description="Filter by producing workflow run (thread id, #4313)"
    ),
    step_name: Optional[str] = Query(
        None, description="Filter by producing workflow node id (#4313)"
    ),
    ids: Optional[list[str]] = Query(
        None, description="Only these artifact ids (a change event's artifact_ids)"
    ),
    limit: int = Query(100, ge=1, le=500, description="Max results"),
    offset: int = Query(0, ge=0, description="Offset for pagination"),
    db: Database = Depends(get_library_database),
) -> ArtifactListResponse:
    """List all artifacts in the library.

    Sorted newest-first; a ``run_id``-scoped listing is instead ordered by
    pipeline ``sequence`` (then creation date) so a run's passes read in
    execution order. Filtering, ordering and pagination all run DB-side
    (#4319) — ``count`` is the total match count, not the page size.
    """
    artifacts, total = db.artifacts_page(
        artifact_type=artifact_type or None,
        run_id=run_id or None,
        step_name=step_name or None,
        ids=ids,
        hide_trashed=True,  # a trashed document's artifacts are out of view with it
        limit=limit,
        offset=offset,
    )

    response_artifacts = [_artifact_response(db, a) for a in artifacts]
    return ArtifactListResponse(items=response_artifacts, count=total)


@router.get("/types", response_model=ArtifactTypeListResponse)
async def list_artifact_types(
    db: Database = Depends(get_library_database),
) -> ArtifactTypeListResponse:
    """List all artifact types in the library.

    Useful for filtering UI.
    """
    from fichero_server.knowledge.trash_visibility import trashed_document_ids  # lazy (#3950)

    trashed = trashed_document_ids(db)  # a trashed document's artifact types are out of view with it
    artifacts = db.query(Artifact)
    types = set(a.artifact_type for a in artifacts if a.artifact_type and a.document_id not in trashed)
    items = sorted(types)
    return ArtifactTypeListResponse(items=items, count=len(items))


@router.get("/document/{doc_id}")
@off_loop
def list_document_artifacts(
    doc_id: str,
    artifact_type: Optional[str] = Query(None, description="Filter by artifact type"),
    limit: int = Query(50, ge=1, le=200, description="Max results"),
    offset: int = Query(0, ge=0, description="Offset for pagination"),
    include_descendants: bool = Query(
        True,
        description=(
            "Include artifacts from children and parent (legacy aggregation). "
            "Set false for strict per-document scope — V2 inspector uses this so "
            "delete operations are visibly per-artifact rather than confused by "
            "sibling artifacts."
        ),
    ),
    db: Database = Depends(get_library_database),
) -> ArtifactListResponse:
    """List all artifacts for a document.

    Returns artifacts sorted by creation date (newest first).
    """
    # Verify document exists
    doc = db.get(Document, doc_id)
    if not doc:
        raise HTTPException(status_code=404, detail=f"Document not found: {doc_id}")

    if include_descendants:
        # Legacy aggregation: doc itself + direct children (pages) + parent
        # (transcription workflows historically save artifacts on the parent
        # PDF, not per page). Used by the V1 inspector. Causes "delete pops
        # back" confusion in V2 where each artifact gets its own panel —
        # deleting a child's artifact made the parent's similar artifact
        # appear to "respawn" because it was always there in the aggregate.
        children = db.query(Document, parent_id=doc_id)
        child_ids = [d.id for d in children]
        # Map page-child doc_id → sequence so we can sort artifacts by page
        # number (ascending) rather than creation time (#1271).
        page_sequence: dict[str, int] = {d.id: (d.sequence or 0) for d in children}
        all_doc_ids = [doc_id] + child_ids
        if doc.parent_id:
            all_doc_ids.append(doc.parent_id)
    else:
        page_sequence = {}
        all_doc_ids = [doc_id]

    # Query artifacts across the resolved doc IDs
    all_artifacts = []
    for did in all_doc_ids:
        query_kwargs: dict = {"document_id": did}
        if artifact_type:
            query_kwargs["artifact_type"] = artifact_type
        all_artifacts.extend(db.query(Artifact, **query_kwargs))

    from fichero_server.knowledge.trash_visibility import trashed_document_ids  # lazy (#3950)

    trashed = trashed_document_ids(db)  # a trashed document's artifacts are out of view with it
    artifacts = [a for a in all_artifacts if a.document_id not in trashed]

    # Sort: non-page artifacts newest-first; page-child artifacts by page
    # sequence ascending so transcription panels read in document order (#1271).
    def _sort_key(a: Artifact) -> tuple:
        if a.document_id in page_sequence:
            return (1, page_sequence[a.document_id], 0.0)
        return (0, 0, -(a.created_at.timestamp() if a.created_at else 0.0))

    artifacts.sort(key=_sort_key)

    # Apply pagination
    total = len(artifacts)
    artifacts = artifacts[offset : offset + limit]

    # Convert to response format
    response_artifacts = [_artifact_response(db, a) for a in artifacts]

    return ArtifactListResponse(items=response_artifacts, count=total)


@router.get("/{artifact_id}")
async def get_artifact(
    artifact_id: str,
    db: Database = Depends(get_library_database),
) -> ArtifactResponse:
    """Get a specific artifact by ID."""
    artifact = db.get(Artifact, artifact_id)
    if not artifact:
        raise HTTPException(
            status_code=404, detail=f"Artifact not found: {artifact_id}"
        )

    return _artifact_response(db, artifact, include_geometry=True)


class ArtifactRegionResponse(BaseModel):
    """Where a span of an artifact's text sits on the page (#4309/#4418)."""

    artifact_id: str
    #: One of OCRGeometryStatus — why the answer is what it is. A caller must
    #: be able to tell "this engine cannot point at the page" apart from
    #: "this page is blank", which a null region alone never said.
    geometry_status: str
    geometry_reason: Optional[str] = None
    region: Optional[SpanRegion] = None


@router.get("/{artifact_id}/region", response_model=ArtifactRegionResponse)
async def get_artifact_region(
    artifact_id: str,
    char_start: Optional[int] = Query(
        None, ge=0, description="Start offset into the artifact's content"
    ),
    char_end: Optional[int] = Query(
        None, ge=0, description="End offset (exclusive) into the artifact's content"
    ),
    line: Optional[int] = Query(
        None, ge=0, description="Zero-based line of the artifact's content"
    ),
    db: Database = Depends(get_library_database),
) -> ArtifactRegionResponse:
    """Resolve a line or character span of a transcription to its page region.

    This is the single addressing scheme #4418 asks for: a region, a text span
    and a claim all name the same thing through character offsets into the
    artifact's content. Resolution lives here rather than in each client so
    there is one answer to "where did this line come from" — two answers would
    be worse than none for archival material.

    Spans are resolved against the artifact's CONTENT, which is what the reader
    is reading, not against the geometry record's own copy of the text.
    """
    artifact = db.get(Artifact, artifact_id)
    if not artifact:
        raise HTTPException(
            status_code=404, detail=f"Artifact not found: {artifact_id}"
        )

    if (char_start is None) != (char_end is None):
        raise HTTPException(
            status_code=422,
            detail="char_start and char_end must be given together",
        )
    if (char_start is None) == (line is None):
        raise HTTPException(
            status_code=422,
            detail="give either line, or char_start and char_end — not both, not neither",
        )

    # LIVE, not the stored block (#4924). This is the one seam where a
    # claim, a highlight or a search hit becomes a place on the page. On a
    # converted artifact the stored block is frozen at the state BEFORE its
    # owner's first edit, so reading it here would point a historian's own
    # claim at where a box USED to be -- silently, on the one page they
    # actually curated.
    geometry = live_geometry(db, artifact)
    status = geometry_status(geometry)
    reason = (
        str(geometry.metadata.get(GEOMETRY_REASON_KEY))
        if geometry is not None and geometry.metadata.get(GEOMETRY_REASON_KEY)
        else None
    )
    if geometry is None or status is not OCRGeometryStatus.CAPTURED:
        # Degrade honestly: no region, and the reason it has none.
        return ArtifactRegionResponse(
            artifact_id=artifact_id,
            geometry_status=str(status),
            geometry_reason=reason,
            region=None,
        )

    content = artifact.content or geometry.text
    if line is not None:
        region = region_for_line(geometry, line, text=content)
    else:
        if char_end <= char_start:
            raise HTTPException(
                status_code=422, detail="char_end must be greater than char_start"
            )
        region = region_for_span(geometry, char_start, char_end)

    return ArtifactRegionResponse(
        artifact_id=artifact_id,
        geometry_status=str(status),
        geometry_reason=reason,
        region=region,
    )


class AlignTranscriptResponse(BaseModel):
    """Outcome of forced transcript↔Kraken-baseline alignment.

    ``aligned`` is the honest bottom line: an exact line-count match saved a new
    ``aligned_transcript`` artifact (returned with geometry); a mismatch saved
    nothing and the counts say why, so the UI can tell the user "28 transcript
    lines, 31 baselines — not aligned" instead of showing wrong text.
    """

    status: str
    aligned: bool
    transcript_line_count: int
    baseline_count: int
    artifact: Optional[ArtifactResponse] = None


@router.post(
    "/{artifact_id}/align-transcript", response_model=AlignTranscriptResponse
)
async def align_transcript_to_regions(
    artifact_id: str,
    db: Database = Depends(get_library_database_for_write),
) -> AlignTranscriptResponse:
    """Hang this page's known transcript on a Kraken ``regions`` artifact.

    ``artifact_id`` names the ``regions`` artifact (Kraken baselines, no text).
    The transcript is resolved from the page — its ``page_content``, else the
    newest ``transcription`` artifact. No model is called: this is pure
    line-level forced alignment (:mod:`media.transcript_alignment`).
    """
    regions_artifact = db.get(Artifact, artifact_id)
    if not regions_artifact:
        raise HTTPException(status_code=404, detail=f"Artifact not found: {artifact_id}")

    transcript = resolve_transcript(db, regions_artifact.document_id)
    if not transcript:
        raise HTTPException(
            status_code=409,
            detail=(
                "This page has no known transcript to align — transcribe it "
                "first, then align the baselines to that text."
            ),
        )

    aligned, artifact = align_and_build_artifact(db, regions_artifact, transcript)
    if artifact is not None:
        db.save(artifact)
        # The aligned result becomes its own pass now (#5222 part 2); never raises.
        from fichero_server.maintenance.project_conversion import convert_new_results

        convert_new_results(db, artifact.document_id)
        # #4890: an artifact that lands on a page with no event is an overlay that
        # does not redraw until somebody clicks the item, which is the defect the
        # maintainer watched happen. The run boundary's emit
        # (`completion.finalize_run_documents`) cannot cover this: there is no run
        # here -- this route aligns one page on demand.
        #
        # Fired whenever an artifact was written, NOT on a status transition. The
        # original defect was precisely that the only event rode on a document
        # changing status, so a page already `completed` broadcast nothing.
        #
        # A failed emit must not fail a write that succeeded -- the artifact is on
        # disk and the window will be right on reload -- so it warns, the way the
        # run boundary does, rather than raising or passing silently.
        from pathlib import Path as _Path

        from fichero_server.api.change_stream import emit_change

        try:
            emit_change(
                str(_Path(str(db.path)).parent),
                type="artifact.updated",
                artifact_ids=[artifact.id],
                document_ids=[artifact.document_id],
                actor="align-transcript",
            )
        except Exception as exc:  # pragma: no cover - defensive, as at the run boundary
            logger.warning(
                "align_transcript_to_regions: change-stream emit failed "
                "(artifact %s persisted; the view will refresh on reload): %s",
                artifact.id,
                exc,
            )

    return AlignTranscriptResponse(
        status=str(aligned.metadata.get(STATUS_KEY)),
        aligned=artifact is not None,
        transcript_line_count=int(aligned.metadata.get(TRANSCRIPT_LINE_COUNT_KEY) or 0),
        baseline_count=int(aligned.metadata.get(BASELINE_COUNT_KEY) or 0),
        artifact=(
            _artifact_response(db, artifact, include_geometry=True)
            if artifact is not None
            else None
        ),
    )


class TextRegionSpan(BaseModel):
    """One char span to resolve, with the search hit's weight for heat-map
    shading (Daniel's ruling, #4604 Q6: hotter for stronger matches)."""

    char_start: int = Field(ge=0)
    char_end: int = Field(ge=0)
    weight: float = Field(default=1.0, ge=0.0, le=1.0)


class DocumentTextRegionsRequest(BaseModel):
    spans: list[TextRegionSpan]


class ResolvedTextRegion(BaseModel):
    char_start: int
    char_end: int
    weight: float
    region: Optional[SpanRegion] = None


class DocumentTextRegionsResponse(BaseModel):
    document_id: str
    artifact_id: Optional[str] = None
    geometry_status: str
    geometry_reason: Optional[str] = None
    regions: list[ResolvedTextRegion] = []


@router.post(
    "/document/{doc_id}/text-regions",
    response_model=DocumentTextRegionsResponse,
)
async def resolve_document_text_regions(
    doc_id: str,
    request: DocumentTextRegionsRequest,
    db: Database = Depends(get_library_database),
) -> DocumentTextRegionsResponse:
    """Resolve MANY char spans of a document's transcription to page regions
    in one call — the search heat map's shape (#4604 Phase 2): every relevant
    passage on the page, each with its weight, one request per page.

    Document-scoped because a search hit knows its document and offsets but
    not the geometry artifact's id; the resolution to the newest CAPTURED
    geometry artifact happens here, once, instead of in each client. Degrades
    honestly like the single-span route: a page whose engine cannot point at
    it returns its status and reason, never a silent empty list.
    """
    doc = db.get(Document, doc_id)
    if not doc:
        raise HTTPException(status_code=404, detail=f"Document not found: {doc_id}")

    # LIVE for every candidate (#4924): the choice of WHICH artifact to
    # resolve against is made on the same boxes the answer is read from, so
    # a curated page cannot be picked by its old geometry and then measured
    # by its new, or the reverse. One projection per candidate, reused.
    live: list[tuple[Artifact, OCRGeometryResult]] = []
    for a in db.query(Artifact, document_id=doc_id):
        a_geometry = live_geometry(db, a)
        if a_geometry is not None:
            live.append((a, a_geometry))
    candidates = sorted(
        live,
        key=lambda pair: -(pair[0].created_at.timestamp() if pair[0].created_at else 0.0),
    )
    chosen = next(
        (
            pair for pair in candidates
            if geometry_status(pair[1]) is OCRGeometryStatus.CAPTURED
        ),
        candidates[0] if candidates else None,
    )
    if chosen is None:
        return DocumentTextRegionsResponse(
            document_id=doc_id,
            geometry_status=str(OCRGeometryStatus.NOT_RUN),
            geometry_reason="no geometry artifact recorded for this document",
        )

    artifact, geometry = chosen
    status = geometry_status(geometry)
    reason = (
        str(geometry.metadata.get(GEOMETRY_REASON_KEY))
        if geometry.metadata.get(GEOMETRY_REASON_KEY)
        else None
    )
    resolved: list[ResolvedTextRegion] = []
    if status is OCRGeometryStatus.CAPTURED:
        for span in request.spans:
            region = (
                region_for_span(geometry, span.char_start, span.char_end)
                if span.char_end > span.char_start
                else None
            )
            resolved.append(
                ResolvedTextRegion(
                    char_start=span.char_start,
                    char_end=span.char_end,
                    weight=span.weight,
                    region=region,
                )
            )
    return DocumentTextRegionsResponse(
        document_id=doc_id,
        artifact_id=artifact.id,
        geometry_status=str(status),
        geometry_reason=reason,
        regions=resolved,
    )


class ArtifactUpdate(BaseModel):
    """Request to update an artifact's editable fields. Used by the V2
    inspector's per-panel edit. Only `content` is editable today; provider,
    model, version etc. are immutable provenance and stay set by the tool
    that produced them.
    """

    content: Optional[str] = None
    reviewed: Optional[bool] = None


ArtifactUpdateActionParams.model_rebuild(
    _types_namespace={"ArtifactUpdate": ArtifactUpdate}
)


@router.put("/{artifact_id}")
async def update_artifact(
    artifact_id: str,
    update: ArtifactUpdate,
    db: Database = Depends(get_library_database_for_write),
    x_fichero_library_path: str | None = Depends(optional_library_path),
    x_fichero_origin_window: str | None = Header(
        default=None,
        alias="X-Fichero-Origin-Window",
    ),
    actor: str = Depends(request_actor),
) -> ArtifactResponse:
    """Update an artifact's editable fields (content, reviewed flag).

    Used by the V2 inspector to let users correct workflow output (e.g. fix
    OCR mistakes in a transcription) without re-running the whole tool. The
    artifact stays attached to its original document and keeps its provider/
    model provenance — we just update the text.
    """
    ctx = _resolve_action_ctx(
        actor=actor,
        library_path=x_fichero_library_path,
        origin_window=x_fichero_origin_window,
        db=db,
    )
    result = registry.invoke(
        db,
        "artifact.update",
        {"artifact_id": artifact_id, "patch": update.model_dump(mode="json")},
        ctx,
    )
    return ArtifactResponse.model_validate(result.result)


@router.delete(
    "/{artifact_id}",
    status_code=204,
    responses={
        409: {
            "model": _ErrorDetail,
            "description": (
                "A converted result something still depends on (#5066): a segment with no recorded "
                "origin, a box whose words have no reading of their own, or a correction that names "
                "it. Nothing was deleted, and the sentence says which."
            ),
        },
    },
)
async def delete_artifact(
    artifact_id: str,
    db: Database = Depends(get_library_database_for_write),
    x_fichero_library_path: str | None = Depends(optional_library_path),
    x_fichero_origin_window: str | None = Header(
        default=None,
        alias="X-Fichero-Origin-Window",
    ),
    actor: str = Depends(request_actor),
) -> None:
    """Delete an artifact."""
    ctx = _resolve_action_ctx(
        actor=actor,
        library_path=x_fichero_library_path,
        origin_window=x_fichero_origin_window,
        db=db,
    )
    registry.invoke(
        db,
        "artifact.delete",
        {"artifact_id": artifact_id},
        ctx,
    )


@action(
    "artifact.create",
    ArtifactCreateRequest,
    domains=["artifact", "document"],
    undoable=True,
    invert=_invert_artifact_create,
)
def _action_create_artifact(
    db: Database, params: ArtifactCreateRequest, ctx: ActionContext
) -> tuple[dict, ChangeSpec]:
    artifact = _create_artifact_impl(db, params)
    spec = ChangeSpec(
        domains=["artifact", "document"],
        target_ids=[artifact.id],
        after={"artifact_id": artifact.id},
        emit_type="artifact.created",
        artifact_ids=[artifact.id],
        document_ids=[artifact.document_id],
    )
    return _artifact_response(db, artifact).model_dump(mode="json"), spec


class ArtifactBulkCreateActionParams(BaseModel):
    artifacts: list[ArtifactCreateRequest]

    def audit_params(self) -> dict:
        """Each artifact as `artifact.create` audits it: no bodies, their digests (#5057)."""
        return {"artifacts": [artifact.audit_params() for artifact in self.artifacts]}


@action(
    "artifact.bulk_create",
    ArtifactBulkCreateActionParams,
    domains=["artifact", "document"],
    undoable=False,
)
def _action_bulk_create_artifacts(
    db: Database, params: ArtifactBulkCreateActionParams, ctx: ActionContext
) -> tuple[dict, ChangeSpec]:
    """Create a batch of artifacts in ONE audited action.

    A corpus drop writes ~4 artifacts per page; one route call each cost
    ~2.4s live on a large library (vs 34ms clean — per-request overhead,
    2026-08-18), turning the artifact phase into 15+ minutes. Unknown
    documents are per-item warnings, never a batch failure.
    """
    created: list[Artifact] = []
    warnings: list[str] = []
    for item in params.artifacts:
        if db.get(Document, item.document_id) is None:
            warnings.append(f"artifact skipped: document not found {item.document_id}")
            continue
        artifact_type = (item.artifact_type or "").strip()
        if not artifact_type:
            warnings.append(f"artifact skipped: missing type for {item.document_id}")
            continue
        artifact = Artifact(
            document_id=item.document_id,
            artifact_type=artifact_type,
            content=item.content,
            data=item.data,
            source_artifact_id=item.source_artifact_id,
            version=item.version,
            source_document_id=item.source_document_id,
            run_id=item.run_id,
            provider=item.provider,
            model=item.model,
            step_name=item.step_name,
            confidence=item.confidence,
            reviewed=item.reviewed,
        )
        db.save(artifact)
        created.append(artifact)
    spec = ChangeSpec(
        domains=["artifact", "document"],
        target_ids=[a.id for a in created],
        after={"created": len(created)},
        emit_type="artifact.created",
        artifact_ids=[a.id for a in created],
        document_ids=sorted({a.document_id for a in created}),
    )
    result = {
        "created_ids": [a.id for a in created],
        "warnings": warnings,
    }
    return result, spec


class ArtifactBulkCreateRequest(BaseModel):
    artifacts: list[ArtifactCreateRequest]


class ArtifactBulkCreateResponse(BaseModel):
    created_ids: list[str]
    warnings: list[str]


@router.post("/bulk", response_model=ArtifactBulkCreateResponse)
async def bulk_create_artifacts(
    request: ArtifactBulkCreateRequest,
    db: Database = Depends(get_library_database_for_write),
    x_fichero_library_path: str | None = Depends(optional_library_path),
    x_fichero_origin_window: str | None = Header(
        default=None,
        alias="X-Fichero-Origin-Window",
    ),
    actor: str = Depends(request_actor),
) -> ArtifactBulkCreateResponse:
    """Create a batch of artifacts (one audited action, #1848)."""
    ctx = _resolve_action_ctx(
        actor=actor,
        library_path=x_fichero_library_path,
        origin_window=x_fichero_origin_window,
        db=db,
    )
    result = registry.invoke(
        db,
        "artifact.bulk_create",
        request.model_dump(mode="json"),
        ctx,
    )
    return ArtifactBulkCreateResponse.model_validate(result.result)


@action(
    "artifact.update",
    ArtifactUpdateActionParams,
    domains=["artifact", "document"],
    undoable=True,
    invert=_invert_artifact_to_restore,
)
def _action_update_artifact(
    db: Database, params: ArtifactUpdateActionParams, ctx: ActionContext
) -> tuple[dict, ChangeSpec]:
    artifact, before = _update_artifact_impl(db, params.artifact_id, params.patch)
    spec = ChangeSpec(
        domains=["artifact", "document"],
        target_ids=[artifact.id],
        before=before,
        after=artifact.model_dump(mode="json"),
        emit_type="artifact.updated",
        artifact_ids=[artifact.id],
        document_ids=[artifact.document_id],
    )
    return _artifact_response(db, artifact).model_dump(mode="json"), spec


@action(
    "artifact.move",
    ArtifactMoveActionParams,
    domains=["artifact", "document"],
    undoable=True,
    invert=_invert_artifact_to_restore,
)
def _action_move_artifact(
    db: Database, params: ArtifactMoveActionParams, ctx: ActionContext
) -> tuple[dict, ChangeSpec]:
    artifact = db.get(Artifact, params.artifact_id)
    if not artifact:
        raise HTTPException(status_code=404, detail=f"Artifact not found: {params.artifact_id}")
    if not db.get(Document, params.document_id):
        raise HTTPException(status_code=404, detail=f"Document not found: {params.document_id}")
    before = artifact.model_dump(mode="json")
    artifact.document_id = params.document_id
    db.save(artifact)
    spec = ChangeSpec(
        domains=["artifact", "document"],
        target_ids=[artifact.id],
        before=before,
        after=artifact.model_dump(mode="json"),
        emit_type="artifact.updated",
        artifact_ids=[artifact.id],
        document_ids=sorted({before["document_id"], artifact.document_id}),
    )
    return artifact.model_dump(mode="json"), spec


@action(
    "artifact.delete",
    ArtifactDeleteActionParams,
    domains=["artifact", "document"],
    undoable=True,
    invert=_invert_artifact_to_restore,
    # Redo of an undone `artifact.create` (whose inverse is this delete) restores the deleted
    # row's own snapshot: the same id, its body intact. Replaying the create's AUDITED params
    # would make an EMPTY artifact, because they carry digests, not the body (#5057).
    redo_via_own_invert=True,
)
def _action_delete_artifact(
    db: Database, params: ArtifactDeleteActionParams, ctx: ActionContext
) -> tuple[None, ChangeSpec]:
    before = _delete_artifact_impl(db, params.artifact_id)
    spec = ChangeSpec(
        domains=["artifact", "document"],
        target_ids=[params.artifact_id],
        before=before,
        after={"artifact_id": params.artifact_id},
        emit_type="artifact.deleted",
        artifact_ids=[params.artifact_id],
        document_ids=[before["document_id"]],
    )
    return None, spec


@action(
    "artifact.restore",
    ArtifactRestoreActionParams,
    domains=["artifact", "document"],
    undoable=False,
)
def _action_restore_artifact(
    db: Database, params: ArtifactRestoreActionParams, ctx: ActionContext
) -> tuple[dict, ChangeSpec]:
    artifact = _restore_artifact_impl(db, params.payload)
    spec = ChangeSpec(
        domains=["artifact", "document"],
        target_ids=[artifact.id],
        after={"artifact_id": artifact.id},
        emit_type="artifact.created",
        artifact_ids=[artifact.id],
        document_ids=[artifact.document_id],
    )
    return _artifact_response(db, artifact).model_dump(mode="json"), spec


# =============================================================================
# artifact.translate action (#3325)
# =============================================================================


class ArtifactTranslateParams(BaseModel):
    """Request to translate a document and persist the result as a searchable artifact.

    Wraps the engine's translation path (DeepL when configured, LLM fallback)
    in an audited action so SwiftUI, chat, and App Intents can trigger a
    translation without authoring a workflow.  The resulting artifact is
    embedded with ``embedding_scope='translation'`` so it is discoverable by
    semantic and fulltext search alongside the original.
    """

    document_id: str = Field(description="Document to translate")
    target_lang: str = Field(description="Target language (e.g. 'en', 'es', 'fr')")
    source_lang: str = Field(default="auto", description="Source language ('auto' to detect)")
    provider: str | None = Field(default=None, description="LLM provider override (optional)")


class ArtifactTranslateUndoParams(BaseModel):
    artifact_id: str


def _invert_translate(
    before: dict | None, after: dict | None, ctx: ActionContext
) -> tuple[str, dict] | None:
    """Undo a translation by deleting the artifact (and its vectors)."""
    if not after or "artifact_id" not in after:
        return None
    return ("artifact.delete", {"artifact_id": after["artifact_id"]})


@action(
    "artifact.translate",
    ArtifactTranslateParams,
    domains=["artifact", "document"],
    undoable=True,
    invert=_invert_translate,
)
def _action_translate(
    db: Database, params: ArtifactTranslateParams, ctx: ActionContext
) -> tuple[dict, ChangeSpec]:
    """Translate a document and persist the result as a searchable artifact."""
    import asyncio


    doc = db.get(Document, params.document_id)
    if not doc:
        raise HTTPException(status_code=404, detail=f"Document not found: {params.document_id}")

    text = getattr(doc, "page_content", None) or ""
    if not text.strip():
        raise HTTPException(
            status_code=422,
            detail=f"Document {params.document_id} has no text content to translate",
        )

    # Imported here rather than at module scope: pulls langchain_core (#3950).
    from fichero_server.llm import LLMConfig, translate_text

    # Build an LLMConfig — explicit provider wins, else default
    llm_config = LLMConfig(
        provider=params.provider or "openai",
        model="gpt-4o-mini",
    )

    # Run the translation (async, off the sync action handler)
    # A sync action runs on a worker thread, which has no event loop: `get_event_loop()` raised there, so Translate from an
    # artifact's menu failed (#4306). A fresh loop is made; under a running loop it runs on its own thread instead.
    coro = translate_text(
        text,
        source_lang=params.source_lang,
        target_lang=params.target_lang,
        config=llm_config,
    )
    try:
        asyncio.get_running_loop()
    except RuntimeError:
        translated = asyncio.run(coro)
    else:
        import concurrent.futures

        with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
            translated = pool.submit(asyncio.run, coro).result()

    # Save the translation artifact
    from fichero_server.models import Artifact as ArtifactModel

    artifact = ArtifactModel(
        document_id=params.document_id,
        source_document_id=params.document_id,
        artifact_type="translation",
        content=translated,
        provider=llm_config.provider,
        model=llm_config.model,
        data={"target_lang": params.target_lang, "source_lang": params.source_lang},
    )
    db.save(artifact)

    # Embed the translation content with the translation scope
    try:
        db.embed_artifact_content(
            doc, translated, artifact_id=artifact.id,
            embedding_scope="translation",
        )
    except Exception as embed_exc:
        logger.error(
            "Translation embedding failed for artifact %s on doc %s: %s",
            artifact.id, params.document_id, embed_exc,
        )

    spec = ChangeSpec(
        domains=["artifact", "document"],
        target_ids=[artifact.id],
        after={"artifact_id": artifact.id, "document_id": params.document_id},
        emit_type="artifact.created",
        artifact_ids=[artifact.id],
        document_ids=[params.document_id],
    )
    return _artifact_response(db, artifact).model_dump(mode="json"), spec


# =============================================================================
# Region curation — regions as first-class objects (Daniel, 2026-08-29)
# =============================================================================
#
# A region is a box inside an artifact's `ocr_geometry.boxes`, addressed by its
# POSITION in that list (boxes carry no ids of their own; inventing ids here
# would fork the geometry contract for one caller). All four verbs run through
# ONE audited, undoable action — the full before-snapshot makes every edit
# reversible (never lossy), and each edit also appends to the geometry's own
# `metadata["curation_log"]` so an exported artifact still carries its history.


class RegionEditOp(StrEnum):
    """A closed vocabulary — an enum in the schema, never a bare str (rule 4)."""

    MOVE = "move"
    DELETE = "delete"
    ADD = "add"
    COMBINE = "combine"


class ArtifactRegionsEditRequest(BaseModel):
    """One curation edit against an artifact's `ocr_geometry.boxes`.

    - ``move``: exactly one index + ``bbox`` — reposition that box.
    - ``delete``: one or more indices — remove those boxes.
    - ``add``: ``bbox`` (+ optional ``text``/``level``) — append a new box;
      bootstraps an empty user geometry when the artifact has none yet
      (the rubber-band draw on a page whose regions artifact is bare).
    - ``combine``: two or more indices — replace them with one box whose bbox
      is the union and whose text is the members' texts concatenated in
      reading order.
    """

    op: RegionEditOp
    indices: list[int] = Field(
        default_factory=list,
        description="Positions into ocr_geometry.boxes (order irrelevant)",
    )
    bbox: Optional[list[float]] = Field(
        default=None,
        description="Normalized [x, y, w, h] for move/add",
    )
    text: str = Field(
        default="",
        description=(
            "Text for the new box on `add`. REFUSED on add until readings "
            "attach to segments (422, `TextNeedsReadings`): once a page's "
            "boxes are segment records there is nowhere lawful to keep "
            "typed words, and a page's first edit converts it (#4924). "
            "Draw the region, then transcribe it. Ignored by the other ops."
        ),
    )
    level: OCRGeometryLevel = OCRGeometryLevel.REGION


class ArtifactRegionsEditActionParams(BaseModel):
    artifact_id: str
    edit: ArtifactRegionsEditRequest


# #4924: `SegmentConvertAndEditParams.edit` is a forward reference to the
# model just above -- `segment_conversion.py` cannot import this module,
# which imports it. Resolved here, once, the same way
# `ArtifactUpdateActionParams` resolves `ArtifactUpdate` below.
SegmentConvertAndEditParams.model_rebuild(
    _types_namespace={"ArtifactRegionsEditRequest": ArtifactRegionsEditRequest}
)


def _validated_box(base: OCRGeometryBox | None, **updates: Any) -> OCRGeometryBox:
    """Build a box through full model validation — `model_copy` skips the bbox
    validator, and an unvalidated bbox is exactly what this route must refuse."""
    payload = (
        base.model_dump(mode="json")
        if base is not None
        else {"text": "", "bbox": [0, 0, 0, 0]}
    )
    payload.update(updates)
    try:
        return OCRGeometryBox.model_validate(payload)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=f"invalid region box: {exc}") from exc


def _edit_regions_impl(
    db: Database, artifact_id: str, edit: ArtifactRegionsEditRequest, actor: str
) -> tuple[Artifact, dict[str, Any]]:
    from fichero_server.core.timeutil import utc_now
    from fichero_server.models.segments import ProvisionalSegmentIdError, assert_not_provisional

    # `source.seam.provisional-ids-refused`: a caller could reach here by
    # forwarding a `PassRead.id` (`legacy:<artifact_id>`) instead of the real
    # artifact id it is prefixed from — refuse with a typed reason rather
    # than a generic 404 that would look like the artifact was just deleted.
    try:
        assert_not_provisional(artifact_id, what="artifact_id")
    except ProvisionalSegmentIdError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    artifact = db.get(Artifact, artifact_id)
    if not artifact:
        raise HTTPException(status_code=404, detail=f"Artifact not found: {artifact_id}")
    # #4924: once this artifact's boxes have become segment rows, its stored
    # block is the record of what the MACHINE produced and is never written
    # again. Editing it here would fork the page into two stores: the rows
    # the seam serves, and a block quietly drifting beside them. Refused
    # with a typed reason, not silently ignored. Step 5 of #4924 replaces
    # this refusal with a re-route to `segment.convert_and_edit`; until then
    # nothing in the product can reach it, because nothing converts a page.
    if is_converted(artifact):
        raise HTTPException(
            status_code=409,
            detail=(
                f"artifact {artifact_id} has been converted to segments "
                f"(pass {artifact.geometry_superseded_by_pass_id}); edit the "
                "segments, not the stored geometry block"
            ),
        )
    before = artifact.model_dump(mode="json")

    # The ONLY writer of the stored block. It has just refused every
    # converted artifact above, so this read can only ever see an
    # unconverted one -- and for an unconverted artifact the block IS the
    # live geometry, which is why taking it raw here is not the stale read
    # the guardrail hunts.
    geometry = artifact.ocr_geometry  # raw-geometry-ok: unconverted only, refused above
    if geometry is None:
        if edit.op is not RegionEditOp.ADD:
            raise HTTPException(
                status_code=422,
                detail=f"artifact {artifact_id} carries no ocr_geometry to edit",
            )
        # Bootstrap: the first hand-drawn region on an artifact that never had
        # geometry. Provider is honest provenance — a person, not a model.
        geometry = OCRGeometryResult(provider="user", boxes=[])

    boxes = list(geometry.boxes)
    indices = list(dict.fromkeys(edit.indices))  # dedupe, keep given order
    for idx in indices:
        if idx < 0 or idx >= len(boxes):
            raise HTTPException(
                status_code=422,
                detail=(
                    f"region index {idx} out of range "
                    f"(artifact has {len(boxes)} boxes)"
                ),
            )

    log_entry: dict[str, Any] = {
        "op": str(edit.op),
        "at": utc_now().isoformat(),
        "actor": actor,
        "indices": indices,
    }

    if edit.op is RegionEditOp.MOVE:
        if len(indices) != 1 or edit.bbox is None:
            raise HTTPException(
                status_code=422, detail="move needs exactly one index and a bbox"
            )
        idx = indices[0]
        log_entry["from_bbox"] = boxes[idx].bbox
        boxes[idx] = _validated_box(boxes[idx], bbox=edit.bbox)

    elif edit.op is RegionEditOp.DELETE:
        if not indices:
            raise HTTPException(status_code=422, detail="delete needs at least one index")
        # Audit-friendly, not merely undoable: the removed boxes ride in the
        # geometry's own log so an exported artifact still explains itself.
        log_entry["removed"] = [
            boxes[i].model_dump(mode="json") for i in sorted(indices)
        ]
        boxes = [b for i, b in enumerate(boxes) if i not in set(indices)]

    elif edit.op is RegionEditOp.ADD:
        if edit.bbox is None:
            raise HTTPException(status_code=422, detail="add needs a bbox")
        boxes.append(
            _validated_box(
                None,
                text=edit.text,
                bbox=edit.bbox,
                level=str(edit.level),
                provider="user",
                source="manual",
            )
        )
        log_entry["added_bbox"] = edit.bbox

    elif edit.op is RegionEditOp.COMBINE:
        if len(indices) < 2:
            raise HTTPException(
                status_code=422, detail="combine needs at least two indices"
            )
        ordered = reading_order([(i, boxes[i]) for i in indices])
        members = [b for _, b in ordered]
        merged_bbox = union_bbox(members)
        texts = [b.text for b in members if b.text]
        levels = {b.level for b in members}
        starts = [b.char_start for b in members]
        ends = [b.char_end for b in members]
        log_entry["combined"] = [b.model_dump(mode="json") for b in members]
        merged = _validated_box(
            None,
            # Reading order, newline-joined: regions read as passages, and a
            # newline keeps two lines' worth of text from running together.
            text="\n".join(texts),
            bbox=merged_bbox,
            level=(
                str(next(iter(levels)))
                if len(levels) == 1
                else str(OCRGeometryLevel.REGION)
            ),
            char_start=min(starts) if all(s is not None for s in starts) else None,
            char_end=max(ends) if all(e is not None for e in ends) else None,
            provider="user",
            source="combine",
        )
        keep_at = min(indices)
        removed_before_keep = sum(1 for i in indices if i < keep_at)
        boxes = [b for i, b in enumerate(boxes) if i not in set(indices)]
        boxes.insert(keep_at - removed_before_keep, merged)

    metadata = dict(geometry.metadata)
    curation_log = list(metadata.get("curation_log") or [])
    curation_log.append(log_entry)
    metadata["curation_log"] = curation_log
    artifact.ocr_geometry = geometry.model_copy(
        update={"boxes": boxes, "metadata": metadata}
    )
    db.save(artifact)
    return artifact, before


@action(
    "artifact.regions_edit",
    ArtifactRegionsEditActionParams,
    domains=["artifact", "document"],
    undoable=True,
    invert=_invert_artifact_to_restore,
)
def _action_edit_artifact_regions(
    db: Database, params: ArtifactRegionsEditActionParams, ctx: ActionContext
) -> tuple[dict, ChangeSpec]:
    artifact, before = _edit_regions_impl(db, params.artifact_id, params.edit, ctx.actor)
    spec = ChangeSpec(
        domains=["artifact", "document"],
        target_ids=[artifact.id],
        before=before,
        after=artifact.model_dump(mode="json"),
        emit_type="artifact.updated",
        artifact_ids=[artifact.id],
        document_ids=[artifact.document_id],
    )
    # Geometry INCLUDED: the caller just edited boxes and re-renders from this
    # response — making it re-fetch would invite a stale-overlay class of bug.
    return (
        _artifact_response(db, artifact, include_geometry=True).model_dump(mode="json"),
        spec,
    )


class ArtifactRegionsEditResponse(ArtifactResponse):
    """The edited artifact, plus the audit row the edit wrote.

    A SUPERSET of `ArtifactResponse`, so every existing caller decodes it unchanged
    and the new field is there for the one caller that needs it.

    WHY (#4941, `source.editor.system-undo`): the app cannot offer ⌘Z for a region
    edit without knowing which action to invert. `POST /api/actions/audit/{id}/undo`
    inverts any audited action, and the app had no id to hand it — reading the newest
    audit row instead would be a race against any other writer, and on a shared
    library that is a person undoing somebody else's edit. The id is already in hand
    here (`registry.invoke` returns it); it was simply not answered.
    """

    #: The `ActionAudit` row this edit wrote. `None` only if the action layer
    #: returned no id, which would itself be a defect worth seeing.
    audit_id: Optional[str] = None


@router.put("/{artifact_id}/regions", response_model=ArtifactRegionsEditResponse)
async def edit_artifact_regions(
    artifact_id: str,
    edit: ArtifactRegionsEditRequest,
    db: Database = Depends(get_library_database_for_write),
    x_fichero_library_path: str | None = Depends(optional_library_path),
    x_fichero_origin_window: str | None = Header(
        default=None,
        alias="X-Fichero-Origin-Window",
    ),
    actor: str = Depends(request_actor),
) -> ArtifactResponse:
    """Curate an artifact's regions: move, delete, add, or combine boxes.

    Curation-grade: one audited, undoable action per edit — nothing is ever
    lost.

    Before a page's first edit, each edit is also appended to the block's
    `curation_log`. The first edit converts the page to segment records;
    from then on the block is never written, and the history is each
    segment's versions and the audit record (#4924).
    """
    ctx = _resolve_action_ctx(
        actor=actor,
        library_path=x_fichero_library_path,
        origin_window=x_fichero_origin_window,
        db=db,
    )
    # #4924: ONE route, ONE action, and the marker decides what it does.
    #
    # `segment.convert_and_edit` converts the page's results if they are
    # not rows yet and applies this edit either way, as a single audited
    # action with a single undo step. On a page nobody has edited that is a
    # conversion plus the edit; on every edit after it, just the edit. The
    # app gets the same `ArtifactResponse` back in both cases, carrying the
    # boxes it should now draw -- projected from the rows once the page is
    # converted -- so nothing about the app changes.
    # `source.seam.provisional-ids-refused`, BEFORE the lookup: a caller can
    # reach here by forwarding a `PassRead.id` (`legacy:<artifact_id>`)
    # instead of the real artifact id it is prefixed from, and that deserves
    # a typed reason rather than a 404 that looks like the artifact was just
    # deleted. `_edit_regions_impl` used to make this check; the route makes
    # it now, because the route is what decides where the edit goes (#4924).
    try:
        assert_not_provisional(artifact_id, what="artifact_id")
    except ProvisionalSegmentIdError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    artifact = db.get(Artifact, artifact_id)
    if artifact is None:
        raise HTTPException(status_code=404, detail=f"Artifact not found: {artifact_id}")

    # #4991: name the boxes by id beside the positions, so a redo replays on the SAME boxes.
    # Positions are read against the page as it is now: the live rows once converted, and the
    # repeatable conversion ids (box order) when it is not. Out-of-range positions are left for
    # the action's own typed 422.
    from fichero_server.api.routes.document.segment_conversion import (
        is_converted as _is_converted,
        live_rows_in_order as _live_rows,
    )
    from fichero_server.models.segments import converted_segment_id as _converted_segment_id

    target_ids: list[str] | None = None
    if edit.indices:
        if _is_converted(artifact):
            ordered = _live_rows(db, artifact.geometry_superseded_by_pass_id)
            if all(0 <= i < len(ordered) for i in edit.indices):
                target_ids = [ordered[i].id for i in edit.indices]
        else:
            # The UNCONVERTED branch of the `is_converted` test above, where the stored
            # block IS the live geometry -- so this is not the stale read the guardrail
            # hunts. `live_geometry` would return this same block and buy nothing here.
            #
            # Why this reader cannot simply go through `live_geometry` for BOTH branches:
            # it does not want geometry, it wants IDENTITY -- which box each index names,
            # so a redo replays on the same boxes (#4991). `live_geometry` answers with
            # boxes and no ids, so the converted branch reads `live_rows_in_order` above
            # and this one mints the repeatable conversion ids. Counting the boxes is all
            # the block is used for.
            block = artifact.ocr_geometry  # raw-geometry-ok: unconverted branch; counted, not served
            box_count = len(block.boxes) if block else 0
            if all(0 <= i < box_count for i in edit.indices):
                target_ids = [_converted_segment_id(artifact_id, i) for i in edit.indices]
    result = registry.invoke(
        db,
        "segment.convert_and_edit",
        {
            "document_id": artifact.document_id,
            "artifact_id": artifact_id,
            "edit": edit.model_dump(mode="json"),
            "edit_targets": target_ids,
        },
        ctx,
    )
    edited = _artifact_response(db, db.get(Artifact, artifact_id), include_geometry=True)
    # The audit row, so the app can offer ⌘Z for this edit without guessing which
    # action to invert (`source.editor.system-undo`).
    return ArtifactRegionsEditResponse(
        **edited.model_dump(mode="json"), audit_id=result.audit_id
    )
