"""The ground truth a step trains on and is measured against is the answers of the project's named editors
(`training-window.truth.editors-only`, #7712). Other people's answers are returned beside it, counted, with who gave
each, and are in no training set and no held-out set.

An editor is a person holding the role `editor` or `owner` on this library (`library_roles`). A library with no role
rows at all is a one-person library: every answer there is the owner's. An answer that names no one (written before
answers named their author) is the owner's too; only an answer whose author is known and holds no editing role is
another person's.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any

EDITING_ROLES = ("editor", "owner")


def editors_of(library: Path | str | None) -> frozenset[str] | None:
    """The user ids that may give ground truth here, or None when the library records no roles (everyone is the owner)."""
    from fichero_server.db.app import get_app_db
    from fichero_server.security.authz import normalize_library_path

    path = normalize_library_path(library)
    if path is None:
        return None
    roles = get_app_db().list_library_roles(path)
    return frozenset(r.user_id for r in roles if r.role in EDITING_ROLES) if roles else None


def _makers(db: Any) -> dict[str, dict[str | None, int]]:
    """For each page, who gave its person-made answers and how many lines each gave: a person's pass counts its
    author once (lines 0 here: the pass is the answer), and a person's reading of a line counts that line."""
    from fichero_server.models import ContentRepresentation
    from fichero_server.models.segments import SegmentPass, made_by_a_person

    by_page: dict[str, dict[str | None, int]] = {}
    for p in db.query_fields(SegmentPass, ("document_id", "provenance_kind", "ground_truth", "actor"), deleted_at=None):
        if made_by_a_person(p):
            by_page.setdefault(p.document_id, {}).setdefault(p.actor, 0)
    for r in db.query_fields(ContentRepresentation, ("document_id", "segment_id", "created_by"), provenance_kind="human"):
        if r.segment_id:
            who = by_page.setdefault(r.document_id, {})
            if r.created_by is None and any(a is not None for a in who):
                continue  # a reading naming no one belongs to the author of the page's person-made pass
            who[r.created_by] = who.get(r.created_by, 0) + 1
    return by_page


def split(db: Any, editors: frozenset[str] | None) -> tuple[list[str], dict[str, int]]:
    """(the pages with an editor's answer, the lines or passes other people gave: who -> how many). A page with an
    editor's and another person's answer is the editors' page; the other person's answers on it are still counted."""
    pages: list[str] = []
    others: dict[str, int] = {}
    for page_id, makers in _makers(db).items():
        mine = [w for w in makers if w is None or editors is None or w in editors]
        if mine:
            pages.append(page_id)
        for who, n in makers.items():
            if who is not None and editors is not None and who not in editors:
                others[who] = others.get(who, 0) + max(n, 1)
    return sorted(pages), dict(sorted(others.items()))


def editors_ground_truth(db: Any, library: Path | str | None) -> dict[str, Any]:
    """The step-agnostic truth of the project: `pages` (the bake-off's one counting rule, over the editors' pages only),
    `left_out`, and `others` ("kept, not ground truth": who gave how many answers, and their total)."""
    from fichero_server.recipes.bakeoff import ground_truth

    page_ids, others = split(db, editors_of(library))
    pages, left_out = ground_truth(db, page_ids) if page_ids else ([], [])
    return {"pages": pages, "left_out": left_out,
            "others": {"count": sum(others.values()), "by": [{"who": w, "answers": n} for w, n in others.items()]}}
