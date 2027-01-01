"""A PDF that fails mid-import does not fail the files after it (#9508).

A forced failure while a PDF's pages are written must roll that one file back,
leave a failed stub for it, and let the next file in the folder import normally.
"""

from __future__ import annotations

import shutil

import pytest

from fichero_server.importers import ingest as ingest_module
from fichero_server.models import Status
from tests.fixture_paths import sample_file


def test_a_failed_pdf_does_not_fail_the_next_file(db, tmp_path, monkeypatch):
    folder = tmp_path / "books"
    folder.mkdir()
    shutil.copy(sample_file("multipage.pdf"), folder / "a_first_broken.pdf")
    (folder / "b_next.txt").write_text("The next file imports normally.", encoding="utf-8")

    real_pages = ingest_module._create_pdf_page_children

    def fail_for_the_broken_pdf(parent_doc, path, db, **kwargs):
        if path.name == "a_first_broken.pdf":
            import duckdb

            raise duckdb.OutOfMemoryException("Out of Memory Error: failed to allocate data (forced)")
        return real_pages(parent_doc, path, db, **kwargs)

    monkeypatch.setattr(ingest_module, "_create_pdf_page_children", fail_for_the_broken_pdf)

    ingest_module.ingest_folder(folder, db=db, auto_embed=False, extract_text=True)

    from fichero_server.models import Document

    by_name = {d.name: d for d in db.query(Document)}

    assert "b_next.txt" in by_name, "the file after the failed PDF was not imported"
    assert by_name["b_next.txt"].status != Status.failed, by_name["b_next.txt"].metadata
    assert by_name["a_first_broken.pdf"].status == Status.failed
    assert "Out of Memory" in by_name["a_first_broken.pdf"].metadata["ingest_error"]


def _folder_with_pdf(tmp_path):
    folder = tmp_path / "books"
    folder.mkdir()
    shutil.copy(sample_file("multipage.pdf"), folder / "long_book.pdf")
    return folder


def test_a_long_pdf_commits_its_pages_in_batches(db, tmp_path, monkeypatch):
    """A 3-page PDF with a batch of one page commits three batches, not one transaction (#9508)."""
    from fichero_server.models import DocType, Document

    monkeypatch.setattr(ingest_module, "_PDF_PAGE_BATCH", 1)
    committed_batches: set[int] = set()
    real_save = db.save

    def record_batch_of_each_page(obj, *args, **kwargs):
        if isinstance(obj, Document) and obj.doc_type == DocType.page and db.in_transaction:
            committed_batches.add(id(db._tx_state.after_commit_hooks))
        return real_save(obj, *args, **kwargs)

    monkeypatch.setattr(db, "save", record_batch_of_each_page)

    ingest_module.ingest_folder(_folder_with_pdf(tmp_path), db=db, auto_embed=False)

    pages = [d for d in db.query(Document) if d.doc_type == DocType.page]
    assert len(pages) == 3
    assert len(committed_batches) == 3, "the pages shared one transaction"


def test_a_failed_batch_leaves_no_page_done_and_the_next_file_imports(db, tmp_path, monkeypatch):
    """A fault on page 2: page 1's committed batch is removed, the PDF is failed, the next file imports."""
    import duckdb

    from fichero_server.models import DocType, Document

    folder = _folder_with_pdf(tmp_path)
    (folder / "z_next.txt").write_text("The next file imports normally.", encoding="utf-8")
    monkeypatch.setattr(ingest_module, "_PDF_PAGE_BATCH", 1)

    real_artifacts = ingest_module._save_pdf_page_artifacts
    calls = {"n": 0}

    def fault_on_the_second_page(page_doc, *args, **kwargs):
        calls["n"] += 1
        if calls["n"] == 2:
            raise duckdb.OutOfMemoryException("Out of Memory Error: failed to allocate data (forced)")
        return real_artifacts(page_doc, *args, **kwargs)

    monkeypatch.setattr(ingest_module, "_save_pdf_page_artifacts", fault_on_the_second_page)

    ingest_module.ingest_folder(folder, db=db, auto_embed=False)

    docs = list(db.query(Document))
    by_name = {d.name: d for d in docs}
    assert by_name["long_book.pdf"].status == Status.failed
    assert by_name["z_next.txt"].status != Status.failed
    leftover_pages = [d for d in docs if d.doc_type == DocType.page]
    assert leftover_pages == [], "a page of the failed PDF is still in the library"
