"""Duplicate, and Paste of copied or cut segments (`source.editor.duplicate`,
`source.editor.copy-cut-paste-segments`, #7111): one copy function behind `segment.duplicate` and `segment.paste`."""

from __future__ import annotations

from typing import Any, Optional

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field

from fichero_server.actions.registry import ActionContext, ChangeSpec, action
from fichero_server.api.routes.document import reading_orders, segments
from fichero_server.models import Document, Segment
from fichero_server.models.reading_orders import ReadingOrder, ReadingOrderEntry

#: How far a copy that would cover its original is moved, across and down, in fractions of the page.
OFFSET = 0.02
#: The fields of a segment a copy takes as they are, beside its kind, shape and parent.
_KEPT_FIELDS = (
    "language", "script", "language_meta", "script_meta", "direction", "direction_meta", "line_progression",
    "is_furniture", "confidence",
)


class SegmentDuplicateParams(BaseModel):
    """`source.editor.duplicate`: the selection, copied beside itself."""

    model_config = ConfigDict(extra="forbid")

    segment_ids: list[str] = Field(description="The segments to duplicate, on one page and in one pass. Each brings its children.")


class SegmentPasteParams(BaseModel):
    """`source.editor.copy-cut-paste-segments`: copied or cut segments, pasted on a page."""

    model_config = ConfigDict(extra="forbid")

    segment_ids: list[str] = Field(description="The copied or cut segments, from one page and one pass. Each brings its children; a cut (deleted) one brings those cut with it.")
    document_id: Optional[str] = Field(default=None, description="The page to paste on. Left out: the page they were copied from.")
    parent_segment_id: Optional[str] = Field(default=None, description="The segment to paste under (a region for lines). Left out: on the page they came from, each one's own parent; on another page, none.")
    point: Optional[list[float]] = Field(default=None, min_length=2, max_length=2, description="Where the centre of the pasted segments goes, [x, y] in fractions of the page. Left out: the place they were copied from.")


def _roots(db: Any, rows: dict[str, Segment]) -> list[Segment]:
    """The named rows with no named ancestor, however far up it sits: a region named with its line, or with its
    line's word, brings each once, as a descendant. The unnamed ancestors are read one level at a time, one query each."""
    known: dict[str, Segment] = dict(rows)
    waiting = {row.parent_segment_id for row in rows.values() if row.parent_segment_id} - set(known)
    while waiting:
        fetched = {row.id: row for row in db.query_in(Segment, "id", sorted(waiting))}
        known.update(fetched)
        waiting = {row.parent_segment_id for row in fetched.values() if row.parent_segment_id} - set(known)

    def under_a_named_one(row: Segment) -> bool:
        parent_id, seen = row.parent_segment_id, set()
        while parent_id and parent_id not in seen:
            if parent_id in rows:
                return True
            seen.add(parent_id)
            parent = known.get(parent_id)
            parent_id = parent.parent_segment_id if parent is not None else None
        return False

    return [row for row in rows.values() if not under_a_named_one(row)]


def _with_descendants(db: Any, roots: list[Segment]) -> list[tuple[Segment, bool]]:
    """Every row to copy, a parent before its children, each with whether it is a root. A live segment's children are
    the live ones; a cut one's are those deleted in the same moment. One query for each level of the tree."""
    found: list[tuple[Segment, bool]] = []
    seen: set[str] = set()
    level = [(row, True) for row in roots]
    while level:
        fresh = []
        for row, is_root in level:
            if row.id not in seen:
                seen.add(row.id)
                fresh.append((row, is_root))
        found += fresh
        by_parent: dict[str, list[Segment]] = {}
        for child in db.query_in(Segment, "parent_segment_id", [row.id for row, _ in fresh]):
            by_parent.setdefault(child.parent_segment_id, []).append(child)
        level = [
            (child, False) for row, _ in fresh for child in by_parent.get(row.id, [])
            if (child.deleted_at is None if row.deleted_at is None else child.deleted_at == row.deleted_at)
        ]
    return found


def _bounds(rows: list[Segment]) -> tuple[float, float, float, float] | None:
    points = [point for row in rows for point in segments._anchor_points(row)]
    if not points:
        return None
    xs, ys = [p[0] for p in points], [p[1] for p in points]
    return min(xs), min(ys), max(xs), max(ys)


def _place_child(
    db: Any, old: Segment, new: Segment, was_in: dict[tuple[str, str], ReadingOrderEntry],
    orders: dict[str, ReadingOrder], parent_entries: dict[str, list[ReadingOrderEntry]],
) -> None:
    """A copied child, in every order that holds its copied parent: at its original's position where that order holds
    the original, else where page order puts it. `was_in` (by order and segment), `orders` and `parent_entries` (by copied
    parent) are read once by the caller, not per child."""
    if new.parent_segment_id not in parent_entries:
        parent_entries[new.parent_segment_id] = db.query(ReadingOrderEntry, segment_id=new.parent_segment_id)
    mine: list[ReadingOrderEntry] = []
    exact = True
    for parent_entry in parent_entries[new.parent_segment_id]:
        was = was_in.get((parent_entry.order_id, old.id))
        if was is not None:
            entry = ReadingOrderEntry(
                order_id=parent_entry.order_id, segment_id=new.id, position=was.position, parent_entry_id=parent_entry.id,
            )
            db.save(entry)
            mine.append(entry)
            continue
        order = orders.get(parent_entry.order_id) or db.get(ReadingOrder, parent_entry.order_id)
        if order is not None:
            reading_orders.place_in_page_order(db, order, new)
            exact = False   # that call writes its own entry, which `mine` does not hold
    if exact:
        # This copy's own children find its entries here instead of asking for them again.
        parent_entries[new.id] = mine


def _copy(
    db: Any, segment_ids: list[str], ctx: ActionContext, *, document_id: str | None, parent_segment_id: str | None,
    point: list[float] | None, beside_original: bool, verb: str,
):
    """The named segments and their children, written again under new ids with their text. Nothing is written until
    every refusal has been checked."""
    if not segment_ids:
        raise HTTPException(status_code=422, detail=f"segment_ids is empty: nothing to {verb}")
    segments._refuse_repeated_ids(segment_ids)
    for segment_id in segment_ids:
        segments._assert_not_provisional_http(segment_id, what="segment_id")
    named = segments._same_pass_and_document(db, segment_ids)
    if beside_original:
        for row in named.values():
            if row.deleted_at is not None:
                raise segments._as_http_error(segments.SegmentDeleted(row.id))
    roots = _roots(db, named)
    source = roots[0]

    target_document, target_pass, parent = source.document_id, source.pass_id, None
    if parent_segment_id is not None:
        parent = db.get(Segment, parent_segment_id)
        if parent is None:
            raise HTTPException(status_code=404, detail=f"Segment not found: {parent_segment_id}")
        if document_id is not None and parent.document_id != document_id:
            raise HTTPException(status_code=422, detail=f"the segment to paste under, {parent_segment_id!r}, is on another page than {document_id!r}")
        target_document, target_pass = parent.document_id, parent.pass_id
    elif document_id is not None and document_id != source.document_id:
        from fichero_server.api.routes.document import segment_readings

        if db.get(Document, document_id) is None:
            raise HTTPException(status_code=404, detail=f"Document not found: {document_id}")
        working = segment_readings.working_pass(db, document_id).pass_id
        if working is None or segment_readings.is_unconverted_pass(working):
            raise HTTPException(status_code=422, detail=f"page {document_id!r} has no segments layer to paste into: draw on it or run a step first")
        target_document, target_pass = document_id, working
    same_page = target_document == source.document_id

    todo = _with_descendants(db, roots)
    dx = dy = 0.0
    box = _bounds([row for row, _is_root in todo])
    if box is not None:
        x0, y0, x1, y1 = box
        if point is not None:
            dx, dy = point[0] - (x0 + x1) / 2, point[1] - (y0 + y1) / 2
        elif beside_original or (same_page and any(row.deleted_at is None for row in roots)):
            dx = dy = OFFSET
        # Held on the page, by one offset for all, as `segment.translate` holds a group.
        dx = min(max(dx, -x0), 1.0 - x1)
        dy = min(max(dy, -y0), 1.0 - y1)

    def moved(points):
        return [[p[0] + dx, p[1] + dy, *p[2:]] for p in points] if points else points

    def anchor_of(row: Segment):
        anchor = row.anchor
        update: dict[str, Any] = {"document_id": target_document, "polygon": moved(anchor.polygon)}
        if anchor.rect:
            update["rect"] = [anchor.rect[0] + dx, anchor.rect[1] + dy, *anchor.rect[2:]]
        if anchor.shapes:
            update["shapes"] = [shape.model_copy(update={"points": moved(shape.points)}) for shape in anchor.shapes]
        if not same_page:
            # The other page's own frame: the fractions are kept, so a page of another size scales by itself.
            update["rendition_id"] = None
            update["page_id"] = None
        return anchor.model_copy(update=update)

    provenance = segments.provenance_kind_from_ctx(ctx)
    copies: dict[str, Segment] = {}
    pairs: list[tuple[Segment, Segment, bool]] = []
    for old, is_root in todo:
        if is_root:
            parent_id = parent.id if parent is not None else (old.parent_segment_id if same_page else None)
        else:
            parent_id = copies[old.parent_segment_id].id
        new = segments._build_segment_row(
            document_id=target_document, pass_id=target_pass,
            spec=segments.SegmentSpec(
                kind=old.kind, anchor=anchor_of(old), baseline=moved(old.baseline), parent_segment_id=parent_id,
                kind_raw=old.kind_raw,
            ),
            actor=ctx.actor, provenance_kind=provenance,
        )
        for field in _KEPT_FIELDS:
            setattr(new, field, getattr(old, field))
        new.metadata = dict(old.metadata or {})
        if is_root and beside_original and new.metadata.get("name"):
            new.metadata["name"] = f"{new.metadata['name']} copy"
        if is_root:
            try:
                segments._validate_segment_placement(
                    db, document_id=target_document, pass_id=target_pass, parent_segment_id=parent_id, anchor=new.anchor,
                )
            except Exception as exc:  # noqa: BLE001 -- `_as_http_error` re-raises what is not a refusal
                raise segments._as_http_error(exc) from exc
        copies[old.id] = new
        pairs.append((old, new, is_root))

    from fichero_server.api.routes.document import segment_readings

    counted = segment_readings.counting_readings_of_every_kind(db, [old for old, _new, _is_root in pairs])
    children = [old.id for old, _new, is_root in pairs if not is_root]
    was_in = {(entry.order_id, entry.segment_id): entry for entry in db.query_in(ReadingOrderEntry, "segment_id", children)}
    orders = {order.id: order for order in db.query_in(ReadingOrder, "id", sorted({key[0] for key in was_in}))}
    parent_entries: dict[str, list[ReadingOrderEntry]] = {}
    readings: dict[str, str] = {}
    for old, new, is_root in pairs:
        cut_from = new.metadata.get("cut_from_representation_id")
        if cut_from in readings:
            new.metadata["cut_from_representation_id"] = readings[cut_from]
        db.save(new)
        for kind, reading in counted.get(old.id, {}).items():
            readings[reading.id] = segments._derived_reading(
                db, document_id=target_document, segment_id=new.id, kind=kind, content=reading.content, ctx=ctx,
                derived_from=reading.id,
            )
        if not is_root:
            _place_child(db, old, new, was_in, orders, parent_entries)
            continue
        if beside_original:
            reading_orders.place_after(db, old.id, [new.id])
        segments._place_in_as_written(db, new, ctx)

    made = [new.id for _old, new, _is_root in pairs]
    spec = ChangeSpec(
        domains=["segment"],
        target_ids=made,
        before=None,
        after={"segment_ids": made},
        emit_type="segment.created",
        segment_ids=made,
        pass_ids=[target_pass],
        document_ids=[target_document],
    )
    result = {
        "segment_ids": made,
        "root_ids": [new.id for _old, new, is_root in pairs if is_root],
        "copies": {old.id: new.id for old, new, _is_root in pairs},
    }
    return result, spec


@action(
    "segment.duplicate",
    SegmentDuplicateParams,
    domains=["segment"],
    undoable=True,
    invert=segments._invert_segment_create,
)
def _action_duplicate(db: Any, params: SegmentDuplicateParams, ctx: ActionContext):
    """Each named segment written again with its children and their counting readings, under new ids, in the same pass
    and under the same parent, moved `OFFSET` across and down (less where the page ends). A copy comes right after its
    original in every reading order that holds it; a named segment's copy is named "<name> copy". A segment named with
    one of its ancestors is copied once, as that ancestor's child. Refused: no ids, an unknown or deleted segment,
    segments of two passes or pages. One undo deletes every copy."""
    return _copy(
        db, params.segment_ids, ctx, document_id=None, parent_segment_id=None, point=None, beside_original=True,
        verb="duplicate",
    )


@action(
    "segment.paste",
    SegmentPasteParams,
    domains=["segment"],
    undoable=True,
    invert=segments._invert_segment_create,
)
def _action_paste(db: Any, params: SegmentPasteParams, ctx: ActionContext):
    """The named segments written again with their children and their counting readings, under new ids. On the page
    they came from they keep their pass and parent, moved `OFFSET` while an original is still there (a cut one pastes
    where it was); on another page they join that page's working pass at the same page fractions; under
    `parent_segment_id` they join that segment's page and pass; with `point` their joint box is centred there. Always
    held on the page. Refused: no ids, an unknown segment, page or parent, segments of two passes or pages, a parent on
    another page than the one named, a page with no pass of segments. One undo deletes every pasted segment."""
    if params.point is not None and not all(0.0 <= value <= 1.0 for value in params.point):
        raise HTTPException(status_code=422, detail=f"point {params.point!r} is off the page: x and y are fractions from 0 to 1")
    return _copy(
        db, params.segment_ids, ctx, document_id=params.document_id, parent_segment_id=params.parent_segment_id,
        point=params.point, beside_original=False, verb="paste",
    )
