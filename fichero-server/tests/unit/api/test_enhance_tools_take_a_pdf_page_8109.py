"""Every image-enhancement tool takes a PDF page as it takes an image (#8109).

A page of a PDF owns no file; the tool renders it from the parent PDF. Fixture:
the generated 3-page PDF, page 2.
"""

from __future__ import annotations

import pytest

from fichero_server.models import DocType, Document
from tests.fixture_paths import sample_file


@pytest.fixture
def pdf_pages(db):
    from fichero_server.importers.ingest import ingest_file

    parent = ingest_file(str(sample_file("multipage.pdf")), db=db)
    pages = sorted(db.query(Document, parent_id=parent.id), key=lambda d: d.sequence or 0)
    assert len(pages) == 3
    return parent, pages


def test_split_pages_takes_a_pdf_page(db, pdf_pages):
    from fichero_server.api.routes.ingest.image_editing import ImageSplitRequest, split_image_impl

    _parent, pages = pdf_pages
    page2 = pages[1]

    children = split_image_impl(db, page2.id, ImageSplitRequest(bboxes=[(0, 0, 100, 200), (100, 0, 100, 200)]))

    assert len(children) == 2
    # Halves are page children of the same PDF, at the page's own number.
    assert all(child.parent_id == page2.parent_id for child in children)
    assert all(child.doc_type == DocType.page and child.sequence == 2 for child in children)
    assert all(child.region_in_parent is not None for child in children)
    assert db.get(Document, page2.id).deleted_at is None
