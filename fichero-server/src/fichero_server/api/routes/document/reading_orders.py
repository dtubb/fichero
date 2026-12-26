"""Source-model slice 10 (#4930) — named reading orders: the writes, and the
reads that answer "what comes next" only when an order is named.

Spec: `build-notes-readings-cascade-orders.md`, "Slice 10 — named reading
orders". Behaviours: `source.order.named-multiple`, `source.order.next-previous`,
`source.segment.flow`.

WHY THE ORDER IS A RECORD AND NOT A SORT. A page's lines have a place on the
paper; they do not have one reading order. So an order is named, authored and
plural -- and `neighbours` refuses to answer without being told WHICH order,
because answering from a default would be the engine choosing a scholarly
reading and not saying so.

`as-written` is PAGE order (ruled 2026-09-26) and its sequence comes from
`segment_readings.segment_order_key`, IMPORTED. This module owns no sort of its
own: a second rule beside that one is the drift its docstring warns about; the
segments route's own creation-order key had a defect found by enumerating them
(`a79b901d8`) and is gone, the route serving box order too (#8185).
"""

from __future__ import annotations

import uuid
from typing import Literal, Optional

import hashlib

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field

from fichero_server.actions.registry import ActionContext, ChangeSpec, action, registry
from fichero_server.api.errors import ErrorDetail as _RefusalBody
from fichero_server.api.auth import action_context
from fichero_server.api.library_header import optional_library_path
from fichero_server.api.main import get_library_database, get_library_database_for_write
from fichero_server.api.routes.document.segment_readings import segment_order_key
from fichero_server.api.routes.document.segments import provenance_kind_from_ctx
from fichero_server.db import Database
from fichero_server.models import Segment
from fichero_server.models.knowledge import ProvenanceKind
from fichero_server.models.reading_orders import (
    AS_WRITTEN,
    POSITION_GAP_FLOOR,
    AlreadyInOrder,
    OrderNotNamed,
    OrderNeedsRenumbering,
    OrderPassMismatch,
    ReadingOrder,
    ReadingOrderEntry,
    ReadingOrderKind,
    midpoint,
    renumbered,
)
from fichero_server.models.segments import assert_not_provisional
from fichero_server.core.timeutil import utc_now

router = APIRouter(prefix="/reading-orders")


def _as_http_error(exc: Exception) -> HTTPException:
    """One place mapping a refusal to a status code, as the segment routes do."""
    if isinstance(exc, (AlreadyInOrder, OrderPassMismatch)):
        return HTTPException(status_code=409, detail=str(exc))
    if isinstance(exc, (OrderNeedsRenumbering, OrderNotNamed)):
        return HTTPException(status_code=422, detail=str(exc))
    raise exc


def _live_order(db: Database, order_id: str) -> ReadingOrder:
    row = db.get(ReadingOrder, order_id)
    if row is None:
        raise HTTPException(status_code=404, detail=f"Reading order not found: {order_id}")
    if row.deleted_at is not None:
        raise HTTPException(status_code=409, detail=f"Reading order is deleted: {order_id}")
    return row


def _segment_order(db: Database, order_id: str) -> ReadingOrder:
    """A live order of segments: an item order holds pages and documents, so a segment or line action refuses it."""
    row = _live_order(db, order_id)
    if row.owner_kind is not None:
        raise HTTPException(
            status_code=422,
            detail=f"{order_id} is an order of items, not of segments; use the item order actions",
        )
    return row


def seeded_entries(order_id: str, rows: list[Segment]) -> list[ReadingOrderEntry]:
    """Entries for `rows` (already in page order): a row whose parent segment is in `rows` sits UNDER the
    parent's entry, positions counted among its siblings. A flat seed listed a line twice in the app, under
    its region and again at the top (#6425). A parent met after its child leaves the child at the top."""
    made: dict[str, ReadingOrderEntry] = {}
    counts: dict[str | None, int] = {}
    for row in rows:
        parent = made.get(row.parent_segment_id) if row.parent_segment_id else None
        key = parent.id if parent else None
        counts[key] = counts.get(key, 0) + 1
        made[row.id] = ReadingOrderEntry(
            order_id=order_id, segment_id=row.id, parent_entry_id=key, position=float(counts[key])
        )
    return list(made.values())


def entries_in_sequence(
    db: Database, order_id: str, *, parent_entry_id: str | None = None
) -> list[ReadingOrderEntry]:
    """One level of one order, in its own order.

    `position` alone decides, and `id` is the last-resort tie-break that makes
    the sort total -- never a meaningful position (#4921). Two entries sharing a
    position is what `OrderNeedsRenumbering` exists to prevent, so a tie here
    means a library that predates that refusal, not a normal state.
    """
    rows = [
        row
        for row in db.query(ReadingOrderEntry, order_id=order_id)
        if row.parent_entry_id == parent_entry_id
    ]
    rows.sort(key=lambda row: (row.position, row.id))
    return rows


def segment_ids_in_reading_sequence(db: Database, order_id: str) -> list[str]:
    """Every segment the order lists, the whole tree: an entry, then its children, in each level's own order
    (a seeded order nests a line under its region's entry, #6425, so the top level alone misses the lines)."""
    by_parent: dict[str | None, list[ReadingOrderEntry]] = {}
    for row in db.query(ReadingOrderEntry, order_id=order_id):
        by_parent.setdefault(row.parent_entry_id, []).append(row)
    for level in by_parent.values():
        level.sort(key=lambda row: (row.position, row.id))
    ids: list[str] = []
    seen: set[str] = set()

    def walk(parent: str | None) -> None:
        for row in by_parent.get(parent, []):
            if row.id in seen:
                continue
            seen.add(row.id)
            ids.append(row.segment_id)
            walk(row.id)

    walk(None)
    return ids


# ---------------------------------------------------------------------------
# `as-written`, kept current as segments arrive
# ---------------------------------------------------------------------------


def as_written_order(db: Database, pass_id: str) -> ReadingOrder | None:
    """The pass's own `as-written` order, or None if it has none yet."""
    for row in db.query(ReadingOrder, pass_id=pass_id):
        if row.deleted_at is None and row.name == AS_WRITTEN:
            return row
    return None


def ensure_as_written_order(
    db: Database,
    *,
    document_id: str,
    pass_id: str,
    provenance_kind: ProvenanceKind,
    created_by: str | None = None,
) -> ReadingOrder:
    """The pass's `as-written` order, made if it is missing.

    Idempotent, because it is called from a pass's creation AND from a
    conversion, and a pass that somehow reached both must not end up with two
    orders of the same name -- two `as-written` orders would make "the page's own
    order" ambiguous, which is the one order that must never be.
    """
    existing = as_written_order(db, pass_id)
    if existing is not None:
        return existing
    order = ReadingOrder(
        document_id=document_id,
        pass_id=pass_id,
        name=AS_WRITTEN,
        kind=ReadingOrderKind.as_written.value,
        # The MACHINE's order until a person edits it: it is derived from where
        # the boxes are, which is an observation and not a reading. Taken as an
        # ARGUMENT rather than from a `ctx`, because two of the three callers have
        # no action context: conversion builds its pass from an artifact, and the
        # empty-pass bootstrap runs inside an edit that is already underway.
        provenance_kind=provenance_kind,
        created_by=created_by,
    )
    db.save(order)
    return order


#: The fields of an order entry that a delete records and its undo writes back -- exactly the row,
#: so the segment comes back to its place, a person's reordering included.
ENTRY_FIELDS = ("id", "order_id", "segment_id", "position", "parent_entry_id", "version")


def remove_segment_entries(db: Database, segment_ids: list[str]) -> list[dict]:
    """Take the deleted segments out of EVERY order, and answer the rows as they were.

    A deleted segment's entry left in the table is a ghost to every reader of the order -- export's
    ReadingOrder, flows, neighbours, the next/previous walk, the Reader's line map -- so the delete
    removes it, and `segment.undelete` (its inverse, and the redo of a create's undo) writes the rows
    back unchanged (2026-09-28). An entry nested under a removed one keeps its parent id: it is out
    of the walk while its parent is deleted and back in its place when the parent is restored.
    """
    removed: list[dict] = []
    for segment_id in dict.fromkeys(segment_ids):
        for entry in db.query(ReadingOrderEntry, segment_id=segment_id):
            removed.append({field: getattr(entry, field) for field in ENTRY_FIELDS})
            db.delete(entry)
    return removed


def restore_segment_entries(db: Database, entries: list[dict]) -> None:
    """Write back what `remove_segment_entries` took, where it was. An order since deleted gets nothing
    back (there is nothing to show it in); an entry the order already holds for that segment is not
    doubled; an entry whose parent entry is gone (and is not coming back with it) is placed by page
    order instead of being left nested under nothing."""
    coming_back = {entry["id"] for entry in entries}
    for fields in entries:
        order = db.get(ReadingOrder, fields["order_id"])
        if order is None or order.deleted_at is not None:
            continue
        if db.get(ReadingOrderEntry, fields["id"]) is not None or any(
            row.segment_id == fields["segment_id"] for row in db.query(ReadingOrderEntry, order_id=order.id)
        ):
            continue
        parent = fields.get("parent_entry_id")
        if parent and parent not in coming_back and db.get(ReadingOrderEntry, parent) is None:
            segment = db.get(Segment, fields["segment_id"])
            if segment is not None:
                place_in_page_order(db, order, segment)
            continue
        db.save(ReadingOrderEntry(**{field: fields.get(field) for field in ENTRY_FIELDS}))


def place_after(db: Database, kept_id: str, new_ids: list[str]) -> None:
    """A split's new parts, in every order that holds the line they were cut from: right after it, in the
    order given, at its level. Read on from one part of a line and you read the next -- the reading
    order of a cut line is the line's, not a page-order guess (2026-09-28: the parts had no entry at all,
    so a split line's second half was missing from every order, its export and the Reader's walk)."""
    for kept in db.query(ReadingOrderEntry, segment_id=kept_id):
        level = entries_in_sequence(db, kept.order_id, parent_entry_id=kept.parent_entry_id)
        following = next((row.position for row in level if row.position > kept.position), None)
        previous = kept.position
        for new_id in new_ids:
            if db.query(ReadingOrderEntry, order_id=kept.order_id, segment_id=new_id):
                continue
            position = midpoint(kept.order_id, previous, following)
            db.save(ReadingOrderEntry(
                order_id=kept.order_id, segment_id=new_id, position=position, parent_entry_id=kept.parent_entry_id,
            ))
            previous = position


def place_in_page_order(db: Database, order: ReadingOrder, segment: Segment) -> ReadingOrderEntry | None:
    """Put one segment into `order` where PAGE order says it belongs.

    ONE row written, by finding the last entry whose segment sorts before this
    one and taking the midpoint after it -- not by appending, which would put a
    line drawn late at the end of an order that claims to be the order the source
    was written in.

    The sort is `segment_order_key`, IMPORTED. Returns None when the segment is
    already in the order, so a caller can be called twice without checking.
    """
    if any(row.segment_id == segment.id for row in db.query(ReadingOrderEntry, order_id=order.id)):
        return None
    parent_entry_id, position = _page_order_slot(db, order, segment)
    entry = ReadingOrderEntry(
        order_id=order.id, segment_id=segment.id, position=position, parent_entry_id=parent_entry_id,
    )
    db.save(entry)
    return entry


def reposition_in_page_order(db: Database, order: ReadingOrder, entry: ReadingOrderEntry, segment: Segment) -> None:
    """Move `segment`'s existing `entry` to where page order puts it under the segment's CURRENT parent
    (`segment-editor.reassign-by-drag`). The entry keeps its id, so entries nested under it stay nested."""
    entry.parent_entry_id, entry.position = _page_order_slot(db, order, segment, skip_entry_id=entry.id)
    db.save(entry)


def _page_order_slot(
    db: Database, order: ReadingOrder, segment: Segment, *, skip_entry_id: str | None = None,
) -> tuple[str | None, float]:
    """The (parent entry, position) page order gives `segment` in `order`, ignoring `skip_entry_id`."""
    # A segment with a parent (a line drawn inside a region) is placed among that parent's children, where
    # page order puts it -- never at the top level beside the regions, which is where it landed before
    # (2026-09-28). A parent the order does not hold leaves it at the top level, as before.
    parent_entry = next(
        (row for row in db.query(ReadingOrderEntry, order_id=order.id)
         if segment.parent_segment_id and row.segment_id == segment.parent_segment_id),
        None,
    )
    parent_entry_id = parent_entry.id if parent_entry is not None else None
    entries = [
        row for row in entries_in_sequence(db, order.id, parent_entry_id=parent_entry_id) if row.id != skip_entry_id
    ]

    key = segment_order_key(segment)
    previous_position: float | None = None
    following_position: float | None = None
    for row in entries:
        sibling = db.get(Segment, row.segment_id)
        if sibling is None:
            continue
        if segment_order_key(sibling) <= key:
            previous_position = row.position
        else:
            following_position = row.position
            break
    return parent_entry_id, midpoint(order.id, previous_position, following_position)


def order_for_text(db: Database, order_id: str) -> ReadingOrder:
    """One live order, for the derived text to follow.

    Its own function so the text path and the entry reads refuse a deleted or
    missing order the same way: a text assembled from an order nobody can read
    back would be a page whose sequence has no record.
    """
    return _segment_order(db, order_id)


# ---------------------------------------------------------------------------
# reading_order.create
# ---------------------------------------------------------------------------


class ReadingOrderCreateParams(BaseModel):
    model_config = ConfigDict(extra="forbid")

    document_id: str
    pass_id: str
    name: str = AS_WRITTEN
    kind: str = ReadingOrderKind.as_written.value
    certainty: Optional[float] = None
    #: Fill the new order with the pass's segments in PAGE order. What
    #: `as-written` means, and the reason a page always has one order to read it
    #: by rather than an empty one the app must explain.
    seed_from_pass: bool = False


def _invert_order_create(before, after, ctx: ActionContext):
    if not after:
        return None
    order_id = after.get("order_id")
    return ("reading_order.discard", {"order_id": order_id}) if order_id else None


@action(
    "reading_order.create",
    ReadingOrderCreateParams,
    domains=["reading_order"],
    undoable=True,
    invert=_invert_order_create,
)
def _action_order_create(
    db: Database, params: ReadingOrderCreateParams, ctx: ActionContext
):
    """Make one named order over one pass (`source.order.named-multiple`)."""
    assert_not_provisional(params.pass_id, what="pass_id")
    order = ReadingOrder(
        document_id=params.document_id,
        pass_id=params.pass_id,
        name=params.name,
        kind=params.kind,
        provenance_kind=provenance_kind_from_ctx(ctx),
        created_by=ctx.actor or None,
        certainty=params.certainty,
    )
    db.save(order)

    seeded = 0
    if params.seed_from_pass:
        rows = [
            row
            for row in db.query(Segment, pass_id=params.pass_id)
            if row.deleted_at is None
        ]
        # PAGE order, imported. See the module docstring for why this module
        # holds no sort of its own.
        rows.sort(key=segment_order_key)
        db.save_many(seeded_entries(order.id, rows))
        seeded = len(rows)

    spec = ChangeSpec(
        domains=["reading_order"],
        target_ids=[order.id],
        before=None,
        after={"order_id": order.id, "entries": seeded},
        emit_type="reading_order.created",
        pass_ids=[order.pass_id],
        document_ids=[order.document_id],
    )
    return {"order_id": order.id, "entries": seeded}, spec


# ---------------------------------------------------------------------------
# reading_order.place / .remove
# ---------------------------------------------------------------------------


class ReadingOrderPlaceParams(BaseModel):
    model_config = ConfigDict(extra="forbid")

    order_id: str
    segment_id: str
    #: The entry this one goes AFTER, or `None` for the start of its level.
    after_entry_id: Optional[str] = None
    #: Append instead. One flag rather than a second action: appending is what a
    #: caller wants nine times in ten, and making it read the last entry's id
    #: first would be a round trip for nothing.
    at_end: bool = False
    parent_entry_id: Optional[str] = None
    expected_version: Optional[int] = None


def _invert_order_place(before, after, ctx: ActionContext):
    """Put the entry back where it was, or take it out if it was not there.

    Reads `before` for the old place -- a POSITION and two ids, which are
    numbers and ids, the only things the build notes allow in an audit row.
    """
    if not after:
        return None
    entry_id = after.get("entry_id")
    if not entry_id:
        return None
    if not before or before.get("position") is None:
        return ("reading_order.remove", {"entry_id": entry_id})
    return (
        "reading_order.restore_place",
        {
            "entry_id": entry_id,
            "position": before["position"],
            "parent_entry_id": before.get("parent_entry_id"),
        },
    )


@action(
    "reading_order.place",
    ReadingOrderPlaceParams,
    domains=["reading_order"],
    undoable=True,
    invert=_invert_order_place,
)
def _action_order_place(db: Database, params: ReadingOrderPlaceParams, ctx: ActionContext):
    """Put one segment at one place in one order, writing ONE row.

    The position is the midpoint between its new neighbours, so inserting in the
    middle of a thousand-entry flow touches one row rather than renumbering
    everything after it.
    """
    assert_not_provisional(params.segment_id, what="segment_id")
    order = _segment_order(db, params.order_id)

    segment = db.get(Segment, params.segment_id)
    if segment is None or segment.deleted_at is not None:
        raise HTTPException(status_code=404, detail=f"Segment not found: {params.segment_id}")
    if segment.pass_id != order.pass_id and order.kind != ReadingOrderKind.flow.value:
        raise _as_http_error(
            OrderPassMismatch(order.id, params.segment_id, order.pass_id)
        )

    siblings = entries_in_sequence(db, order.id, parent_entry_id=params.parent_entry_id)
    existing = next(
        (row for row in db.query(ReadingOrderEntry, order_id=order.id)
         if row.segment_id == params.segment_id),
        None,
    )

    before_state = None
    if existing is not None:
        if params.expected_version is not None and existing.version != params.expected_version:
            raise HTTPException(
                status_code=409,
                detail={
                    "message": f"entry {existing.id} changed since it was read",
                    "entry_id": existing.id,
                    "expected_version": params.expected_version,
                    "current_version": existing.version,
                },
            )
        before_state = {
            "entry_id": existing.id,
            "position": existing.position,
            "parent_entry_id": existing.parent_entry_id,
        }
        siblings = [row for row in siblings if row.id != existing.id]

    anchor_index = len(siblings) - 1 if params.at_end else -1
    if params.after_entry_id is not None:
        anchor_index = next(
            (i for i, row in enumerate(siblings) if row.id == params.after_entry_id), -1
        )
        if anchor_index == -1:
            raise HTTPException(
                status_code=404,
                detail=(
                    f"after_entry_id {params.after_entry_id} is not an entry of order "
                    f"{order.id} at this level"
                ),
            )
    previous = siblings[anchor_index].position if anchor_index >= 0 else None
    following = (
        siblings[anchor_index + 1].position if anchor_index + 1 < len(siblings) else None
    )

    try:
        position = midpoint(order.id, previous, following)
    except OrderNeedsRenumbering as refusal:
        raise _as_http_error(refusal) from refusal

    if existing is not None:
        existing.position = position
        existing.parent_entry_id = params.parent_entry_id
        existing.version += 1
        db.save(existing)
        entry = existing
    else:
        entry = ReadingOrderEntry(
            order_id=order.id,
            segment_id=params.segment_id,
            position=position,
            parent_entry_id=params.parent_entry_id,
        )
        db.save(entry)

    spec = ChangeSpec(
        domains=["reading_order"],
        target_ids=[entry.id],
        before=before_state,
        after={"entry_id": entry.id, "position": entry.position, "order_id": order.id},
        emit_type="reading_order.changed",
        segment_ids=[params.segment_id],
        pass_ids=[order.pass_id],
        document_ids=[order.document_id],
    )
    return {"entry_id": entry.id, "position": entry.position, "version": entry.version}, spec


class ReadingOrderRemoveParams(BaseModel):
    model_config = ConfigDict(extra="forbid")

    entry_id: str


def _invert_order_remove(before, after, ctx: ActionContext):
    if not before or not before.get("entry_id"):
        return None
    return (
        "reading_order.restore_place",
        {
            "entry_id": before["entry_id"],
            "position": before.get("position"),
            "parent_entry_id": before.get("parent_entry_id"),
            "order_id": before.get("order_id"),
            "segment_id": before.get("segment_id"),
        },
    )


@action(
    "reading_order.remove",
    ReadingOrderRemoveParams,
    domains=["reading_order"],
    undoable=True,
    invert=_invert_order_remove,
)
def _action_order_remove(db: Database, params: ReadingOrderRemoveParams, ctx: ActionContext):
    """Take one segment out of one order. The SEGMENT is untouched."""
    entry = db.get(ReadingOrderEntry, params.entry_id)
    if entry is None:
        raise HTTPException(status_code=404, detail=f"Entry not found: {params.entry_id}")
    order = _segment_order(db, entry.order_id)

    before_state = {
        "entry_id": entry.id,
        "order_id": entry.order_id,
        "segment_id": entry.segment_id,
        "position": entry.position,
        "parent_entry_id": entry.parent_entry_id,
    }
    db.delete(entry)

    spec = ChangeSpec(
        domains=["reading_order"],
        target_ids=[entry.id],
        before=before_state,
        after={"entry_id": entry.id, "removed": True},
        emit_type="reading_order.changed",
        segment_ids=[entry.segment_id],
        pass_ids=[order.pass_id],
        document_ids=[order.document_id],
    )
    return {"entry_id": entry.id, "removed": True}, spec


class ReadingOrderRestorePlaceParams(BaseModel):
    """The inverse of `place` and of `remove`: put an entry back at a position.

    Its own action rather than a flag on `place`, because it takes a POSITION
    rather than a neighbour -- undo restores the exact place, and re-deriving a
    midpoint from neighbours that have since moved would put the entry
    somewhere else and call it undo.
    """

    model_config = ConfigDict(extra="forbid")

    entry_id: str
    position: float
    parent_entry_id: Optional[str] = None
    #: Only needed when the entry was REMOVED and has to be made again.
    order_id: Optional[str] = None
    segment_id: Optional[str] = None
    #: An item order's entry names a page or document instead of a segment.
    item_id: Optional[str] = None


def _restored_position(
    db: Database,
    entry: ReadingOrderEntry,
    requested: float,
    parent_entry_id: str | None,
) -> float:
    """The position to restore to, which is USUALLY the requested one.

    **Found by a test 2026-09-26, and it is the gap in "undo across a renumber is
    correct because renumbering preserves the order".** That is true when the
    restored position falls strictly between two others — 2.5 still lands between
    whatever is now 2.0 and 3.0. It is NOT true when the position is one a
    renumber has since handed to somebody else: restoring at 1.0 after a renumber
    put another entry at 1.0 makes two entries share a position, and the sequence
    falls through to the tie-break — a uuid deciding which line reads first, which
    is exactly what #4921 forbids and what the renumber existed to prevent.

    So a collision is resolved by landing immediately BEFORE the entry now holding
    that position, which preserves what the stored position MEANT (this entry came
    before that one) rather than the number it was written as.
    """
    taken = next(
        (
            row
            for row in db.query(ReadingOrderEntry, order_id=entry.order_id)
            if row.id != entry.id
            and row.parent_entry_id == parent_entry_id
            and abs(row.position - requested) < POSITION_GAP_FLOOR
        ),
        None,
    )
    if taken is None:
        return requested

    siblings = [
        row
        for row in entries_in_sequence(db, entry.order_id, parent_entry_id=parent_entry_id)
        if row.id != entry.id
    ]
    index = next(i for i, row in enumerate(siblings) if row.id == taken.id)
    previous = siblings[index - 1].position if index > 0 else None
    return midpoint(entry.order_id, previous, taken.position)


@action(
    "reading_order.restore_place",
    ReadingOrderRestorePlaceParams,
    domains=["reading_order"],
    undoable=False,
)
def _action_order_restore_place(
    db: Database, params: ReadingOrderRestorePlaceParams, ctx: ActionContext
):
    entry = db.get(ReadingOrderEntry, params.entry_id)
    if entry is None:
        if not params.order_id or not (params.segment_id or params.item_id):
            raise HTTPException(
                status_code=404,
                detail=(
                    f"Entry not found: {params.entry_id}; restoring a removed entry "
                    "needs order_id and segment_id (or item_id)"
                ),
            )
        order = _live_order(db, params.order_id)
        if bool(params.segment_id) == bool(params.item_id) or bool(params.item_id) != (order.owner_kind is not None):
            raise HTTPException(
                status_code=422,
                detail="an entry of an order of segments names a segment, and one of an item order names an item",
            )
        entry = ReadingOrderEntry(
            id=params.entry_id,
            order_id=params.order_id,
            segment_id=params.segment_id,
            item_id=params.item_id,
            position=params.position,
            parent_entry_id=params.parent_entry_id,
        )
    else:
        entry.position = _restored_position(
            db, entry, params.position, params.parent_entry_id
        )
        entry.parent_entry_id = params.parent_entry_id
        entry.version += 1
    db.save(entry)
    order = db.get(ReadingOrder, entry.order_id)

    spec = ChangeSpec(
        domains=["reading_order"],
        target_ids=[entry.id],
        before=None,
        after={"entry_id": entry.id, "position": entry.position},
        emit_type="reading_order.changed",
        segment_ids=[entry.segment_id] if entry.segment_id else [],
        pass_ids=[order.pass_id] if order and order.pass_id else [],
        document_ids=[order.document_id] if order else [],
    )
    return {"entry_id": entry.id, "position": entry.position}, spec


# ---------------------------------------------------------------------------
# reading_order.renumber / .delete / .restore
# ---------------------------------------------------------------------------


class ReadingOrderRenumberParams(BaseModel):
    model_config = ConfigDict(extra="forbid")

    order_id: str


@action(
    "reading_order.renumber",
    ReadingOrderRenumberParams,
    domains=["reading_order"],
    # NOT undoable, and the reason is that there is nothing to undo: renumbering
    # rewrites the NUMBERS and preserves the SEQUENCE exactly, so no reader of
    # the order can tell it happened. An "undo" would restore spacing nobody can
    # see, at the cost of an inverse that has to carry every position. The audit
    # row records that it ran, which is what matters.
    undoable=False,
)
def _action_order_renumber(
    db: Database, params: ReadingOrderRenumberParams, ctx: ActionContext
):
    """Rewrite one order's positions as 1.0, 2.0, 3.0 — the only action that
    touches many rows of one order, and never more than one order.

    The app never calls this on its own: it is what `OrderNeedsRenumbering` tells
    a caller to run when midpoints have run out of room.

    **IT MUST STAY ORDER-PRESERVING, and that property is load-bearing somewhere
    else entirely.** `reading_order.restore_place` undoes a move by restoring an
    EXACT position. If a renumber happens between a move and its undo, that
    position is now expressed in different numbers — and the undo is still correct
    only because renumbering preserves the sequence: an entry restored at 2.5
    still falls between whatever is now 2.0 and 3.0, which are the same two
    neighbours it fell between before. Anything cleverer than order-preserving
    rescaling here (dropping entries, reordering ties, compacting levels
    together) silently breaks undo in a different action. The test
    `TestRenumberingIsOrderPreserving` is what would catch that.
    """
    order = _live_order(db, params.order_id)
    rows = list(db.query(ReadingOrderEntry, order_id=order.id))
    by_level: dict[str | None, list[ReadingOrderEntry]] = {}
    for row in rows:
        by_level.setdefault(row.parent_entry_id, []).append(row)

    touched = 0
    for level_rows in by_level.values():
        level_rows.sort(key=lambda row: (row.position, row.id))
        for row, position in zip(level_rows, renumbered(len(level_rows))):
            if row.position != position:
                row.position = position
                row.version += 1
                db.save(row)
                touched += 1

    spec = ChangeSpec(
        domains=["reading_order"],
        target_ids=[order.id],
        before=None,
        after={"order_id": order.id, "renumbered": touched},
        emit_type="reading_order.changed",
        pass_ids=[order.pass_id] if order.pass_id else [],
        document_ids=[order.document_id],
    )
    return {"order_id": order.id, "renumbered": touched}, spec


class ReadingOrderSequenceParams(BaseModel):
    model_config = ConfigDict(extra="forbid")

    order_id: str
    #: The segments in the order they were clicked; all at one level of the order (one region's lines, or the page's
    #: regions).
    segment_ids: list[str] = Field(min_length=1)
    #: ⇧-click: the clicked segments read right after this one (at the same level); none, they read first.
    after_segment_id: Optional[str] = None


class ReadingOrderRestorePositionsParams(BaseModel):
    model_config = ConfigDict(extra="forbid")

    order_id: str
    #: {entry_id: position} as they were.
    positions: dict[str, float]


def _invert_restore_positions(before, after, ctx: ActionContext):
    """Both actions record, in `after`, the positions they overwrote; writing them back is the inverse."""
    if not after or not after.get("positions_before"):
        return None
    return ("reading_order.restore_positions", {"order_id": after["order_id"], "positions": after["positions_before"]})


@action(
    "reading_order.sequence",
    ReadingOrderSequenceParams,
    domains=["reading_order"],
    undoable=True,
    invert=_invert_restore_positions,
)
def _action_order_sequence(db: Database, params: ReadingOrderSequenceParams, ctx: ActionContext):
    """Order by clicking (`segment-editor.order-by-clicking`): the clicked segments read in click order, first at their
    level or right after `after_segment_id`; the rest keep their relative order around them. The level is numbered
    1, 2, 3 ... again. ONE action for the whole sequence, one undo (never one per click)."""
    order = _segment_order(db, params.order_id)
    by_segment = {row.segment_id: row for row in db.query(ReadingOrderEntry, order_id=order.id)}
    wanted = list(dict.fromkeys(params.segment_ids + ([params.after_segment_id] if params.after_segment_id else [])))
    missing = [segment_id for segment_id in wanted if segment_id not in by_segment]
    if missing:
        raise HTTPException(status_code=404, detail=f"segments the order does not hold: {missing}")
    levels = {by_segment[segment_id].parent_entry_id for segment_id in wanted}
    if len(levels) > 1:
        raise HTTPException(
            status_code=422, detail="the segments are at different levels of the order (a region and a line); order one level at a time",
        )
    level = entries_in_sequence(db, order.id, parent_entry_id=levels.pop())
    clicked = [by_segment[segment_id] for segment_id in dict.fromkeys(params.segment_ids)]
    clicked_ids = {row.id for row in clicked}
    others = [row for row in level if row.id not in clicked_ids]
    cut = 0
    if params.after_segment_id and params.after_segment_id not in params.segment_ids:
        cut = next(i for i, row in enumerate(others) if row.segment_id == params.after_segment_id) + 1
    sequence = others[:cut] + clicked + others[cut:]

    before: dict[str, float] = {}
    for row, position in zip(sequence, renumbered(len(sequence))):
        if row.position != position:
            before[row.id] = row.position
            row.position = position
            row.version += 1
            db.save(row)
    spec = ChangeSpec(
        domains=["reading_order"],
        target_ids=[order.id],
        before={"order_id": order.id, "positions": before},
        after={"order_id": order.id, "moved": len(before), "positions_before": before},
        emit_type="reading_order.changed",
        segment_ids=[row.segment_id for row in clicked],
        pass_ids=[order.pass_id],
        document_ids=[order.document_id],
    )
    return {"order_id": order.id, "moved": len(before)}, spec


@action(
    "reading_order.restore_positions",
    ReadingOrderRestorePositionsParams,
    domains=["reading_order"],
    undoable=True,
    invert=_invert_restore_positions,
    # Its own inverse is the redo: the positions it overwrote, exactly (`reading_order.sequence`'s).
    redo_via_own_invert=True,
)
def _action_order_restore_positions(db: Database, params: ReadingOrderRestorePositionsParams, ctx: ActionContext):
    """The inverse of `reading_order.sequence`: entries put back at the positions recorded. An entry since removed is
    skipped (its own undo brings it back where it was)."""
    order = _segment_order(db, params.order_id)
    before: dict[str, float] = {}
    for entry_id, position in params.positions.items():
        row = db.get(ReadingOrderEntry, entry_id)
        if row is None or row.order_id != order.id:
            continue
        before[row.id] = row.position
        row.position = position
        row.version += 1
        db.save(row)
    spec = ChangeSpec(
        domains=["reading_order"],
        target_ids=[order.id],
        before={"order_id": order.id, "positions": before},
        after={"order_id": order.id, "restored": len(before), "positions_before": before},
        emit_type="reading_order.changed",
        pass_ids=[order.pass_id],
        document_ids=[order.document_id],
    )
    return {"order_id": order.id, "restored": len(before)}, spec


class ReadingOrderMoveParams(BaseModel):
    model_config = ConfigDict(extra="forbid")

    order_id: str
    #: The dragged segments in the relative order they keep.
    segment_ids: list[str] = Field(min_length=1)
    #: The segment whose children they become; none, the top level of the order.
    parent_segment_id: Optional[str] = None
    #: They read right after this segment at the target level; none, first.
    after_segment_id: Optional[str] = None


class RestorePlace(BaseModel):
    model_config = ConfigDict(extra="forbid")

    position: float
    parent_entry_id: Optional[str] = None


class ReadingOrderRestorePlacesParams(BaseModel):
    model_config = ConfigDict(extra="forbid")

    order_id: str
    #: {entry_id: place} as they were.
    places: dict[str, RestorePlace]


def _invert_restore_places(before, after, ctx: ActionContext):
    if not after or not after.get("places_before"):
        return None
    return ("reading_order.restore_places", {"order_id": after["order_id"], "places": after["places_before"]})


@action(
    "reading_order.move",
    ReadingOrderMoveParams,
    domains=["reading_order"],
    undoable=True,
    invert=_invert_restore_places,
)
def _action_order_move(db: Database, params: ReadingOrderMoveParams, ctx: ActionContext):
    """A drag in the segment list (`segment-editor.list-drag-reorder`): the dragged segments' entries move to a place
    under a parent, keeping their relative order; the target level is numbered 1, 2, 3 ... again. All or nothing,
    ONE action, one undo."""
    order = _segment_order(db, params.order_id)
    by_segment = {row.segment_id: row for row in db.query(ReadingOrderEntry, order_id=order.id)}
    moved_ids = list(dict.fromkeys(params.segment_ids))
    named = moved_ids + [s for s in (params.parent_segment_id, params.after_segment_id) if s]
    missing = [segment_id for segment_id in named if segment_id not in by_segment]
    if missing:
        raise HTTPException(status_code=404, detail=f"segments the order does not hold: {missing}")
    moved = [by_segment[segment_id] for segment_id in moved_ids]
    parent_entry_id = by_segment[params.parent_segment_id].id if params.parent_segment_id else None
    by_id = {row.id: row for row in by_segment.values()}
    moved_entry_ids = {row.id for row in moved}
    cursor, hops = parent_entry_id, 0
    while cursor is not None and hops < 64:
        if cursor in moved_entry_ids:
            raise HTTPException(status_code=422, detail="a segment cannot be moved into itself or something it holds")
        cursor = by_id[cursor].parent_entry_id
        hops += 1
    others = sorted(
        (row for row in by_id.values() if row.parent_entry_id == parent_entry_id and row.id not in moved_entry_ids),
        key=lambda row: (row.position, row.id),
    )
    cut = 0
    if params.after_segment_id:
        after = by_segment[params.after_segment_id]
        if after.parent_entry_id != parent_entry_id or after.id in moved_entry_ids:
            raise HTTPException(status_code=422, detail="after_segment_id is not at the level they are dropped on")
        cut = next(i for i, row in enumerate(others) if row.id == after.id) + 1
    sequence = others[:cut] + moved + others[cut:]

    before: dict[str, dict] = {}
    for row, position in zip(sequence, renumbered(len(sequence))):
        if row.position != position or row.parent_entry_id != parent_entry_id:
            before[row.id] = {"position": row.position, "parent_entry_id": row.parent_entry_id}
            row.position = position
            row.parent_entry_id = parent_entry_id
            row.version += 1
            db.save(row)
    spec = ChangeSpec(
        domains=["reading_order"],
        target_ids=[order.id],
        before={"order_id": order.id},
        after={"order_id": order.id, "moved": len(before), "places_before": before},
        emit_type="reading_order.changed",
        segment_ids=[row.segment_id for row in moved],
        pass_ids=[order.pass_id],
        document_ids=[order.document_id],
    )
    return {"order_id": order.id, "moved": len(before)}, spec


@action(
    "reading_order.restore_places",
    ReadingOrderRestorePlacesParams,
    domains=["reading_order"],
    undoable=True,
    invert=_invert_restore_places,
    redo_via_own_invert=True,
)
def _action_order_restore_places(db: Database, params: ReadingOrderRestorePlacesParams, ctx: ActionContext):
    """The inverse of `reading_order.move`: entries put back at the positions and parents recorded."""
    order = _segment_order(db, params.order_id)
    in_order = {row.id: row for row in db.query(ReadingOrderEntry, order_id=order.id)}
    for entry_id, place in params.places.items():
        if place.parent_entry_id is not None and (place.parent_entry_id == entry_id or place.parent_entry_id not in in_order):
            raise HTTPException(
                status_code=422, detail=f"entry {entry_id} cannot sit under {place.parent_entry_id}: not another entry of this order")
    before: dict[str, dict] = {}
    for entry_id, place in params.places.items():
        row = in_order.get(entry_id)
        if row is None:
            continue
        before[row.id] = {"position": row.position, "parent_entry_id": row.parent_entry_id}
        row.position = place.position
        row.parent_entry_id = place.parent_entry_id
        row.version += 1
        db.save(row)
    spec = ChangeSpec(
        domains=["reading_order"],
        target_ids=[order.id],
        before={"order_id": order.id},
        after={"order_id": order.id, "restored": len(before), "places_before": before},
        emit_type="reading_order.changed",
        pass_ids=[order.pass_id],
        document_ids=[order.document_id],
    )
    return {"order_id": order.id, "restored": len(before)}, spec


class ReadingOrderDeleteParams(BaseModel):
    model_config = ConfigDict(extra="forbid")

    order_id: str


def _invert_order_delete(before, after, ctx: ActionContext):
    order_id = (after or {}).get("order_id")
    return ("reading_order.restore", {"order_id": order_id}) if order_id else None


def _soft_delete_order(db: Database, order: ReadingOrder):
    order.deleted_at = utc_now()
    db.save(order)

    spec = ChangeSpec(
        domains=["reading_order"],
        target_ids=[order.id],
        before={"order_id": order.id, "deleted": False},
        after={"order_id": order.id, "deleted": True},
        emit_type="reading_order.deleted",
        pass_ids=[order.pass_id],
        document_ids=[order.document_id],
    )
    return {"order_id": order.id, "deleted": True}, spec


@action(
    "reading_order.delete",
    ReadingOrderDeleteParams,
    domains=["reading_order"],
    undoable=True,
    invert=_invert_order_delete,
)
def _action_order_delete(db: Database, params: ReadingOrderDeleteParams, ctx: ActionContext):
    """Soft-delete one order. Its entries stay, so restoring brings the whole
    claim back rather than an empty order."""
    order = _live_order(db, params.order_id)
    if order.name == AS_WRITTEN:
        raise HTTPException(
            status_code=409,
            detail="the as-written order is the page's own order and cannot be deleted",
        )
    return _soft_delete_order(db, order)


@action(
    "reading_order.discard",
    ReadingOrderDeleteParams,
    domains=["reading_order"],
    undoable=True,
    invert=_invert_order_delete,
)
def _action_order_discard(db: Database, params: ReadingOrderDeleteParams, ctx: ActionContext):
    """Take back a `reading_order.create`: soft-deletes the order it made, the as-written one too.
    A person deletes with `reading_order.delete`, which keeps the as-written order."""
    return _soft_delete_order(db, _live_order(db, params.order_id))


@action(
    "reading_order.restore",
    ReadingOrderDeleteParams,
    domains=["reading_order"],
    undoable=False,
)
def _action_order_restore(db: Database, params: ReadingOrderDeleteParams, ctx: ActionContext):
    order = db.get(ReadingOrder, params.order_id)
    if order is None:
        raise HTTPException(
            status_code=404, detail=f"Reading order not found: {params.order_id}"
        )
    order.deleted_at = None
    db.save(order)

    spec = ChangeSpec(
        domains=["reading_order"],
        target_ids=[order.id],
        before={"order_id": order.id, "deleted": True},
        after={"order_id": order.id, "deleted": False},
        emit_type="reading_order.changed",
        pass_ids=[order.pass_id],
        document_ids=[order.document_id],
    )
    return {"order_id": order.id, "deleted": False}, spec


# ---------------------------------------------------------------------------
# Managing a page's orders (#7109): rename, duplicate, the default, the orders' own order.
# `source.editor.orders.rename-duplicate-default-reorder-are-audited`
# ---------------------------------------------------------------------------


def _free_name(db: Database, document_id: str, name: str, *, renaming: str | None = None) -> str:
    """`name` trimmed, or a refusal in words: empty, the pass's own name, or one a live order of the page
    already has (compared without case; the order being renamed, `renaming`, may keep its own)."""
    wanted = name.strip()
    if not wanted:
        raise HTTPException(status_code=422, detail="an order needs a name")
    if wanted.casefold() == AS_WRITTEN:
        raise HTTPException(status_code=422, detail=f"the name “{AS_WRITTEN}” is kept for a pass's own order")
    for other in db.query(ReadingOrder, document_id=document_id):
        if other.id != renaming and other.deleted_at is None and other.name.strip().casefold() == wanted.casefold():
            raise HTTPException(status_code=409, detail=f"this page already has an order named “{other.name}”")
    return wanted


class ReadingOrderRenameParams(BaseModel):
    model_config = ConfigDict(extra="forbid")

    order_id: str
    name: str


def _invert_order_rename(before, after, ctx: ActionContext):
    if not before or not before.get("order_id"):
        return None
    return ("reading_order.rename", {"order_id": before["order_id"], "name": before["name"]})


@action(
    "reading_order.rename",
    ReadingOrderRenameParams,
    domains=["reading_order"],
    undoable=True,
    invert=_invert_order_rename,
)
def _action_order_rename(db: Database, params: ReadingOrderRenameParams, ctx: ActionContext):
    """Give one order another name. A pass's own order is found by its name (`as_written_order`), so it
    keeps it, and no other order takes it."""
    order = _live_order(db, params.order_id)
    if order.name == AS_WRITTEN:
        raise HTTPException(
            status_code=422, detail="the as-written order keeps its name: it is how the page's own order is found",
        )
    old = order.name
    order.name = _free_name(db, order.document_id, params.name, renaming=order.id)
    db.save(order)

    spec = ChangeSpec(
        domains=["reading_order"],
        target_ids=[order.id],
        before={"order_id": order.id, "name": old},
        after={"order_id": order.id, "name": order.name},
        emit_type="reading_order.changed",
        pass_ids=[order.pass_id],
        document_ids=[order.document_id],
    )
    return {"order_id": order.id, "name": order.name}, spec


class ReadingOrderDuplicateParams(BaseModel):
    model_config = ConfigDict(extra="forbid")

    order_id: str
    #: The copy's name; none, "<name> copy", numbered until no live order of the page has it.
    name: Optional[str] = None


def _copy_name(db: Database, order: ReadingOrder) -> str:
    taken = {
        row.name.strip().casefold()
        for row in db.query(ReadingOrder, document_id=order.document_id)
        if row.deleted_at is None
    }
    name, n = f"{order.name} copy", 1
    while name.casefold() in taken:
        n += 1
        name = f"{order.name} copy {n}"
    return name


@action(
    "reading_order.duplicate",
    ReadingOrderDuplicateParams,
    domains=["reading_order"],
    undoable=True,
    # The same inverse as a create: the copy is soft-deleted, and `reading_order.restore` redoes it.
    invert=_invert_order_create,
)
def _action_order_duplicate(db: Database, params: ReadingOrderDuplicateParams, ctx: ActionContext):
    """A new order over the same pass with a copy of every entry, nesting and positions kept. A copy of a
    pass's own order is a person's order (`imposed`), never a second as-written one."""
    source = _live_order(db, params.order_id)
    name = _free_name(db, source.document_id, params.name) if params.name is not None else _copy_name(db, source)
    copy = ReadingOrder(
        document_id=source.document_id,
        pass_id=source.pass_id,
        name=name,
        kind=(
            ReadingOrderKind.imposed.value if source.kind == ReadingOrderKind.as_written.value else source.kind
        ),
        provenance_kind=provenance_kind_from_ctx(ctx),
        created_by=ctx.actor or None,
        certainty=source.certainty,
    )
    db.save(copy)

    rows = list(db.query(ReadingOrderEntry, order_id=source.id))
    new_ids = {row.id: uuid.uuid4().hex for row in rows}
    db.save_many([
        ReadingOrderEntry(
            id=new_ids[row.id], order_id=copy.id, segment_id=row.segment_id, position=row.position,
            # A parent entry the source no longer holds leaves the copy's entry at the top level.
            parent_entry_id=new_ids.get(row.parent_entry_id) if row.parent_entry_id else None,
        )
        for row in rows
    ])

    spec = ChangeSpec(
        domains=["reading_order"],
        target_ids=[copy.id],
        before=None,
        after={"order_id": copy.id, "entries": len(rows), "copied_from": source.id},
        emit_type="reading_order.created",
        pass_ids=[copy.pass_id],
        document_ids=[copy.document_id],
    )
    return {"order_id": copy.id, "name": copy.name, "entries": len(rows)}, spec


class ReadingOrderSetDefaultParams(BaseModel):
    model_config = ConfigDict(extra="forbid")

    order_id: str


class ReadingOrderRestoreDefaultParams(BaseModel):
    """The inverse of `reading_order.set_default`: the mark back on the order that had it, or on none."""

    model_config = ConfigDict(extra="forbid")

    document_id: str
    order_id: Optional[str] = None


def _mark_default(db: Database, document_id: str, order_id: str | None) -> str | None:
    """Mark `order_id` (or no order) the page's default and unmark every other order of the page, deleted
    ones included, so restoring one never makes a second default. Answers the order that had the mark."""
    previous = None
    for row in db.query(ReadingOrder, document_id=document_id):
        if row.is_default and previous is None:
            previous = row.id
        if row.is_default != (row.id == order_id):
            row.is_default = row.id == order_id
            db.save(row)
    return previous


def _invert_set_default(before, after, ctx: ActionContext):
    if not before or not before.get("document_id"):
        return None
    return (
        "reading_order.restore_default",
        {"document_id": before["document_id"], "order_id": before.get("default_order_id")},
    )


@action(
    "reading_order.set_default",
    ReadingOrderSetDefaultParams,
    domains=["reading_order"],
    undoable=True,
    invert=_invert_set_default,
)
def _action_order_set_default(db: Database, params: ReadingOrderSetDefaultParams, ctx: ActionContext):
    """Make one live order the page's default; the page's other orders lose the mark in the same action."""
    order = _live_order(db, params.order_id)
    previous = _mark_default(db, order.document_id, order.id)

    spec = ChangeSpec(
        domains=["reading_order"],
        target_ids=[order.id],
        before={"document_id": order.document_id, "default_order_id": previous},
        after={"document_id": order.document_id, "default_order_id": order.id},
        emit_type="reading_order.changed",
        pass_ids=[order.pass_id],
        document_ids=[order.document_id],
    )
    return {"order_id": order.id, "is_default": True}, spec


@action(
    "reading_order.restore_default",
    ReadingOrderRestoreDefaultParams,
    domains=["reading_order"],
    undoable=False,
)
def _action_order_restore_default(db: Database, params: ReadingOrderRestoreDefaultParams, ctx: ActionContext):
    if params.order_id is not None:
        order = db.get(ReadingOrder, params.order_id)
        if order is None or order.document_id != params.document_id:
            raise HTTPException(status_code=404, detail=f"Reading order not found on this page: {params.order_id}")
    _mark_default(db, params.document_id, params.order_id)

    spec = ChangeSpec(
        domains=["reading_order"],
        target_ids=[params.order_id] if params.order_id else [],
        before=None,
        after={"document_id": params.document_id, "default_order_id": params.order_id},
        emit_type="reading_order.changed",
        document_ids=[params.document_id],
    )
    return {"document_id": params.document_id, "default_order_id": params.order_id}, spec


def orders_as_listed(db: Database, document_id: str, *, include_deleted: bool = False) -> list[ReadingOrder]:
    """A page's orders in the order the list route answers them: the placed ones by `list_position`, then
    the rest with the WORKING pass's own order first (#5450: the Order tab shows the first as-written
    order listed, and sorted by name and id alone that was any pass's)."""
    from fichero_server.actions.page_text_cache import _working_pass_id

    rows = [
        row for row in db.query(ReadingOrder, document_id=document_id)
        if row.owner_kind is None and (include_deleted or row.deleted_at is None)
    ]
    working = _working_pass_id(db, document_id) if rows else None
    rows.sort(key=lambda row: (
        row.list_position is None, row.list_position or 0.0,
        row.kind != AS_WRITTEN, row.pass_id != working, row.name, row.id,
    ))
    return rows


class ReadingOrderReorderParams(BaseModel):
    model_config = ConfigDict(extra="forbid")

    document_id: str
    #: The page's live orders, each once, in the order they are to be listed.
    order_ids: list[str] = Field(min_length=1)


def _invert_order_reorder(before, after, ctx: ActionContext):
    if not before or not before.get("order_ids"):
        return None
    return ("reading_order.reorder", {"document_id": before["document_id"], "order_ids": before["order_ids"]})


@action(
    "reading_order.reorder",
    ReadingOrderReorderParams,
    domains=["reading_order"],
    undoable=True,
    invert=_invert_order_reorder,
)
def _action_order_reorder(db: Database, params: ReadingOrderReorderParams, ctx: ActionContext):
    """Store the orders' own order: `list_position` 1, 2, 3 ... down `order_ids`. All or nothing.

    Its undo is the same action with the sequence listed before, so it is refused in words, as any
    reorder is, once an order has been made or deleted since."""
    listed = [row.id for row in orders_as_listed(db, params.document_id)]
    wanted = params.order_ids
    twice = sorted({order_id for order_id in wanted if wanted.count(order_id) > 1})
    strangers = [order_id for order_id in wanted if order_id not in listed]
    left_out = [order_id for order_id in listed if order_id not in wanted]
    if twice:
        raise HTTPException(status_code=422, detail=f"order_ids names an order more than once: {twice}")
    if strangers:
        raise HTTPException(status_code=422, detail=f"these are not live orders of this page: {strangers}")
    if left_out:
        raise HTTPException(status_code=422, detail=f"order_ids leaves out orders of this page: {left_out}")

    by_id = {row.id: row for row in db.query(ReadingOrder, document_id=params.document_id)}
    for order_id, position in zip(wanted, renumbered(len(wanted))):
        row = by_id[order_id]
        if row.list_position != position:
            row.list_position = position
            db.save(row)

    spec = ChangeSpec(
        domains=["reading_order"],
        target_ids=list(wanted),
        before={"document_id": params.document_id, "order_ids": listed},
        after={"document_id": params.document_id, "order_ids": list(wanted)},
        emit_type="reading_order.changed",
        pass_ids=sorted({by_id[order_id].pass_id for order_id in wanted}),
        document_ids=[params.document_id],
    )
    return {"document_id": params.document_id, "order_ids": list(wanted)}, spec


# ---------------------------------------------------------------------------
# Reads
# ---------------------------------------------------------------------------


class ReadingOrderRead(BaseModel):
    """One order, without its entries: a list of orders must not pull every
    entry of every order (`source.store.bounded-reads`)."""

    id: str
    document_id: str
    pass_id: str
    name: str
    kind: str
    provenance_kind: str
    created_by: str | None = None
    certainty: float | None = None
    entry_count: int
    #: The page's default order: the one a person marked, else the working pass's own (#7109). Worked out
    #: by the list route; a single order read elsewhere carries the stored mark alone.
    is_default: bool = False


class ReadingOrderListResponse(BaseModel):
    document_id: str
    orders: list[ReadingOrderRead]


class ReadingOrderEntryRead(BaseModel):
    id: str
    order_id: str
    segment_id: str
    position: float
    parent_entry_id: str | None = None
    version: int


class ReadingOrderEntryListResponse(BaseModel):
    order_id: str
    parent_entry_id: str | None = None
    entries: list[ReadingOrderEntryRead]


class NeighboursResponse(BaseModel):
    order_id: str
    segment_id: str
    previous_segment_id: str | None = None
    next_segment_id: str | None = None


def _order_read(db: Database, order: ReadingOrder) -> ReadingOrderRead:
    return ReadingOrderRead(
        id=order.id,
        document_id=order.document_id,
        pass_id=order.pass_id,
        name=order.name,
        kind=order.kind,
        provenance_kind=order.provenance_kind.value,
        created_by=order.created_by,
        certainty=order.certainty,
        entry_count=len(db.query(ReadingOrderEntry, order_id=order.id)),
        is_default=order.is_default,
    )


@router.get("/document/{document_id}", response_model=ReadingOrderListResponse)
async def list_document_orders(
    document_id: str,
    include_deleted: bool = Query(False, description="Include soft-deleted orders"),
    db: Database = Depends(get_library_database),
) -> ReadingOrderListResponse:
    """`GET /api/reading-orders/document/{document_id}` — a source's orders."""
    from fichero_server.actions.page_text_cache import _working_pass_id

    rows = orders_as_listed(db, document_id, include_deleted=include_deleted)
    orders = [_order_read(db, row) for row in rows]
    working = _working_pass_id(db, document_id) if orders else None
    # ONE default among the live orders: the marked one, else the working pass's own order.
    marked = next((row.id for row in rows if row.is_default and row.deleted_at is None), None)
    if marked is None and working:
        own = as_written_order(db, working)
        marked = own.id if own is not None else None
    for row in orders:
        row.is_default = row.id == marked
    return ReadingOrderListResponse(document_id=document_id, orders=orders)


@router.get("/{order_id}/entries", response_model=ReadingOrderEntryListResponse)
async def list_order_entries(
    request: Request,
    order_id: str,
    parent_entry_id: Optional[str] = Query(
        None, description="One level at a time; omit for the top level"
    ),
    db: Database = Depends(get_library_database),
):
    """`GET /api/reading-orders/{order_id}/entries` — one LEVEL of one order.

    One level at a time on purpose: orders nest (regions in order, lines in order
    inside each), and returning a whole tree would make a bounded read depend on
    how deeply a scholar nested their reading.
    """
    if _live_order(db, order_id).owner_kind is not None:
        raise HTTPException(
            status_code=422,
            detail=f"{order_id} is an order of items; list it with GET /api/organize/orders/{order_id}/entries")
    body = ReadingOrderEntryListResponse(
        order_id=order_id,
        parent_entry_id=parent_entry_id,
        entries=[
            ReadingOrderEntryRead(**row.model_dump())
            for row in entries_in_sequence(db, order_id, parent_entry_id=parent_entry_id)
        ],
    )
    # An unchanged level revalidates with `If-None-Match` and costs no body (#8413).
    etag = '"' + hashlib.sha256(body.model_dump_json().encode()).hexdigest()[:32] + '"'
    if request.headers.get("if-none-match") == etag:
        return Response(status_code=304, headers={"ETag": etag})
    return JSONResponse(content=jsonable_encoder(body), headers={"ETag": etag})


@router.get("/{order_id}/neighbours", response_model=NeighboursResponse)
async def order_neighbours(
    order_id: str,
    segment_id: str = Query(..., description="The segment to find the neighbours of"),
    db: Database = Depends(get_library_database),
) -> NeighboursResponse:
    """`GET /api/reading-orders/{order_id}/neighbours` — what reads before and
    after one segment IN THIS ORDER (`source.order.next-previous`).

    Always of a NAMED order. There is no "next segment" call without one: a page
    holds several orders, so answering from a default would be the engine picking
    a scholarly reading without saying so. FastAPI refuses a missing `order_id`
    at the path; `OrderNotNamed` covers a caller that reaches the function some
    other way.
    """
    if not order_id:
        raise _as_http_error(OrderNotNamed())
    _segment_order(db, order_id)

    entry = next(
        (row for row in db.query(ReadingOrderEntry, order_id=order_id)
         if row.segment_id == segment_id),
        None,
    )
    if entry is None:
        raise HTTPException(
            status_code=404,
            detail=f"segment {segment_id} is not in order {order_id}",
        )

    # TWO indexed lookups, not a read of the order: a flow across a codex holds
    # thousands of entries, and picking neighbours in memory would cost the
    # manuscript's length per call (`source.store.bounded-reads`). The SQL lives
    # in the persistence layer behind this typed method (#1876).
    previous_segment_id, next_segment_id = db.reading_order_neighbours(
        order_id, position=entry.position, parent_entry_id=entry.parent_entry_id
    )
    return NeighboursResponse(
        order_id=order_id,
        segment_id=segment_id,
        previous_segment_id=previous_segment_id,
        next_segment_id=next_segment_id,
    )


class ReadingOrderWrite(BaseModel):
    """`POST /api/reading-orders` — make an order. The other writes are the
    audited actions; the ones the app needs get a typed route here, because the
    generic action route is not in the contract the app is generated from."""

    model_config = ConfigDict(extra="forbid")

    document_id: str
    pass_id: str
    name: str = AS_WRITTEN
    kind: str = ReadingOrderKind.as_written.value
    certainty: Optional[float] = None
    seed_from_pass: bool = False


@router.post("", response_model=dict)
async def create_reading_order(
    body: ReadingOrderWrite,
    db: Database = Depends(get_library_database_for_write),
    ctx: ActionContext = Depends(action_context),
) -> dict:
    result = registry.invoke(db, "reading_order.create", body.model_dump(), ctx)
    return {"ok": result.ok, "result": result.result, "audit_id": result.audit_id}


class ReadingOrderPlaceBody(BaseModel):
    """`POST /api/reading-orders/{order_id}/place` -- move or insert one segment (slice 13, Q5).

    The body of `reading_order.place` without the order id, which is in the path."""

    model_config = ConfigDict(extra="forbid")

    segment_id: str
    after_entry_id: Optional[str] = None
    at_end: bool = False
    parent_entry_id: Optional[str] = None
    expected_version: Optional[int] = None


class ReadingOrderActionAnswer(BaseModel):
    ok: bool
    result: dict
    audit_id: Optional[str] = None


@router.post("/{order_id}/place", response_model=ReadingOrderActionAnswer)
async def place_in_reading_order(
    order_id: str,
    body: ReadingOrderPlaceBody,
    db: Database = Depends(get_library_database_for_write),
    ctx: ActionContext = Depends(action_context),
) -> ReadingOrderActionAnswer:
    """The ONE reorder call the Reader, the Inspector and the Segments pane all make, by drag or
    by key (ruled 2026-09-27, Q5). Thin: the audited `reading_order.place` does the work, so
    it is undoable through the audit trail like every other edit."""
    result = registry.invoke(db, "reading_order.place", {"order_id": order_id, **body.model_dump()}, ctx)
    return ReadingOrderActionAnswer(ok=result.ok, result=result.result, audit_id=result.audit_id)


# ---------------------------------------------------------------------------
# Flows that could continue onto a page (`source.segment.flow`): so the app can add THIS page's
# segments to a flow that ended on an earlier page -- a letter's text running on from folio 3r to 3v.
# ---------------------------------------------------------------------------


class FlowCandidate(BaseModel):
    order: ReadingOrderRead
    #: Where the flow ends now: its last entry's segment and that segment's page.
    last_segment_id: str | None = None
    last_page_id: str | None = None
    #: "earlier page": ends on a page before this one in the source's page order. "same project":
    #: a flow on a source a project shares with this page -- other sources have no page order with
    #: this one, so it is offered and marked, not ranked.
    relation: str


class FlowCandidatesResponse(BaseModel):
    document_id: str
    flows: list[FlowCandidate]
    #: Flows on pages this caller may not read, left out and counted (#5135, #5180).
    withheld: int = 0


def flows_continuing_onto(db: Database, page_id: str) -> list[tuple[ReadingOrder, Segment | None, str]]:
    """Live flows that could continue onto `page_id`: ending on an earlier page of its source, or on a
    source a project shares with it. A flow that already ends on this page (or later) is not a
    candidate. Nearest first."""
    from fichero_server.models import Document
    from fichero_server.models.knowledge import ProjectInclusion

    page = db.get(Document, page_id)
    if page is None or page.deleted_at is not None:
        raise HTTPException(status_code=404, detail=f"Document not found: {page_id}")
    siblings = [page]
    if page.parent_id:
        from fichero_server.api.routes.document.documents import _ordered_by_sort_order

        siblings = _ordered_by_sort_order([d for d in db.query(Document, parent_id=page.parent_id) if d.deleted_at is None])
    position = {doc.id: i for i, doc in enumerate(siblings)}
    here = position[page.id]
    members = {page.id, *( [page.parent_id] if page.parent_id else [])}
    projects = {row.project_id for row in db.query_in(ProjectInclusion, "target_id", sorted(members))}
    shared = {row.target_id for row in db.query_in(ProjectInclusion, "project_id", sorted(projects))} - members
    project_pages = set(shared)
    for doc_id in shared:          # a project may include a whole source: its pages count too
        project_pages.update(d.id for d in db.query(Document, parent_id=doc_id) if d.deleted_at is None)

    homes = [doc_id for doc_id in position if position[doc_id] < here] + sorted(project_pages)
    out = []
    for order in db.query_in(ReadingOrder, "document_id", homes):
        if order.deleted_at is not None or order.kind != ReadingOrderKind.flow.value:
            continue
        entries = entries_in_sequence(db, order.id)
        last = db.get(Segment, entries[-1].segment_id) if entries else None
        last_page = last.document_id if last is not None else order.document_id
        if last_page in position:
            if position[last_page] >= here:
                continue            # it already reaches this page, or runs past it
            out.append((order, last, "earlier page", here - position[last_page]))
        elif last_page in project_pages:
            out.append((order, last, "same project", len(position) + 1))
    out.sort(key=lambda row: (row[3], row[0].name, row[0].id))
    return [(order, last, relation) for order, last, relation, _distance in out]


@router.get("/flows/onto/{document_id}", response_model=FlowCandidatesResponse)
async def flows_onto_page(
    document_id: str,
    request: Request,
    x_fichero_library_path: str | None = Depends(optional_library_path),
    db: Database = Depends(get_library_database),
) -> FlowCandidatesResponse:
    """`GET /api/reading-orders/flows/onto/{document_id}` -- the flows this page's segments could be
    added to (`reading_order.place` then continues them here). Nearest earlier page first."""
    from fichero_server.api.main import readable_documents

    found = flows_continuing_onto(db, document_id)
    readable = set(readable_documents(request, x_fichero_library_path,
                                      sorted({order.document_id for order, _l, _r in found})))
    kept = [row for row in found if row[0].document_id in readable]
    return FlowCandidatesResponse(
        document_id=document_id,
        flows=[FlowCandidate(order=_order_read(db, order), last_segment_id=last.id if last else None,
                             last_page_id=last.document_id if last else order.document_id, relation=relation)
               for order, last, relation in kept],
        withheld=len(found) - len(kept),
    )


# ---------------------------------------------------------------------------
# Flow continuations (#7109): listed, re-pointed and ended.
# `source.editor.orders.flows-listed-changed-and-removed`
# ---------------------------------------------------------------------------


def _live_flow(db: Database, order_id: str) -> ReadingOrder:
    order = _live_order(db, order_id)
    if order.kind != ReadingOrderKind.flow.value:
        raise HTTPException(status_code=409, detail=f"“{order.name}” is not a flow")
    return order


def _continuing_entry(db: Database, order: ReadingOrder, entry_id: str) -> tuple[ReadingOrderEntry, Segment, Segment]:
    """`entry_id` of the flow, the top-level entry before it, and both segments -- or a refusal in words when
    the entry is not the second end of a crossing between two pages."""
    entry = db.get(ReadingOrderEntry, entry_id)
    if entry is None or entry.order_id != order.id:
        raise HTTPException(status_code=404, detail=f"“{order.name}” has no entry {entry_id}")
    level = entries_in_sequence(db, order.id)
    at = next((i for i, row in enumerate(level) if row.id == entry.id), None)
    previous = db.get(Segment, level[at - 1].segment_id) if at else None
    here = db.get(Segment, entry.segment_id)
    if previous is None or here is None or previous.document_id == here.document_id:
        raise HTTPException(status_code=409, detail="this entry does not continue from another page")
    return entry, previous, here


class FlowUpdateParams(BaseModel):
    model_config = ConfigDict(extra="forbid")

    order_id: str
    #: The continuation's second entry: it keeps its place and takes `segment_id`.
    entry_id: str
    segment_id: str


def _invert_flow_update(before, after, ctx: ActionContext):
    if not before or not before.get("segment_id"):
        return None
    return ("reading_order.flow_update", {
        "order_id": before["order_id"], "entry_id": before["entry_id"], "segment_id": before["segment_id"],
    })


@action(
    "reading_order.flow_update",
    FlowUpdateParams,
    domains=["reading_order"],
    undoable=True,
    invert=_invert_flow_update,
)
def _action_flow_update(db: Database, params: FlowUpdateParams, ctx: ActionContext):
    """Point a continuation's second entry at another segment of the page it arrives on."""
    order = _live_flow(db, params.order_id)
    entry, previous, current = _continuing_entry(db, order, params.entry_id)
    target = db.get(Segment, params.segment_id)
    if target is None or target.deleted_at is not None:
        raise HTTPException(status_code=404, detail=f"Segment not found: {params.segment_id}")
    if any(row.segment_id == target.id for row in db.query(ReadingOrderEntry, order_id=order.id)):
        raise HTTPException(status_code=409, detail=f"“{order.name}” already holds that segment")
    if target.document_id == previous.document_id:
        raise HTTPException(
            status_code=422,
            detail="a flow continues onto another page; that segment is on the page it comes from",
        )
    entry.segment_id = target.id
    db.save(entry)

    spec = ChangeSpec(
        domains=["reading_order"],
        target_ids=[order.id],
        before={"order_id": order.id, "entry_id": entry.id, "segment_id": current.id},
        after={"order_id": order.id, "entry_id": entry.id, "segment_id": target.id},
        emit_type="reading_order.changed",
        pass_ids=[order.pass_id],
        document_ids=sorted({order.document_id, previous.document_id, current.document_id, target.document_id}),
    )
    return {"order_id": order.id, "entry_id": entry.id, "segment_id": target.id}, spec


class FlowRemoveParams(BaseModel):
    model_config = ConfigDict(extra="forbid")

    order_id: str
    #: A continuation's second entry: it and every entry after it leave the flow.
    entry_id: str


class ReadingOrderEntryRestore(BaseModel):
    """One entry a `flow_remove` took: the fields of `ENTRY_FIELDS`."""

    model_config = ConfigDict(extra="forbid")

    id: str
    order_id: str
    segment_id: str
    position: float
    parent_entry_id: Optional[str] = None
    version: int = 1


class FlowRestoreParams(BaseModel):
    model_config = ConfigDict(extra="forbid")

    order_id: str
    entries: list[ReadingOrderEntryRestore] = Field(max_length=5000)


def _invert_flow_remove(before, after, ctx: ActionContext):
    if not before or not before.get("entries"):
        return None
    return ("reading_order.flow_restore", {"order_id": before["order_id"], "entries": before["entries"]})


@action(
    "reading_order.flow_remove",
    FlowRemoveParams,
    domains=["reading_order"],
    undoable=True,
    invert=_invert_flow_remove,
)
def _action_flow_remove(db: Database, params: FlowRemoveParams, ctx: ActionContext):
    """End the flow before one entry: the entry, every later one and what is nested under them leave it.
    The segments are untouched."""
    order = _live_flow(db, params.order_id)
    entry, previous, current = _continuing_entry(db, order, params.entry_id)
    level = entries_in_sequence(db, order.id)
    going = [row.id for row in level[next(i for i, row in enumerate(level) if row.id == entry.id):]]
    every = db.query(ReadingOrderEntry, order_id=order.id)
    doomed = set(going)
    grew = True
    while grew:                       # entries nested under a leaving entry leave with it
        grew = False
        for row in every:
            if row.parent_entry_id in doomed and row.id not in doomed:
                doomed.add(row.id)
                grew = True
    taken = [row for row in every if row.id in doomed]
    snapshot = [{field: getattr(row, field) for field in ENTRY_FIELDS} for row in taken]
    pages = {order.document_id, previous.document_id}
    pages.update(seg.document_id for seg in db.query_in(Segment, "id", sorted({row.segment_id for row in taken})))
    for row in taken:
        db.delete(row)

    spec = ChangeSpec(
        domains=["reading_order"],
        target_ids=[order.id],
        before={"order_id": order.id, "entries": snapshot},
        after={"order_id": order.id, "removed": len(snapshot)},
        emit_type="reading_order.changed",
        pass_ids=[order.pass_id],
        document_ids=sorted(pages),
    )
    return {"order_id": order.id, "removed": len(snapshot)}, spec


@action(
    "reading_order.flow_restore",
    FlowRestoreParams,
    domains=["reading_order"],
    undoable=False,
)
def _action_flow_restore(db: Database, params: FlowRestoreParams, ctx: ActionContext):
    """Write back the entries a `flow_remove` took, where they were."""
    order = _live_order(db, params.order_id)
    restore_segment_entries(db, [row.model_dump() for row in params.entries])
    pages = {order.document_id}
    pages.update(seg.document_id for seg in db.query_in(Segment, "id", sorted({row.segment_id for row in params.entries})))
    spec = ChangeSpec(
        domains=["reading_order"],
        target_ids=[order.id],
        before={"order_id": order.id},
        after={"order_id": order.id, "restored": len(params.entries)},
        emit_type="reading_order.changed",
        pass_ids=[order.pass_id],
        document_ids=sorted(pages),
    )
    return {"order_id": order.id, "restored": len(params.entries)}, spec


class FlowContinuation(BaseModel):
    """One crossing of a flow from a segment on one page to the next entry's segment on another."""

    order_id: str
    order_name: str
    #: "outgoing": the first segment is on the page asked about; "incoming": the second is.
    direction: Literal["outgoing", "incoming"]
    #: The second entry: what `flow_update` and `flow_remove` take.
    entry_id: str
    from_segment_id: str
    to_segment_id: str
    from_page_id: str
    to_page_id: str
    from_page_name: str
    to_page_name: str
    #: The segment's kind and its number among its page's segments of that kind in page order (region, 3);
    #: the app words it ("Region 3") in the reader's language.
    from_kind: str
    from_number: int
    to_kind: str
    to_number: int


class FlowContinuationsResponse(BaseModel):
    document_id: str
    continuations: list[FlowContinuation]
    #: Continuations whose other page this caller may not read, left out and counted.
    withheld: int = 0


def _segment_number(db: Database, segment: Segment, cache: dict[str, list[Segment]]) -> int:
    if segment.document_id not in cache:
        cache[segment.document_id] = sorted(
            (row for row in db.query(Segment, document_id=segment.document_id) if row.deleted_at is None),
            key=segment_order_key,
        )
    same_kind = [row for row in cache[segment.document_id] if row.kind == segment.kind]
    return next((i for i, row in enumerate(same_kind, 1) if row.id == segment.id), 0)


@router.get(
    "/flows/document/{document_id}",
    response_model=FlowContinuationsResponse,
    responses={404: {"model": _RefusalBody, "description": "No page with this id exists"}},
)
async def flow_continuations(
    document_id: str,
    request: Request,
    x_fichero_library_path: str | None = Depends(optional_library_path),
    db: Database = Depends(get_library_database),
) -> FlowContinuationsResponse:
    """`GET /api/reading-orders/flows/document/{document_id}` -- the crossings of live flows that leave this
    page or arrive on it."""
    from fichero_server.api.main import readable_documents
    from fichero_server.models import Document

    page = db.get(Document, document_id)
    if page is None or page.deleted_at is not None:
        raise HTTPException(status_code=404, detail=f"Document not found: {document_id}")
    mine = {row.id for row in db.query(Segment, document_id=document_id) if row.deleted_at is None}
    order_ids = sorted({row.order_id for row in db.query_in(ReadingOrderEntry, "segment_id", sorted(mine))})
    found: list[tuple[FlowContinuation, str]] = []
    labels: dict[str, list[Segment]] = {}
    for order in db.query_in(ReadingOrder, "id", order_ids):
        if order.deleted_at is not None or order.kind != ReadingOrderKind.flow.value:
            continue
        level = entries_in_sequence(db, order.id)
        by_id = {seg.id: seg for seg in db.query_in(Segment, "id", sorted({row.segment_id for row in level}))}
        segments = {row.id: by_id.get(row.segment_id) for row in level}
        for before, after in zip(level, level[1:]):
            first, second = segments[before.id], segments[after.id]
            if first is None or second is None or first.document_id == second.document_id:
                continue
            if document_id not in (first.document_id, second.document_id):
                continue
            found.append((FlowContinuation(
                order_id=order.id, order_name=order.name,
                direction="outgoing" if first.document_id == document_id else "incoming",
                entry_id=after.id, from_segment_id=first.id, to_segment_id=second.id,
                from_page_id=first.document_id, to_page_id=second.document_id,
                from_page_name="", to_page_name="",
                from_kind=first.kind, from_number=_segment_number(db, first, labels),
                to_kind=second.kind, to_number=_segment_number(db, second, labels),
            ), second.document_id if first.document_id == document_id else first.document_id))
    names = {doc.id: doc.name for doc in db.query_in(
        Document, "id", sorted({c.from_page_id for c, _o in found} | {c.to_page_id for c, _o in found}))}
    for crossing, _other in found:
        crossing.from_page_name = names.get(crossing.from_page_id, "")
        crossing.to_page_name = names.get(crossing.to_page_id, "")
    readable = set(readable_documents(request, x_fichero_library_path, sorted({other for _c, other in found})))
    kept = [row for row, other in found if other in readable]
    kept.sort(key=lambda row: (row.direction != "outgoing", row.order_name, row.entry_id))
    return FlowContinuationsResponse(document_id=document_id, continuations=kept, withheld=len(found) - len(kept))
