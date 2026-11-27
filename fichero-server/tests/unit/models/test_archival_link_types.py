"""Canvas organize, Stage 1 (docs/contributor_manual/specs/ui/canvas-organize.md, section A)."""
from __future__ import annotations

from fichero_server.models import DocType
from fichero_server.models.typed_links import LibraryLinkType
from ._organize_fixtures import _add, _doc, _filed, _link, _node, _order, _person, _run, _segment, _two_folders, EIGHT  # noqa: F401


def test_the_eight_types_are_seeded_once(db):
    rows = [r for r in db.query(LibraryLinkType) if r.key in EIGHT]
    assert sorted(r.key for r in rows) == sorted(EIGHT)
    assert all(r.builtin and r.label and r.inverse_label for r in rows)
    db._seed_builtin_link_types()
    assert len([r for r in db.query(LibraryLinkType) if r.key in EIGHT]) == 8
    joins = next(r for r in rows if r.key == "joins")
    assert joins.label == joins.inverse_label


def test_joins_is_symmetric_and_the_rest_are_directed(db):
    one, other = _doc(db, DocType.page, "a"), _doc(db, DocType.page, "b")
    assert _link(db, one, other, "joins")["directed"] is False
    assert _link(db, one, other, "verso_of")["directed"] is True
