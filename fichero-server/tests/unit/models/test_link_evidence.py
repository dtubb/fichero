"""Canvas organize, Stage 1 (docs/contributor_manual/specs/ui/canvas-organize.md, section A)."""
from __future__ import annotations

from fichero_server.models import DocType
from fichero_server.models.typed_links import TypedLink
from ._organize_fixtures import _add, _doc, _filed, _link, _node, _order, _person, _run, _segment, _two_folders, EIGHT  # noqa: F401


def test_a_hand_made_link_says_a_person_made_it(db):
    a, b = _doc(db, DocType.page, "a"), _doc(db, DocType.page, "b")
    made = _link(db, a, b, "verso_of")
    link = db.get(TypedLink, made["link_id"])
    assert len(link.evidence) == 1
    row = link.evidence[0]
    assert (row.source_kind, row.source) == ("person", "historian")


def test_evidence_is_kept_and_returned_with_the_link(db):
    import asyncio

    from fichero_server.api.routes.document.typed_links import links_of

    a, b = _doc(db, DocType.page, "a"), _doc(db, DocType.page, "b")
    evidence = [{"source_kind": "recognizer", "source": "torn-edge", "method_version": "1", "score": 0.8,
                 "reason": "edges fit", "from_segment_id": None, "to_segment_id": None}]
    made = _link(db, a, b, "joins", evidence=evidence)
    link = db.get(TypedLink, made["link_id"])
    assert [(e.source_kind, e.source, e.score) for e in link.evidence] == [("recognizer", "torn-edge", 0.8)]
    read = asyncio.run(links_of(a.id, include_deleted=False, db=db))
    assert read.links[0].evidence[0].reason == "edges fit"
