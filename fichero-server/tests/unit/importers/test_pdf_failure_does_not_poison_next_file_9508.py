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


def _count_outermost_transactions(db, monkeypatch) -> dict:
    """Number each outermost db.transaction() entry, so a save can be tied to the transaction it ran in."""
    from contextlib import contextmanager

    counter = {"outer": 0}
    real_transaction = db.transaction

    @contextmanager
    def counted(*args, **kwargs):
        if not db.in_transaction:
            counter["outer"] += 1
        with real_transaction(*args, **kwargs):
            yield

    monkeypatch.setattr(db, "transaction", counted)
    return counter


def test_a_long_pdf_commits_its_pages_in_batches(db, tmp_path, monkeypatch):
    """A 3-page PDF with a batch of one page commits three batches, not one transaction (#9508)."""
    from fichero_server.models import DocType, Document

    monkeypatch.setattr(ingest_module, "_PDF_PAGE_BATCH", 1)
    counter = _count_outermost_transactions(db, monkeypatch)
    committed_batches: set[int] = set()
    real_save = db.save

    def record_batch_of_each_page(obj, *args, **kwargs):
        if isinstance(obj, Document) and obj.doc_type == DocType.page and db.in_transaction:
            committed_batches.add(counter["outer"])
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
    # The committed page's artifacts and the PDF's own artifacts went with it: none is left without its document.
    from fichero_server.models import Artifact

    doc_ids = {d.id for d in docs}
    orphans = [a for a in db.query(Artifact) if a.document_id not in doc_ids]
    assert orphans == [], f"{len(orphans)} artifact(s) of the failed PDF are still in the library"


def test_a_failure_after_the_pages_leaves_one_failed_row_and_the_source(db, tmp_path, monkeypatch):
    """on_saved raises after every page committed: the PDF is one failed row, its pages and copy are gone, and a
    MOVE source stays where it was (#9508)."""
    from fichero_server.importers.ingest import IngestMode
    from fichero_server.models import DocType, Document

    folder = _folder_with_pdf(tmp_path)
    source = folder / "long_book.pdf"
    copies: list = []
    real_copy = ingest_module._copy_to_library

    def remember_copy(*args, **kwargs):
        dest = real_copy(*args, **kwargs)
        copies.append(dest)
        return dest

    monkeypatch.setattr(ingest_module, "_copy_to_library", remember_copy)

    page_ids: set[str] = set()

    def fail_after_the_pages(docs):
        # The rows a page carries by the time the save fails: an annotation and a queued job (#9508).
        from fichero_server.execution import jobs
        from fichero_server.importers.derivatives import EMBED_KIND
        from fichero_server.models.knowledge import Annotation, AnnotationKind

        for doc in docs:
            for page in db.query(Document, parent_id=doc.id):
                page_ids.add(page.id)
                db.save(Annotation(document_id=page.id, page_id=page.id, kind=AnnotationKind.note, text="forced"))
                jobs.enqueue(db, EMBED_KIND, page.id)
        raise RuntimeError("forced: a job row could not be written")

    ingest_module.ingest_folder(
        folder,
        db=db,
        auto_embed=False,
        mode=IngestMode.MOVE,
        on_saved=fail_after_the_pages,
    )

    docs = list(db.query(Document))
    pdfs = [d for d in docs if d.name == "long_book.pdf"]
    assert len(pdfs) == 1, "the failed PDF left more than one row"
    assert pdfs[0].status == Status.failed
    assert [d for d in docs if d.doc_type == DocType.page] == []
    assert copies and not copies[0].exists(), "the library copy of the failed PDF was left behind"
    assert source.exists(), "the MOVE source was deleted although the import failed"
    assert page_ids, "on_saved saw no pages, so the orphan checks below prove nothing"

    from fichero_server.models.knowledge import Annotation

    orphan_annotations = [a for a in db.query(Annotation) if a.document_id in page_ids]
    assert orphan_annotations == [], "an annotation of a removed page is still in the library"
    marks = ", ".join("?" * len(page_ids))
    # Activity's delete marks a removed page's job rows cleared and keeps them for the record (#9508, the review's
    # cleared_at requirement). Each page had one job; none may be deleted, none may be left uncleared or live.
    job_rows = db.execute_fetchall(
        f"SELECT id, state, cleared_at FROM jobs WHERE subject IN ({marks})", sorted(page_ids)
    )
    assert len(job_rows) == len(page_ids), "a job row of a removed page was deleted, not kept as cleared"
    live = [row for row in job_rows if row[2] is None]
    assert live == [], "a job row of a removed page is still live, not marked cleared"
    unfinished = [row for row in job_rows if row[1] not in ("done", "failed", "cancelled")]
    assert unfinished == [], "a cleared job row of a removed page is not in a finished state"


def test_a_page_that_cannot_be_removed_keeps_its_artifacts(db, tmp_path, monkeypatch):
    """A page the discard cannot delete is kept failed WITH its artifacts: the artifact removal rolls back with the
    delete that failed, so no kept page is left without the artifacts it had (#9508)."""
    import duckdb

    from fichero_server.models import Artifact, DocType, Document

    folder = _folder_with_pdf(tmp_path)
    monkeypatch.setattr(ingest_module, "_PDF_PAGE_BATCH", 1)

    real_artifacts = ingest_module._save_pdf_page_artifacts
    calls = {"n": 0}

    def fault_on_the_second_page(page_doc, *args, **kwargs):
        calls["n"] += 1
        if calls["n"] == 2:
            raise duckdb.OutOfMemoryException("Out of Memory Error: failed to allocate data (forced)")
        return real_artifacts(page_doc, *args, **kwargs)

    monkeypatch.setattr(ingest_module, "_save_pdf_page_artifacts", fault_on_the_second_page)

    real_delete = db.delete

    def refuse_to_delete_a_page(obj):
        if isinstance(obj, Document) and obj.doc_type == DocType.page:
            raise duckdb.OutOfMemoryException("Out of Memory Error: failed to allocate data (forced)")
        return real_delete(obj)

    monkeypatch.setattr(db, "delete", refuse_to_delete_a_page)

    ingest_module.ingest_folder(folder, db=db, auto_embed=False)

    kept = [d for d in db.query(Document) if d.doc_type == DocType.page]
    assert kept, "no page was kept, so the artifacts were not checked"
    for page in kept:
        assert page.status == Status.failed
        assert db.query(Artifact, document_id=page.id), f"kept page {page.id} lost its artifacts"


def test_a_crash_between_page_batches_does_not_poison_the_reimport(db, tmp_path, monkeypatch):
    """The process dies after page 1's batch and before page 2's: the PDF row left behind is marked incomplete, is not
    counted as imported by dedup, and the next import of the same file replaces it with a whole PDF (#9508)."""
    from fichero_server.models import DocType, Document

    folder = _folder_with_pdf(tmp_path)
    monkeypatch.setattr(ingest_module, "_PDF_PAGE_BATCH", 1)

    real_artifacts = ingest_module._save_pdf_page_artifacts
    calls = {"n": 0}

    def crash_on_the_second_page(page_doc, *args, **kwargs):
        calls["n"] += 1
        if calls["n"] == 2:
            raise KeyboardInterrupt("forced: the process stops between batches")
        return real_artifacts(page_doc, *args, **kwargs)

    monkeypatch.setattr(ingest_module, "_save_pdf_page_artifacts", crash_on_the_second_page)
    # A process that dies runs no cleanup: the failure handler's discard does not run either.
    discard_for_real = ingest_module.discard_failed_pdf
    monkeypatch.setattr(ingest_module, "discard_failed_pdf", lambda *args, **kwargs: None)

    with pytest.raises(KeyboardInterrupt):
        ingest_module.ingest_folder(folder, db=db, auto_embed=False)

    stale = [d for d in db.query(Document) if d.name == "long_book.pdf"]
    assert len(stale) == 1 and stale[0].metadata.get("pages_incomplete") is True, "the crash left no incomplete marker"
    checksum = stale[0].metadata["checksum"]
    assert all(source != checksum for source, _ in db.ingest_dedup_keys()), "dedup counts the incomplete PDF as imported"

    monkeypatch.setattr(ingest_module, "_save_pdf_page_artifacts", real_artifacts)
    monkeypatch.setattr(ingest_module, "discard_failed_pdf", discard_for_real)
    ingest_module.ingest_folder(folder, db=db, auto_embed=False)

    pdfs = [d for d in db.query(Document) if d.name == "long_book.pdf"]
    assert len(pdfs) == 1, "the stale incomplete row was not replaced"
    assert pdfs[0].status != Status.failed
    assert "pages_incomplete" not in pdfs[0].metadata or pdfs[0].metadata["pages_incomplete"] is False
    pages = [d for d in db.query(Document) if d.doc_type == DocType.page and d.parent_id == pdfs[0].id]
    assert len(pages) == 3, f"the reimported PDF has {len(pages)} of its 3 pages"
