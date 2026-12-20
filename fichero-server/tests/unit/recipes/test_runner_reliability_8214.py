"""The names gate reads every page's certainty in a bounded number of queries (#8214)."""
from __future__ import annotations

from fichero_server.models import ProvenanceKind, ContentRepresentation, DocType, Document, FileType, Status
from fichero_server.recipes import runner


def _page(db, name):
    doc = Document(name=name, doc_type=DocType.file, file_type=FileType.image, path=f"/p/{name}", status=Status.completed)
    db.save(doc)
    return doc


def _reading(db, page, segment, sure, created_at=None, **more):
    row = ContentRepresentation(document_id=page.id, kind="transcription", content="x", segment_id=segment,
                                machine_confidence=sure, **more)
    if created_at is not None:
        row.created_at = created_at
    db.save(row)


class _Counting:
    """Counts the SQL statements a block sends through the database's execute paths."""

    def __init__(self, db):
        self.db, self.count = db, 0

    def __enter__(self):
        self._saved = {}
        for name in ("execute", "execute_fetchall", "execute_fetchone", "_execute_fetch_with_columns"):
            original = getattr(self.db, name)
            self._saved[name] = original

            def counted(*a, _o=original, **k):
                self.count += 1
                return _o(*a, **k)

            setattr(self.db, name, counted)
        return self

    def __exit__(self, *exc):
        for name in self._saved:
            delattr(self.db, name)


def test_the_names_gate_reads_500_pages_in_a_bounded_number_of_queries(db):
    pages = [_page(db, f"{i}.jpg") for i in range(500)]
    for i, page in enumerate(pages):
        _reading(db, page, f"s{i}", 0.3 if i % 2 else 0.9)
    with _Counting(db) as counted:
        out = runner.too_uncertain_for_names(db, [p.id for p in pages])
    assert len(out) == 250 and out[0]["page"] == "1.jpg"
    assert counted.count <= 10, f"{counted.count} queries for 500 pages"


def test_the_bulk_confidence_keeps_the_newest_reading_the_human_and_the_retraction(db):
    from datetime import timedelta

    from fichero_server.core.timeutil import utc_now

    page = _page(db, "mixed.jpg")
    old = utc_now() - timedelta(days=1)
    _reading(db, page, "newest", 0.1, created_at=old)
    _reading(db, page, "newest", 0.9)          # the newer reading of the line wins
    _reading(db, page, "gone", 0.0, retracted_at=utc_now())  # a retracted reading counts for nothing
    _reading(db, page, "human", 0.2, provenance_kind=ProvenanceKind.human)  # a person's reading is sure
    bare = _page(db, "bare.jpg")
    assert runner.reading_confidences(db, [page.id, bare.id]) == {page.id: (0.9 + 1.0) / 2, bare.id: None}
    assert runner.reading_confidence(db, page.id) == (0.9 + 1.0) / 2
