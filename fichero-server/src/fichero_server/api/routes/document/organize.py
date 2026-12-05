"""Canvas organize, Stage 1.2 (#4192, #5548, #4639): sets, item orders, the filed order, one listing for a scope.

Spec: docs/contributor_manual/specs/ui/canvas-organize.md, section A.

Nothing here is a new table. A set is a `CanvasItem` of kind `set` whose members are `member_of` typed
links (add and remove are `typed_link.create` and `typed_link.delete`); an item order is a
`ReadingOrder` that has an owner (`owner_kind`) and entries that name an item (`ReadingOrderEntry.item_id`),
so one renumbering rule and one position rule serve both. No action here writes a document's
`parent_id`, `sort_order` or `sequence`: As Filed is read from the library's own sort order.
"""

from __future__ import annotations

from typing import Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel, ConfigDict, Field

from fichero_server.actions.registry import ActionContext, ChangeSpec, action, registry
from fichero_server.api.auth import action_context
from fichero_server.api.main import (
    claim_visible,
    document_reader,
    entity_visible,
    get_library_database,
    get_library_database_for_write,
    optional_library_path,
    readable_documents,
    write_check,
)
from fichero_server.api.library_header import require_library_path
from fichero_server.api.routes.document.reading_orders import _live_order, entries_in_sequence
from fichero_server.api.routes.document.segments import provenance_kind_from_ctx
from fichero_server.core.naturalsort import in_folder_order
from fichero_server.core.timeutil import utc_now
from fichero_server.db import Database
from fichero_server.models import Document, Segment
from fichero_server.models.canvas import CanvasItem, CanvasItemKind
from fichero_server.models.knowledge import KnowledgeClaim, KnowledgeEntity, Note
from fichero_server.models.reading_orders import (
    OrderNeedsRenumbering,
    ReadingOrder,
    ReadingOrderEntry,
    ReadingOrderKind,
    midpoint,
)
from fichero_server.models.typed_links import TypedLink
from fichero_server.security import authz

router = APIRouter(prefix="/organize")

#: What an item order may belong to, and what an item in it may be.
OrderOwnerKind = Literal["set", "group", "folder"]
ORDERED_ITEM_TYPES: tuple[str, ...] = ("page", "file", "group")

#: Caps on what a person types; each lands in the audit chain, which nothing purges.
_LABEL_MAX = 200
_KIND_MAX = 64
_COLOR_MAX = 32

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
    label: str = Field(max_length=_LABEL_MAX)
    set_kind: str = Field(max_length=_KIND_MAX)
    color: Optional[str] = Field(default=None, max_length=_COLOR_MAX)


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


class SetRenameBody(BaseModel):
    model_config = ConfigDict(extra="forbid")

    label: str = Field(max_length=_LABEL_MAX)


class SetRenameParams(SetRenameBody):
    set_id: str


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


def _owner_document_id(db: Database, owner_kind: OrderOwnerKind, owner_id: str) -> str:
    """The document node an order's owner lives on (access follows it)."""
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

    owner_kind: OrderOwnerKind
    owner_id: str
    name: str = Field(max_length=_LABEL_MAX)
    #: `physical`, `chronological`, `as-read` or a project's own term.
    kind: str = Field(default="as-read", max_length=_KIND_MAX)
    certainty: Optional[float] = Field(default=None, ge=0, le=1)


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
    if params.kind.strip() == ReadingOrderKind.flow.value:
        raise HTTPException(
            status_code=422,
            detail="a flow follows text from one line to the next, so it cannot order items; pick another kind",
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


class ItemOrderPlaceBody(BaseModel):
    model_config = ConfigDict(extra="forbid")

    item_id: str
    after_entry_id: Optional[str] = None
    at_end: bool = False


class ItemOrderPlaceParams(ItemOrderPlaceBody):
    order_id: str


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
    # ponytail: the natural name key is computed in Python, so every child's sort fields are read; a stored
    # sort key would let SQL page it.
    rows = db.query_fields(Document, ("id", "sort_order", "sequence", "name"), parent_id=folder_id, deleted_at=None)
    return [d.id for d in sorted(rows, key=in_folder_order)]


class FiledOrderResponse(BaseModel):
    folder_id: str
    ids: list[str]
    #: How many items filed in the folder the caller may read, so a client can page.
    total: int
    #: Items filed there that the caller may not read, left out (#5135/#5180).
    withheld: int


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
    member_count: int
    #: The first `_ROLLED_IDS_CAP` members by id; every membership is also a `member_of` row in `links`.
    member_ids: list[str]


class OrderRead(BaseModel):
    id: str
    name: str
    kind: str
    owner_kind: str
    owner_id: str
    entry_count: int


class ScopeRelationsResponse(BaseModel):
    """One page of each list: `limit` and `offset` apply to links, sets and orders alike."""

    folder_id: str
    links: list[RelationRead]
    #: Every rolled-up relation in the scope, so a client can page.
    total: int
    sets: list[SetRead]
    sets_total: int
    orders: list[OrderRead]
    orders_total: int
    #: Links, sets, orders and set member ids on this page left out because an end is on a page the caller may
    #: not read (#5135/#5180). The `*total` counts are taken before that filter.
    withheld: int


#: Link ids kept on one rolled-up row, and member ids on one set; the count says how many there were.
_ROLLED_IDS_CAP = 20


def relations_in_scope(db: Database, folder_id: str, *, limit: int, offset: int) -> ScopeRelationsResponse:
    """Every link, set and order whose ends are in a folder's scope (the folder and what is filed under it),
    paged. A link whose end is a segment is reported against that segment's page."""
    if db.get(Document, folder_id) is None:
        raise HTTPException(status_code=404, detail=f"Folder not found: {folder_id}")
    rows, total = db.scope_link_rows(folder_id, limit=limit, offset=offset, ids_cap=_ROLLED_IDS_CAP)
    links = [
        RelationRead(from_kind=fk, from_id=fid, to_kind=tk, to_id=tid, link_type=link_type,
                     count=n, rolled_up=bool(rolled), link_ids=ids)
        for fk, fid, tk, tid, link_type, n, rolled, ids in rows
    ]
    set_rows, sets_total = db.scope_set_rows(folder_id, limit=limit, offset=offset, ids_cap=_ROLLED_IDS_CAP)
    sets = [
        SetRead(id=item.id, label=item.text, set_kind=item.payload.get("set_kind", ""),
                color=item.payload.get("color"), folder_id=item.folder_id,
                member_count=n, member_ids=ids)
        for item, n, ids in set_rows
    ]
    order_rows, orders_total = db.scope_order_rows(folder_id, limit=limit, offset=offset)
    orders = [
        OrderRead(id=oid, name=name, kind=kind, owner_kind=owner_kind, owner_id=owner_id, entry_count=n)
        for oid, name, kind, owner_kind, owner_id, n in order_rows
    ]
    return ScopeRelationsResponse(
        folder_id=folder_id, links=links, total=total, sets=sets, sets_total=sets_total,
        orders=orders, orders_total=orders_total, withheld=0)


def _denied(db: Database, request: Request | None, library_path: str | None, ids) -> set[str]:
    """Of ``ids``, those on a page the caller may not read (#5135/#5180). A document itself, a segment's page and a
    canvas item's folder, and a note's page or folder, are read in batches; a claim and an entity in two more, hidden as `claim_visible` and
    `entity_visible` hide them (#6320). Only an id none of those match goes to `authz._owning_document`, one at a time."""
    may_read = document_reader(request, library_path)
    if may_read is None:
        return set()  # every document is readable to this caller
    ids = {i for i in ids if i}
    # A note is read as its page or folder is (before the document batch, which would take a note's own row for a page).
    page = {n.id: n.page_id or n.folder_id for n in db.query_fields_in(Note, ("id", "page_id", "folder_id"), "id", ids)
            if n.page_id or n.folder_id}
    page |= {row.id: row.id for row in db.query_fields_in(Document, ("id",), "id", ids - page.keys())}
    page |= {row.id: row.document_id
             for row in db.query_fields_in(Segment, ("id", "document_id"), "id", ids - page.keys())}
    page |= {row.id: row.folder_id
             for row in db.query_fields_in(CanvasItem, ("id", "folder_id"), "id", ids - page.keys())}
    rest = ids - page.keys()
    claims = db.query_fields_in(KnowledgeClaim, ("id", "source_document_id"), "id", rest)
    entities = db.query_fields_in(KnowledgeEntity, ("id", "source_document_ids"), "id", rest)
    hidden = {c.id for c in claims if not claim_visible(may_read, c)} | {
        e.id for e in entities if not entity_visible(may_read, e)}
    rest -= hidden | {c.id for c in claims} | {e.id for e in entities}
    for item_id in rest:  # whatever is still unmatched, resolved one id at a time
        page[item_id] = authz._owning_document(db, item_id)
    readable = set(readable_documents(request, library_path, sorted({p for p in page.values() if p})))
    return hidden | {item_id for item_id, p in page.items() if p and p not in readable}


def _withhold(db: Database, request: Request | None, library_path: str | None,
              found: ScopeRelationsResponse) -> ScopeRelationsResponse:
    """``found`` without what sits on a page the caller may not read, counted in ``withheld``."""
    denied = _denied(db, request, library_path, {
        *(end for r in found.links for end in (r.from_id, r.to_id)),
        *(s.id for s in found.sets), *(m for s in found.sets for m in s.member_ids),
        *(o.owner_id for o in found.orders)})
    links = [r for r in found.links if r.from_id not in denied and r.to_id not in denied]
    sets = [s.model_copy(update={"member_ids": [m for m in s.member_ids if m not in denied]})
            for s in found.sets if s.id not in denied]
    orders = [o for o in found.orders if o.owner_id not in denied]
    withheld = (len(found.links) - len(links) + len(found.sets) - len(sets) + len(found.orders) - len(orders)
                + sum(len(s.member_ids) for s in found.sets if s.id not in denied)
                - sum(len(s.member_ids) for s in sets))
    return found.model_copy(update={"links": links, "sets": sets, "orders": orders, "withheld": withheld})


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------


def _invoke(db: Database, name: str, params: dict, ctx: ActionContext) -> dict:
    return registry.invoke(db, name, params, ctx).result


@router.get("/folders/{folder_id}/relations", response_model=ScopeRelationsResponse)
async def folder_relations(
    folder_id: str,
    request: Request,
    limit: int = Query(200, ge=1, le=1000),
    offset: int = Query(0, ge=0),
    x_fichero_library_path: str | None = Depends(optional_library_path),
    db: Database = Depends(get_library_database),
) -> ScopeRelationsResponse:
    """`GET /api/organize/folders/{id}/relations` — every link, set and order in a folder's scope, paged; what sits
    on a page the caller may not read is left out and counted in `withheld`."""
    found = relations_in_scope(db, folder_id, limit=limit, offset=offset)
    return _withhold(db, request, x_fichero_library_path, found)


@router.get("/folders/{folder_id}/filed-order", response_model=FiledOrderResponse)
async def folder_filed_order(
    folder_id: str,
    request: Request,
    limit: int = Query(200, ge=1, le=1000),
    offset: int = Query(0, ge=0),
    x_fichero_library_path: str | None = Depends(optional_library_path),
    db: Database = Depends(get_library_database),
) -> FiledOrderResponse:
    """`GET /api/organize/folders/{id}/filed-order` — As Filed: the library's own order, never stored, paged; an
    item the caller may not read is left out and counted in `withheld`."""
    if db.get(Document, folder_id) is None:
        raise HTTPException(status_code=404, detail=f"Folder not found: {folder_id}")
    ids = filed_order(db, folder_id)
    kept = readable_documents(request, x_fichero_library_path, ids)
    return FiledOrderResponse(folder_id=folder_id, ids=kept[offset:offset + limit], total=len(kept),
                              withheld=len(ids) - len(kept))


class ItemEntryRead(BaseModel):
    id: str
    item_id: str
    position: float
    version: int


class ItemEntryListResponse(BaseModel):
    order_id: str
    entries: list[ItemEntryRead]
    #: Every entry in the order the caller may read, so a client can page.
    total: int
    #: Entries whose item is on a page the caller may not read, left out (#5135/#5180).
    withheld: int


@router.get("/orders/{order_id}/entries", response_model=ItemEntryListResponse)
async def item_order_entries(
    order_id: str,
    request: Request,
    limit: int = Query(200, ge=1, le=1000),
    offset: int = Query(0, ge=0),
    x_fichero_library_path: str | None = Depends(optional_library_path),
    db: Database = Depends(get_library_database),
) -> ItemEntryListResponse:
    """`GET /api/organize/orders/{id}/entries` — an item order's entries in its own order, paged; an entry whose
    item the caller may not read is left out and counted in `withheld`."""
    _item_order(db, order_id)
    # ponytail: sorted in Python over the entries' four fields; an ORDER BY ... LIMIT read pages it in SQL.
    rows = sorted(
        db.query_fields(ReadingOrderEntry, ("id", "item_id", "position", "version"), order_id=order_id),
        key=lambda r: (r.position, r.id))
    denied = _denied(db, request, x_fichero_library_path, {r.item_id for r in rows})
    kept = [r for r in rows if r.item_id not in denied]
    return ItemEntryListResponse(
        order_id=order_id, total=len(kept), withheld=len(rows) - len(kept),
        entries=[ItemEntryRead(**vars(r)) for r in kept[offset:offset + limit]])


class SetCreated(BaseModel):
    set_id: str


class SetRenamed(BaseModel):
    set_id: str
    label: str


class SetDeleted(BaseModel):
    set_id: str
    deleted: bool


class OrderCreated(BaseModel):
    order_id: str


class EntryPlaced(BaseModel):
    entry_id: str
    position: float
    version: int


class EntryRemoved(BaseModel):
    entry_id: str
    removed: bool


class OrderDeleted(BaseModel):
    order_id: str
    deleted: bool


@router.post("/sets", response_model=SetCreated)
async def create_set(
    body: SetCreateParams, http: Request, db: Database = Depends(get_library_database_for_write),
    ctx: ActionContext = Depends(action_context), library_path: str = Depends(require_library_path),
) -> SetCreated:
    # The folder the body names is where the set lands: the caller must write there (a denied page on a write, #4192).
    await write_check(http, library_path, db, [body.folder_id], deep=False)
    return SetCreated(**_invoke(db, "set.create", body.model_dump(), ctx))


@router.patch("/sets/{set_id}", response_model=SetRenamed)
async def rename_set(
    set_id: str, body: SetRenameBody, db: Database = Depends(get_library_database_for_write),
    ctx: ActionContext = Depends(action_context),
) -> SetRenamed:
    return SetRenamed(**_invoke(db, "set.rename", {"set_id": set_id, **body.model_dump()}, ctx))


@router.delete("/sets/{set_id}", response_model=SetDeleted)
async def delete_set(
    set_id: str, db: Database = Depends(get_library_database_for_write),
    ctx: ActionContext = Depends(action_context),
) -> SetDeleted:
    return SetDeleted(**_invoke(db, "set.delete", {"set_id": set_id}, ctx))


@router.post("/orders", response_model=OrderCreated)
async def create_item_order(
    body: ItemOrderCreateParams, http: Request, db: Database = Depends(get_library_database_for_write),
    ctx: ActionContext = Depends(action_context), library_path: str = Depends(require_library_path),
) -> OrderCreated:
    # The order lives on its owner's document (a set's folder): the caller must write there.
    await write_check(http, library_path, db, [_owner_document_id(db, body.owner_kind, body.owner_id)], deep=False)
    return OrderCreated(**_invoke(db, "item_order.create", body.model_dump(), ctx))


@router.post("/orders/{order_id}/place", response_model=EntryPlaced)
async def place_in_item_order(
    order_id: str, body: ItemOrderPlaceBody, http: Request, db: Database = Depends(get_library_database_for_write),
    ctx: ActionContext = Depends(action_context), library_path: str = Depends(require_library_path),
) -> EntryPlaced:
    # The order is checked by its path id; the item the body puts in it is a page the caller must write too.
    await write_check(http, library_path, db, [body.item_id], deep=False)
    return EntryPlaced(**_invoke(db, "item_order.place", {"order_id": order_id, **body.model_dump()}, ctx))


@router.delete("/orders/entries/{entry_id}", response_model=EntryRemoved)
async def remove_from_item_order(
    entry_id: str, db: Database = Depends(get_library_database_for_write),
    ctx: ActionContext = Depends(action_context),
) -> EntryRemoved:
    return EntryRemoved(**_invoke(db, "item_order.remove", {"entry_id": entry_id}, ctx))


@router.delete("/orders/{order_id}", response_model=OrderDeleted)
async def delete_item_order(
    order_id: str, db: Database = Depends(get_library_database_for_write),
    ctx: ActionContext = Depends(action_context),
) -> OrderDeleted:
    return OrderDeleted(**_invoke(db, "item_order.delete", {"order_id": order_id}, ctx))
