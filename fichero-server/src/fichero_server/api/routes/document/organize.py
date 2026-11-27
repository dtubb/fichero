"""Canvas organize, Stage 1.2 (#4192, #5548, #4639): sets, item orders, the filed order, one listing for a scope.

Spec: docs/contributor_manual/specs/ui/canvas-organize.md, section A.

Nothing here is a new table. A set is a `CanvasItem` of kind `set` whose members are `member_of` typed
links (add and remove are `typed_link.create` and `typed_link.delete`); an item order is a
`ReadingOrder` that has an owner (`owner_kind`) and entries that name an item (`ReadingOrderEntry.item_id`),
so one renumbering rule and one position rule serve both. No action here writes a document's
`parent_id`, `sort_order` or `sequence`: As Filed is read from the library's own sort order.
"""

from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, ConfigDict

from fichero_server.actions.registry import ActionContext, ChangeSpec, action, registry
from fichero_server.api.auth import action_context
from fichero_server.api.main import get_library_database, get_library_database_for_write
from fichero_server.api.routes.document.reading_orders import _live_order, entries_in_sequence
from fichero_server.api.routes.document.segments import provenance_kind_from_ctx
from fichero_server.core.naturalsort import in_folder_order
from fichero_server.core.timeutil import utc_now
from fichero_server.db import Database
from fichero_server.models import Document, Segment
from fichero_server.models.canvas import CanvasItem, CanvasItemKind
from fichero_server.models.reading_orders import (
    OrderNeedsRenumbering,
    ReadingOrder,
    ReadingOrderEntry,
    midpoint,
)
from fichero_server.models.typed_links import TypedLink

router = APIRouter(prefix="/organize")

#: The set kinds that ship; a project may use its own term, so the field is open.
BUILTIN_SET_KINDS: tuple[str, ...] = ("series", "correspondence", "case", "file", "bundle", "free")

#: What an item order may belong to, and what an item in it may be.
ORDER_OWNER_KINDS: tuple[str, ...] = ("set", "group", "folder")
ORDERED_ITEM_TYPES: tuple[str, ...] = ("page", "file", "group")

#: The one name no stored order may carry: the filed order is the library's own sort order.
AS_FILED = "as filed"


# ---------------------------------------------------------------------------
# Sets
# ---------------------------------------------------------------------------


def _live_set(db: Database, set_id: str) -> CanvasItem:
    item = db.get(CanvasItem, set_id)
    if item is None or item.kind != CanvasItemKind.set:
        raise HTTPException(status_code=404, detail=f"Set not found: {set_id}")
    return item


class SetCreateParams(BaseModel):
    model_config = ConfigDict(extra="forbid")

    folder_id: str
    label: str
    set_kind: str
    color: Optional[str] = None


@action(
    "set.create",
    SetCreateParams,
    domains=["canvas"],
    undoable=True,
    invert=lambda before, after, ctx: ("set.delete", {"set_id": after["item"]["id"]}) if after else None,
)
def _action_set_create(db: Database, params: SetCreateParams, ctx: ActionContext):
    """Make a set on a folder's board (`canvas-organize.set.record`). It moves nothing."""
    if not params.set_kind.strip() or not params.label.strip():
        raise HTTPException(status_code=422, detail="a set needs a label and a set kind")
    if db.get(Document, params.folder_id) is None:
        raise HTTPException(status_code=404, detail=f"Folder not found: {params.folder_id}")
    item = CanvasItem(
        folder_id=params.folder_id,
        kind=CanvasItemKind.set,
        text=params.label.strip(),
        payload={"set_kind": params.set_kind.strip(), "color": params.color},
    )
    db.save(item)
    spec = ChangeSpec(
        domains=["canvas"], target_ids=[item.id], before=None,
        after={"item": {"id": item.id, "folder_id": item.folder_id}}, emit_type="canvas.item.created",
    )
    return {"set_id": item.id}, spec


class SetRenameParams(BaseModel):
    model_config = ConfigDict(extra="forbid")

    set_id: str
    label: str


@action(
    "set.rename",
    SetRenameParams,
    domains=["canvas"],
    undoable=True,
    invert=lambda before, after, ctx: ("set.rename", {"set_id": after["set_id"], "label": before["label"]})
    if before and after else None,
)
def _action_set_rename(db: Database, params: SetRenameParams, ctx: ActionContext):
    if not params.label.strip():
        raise HTTPException(status_code=422, detail="a set needs a label")
    item = _live_set(db, params.set_id)
    before = {"label": item.text}
    item.text = params.label.strip()
    item.updated_at = utc_now()
    db.save(item)
    spec = ChangeSpec(
        domains=["canvas"], target_ids=[item.id], before=before,
        after={"set_id": item.id, "label": item.text}, emit_type="canvas.item.updated",
    )
    return {"set_id": item.id, "label": item.text}, spec


class SetDeleteParams(BaseModel):
    model_config = ConfigDict(extra="forbid")

    set_id: str


@action(
    "set.delete",
    SetDeleteParams,
    domains=["canvas"],
    # The membership links are withdrawn with the set; undoing would need their ids carried in the audit row.
    undoable=False,
)
def _action_set_delete(db: Database, params: SetDeleteParams, ctx: ActionContext):
    """Delete a set and withdraw its `member_of` links. The members are untouched."""
    item = _live_set(db, params.set_id)
    now = utc_now()
    for link in db.query(TypedLink, to_id=item.id, link_type="member_of"):
        if link.deleted_at is None:
            link.deleted_at = now
            db.save(link)
    db.delete(item)
    spec = ChangeSpec(
        domains=["canvas"], target_ids=[item.id], before={"item": {"id": item.id, "folder_id": item.folder_id}},
        after={"set_id": item.id, "deleted": True}, emit_type="canvas.item.deleted",
    )
    return {"set_id": item.id, "deleted": True}, spec


# ---------------------------------------------------------------------------
# Item orders
# ---------------------------------------------------------------------------


def _owner_document_id(db: Database, owner_kind: str, owner_id: str) -> str:
    """The document node an order's owner lives on (access follows it)."""
    if owner_kind not in ORDER_OWNER_KINDS:
        raise HTTPException(status_code=422, detail=f"an order belongs to one of {', '.join(ORDER_OWNER_KINDS)}")
    if owner_kind == "set":
        return _live_set(db, owner_id).folder_id
    doc = db.get(Document, owner_id)
    if doc is None:
        raise HTTPException(status_code=404, detail=f"Document not found: {owner_id}")
    if getattr(doc.doc_type, "value", doc.doc_type) != owner_kind:
        raise HTTPException(status_code=422, detail=f"{owner_id} is not a {owner_kind}")
    return doc.id


def _item_order(db: Database, order_id: str) -> ReadingOrder:
    order = _live_order(db, order_id)
    if order.owner_kind is None:
        raise HTTPException(status_code=422, detail=f"{order_id} is an order of segments, not of items")
    return order


class ItemOrderCreateParams(BaseModel):
    model_config = ConfigDict(extra="forbid")

    owner_kind: str
    owner_id: str
    name: str
    #: `physical`, `chronological`, `as-read` or a project's own term.
    kind: str = "as-read"
    certainty: Optional[float] = None


@action(
    "item_order.create",
    ItemOrderCreateParams,
    domains=["reading_order"],
    undoable=True,
    invert=lambda before, after, ctx: ("reading_order.delete", {"order_id": after["order_id"]}) if after else None,
)
def _action_item_order_create(db: Database, params: ItemOrderCreateParams, ctx: ActionContext):
    """A named order over pages and documents (`canvas-organize.order.items`)."""
    if not params.name.strip() or not params.kind.strip():
        raise HTTPException(status_code=422, detail="an order needs a name and a kind")
    if params.name.strip().casefold() == AS_FILED:
        raise HTTPException(
            status_code=422,
            detail="As Filed is the library's own order and is never stored; pick another name",
        )
    document_id = _owner_document_id(db, params.owner_kind, params.owner_id)
    order = ReadingOrder(
        document_id=document_id, owner_kind=params.owner_kind, owner_id=params.owner_id,
        name=params.name.strip(), kind=params.kind.strip(), provenance_kind=provenance_kind_from_ctx(ctx),
        created_by=ctx.actor or None, certainty=params.certainty,
    )
    db.save(order)
    spec = ChangeSpec(
        domains=["reading_order"], target_ids=[order.id], before=None,
        after={"order_id": order.id, "entries": 0}, emit_type="reading_order.created",
        document_ids=[document_id],
    )
    return {"order_id": order.id}, spec


class ItemOrderPlaceParams(BaseModel):
    model_config = ConfigDict(extra="forbid")

    order_id: str
    item_id: str
    after_entry_id: Optional[str] = None
    at_end: bool = False


def _invert_item_place(before, after, ctx: ActionContext):
    entry_id = (after or {}).get("entry_id")
    if not entry_id:
        return None
    if not before or before.get("position") is None:
        return ("item_order.remove", {"entry_id": entry_id})
    return ("reading_order.restore_place", {
        "entry_id": entry_id, "position": before["position"], "parent_entry_id": None})


@action(
    "item_order.place",
    ItemOrderPlaceParams,
    domains=["reading_order"],
    undoable=True,
    invert=_invert_item_place,
)
def _action_item_order_place(db: Database, params: ItemOrderPlaceParams, ctx: ActionContext):
    """Put one page or document at one place in an order, writing ONE row (the midpoint of its neighbours)."""
    order = _item_order(db, params.order_id)
    doc = db.get(Document, params.item_id)
    if doc is None:
        raise HTTPException(status_code=404, detail=f"Document not found: {params.item_id}")
    doc_type = getattr(doc.doc_type, "value", doc.doc_type)
    if doc_type not in ORDERED_ITEM_TYPES:
        raise HTTPException(
            status_code=422, detail=f"{params.item_id} is a {doc_type}; an order holds {', '.join(ORDERED_ITEM_TYPES)}")

    existing = next((r for r in db.query(ReadingOrderEntry, order_id=order.id) if r.item_id == doc.id), None)
    siblings = [r for r in entries_in_sequence(db, order.id) if existing is None or r.id != existing.id]
    anchor = len(siblings) - 1 if params.at_end else -1
    if params.after_entry_id is not None:
        anchor = next((i for i, r in enumerate(siblings) if r.id == params.after_entry_id), -1)
        if anchor == -1:
            raise HTTPException(
                status_code=404, detail=f"after_entry_id {params.after_entry_id} is not an entry of order {order.id}")
    previous = siblings[anchor].position if anchor >= 0 else None
    following = siblings[anchor + 1].position if anchor + 1 < len(siblings) else None
    try:
        position = midpoint(order.id, previous, following)
    except OrderNeedsRenumbering as refusal:
        raise HTTPException(status_code=422, detail=str(refusal)) from refusal

    before_state = {"entry_id": existing.id, "position": existing.position} if existing else None
    if existing is not None:
        existing.position = position
        existing.version += 1
        entry = existing
    else:
        entry = ReadingOrderEntry(order_id=order.id, item_id=doc.id, position=position)
    db.save(entry)
    spec = ChangeSpec(
        domains=["reading_order"], target_ids=[entry.id], before=before_state,
        after={"entry_id": entry.id, "position": entry.position, "order_id": order.id},
        emit_type="reading_order.changed", document_ids=[order.document_id],
    )
    return {"entry_id": entry.id, "position": entry.position, "version": entry.version}, spec


class ItemOrderRemoveParams(BaseModel):
    model_config = ConfigDict(extra="forbid")

    entry_id: str


@action(
    "item_order.remove",
    ItemOrderRemoveParams,
    domains=["reading_order"],
    undoable=True,
    invert=lambda before, after, ctx: ("reading_order.restore_place", {
        "entry_id": before["entry_id"], "position": before["position"], "parent_entry_id": None,
        "order_id": before["order_id"], "item_id": before["item_id"]}) if before else None,
)
def _action_item_order_remove(db: Database, params: ItemOrderRemoveParams, ctx: ActionContext):
    """Take one item out of an order. The item is untouched."""
    entry = db.get(ReadingOrderEntry, params.entry_id)
    if entry is None or entry.item_id is None:
        raise HTTPException(status_code=404, detail=f"Item entry not found: {params.entry_id}")
    order = _item_order(db, entry.order_id)
    before = {"entry_id": entry.id, "order_id": entry.order_id, "item_id": entry.item_id, "position": entry.position}
    db.delete(entry)
    spec = ChangeSpec(
        domains=["reading_order"], target_ids=[entry.id], before=before,
        after={"entry_id": entry.id, "removed": True}, emit_type="reading_order.changed",
        document_ids=[order.document_id],
    )
    return {"entry_id": entry.id, "removed": True}, spec


class ItemOrderDeleteParams(BaseModel):
    model_config = ConfigDict(extra="forbid")

    order_id: str


@action(
    "item_order.delete",
    ItemOrderDeleteParams,
    domains=["reading_order"],
    undoable=True,
    invert=lambda before, after, ctx: ("reading_order.restore", {"order_id": after["order_id"]}) if after else None,
)
def _action_item_order_delete(db: Database, params: ItemOrderDeleteParams, ctx: ActionContext):
    """Soft-delete an item order; its entries stay so restoring brings the whole claim back."""
    order = _item_order(db, params.order_id)
    order.deleted_at = utc_now()
    db.save(order)
    spec = ChangeSpec(
        domains=["reading_order"], target_ids=[order.id], before={"order_id": order.id, "deleted": False},
        after={"order_id": order.id, "deleted": True}, emit_type="reading_order.deleted",
        document_ids=[order.document_id],
    )
    return {"order_id": order.id, "deleted": True}, spec


# ---------------------------------------------------------------------------
# The filed order, and one listing for a scope
# ---------------------------------------------------------------------------


def filed_order(db: Database, folder_id: str) -> list[str]:
    """The ids filed directly in a folder, in the library's own order. Never stored, never copied into an
    order record (`canvas-organize.order.filed-is-kept`)."""
    rows = [d for d in db.query(Document, parent_id=folder_id) if getattr(d, "deleted_at", None) is None]
    return [d.id for d in sorted(rows, key=in_folder_order)]


class RelationRead(BaseModel):
    """Links between two ends, a segment's rolled up to its page, with how many were folded in."""

    from_kind: str
    from_id: str
    to_kind: str
    to_id: str
    link_type: str
    count: int
    rolled_up: bool
    link_ids: list[str]


class SetRead(BaseModel):
    id: str
    label: str
    set_kind: str
    color: Optional[str] = None
    folder_id: str
    member_ids: list[str]


class OrderRead(BaseModel):
    id: str
    name: str
    kind: str
    owner_kind: str
    owner_id: str
    entry_count: int


class ScopeRelationsResponse(BaseModel):
    folder_id: str
    links: list[RelationRead]
    #: Every rolled-up relation in the scope, so a client can page.
    total: int
    sets: list[SetRead]
    orders: list[OrderRead]


#: Link ids kept on one rolled-up row; the count says how many there were.
_ROLLED_IDS_CAP = 20


def _scope_document_ids(db: Database, folder_id: str) -> set[str]:
    if db.get(Document, folder_id) is None:
        raise HTTPException(status_code=404, detail=f"Folder not found: {folder_id}")
    scope = {folder_id}
    frontier = [folder_id]
    while frontier:
        children = db.query_in(Document, "parent_id", frontier)
        frontier = [c.id for c in children if c.id not in scope]
        scope.update(frontier)
    return scope


def _segment_pages(db: Database, column: str, values, *, live_only: bool = True) -> dict[str, str]:
    """Segment id -> page id for the segments whose `column` is in `values`: two columns, not whole rows."""
    if column not in ("id", "document_id"):
        raise ValueError(f"not a segment lookup column: {column}")
    table = db._sql_table_name(Segment)
    db._ensure_table(Segment)
    ids = sorted(set(values))
    out: dict[str, str] = {}
    for start in range(0, len(ids), 500):
        chunk = ids[start: start + 500]
        marks = ",".join(f"$v{i}" for i in range(len(chunk)))
        live = " AND deleted_at IS NULL" if live_only else ""
        rows = db.execute_fetchall(
            f"SELECT id, document_id FROM {table} WHERE {column} IN ({marks}){live}",
            {f"v{i}": v for i, v in enumerate(chunk)})
        out.update((seg_id, page) for seg_id, page in rows)
    return out


def relations_in_scope(db: Database, folder_id: str, *, limit: int, offset: int) -> ScopeRelationsResponse:
    """Every link, set and order whose ends are in a folder's scope (the folder and what is filed under it),
    paged. A link whose end is a segment is reported against that segment's page."""
    scope = _scope_document_ids(db, folder_id)
    scope_items = {i.id: i for i in db.query_in(CanvasItem, "folder_id", scope)}
    segment_page = _segment_pages(db, "document_id", scope)
    ends = scope | set(scope_items) | set(segment_page)
    seen: dict[str, TypedLink] = {}
    for column in ("from_id", "to_id"):
        for link in db.query_in(TypedLink, column, ends):
            if link.deleted_at is None:
                seen[link.id] = link

    segment_pages: dict[str, str | None] = dict(segment_page)
    outside = {
        end_id
        for link in seen.values()
        for kind, end_id in ((link.from_kind, link.from_id), (link.to_kind, link.to_id))
        if kind == "segment" and end_id not in segment_pages
    }
    if outside:
        found = _segment_pages(db, "id", outside, live_only=False)
        segment_pages.update({end_id: found.get(end_id) for end_id in outside})

    def resolve(kind: str, end_id: str) -> tuple[str, str, bool]:
        if kind == "segment":
            page = segment_pages[end_id]
            return ("document", page, True) if page else (kind, end_id, False)
        return kind, end_id, False

    rolled: dict[tuple, RelationRead] = {}
    for link in sorted(seen.values(), key=lambda row: row.id):
        from_kind, from_id, from_rolled = resolve(link.from_kind, link.from_id)
        to_kind, to_id, to_rolled = resolve(link.to_kind, link.to_id)
        key = (from_kind, from_id, to_kind, to_id, link.link_type)
        row = rolled.get(key)
        if row is None:
            row = rolled[key] = RelationRead(
                from_kind=from_kind, from_id=from_id, to_kind=to_kind, to_id=to_id, link_type=link.link_type,
                count=0, rolled_up=False, link_ids=[])
        row.count += 1
        row.rolled_up = row.rolled_up or from_rolled or to_rolled
        if len(row.link_ids) < _ROLLED_IDS_CAP:
            row.link_ids.append(link.id)
    ordered = sorted(rolled.values(), key=lambda r: (r.link_type, r.from_id, r.to_id))

    members: dict[str, list[str]] = {}
    set_ids = [i for i, item in scope_items.items() if item.kind == CanvasItemKind.set]
    for link in db.query_in(TypedLink, "to_id", set_ids):
        if link.link_type == "member_of" and link.deleted_at is None:
            members.setdefault(link.to_id, []).append(link.from_id)
    sets = [
        SetRead(
            id=i, label=scope_items[i].text, set_kind=scope_items[i].payload.get("set_kind", ""),
            color=scope_items[i].payload.get("color"), folder_id=scope_items[i].folder_id,
            member_ids=sorted(members.get(i, [])))
        for i in sorted(set_ids)
    ]
    order_rows = [
        o for o in sorted(db.query_in(ReadingOrder, "document_id", scope), key=lambda o: o.id)
        if o.owner_kind is not None and o.deleted_at is None
    ]
    entry_counts: dict[str, int] = {}
    for entry in db.query_in(ReadingOrderEntry, "order_id", [o.id for o in order_rows]):
        entry_counts[entry.order_id] = entry_counts.get(entry.order_id, 0) + 1
    orders = [
        OrderRead(
            id=o.id, name=o.name, kind=o.kind, owner_kind=o.owner_kind, owner_id=o.owner_id,
            entry_count=entry_counts.get(o.id, 0))
        for o in order_rows
    ]
    return ScopeRelationsResponse(
        folder_id=folder_id, links=ordered[offset: offset + limit], total=len(ordered), sets=sets, orders=orders)


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------


def _invoke(db: Database, name: str, params: dict, ctx: ActionContext) -> dict:
    return registry.invoke(db, name, params, ctx).result


@router.get("/folders/{folder_id}/relations", response_model=ScopeRelationsResponse)
async def folder_relations(
    folder_id: str,
    limit: int = Query(200, ge=1, le=1000),
    offset: int = Query(0, ge=0),
    db: Database = Depends(get_library_database),
) -> ScopeRelationsResponse:
    """`GET /api/organize/folders/{id}/relations` — every link, set and order in a folder's scope, paged."""
    return relations_in_scope(db, folder_id, limit=limit, offset=offset)


@router.get("/folders/{folder_id}/filed-order", response_model=list[str])
async def folder_filed_order(folder_id: str, db: Database = Depends(get_library_database)) -> list[str]:
    """`GET /api/organize/folders/{id}/filed-order` — As Filed: the library's own order, never stored."""
    if db.get(Document, folder_id) is None:
        raise HTTPException(status_code=404, detail=f"Folder not found: {folder_id}")
    return filed_order(db, folder_id)


@router.post("/sets", response_model=dict)
async def create_set(
    body: SetCreateParams, db: Database = Depends(get_library_database_for_write),
    ctx: ActionContext = Depends(action_context),
) -> dict:
    return _invoke(db, "set.create", body.model_dump(), ctx)


@router.patch("/sets/{set_id}", response_model=dict)
async def rename_set(
    set_id: str, label: str = Query(...), db: Database = Depends(get_library_database_for_write),
    ctx: ActionContext = Depends(action_context),
) -> dict:
    return _invoke(db, "set.rename", {"set_id": set_id, "label": label}, ctx)


@router.delete("/sets/{set_id}", response_model=dict)
async def delete_set(
    set_id: str, db: Database = Depends(get_library_database_for_write),
    ctx: ActionContext = Depends(action_context),
) -> dict:
    return _invoke(db, "set.delete", {"set_id": set_id}, ctx)


@router.post("/orders", response_model=dict)
async def create_item_order(
    body: ItemOrderCreateParams, db: Database = Depends(get_library_database_for_write),
    ctx: ActionContext = Depends(action_context),
) -> dict:
    return _invoke(db, "item_order.create", body.model_dump(), ctx)


@router.post("/orders/{order_id}/place", response_model=dict)
async def place_in_item_order(
    order_id: str, item_id: str = Query(...), after_entry_id: Optional[str] = Query(None),
    at_end: bool = Query(False), db: Database = Depends(get_library_database_for_write),
    ctx: ActionContext = Depends(action_context),
) -> dict:
    return _invoke(db, "item_order.place", {
        "order_id": order_id, "item_id": item_id, "after_entry_id": after_entry_id, "at_end": at_end}, ctx)


@router.delete("/orders/entries/{entry_id}", response_model=dict)
async def remove_from_item_order(
    entry_id: str, db: Database = Depends(get_library_database_for_write),
    ctx: ActionContext = Depends(action_context),
) -> dict:
    return _invoke(db, "item_order.remove", {"entry_id": entry_id}, ctx)


@router.delete("/orders/{order_id}", response_model=dict)
async def delete_item_order(
    order_id: str, db: Database = Depends(get_library_database_for_write),
    ctx: ActionContext = Depends(action_context),
) -> dict:
    return _invoke(db, "item_order.delete", {"order_id": order_id}, ctx)
