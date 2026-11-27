"""Canvas organize, Stage 1 (docs/contributor_manual/specs/ui/canvas-organize.md, section A)."""
from __future__ import annotations

from fichero_server.actions.registry import ActionContext, registry
from fichero_server.models import DocType, Document, FileType, Segment, Status
from fichero_server.models.anchors import SourceAnchor
from fichero_server.models.knowledge import ProvenanceKind
from fichero_server.models.segments import SegmentPass


EIGHT = ("joins", "verso_of", "encloses", "copy_of", "draft_of", "stacked_on", "belongs_in", "member_of")


def _person() -> ActionContext:
    return ActionContext(actor="historian", is_bootstrap=True)


def _doc(db, doc_type: DocType, name: str = "d") -> Document:
    row = Document(name=name, doc_type=doc_type, file_type=FileType.image, path=f"/p/{name}", status=Status.completed)
    db.save(row)
    return row


def _link(db, one, other, link_type, from_kind="document", to_kind="document", **extra):
    return registry.invoke(
        db, "typed_link.create",
        {"from_id": one.id, "to_id": other.id, "link_type": link_type,
         "from_kind": from_kind, "to_kind": to_kind, **extra},
        _person(),
    ).result


def _person() -> ActionContext:
    return ActionContext(actor="historian", is_bootstrap=True)


def _run(db, action, params):
    return registry.invoke(db, action, params, _person()).result


def _node(db, doc_type, name, parent=None, sort_order=0, sequence=None) -> Document:
    row = Document(name=name, doc_type=doc_type, file_type=FileType.image, path=f"/p/{name}",
                   status=Status.completed, parent_id=parent, sort_order=sort_order, sequence=sequence)
    db.save(row)
    return row


def _two_folders(db):
    one, two = _node(db, DocType.folder, "box 1"), _node(db, DocType.folder, "box 2")
    a = _node(db, DocType.page, "a", one.id, sort_order=3, sequence=1)
    b = _node(db, DocType.page, "b", two.id, sort_order=7, sequence=2)
    return one, two, a, b


def _filed(db, *ids):
    return {i: (d.parent_id, d.sort_order, d.sequence) for i in ids if (d := db.get(Document, i))}


def _add(db, member, set_id):
    return _run(db, "typed_link.create", {"from_id": member.id, "to_id": set_id, "link_type": "member_of",
                                          "from_kind": "document", "to_kind": "canvas_item"})


def _order(db, folder, name="Postmarks", kind="chronological"):
    return _run(db, "item_order.create",
                {"owner_kind": "folder", "owner_id": folder.id, "name": name, "kind": kind, "certainty": 0.7})


def _segment(db, doc, y):
    pass_row = next(iter(db.query(SegmentPass, document_id=doc.id)), None)
    if pass_row is None:
        pass_row = SegmentPass(document_id=doc.id, name="hand", provenance_kind=ProvenanceKind.human)
        db.save(pass_row)
    row = Segment(document_id=doc.id, pass_id=pass_row.id, kind="line", doc_kind=f"{doc.id}:line",
                  anchor=SourceAnchor(document_id=doc.id, rect=[0.1, y, 0.4, 0.04]),
                  bbox_x=0.1, bbox_y=y, bbox_w=0.4, bbox_h=0.04, tile="", provenance_kind=ProvenanceKind.human)
    db.save(row)
    return row
