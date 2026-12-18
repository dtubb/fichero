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


NODE_TOOLS = [
    "split_pages", "split_images", "rotate_images", "contrast_images", "enhance_images",
    "fuzzy_clean_images", "remove_background_images", "segment_images", "prepare_images",
    "stain_flatten_images", "ruled_lines_images", "bleed_through_images", "binarise_images",
    "yellowing_images", "sharpen_images", "flip_images", "grayscale_images", "auto_levels_images",
]


@pytest.mark.parametrize("tool", NODE_TOOLS)
def test_workflow_node_takes_a_pdf_page(db, pdf_pages, tool, tmp_path):
    """The node reads page 2 as a picture, not "Unsupported input file type: .pdf"."""
    import asyncio

    import fichero_server.workflows.tools  # noqa: F401  (registers the tools)
    from fichero_server.db.storage import resolve_source
    from fichero_server.workflows.registry import get_tool

    parent, pages = pdf_pages
    page2 = pages[1]
    library = str(db.path.parent)
    pdf = str(resolve_source(parent, library_root=db.path.parent))
    state = {"library_path": library, "task_id": f"t8109-{tool}", "selected_doc_ids": [page2.id]}
    inputs = {"files": [pdf], "documents": [{"id": page2.id}], "library_path": library,
              "output_dir": str(tmp_path / "out"), "use_apple_vision": False}

    result = asyncio.run(get_tool(tool)(inputs, state, None))

    assert not result.get("error"), result.get("error")
    for entry in result.get("results") or []:
        assert not entry.get("error"), entry["error"]
        assert entry["source"].endswith(f"{page2.id}.png")
