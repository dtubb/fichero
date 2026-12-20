"""Statement budgets for the hot paths: the SQL a call issues must not grow with the pages (#8214).

Each case seeds a library with 10 pages, counts the statements one call issues (`count_statements`), grows the library to
100 pages, counts again, and holds BOTH counts to one budget. A per-page query (an N+1) shows at 100 pages as a count
well over the 10-page one and over the budget. The budgets are the counts measured on 2026-12-19.
"""
from __future__ import annotations

import pytest

from fichero_server.core.duckdb_session import count_statements
from fichero_server.models import ContentRepresentation, DocType, Document, FileType, ProvenanceKind, Segment
from fichero_server.models.anchors import SourceAnchor
from fichero_server.models.knowledge import EntityType, KnowledgeEntity
from fichero_server.models.segments import SegmentPass
from fichero_server.recipes import done, runner

LINES = 3  # lines on every page, 2 of them read
FEW, MANY = 10, 100

#: Statements per call, measured 2026-12-19 at 10 and 100 pages (the same at both unless noted); a call may issue at most
#: its budget at either size. `PER_PAGE` marks a known N+1: its budget is statements a page, not a flat number.
BUDGETS: dict[str, int] = {
    "recipe planning: done.split_done": 2,
    "recipe planning: done.annotate": 5,
    "recipe planning: done.material": 4,
    "recipe runner: one page's reading_confidence": 1,
    "document list: GET /api/documents": 2,
    "document open: GET /api/documents/{id}": 2,
    "document open: GET /api/documents/{id}/view": 7,
    "segment list: GET /api/segments/document/{id} (a page of 3 lines)": 14,
    "segment list: GET /api/segments/document/{id} (a page of as many lines as the library has pages)": 14,
    "entity list: GET /api/entities": 2,
}
#: `runner.too_uncertain_for_names` asks `reading_confidence` of each page (one query a page: 10 at 10 pages, 100 at 100). Not
#: fixed here: batching it must also cover the `working_lines` fallback. The ceiling is today's one query a page.
PER_PAGE: dict[str, int] = {"recipe runner: too_uncertain_for_names": 1}


def _pages(db, folder_id, how_many, lines=LINES):
    from fichero_server.api.routes.document.segments import bbox_and_tile_from_anchor

    docs = [Document(name="p.png", doc_type=DocType.file, file_type=FileType.image, path="/p.png", parent_id=folder_id)
            for _ in range(how_many)]
    db.save_many(docs)
    passes, segments, readings = [], [], []
    for doc in docs:
        passes.append(pas := SegmentPass(document_id=doc.id, name="lines", provenance_kind=ProvenanceKind.workflow))
        for i in range(lines):
            anchor = SourceAnchor(document_id=doc.id, rect=[0.1, 0.9 * i / lines, 0.6, 0.5 / lines])
            x, y, w, h, tile = bbox_and_tile_from_anchor(anchor)
            segments.append(seg := Segment(document_id=doc.id, pass_id=pas.id, kind="line", anchor=anchor, bbox_x=x, bbox_y=y,
                                           bbox_w=w, bbox_h=h, tile=tile, doc_kind=f"{doc.id}:line",
                                           provenance_kind=ProvenanceKind.workflow))
            if i < lines - 1:
                readings.append(ContentRepresentation(document_id=doc.id, segment_id=seg.id, kind="transcription",
                                                      content="texto", source_anchor=anchor, machine_confidence=0.9))
    for rows in (passes, segments, readings):
        db.save_many(rows)
    return [d.id for d in docs]


class _Library:
    """A library that grows by pages under one folder, and the calls whose statements are counted."""

    def __init__(self, db, client):
        self.db, self.client = db, client
        self.folder = Document(name="Folder", doc_type=DocType.folder)
        db.save(self.folder)
        self.pages: list[str] = []

    def grow(self, to):
        """Pages up to `to`, the last with `to` lines (the others with LINES), and as many entities."""
        added = to - len(self.pages) - 1
        self.pages += _pages(self.db, self.folder.id, added)
        self.wide = _pages(self.db, self.folder.id, 1, lines=to)[0]
        self.pages.append(self.wide)
        self.db.save_many([KnowledgeEntity(canonical_name=f"Ana {to}-{i}", entity_type=EntityType.person) for i in range(to)])

    def get(self, url):
        r = self.client.get(url)
        assert r.status_code == 200, r.text


def _calls(lib: _Library):
    db = lib.db
    card = {"job": "read-a-line", "model_override": None}
    return {
        "recipe planning: done.split_done": lambda: done.split_done(db, card, lib.pages),
        "recipe planning: done.annotate": lambda: done.annotate(db, {"runs": [{"job": "find-lines", "card": "workflow", "steps": ["find-lines"]}]}),
        "recipe planning: done.material": lambda: done.material(db),
        "recipe runner: too_uncertain_for_names": lambda: runner.too_uncertain_for_names(db, lib.pages),
        "recipe runner: one page's reading_confidence": lambda: runner.reading_confidence(db, lib.pages[0]),
        "document list: GET /api/documents": lambda: lib.get("/api/documents?limit=1000"),
        "document open: GET /api/documents/{id}": lambda: lib.get(f"/api/documents/{lib.folder.id}"),
        "document open: GET /api/documents/{id}/view": lambda: lib.get(f"/api/documents/{lib.folder.id}/view"),
        "segment list: GET /api/segments/document/{id} (a page of 3 lines)": lambda: lib.get(f"/api/segments/document/{lib.pages[0]}"),
        "segment list: GET /api/segments/document/{id} (a page of as many lines as the library has pages)": lambda: lib.get(f"/api/segments/document/{lib.wide}"),
        "entity list: GET /api/entities": lambda: lib.get("/api/entities?limit=1000"),
    }


def _measure(lib, call):
    with count_statements(lib.db) as seen:
        call()
    return seen.count


def test_no_hot_path_issues_statements_that_grow_with_the_pages(db, client):
    lib = _Library(db, client)
    counts: dict[str, list[int]] = {}
    for n in (FEW, MANY):
        lib.grow(n)
        for name, call in _calls(lib).items():
            counts.setdefault(name, []).append(_measure(lib, call))
    assert set(counts) == set(BUDGETS) | set(PER_PAGE), "every measured path needs a budget, and every budget a path"
    over = []
    for name, (few, many) in counts.items():
        for pages, seen in ((FEW, few), (MANY, many)):
            budget = BUDGETS[name] if name in BUDGETS else PER_PAGE[name] * pages
            if seen > budget:
                over.append(f"{name}: {seen} statements at {pages} pages, budget {budget} (counts: {few} at {FEW}, {many} at {MANY})")
    assert not over, "statements grew past the budget:\n" + "\n".join(over)
