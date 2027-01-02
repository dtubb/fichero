"""#8268: a PDF import yields one child per pdfium page, whatever text extraction did, and says so to the plan.

The owner's 153-page handwritten manuscript has no text layer. Text extraction failed, the import skipped the page
split, the PDF stayed one document, and setup counted "Pages 1". All PDFs here are generated.
"""
from __future__ import annotations
import contextlib

from unittest.mock import patch

from tests.pdf_writer import write_pdf

from fichero_server.models import DocType, Status

PAGES = 5


class _FakeDB:
    @contextlib.contextmanager
    def transaction(self):
        yield  # a clean exit commits; an exception through it rolls back (#9508)
    def __init__(self, path=None):
        self.saved: list = []
        if path is not None:
            self.path = path

    def save(self, doc):
        self.saved.append(doc)

    def get(self, *_args, **_kwargs):
        return None

    def query(self, *_args, **_kwargs):
        return []  # no earlier pages or rows to replace (#9508)

    def execute_fetchall(self, *_args, **_kwargs):
        return []  # no earlier PDF left incomplete (#9508)

    def embed(self, *_args, **_kwargs):
        return False

    @property
    def pages(self) -> list:
        return sorted((d for d in self.saved if getattr(d, "doc_type", None) == DocType.page), key=lambda d: d.sequence)


def _image_only_pdf(tmp_path, pages=PAGES):
    return write_pdf(tmp_path / "scan.pdf", [""] * pages)


def test_an_image_only_pdf_whose_text_extraction_failed_still_yields_every_page(tmp_path):
    from fichero_server.importers.ingest import IngestMode, ingest_file
    from fichero_server.loaders.kreuzberg_cache import KreuzbergSubprocessError

    db = _FakeDB()
    with (
        patch("fichero_server.bookmarks.create_bookmark", return_value=None),
        patch("fichero_server.importers.ingest._extract_text_content", side_effect=RuntimeError("no text layer")),
        patch("fichero_server.loaders.kreuzberg_cache.kreuzberg_pdf_usable", return_value=True),
        patch(
            "fichero_server.loaders.kreuzberg_cache.extract_pdf_pages_subprocess",
            side_effect=KreuzbergSubprocessError("extraction failed"),
        ),
    ):
        parent = ingest_file(_image_only_pdf(tmp_path), mode=IngestMode.LINK, extract_text=True, db=db)

    assert parent.status == Status.failed  # the failure is still on the record
    assert [p.sequence for p in db.pages] == list(range(1, PAGES + 1))
    assert all(p.parent_id == parent.id for p in db.pages)


def test_a_short_extractor_split_is_filled_to_the_pdfium_page_count(tmp_path):
    from fichero_server.importers.ingest import _create_pdf_page_children
    from fichero_server.models import Document, FileType

    parent = Document(name="scan.pdf", doc_type=DocType.file, file_type=FileType.pdf)
    db = _FakeDB()
    short = [{"page_number": n, "content": f"text {n}", "is_blank": False} for n in (1, 2)]
    with (
        patch("fichero_server.loaders.kreuzberg_cache.kreuzberg_pdf_usable", return_value=True),
        patch("fichero_server.loaders.kreuzberg_cache.extract_pdf_pages_subprocess", return_value=short),
    ):
        created = _create_pdf_page_children(parent, _image_only_pdf(tmp_path), db)

    assert [p.sequence for p in created] == list(range(1, PAGES + 1))
    assert [p.page_content for p in created[:2]] == ["text 1", "text 2"]
    assert all(p.metadata["is_blank"] and p.page_content is None for p in created[2:])


def test_pages_created_for_a_pdf_move_the_library_generation_the_setup_plan_is_cached_on(tmp_path):
    """The Start plan is cached until the library's generation moves (`core/change_cache`)."""
    from fichero_server.api.change_stream import library_generation
    from fichero_server.importers.ingest import _create_pdf_page_children
    from fichero_server.models import Document, FileType

    library = tmp_path / "library"
    library.mkdir()
    parent = Document(name="scan.pdf", doc_type=DocType.file, file_type=FileType.pdf)
    db = _FakeDB(path=library / "library.duckdb")
    before = library_generation(str(library))
    with patch("fichero_server.loaders.kreuzberg_cache.kreuzberg_pdf_usable", return_value=False):
        created = _create_pdf_page_children(parent, _image_only_pdf(tmp_path), db)

    assert len(created) == PAGES
    assert library_generation(str(library)) > before
