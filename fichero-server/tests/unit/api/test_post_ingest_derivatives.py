"""Imported images get a thumbnail and leave Pending (#4225).

Before this stage existed, an imported image sat at ``Status: Pending`` with
no thumbnail forever: nothing in the ingest path produced a derivative, and
nothing moved the document off ``pending``. Thumbnails existed only where some
other process happened to have made one.

The shape (Daniel, 2026-07-28): "we want import fast, and then thumbnails
loading on a separate process". So the assertions below are about the SPLIT as
much as the outcome — the derivative work must not be on the import path, must
be bounded, and must announce itself per document so a row updates in place.
"""

from __future__ import annotations

import threading
from pathlib import Path

import pytest

from fichero_server.importers.derivatives import (
    DERIVATIVE_FILE_TYPES,
    MAX_CONCURRENT_DERIVATIVES,
    generate_derivative,
    needs_derivative,
    queue_derivatives,
)
from fichero_server.models import Document, DocType, FileType, Status


def _drain(futures, timeout: float = 30) -> None:
    """Wait for every future with a HARD per-future timeout that RAISES on
    a hang, instead of `concurrent.futures.wait(futures, timeout=N)`'s
    silent return-without-raising (team-lead review, 2026-09-18 -- a
    background suite hang traced to an unlocked concurrent spaCy pipeline
    call left a worker thread stuck forever; `wait()` alone never surfaced
    it as a fast, named test failure)."""
    for future in futures:
        future.result(timeout=timeout)


def _jpeg_bytes(size: tuple[int, int] = (64, 48)) -> bytes:
    from io import BytesIO

    from PIL import Image

    buf = BytesIO()
    Image.new("RGB", size, (120, 30, 30)).save(buf, format="JPEG")
    return buf.getvalue()


@pytest.fixture()
def ingested_image(db, test_package):
    """A LINK-mode image document, exactly as ingest records one."""
    from fichero_server.importers.ingest import IngestMode, ingest_file

    source = Path(test_package).parent / "IMG_075.jpg"
    source.write_bytes(_jpeg_bytes())
    doc = ingest_file(
        source,
        mode=IngestMode.LINK,
        db=db,
        package_path=Path(test_package),
        extract_text=False,
        auto_embed=False,
    )
    return doc


class TestTheStageProducesADerivative:
    def test_ingest_leaves_the_document_pending_without_a_thumbnail(
        self, ingested_image
    ):
        """The precondition — import itself still does the minimum (#4203)."""
        from fichero_server.db.storage import has_thumbnail

        assert ingested_image.status == Status.pending
        assert not has_thumbnail(ingested_image.id)

    def test_the_derivative_stage_produces_a_thumbnail(
        self, ingested_image, test_package
    ):
        thumb = generate_derivative(ingested_image.id, test_package)

        assert thumb is not None
        assert thumb.exists()
        assert thumb.stat().st_size > 0

    def test_the_document_leaves_pending(self, ingested_image, test_package, db):
        generate_derivative(ingested_image.id, test_package)

        after = db.get(Document, ingested_image.id)
        assert after.status == Status.completed
        assert "derivative_error" not in (after.metadata or {})

    def test_queueing_drains_and_produces_the_thumbnail(
        self, ingested_image, test_package, db
    ):
        futures = queue_derivatives([ingested_image], library_path=test_package)
        _drain(futures, timeout=60)

        assert [f.result() for f in futures] != [None]
        assert db.get(Document, ingested_image.id).status == Status.completed


class TestFailureIsVisibleNotSilent:
    def test_a_missing_source_records_an_error_and_stays_pending(
        self, ingested_image, test_package, db
    ):
        """A document that CANNOT be rendered must not read as completed.

        "No thumbnail" alone is indistinguishable from "not yet"; the recorded
        error is what makes a failure selectable for retry (#4203's model).
        """
        Path(ingested_image.path).unlink()

        assert generate_derivative(ingested_image.id, test_package) is None

        after = db.get(Document, ingested_image.id)
        assert after.status == Status.pending
        assert (after.metadata or {}).get("derivative_error")

    def test_a_vanished_document_does_not_raise(self, test_package):
        assert generate_derivative("no-such-document", test_package) is None

    def test_a_later_success_clears_the_recorded_error(
        self, ingested_image, test_package, db
    ):
        source = Path(ingested_image.path)
        original = source.read_bytes()
        source.unlink()
        generate_derivative(ingested_image.id, test_package)
        source.write_bytes(original)

        generate_derivative(ingested_image.id, test_package)

        after = db.get(Document, ingested_image.id)
        assert "derivative_error" not in (after.metadata or {})
        assert after.status == Status.completed


class TestTheSplitAndItsBounds:
    def test_concurrency_is_bounded(self):
        """#1400: unbounded concurrent decode destabilised the window server."""
        assert 1 <= MAX_CONCURRENT_DERIVATIVES <= 4

    def test_only_renderable_types_are_queued(self):
        assert DERIVATIVE_FILE_TYPES == frozenset({FileType.image, FileType.pdf})
        assert needs_derivative(
            Document(name="a.jpg", doc_type=DocType.file, file_type=FileType.image)
        )
        assert not needs_derivative(
            Document(name="a.zip", doc_type=DocType.file, file_type=FileType.other)
        )

    def test_queueing_a_non_renderable_document_is_a_no_op(self, test_package):
        doc = Document(name="a.zip", doc_type=DocType.file, file_type=FileType.other)

        assert queue_derivatives([doc], library_path=test_package) == []

    def test_queueing_without_a_library_path_is_refused_loudly(self, caplog):
        doc = Document(name="a.jpg", doc_type=DocType.file, file_type=FileType.image)

        with caplog.at_level("WARNING"):
            assert queue_derivatives([doc], library_path="") == []

        assert "derivatives" in caplog.text.lower()

    def test_queueing_inside_a_transaction_waits_for_the_commit(
        self, ingested_image, test_package, db
    ):
        """The audited import.file action is ATOMIC.

        Submitting inside the open transaction lets a worker look up a
        document id that has not been committed yet, find nothing, and drop
        the thumbnail — a silent loss. The submission must ride the
        after-commit hook.
        """
        with db.transaction():
            # A real write, because the DB starts its transaction lazily and
            # only runs after-commit hooks when one actually started — a
            # read-only `with db.transaction()` discards them.
            db.save(ingested_image)
            futures = queue_derivatives(
                [ingested_image], library_path=test_package, db=db
            )
            assert futures == [], "must not submit before the commit"

        _drain(futures, timeout=60)
        assert futures, "the commit must release the queued work"
        assert db.get(Document, ingested_image.id).status == Status.completed

    def test_the_route_passes_its_db_so_the_hook_is_used(self):
        import inspect

        from fichero_server.api.routes.ingest import core

        assert "db=db" in inspect.getsource(core.import_file_impl)

    def test_the_ingest_route_queues_the_work(self):
        """The stage must be WIRED — a queue nobody fills is not a pipeline."""
        import inspect

        from fichero_server.api.routes.ingest import core

        # A file's work is queued by its import action once the document is final (2026-10-11: a TEI file
        # becomes a document of its pages first, and its raw XML is not its text to embed).
        assert "queue_derivatives" in inspect.getsource(core._action_import_file)
        assert "queue_derivatives" in inspect.getsource(core.import_folder_impl)


class TestTheDocumentUpdatedEventLands:
    def test_each_completed_derivative_emits_document_updated(
        self, ingested_image, test_package, monkeypatch
    ):
        """Rows update in place off the change stream — no manual refresh."""
        seen: list[tuple[str, tuple[str, ...]]] = []

        import fichero_server.api.change_stream as change_stream

        def record(library_path, *, type, document_ids=(), **kwargs):
            seen.append((type, tuple(document_ids)))

        monkeypatch.setattr(change_stream, "emit_change", record)

        generate_derivative(ingested_image.id, test_package)

        assert ("document.updated", (ingested_image.id,)) in seen


class TestDeferredEmbedding:
    """Embedding moved off the import path (2026-08-09).

    The old inline default made a first import pay the ~19s embedding-model
    load plus per-page compute before the request finished — Daniel:
    "shouldn't embeddings happen after it's imported?". Rows now land
    instantly; this stage embeds and only then clears ``pending``.
    """

    def test_ingest_request_defaults_defer_embedding(self):
        from fichero_server.api.routes.ingest.core import (
            IngestFileRequest,
            IngestFolderRequest,
        )

        assert IngestFileRequest(path="/x").auto_embed is False
        assert IngestFolderRequest(path="/x").auto_embed is False

    def test_text_bearing_documents_are_queued(self, test_package):
        from fichero_server.importers.derivatives import needs_embedding

        text_doc = Document(
            name="a.md", doc_type=DocType.file,
            file_type=FileType.text, page_content="hello",
        )
        assert needs_embedding(text_doc)
        assert queue_derivatives([text_doc], library_path=test_package)
        assert not needs_embedding(
            Document(name="a.zip", doc_type=DocType.file, file_type=FileType.other)
        )

    def test_the_stage_embeds_the_document_and_its_pdf_pages(
        self, db, test_package, monkeypatch
    ):
        parent = Document(
            name="a.pdf", doc_type=DocType.file, file_type=FileType.pdf,
            status=Status.pending, page_content="doc text",
        )
        db.save(parent)
        page = Document(
            name="page 1", doc_type=DocType.file, parent_id=parent.id,
            status=Status.completed, page_content="page text",
        )
        db.save(page)
        embedded: list[str] = []
        monkeypatch.setattr(
            type(db), "embed",
            lambda self, doc: (embedded.append(doc.id), True)[1],
        )

        generate_derivative(parent.id, test_package)

        assert parent.id in embedded
        assert page.id in embedded

    def test_pending_clears_after_deferred_embedding(
        self, db, test_package, monkeypatch
    ):
        doc = Document(
            name="a.md", doc_type=DocType.file, file_type=FileType.text,
            status=Status.pending, page_content="hello",
        )
        db.save(doc)
        monkeypatch.setattr(type(db), "embed", lambda self, d: True)

        generate_derivative(doc.id, test_package)

        refreshed = db.get(Document, doc.id)
        assert refreshed.status == Status.completed
        assert "embedding_error" not in (refreshed.metadata or {})

    def test_an_embed_failure_is_recorded_and_does_not_strand_pending(
        self, db, test_package, monkeypatch
    ):
        doc = Document(
            name="a.md", doc_type=DocType.file, file_type=FileType.text,
            status=Status.pending, page_content="hello",
        )
        db.save(doc)

        def exploding_embed(self, _doc):
            raise RuntimeError("model blew up")

        monkeypatch.setattr(type(db), "embed", exploding_embed)

        # The import's inline pass records the error and goes on (the embed JOB is the loud one, owner 2026-11-13).
        generate_derivative(doc.id, test_package)

        refreshed = db.get(Document, doc.id)
        assert refreshed.status == Status.completed, "the page is not stranded pending"
        assert "embeds failed" in refreshed.metadata["embedding_error"]

    def test_the_upload_import_path_defers_embedding_and_queues_the_stage(
        self, db, test_package, monkeypatch
    ):
        """The 'Import…' button path (POST /import) froze on the inline
        embed exactly like drag-in ingest did; it must queue instead."""
        from fichero_server.actions import ActionContext, registry
        from fichero_server.importers import derivatives as derivatives_module

        queued: list[str] = []
        monkeypatch.setattr(
            derivatives_module, "queue_derivatives",
            lambda docs, **_kwargs: queued.extend(d.id for d in docs) or [],
        )
        embeds: list[str] = []
        monkeypatch.setattr(
            type(db), "embed", lambda self, d: embeds.append(d.id) or True
        )
        source = Path(test_package).parent / "upload.md"
        source.write_text("uploaded text", encoding="utf-8")
        # The import body checks the path against the import roots; a test run's temp dir is not one.
        monkeypatch.setenv("FICHERO_LIBRARY_ALLOWED_ROOTS", str(source.parent))

        result = registry.invoke(
            db,
            "import.upload_file",
            {"path": str(source), "original_filename": "upload.md"},
            ActionContext(library_path=str(Path(test_package).parent), is_bootstrap=True),
        )
        doc_id = result.result["id"]

        assert embeds == []  # nothing embedded inline
        assert queued == [doc_id]


class TestEmbedStageDoesNotFloodChangeEvents:
    """Bulk embedding must NOT emit a per-doc document.updated (#[[user-machine-
    always-useful]]).

    Each such event ticked the library revision and re-fired the in-flight
    content load, turning a 400ms folder click into 34s of supersede-thrash on a
    1,600-page import. Embedding a vector changes nothing the UI renders, so the
    embed stage stays silent; live progress rides the coalesced backend.work.*
    frames, and completed status is persisted for the next load.
    """

    def test_embed_stage_emits_no_document_updated(self, db, test_package, monkeypatch):
        from fichero_server.importers import derivatives
        from fichero_server import db as db_module

        note = Document(
            name="a note",
            doc_type=DocType.file,
            file_type=FileType.text,
            page_content="some text worth embedding",
            status=Status.pending,
        )
        db.save(note)

        # Avoid loading the real embedder — the point is the EVENT, not the vector.
        monkeypatch.setattr(db_module.Database, "embed", lambda self, target, **k: True)

        events: list[dict] = []

        def _capture(library, *, type, **kwargs):  # noqa: A002 - mirror emit_change
            events.append({"type": type, **kwargs})

        monkeypatch.setattr(
            "fichero_server.api.change_stream.emit_change", _capture
        )

        derivatives._embed_stage(note.id, str(test_package))

        assert not any(e["type"] == "document.updated" for e in events), (
            f"embed stage must not emit document.updated; got {events}"
        )

    def test_thumbnail_stage_still_announces_itself(self, ingested_image, test_package, monkeypatch):
        # The counterpart guard: a landed thumbnail IS a render change and must
        # still fire, so suppressing the embed flood didn't silence thumbnails.
        from fichero_server.importers import derivatives

        events: list[dict] = []
        monkeypatch.setattr(
            "fichero_server.api.change_stream.emit_change",
            lambda library, *, type, **kwargs: events.append({"type": type, **kwargs}),
        )

        derivatives._thumbnail_stage(ingested_image.id, str(test_package))

        assert any(e["type"] == "document.updated" for e in events), (
            "thumbnail stage must still announce the landed thumbnail"
        )


class TestEmbedResumeSkipsAlreadyEmbedded:
    """Restart-resume must not re-hog the machine re-embedding finished pages
    ([[user-machine-always-useful]]). The open-time resume re-queues every
    `pending` doc; a page already carrying a vector (embedded, but its status
    flip was lost to a crash/quit) is skipped by a cheap has_embedding lookup —
    never re-vectorized."""

    def test_already_embedded_target_is_not_re_embedded(self, db, test_package, monkeypatch):
        from fichero_server.importers import derivatives
        from fichero_server import db as db_module

        note = Document(
            name="already embedded",
            doc_type=DocType.file,
            file_type=FileType.text,
            page_content="text that already has a vector",
            status=Status.pending,
        )
        db.save(note)

        monkeypatch.setattr(db_module.Database, "has_embedding", lambda self, doc_id: True)
        embed_calls: list[str] = []
        monkeypatch.setattr(
            db_module.Database,
            "embed",
            lambda self, target, **k: (embed_calls.append(target.id), True)[1],
        )
        monkeypatch.setattr(
            "fichero_server.api.change_stream.emit_change", lambda *a, **k: None
        )

        derivatives._embed_stage(note.id, str(test_package))

        assert embed_calls == [], "an already-embedded page must not be re-embedded"

    def test_unembedded_target_is_embedded(self, db, test_package, monkeypatch):
        from fichero_server.importers import derivatives
        from fichero_server import db as db_module

        note = Document(
            name="fresh",
            doc_type=DocType.file,
            file_type=FileType.text,
            page_content="text with no vector yet",
            status=Status.pending,
        )
        db.save(note)

        monkeypatch.setattr(db_module.Database, "has_embedding", lambda self, doc_id: False)
        embed_calls: list[str] = []
        monkeypatch.setattr(
            db_module.Database,
            "embed",
            lambda self, target, **k: (embed_calls.append(target.id), True)[1],
        )
        monkeypatch.setattr(
            "fichero_server.api.change_stream.emit_change", lambda *a, **k: None
        )

        derivatives._embed_stage(note.id, str(test_package))

        assert note.id in embed_calls, "a page with no vector must be embedded"


class TestQueueEmitsCoalescedTrackerActivity:
    """Embedding/importing must appear in the FULL Activity viewer (which reads
    the tracker), but as a COALESCED summary — one 'started' + one 'completed'
    per queue, NEVER per doc. Per-doc tracker writes would be the flood the
    per-doc document.updated was ([[user-machine-always-useful]] FIX 3(a))."""

    def test_started_and_completed_only_not_per_doc(self, monkeypatch):
        from fichero_server.importers import derivatives

        logged: list[dict] = []

        class _FakeTracker:
            def log(self, **kwargs):
                logged.append(kwargs)

        monkeypatch.setattr(
            "fichero_server.workflows.activity.get_activity_tracker",
            lambda db_path: _FakeTracker(),
        )
        monkeypatch.setattr(derivatives, "_progress", {})
        monkeypatch.setattr(derivatives, "_queue_db_paths", {})
        monkeypatch.setattr(
            "fichero_server.api.change_stream.emit_change", lambda *a, **k: None
        )

        library = "/lib/A.fichero"
        derivatives._progress_add(library, 3, db_path=f"{library}/fichero.duckdb")
        for _ in range(3):  # three docs drain the queue
            derivatives._progress_tick(library)

        messages = [entry["message"] for entry in logged]
        assert sum("started" in m for m in messages) == 1
        assert sum("completed" in m for m in messages) == 1
        # Exactly two — the queue lifecycle, not one-per-doc.
        assert len(logged) == 2, f"expected coalesced start+complete, got {messages}"

    def test_no_activity_without_a_db_path(self, monkeypatch):
        # The direct (non-DB) submit path has no library DB — emit nothing rather
        # than guess a tracker.
        from fichero_server.importers import derivatives

        logged: list[dict] = []
        monkeypatch.setattr(
            "fichero_server.workflows.activity.get_activity_tracker",
            lambda db_path: (_ for _ in ()).throw(AssertionError("should not be called")),
        )
        monkeypatch.setattr(derivatives, "_progress", {})
        monkeypatch.setattr(derivatives, "_queue_db_paths", {})
        monkeypatch.setattr(
            "fichero_server.api.change_stream.emit_change", lambda *a, **k: None
        )

        derivatives._progress_add("/lib/B.fichero", 1, db_path=None)
        derivatives._progress_tick("/lib/B.fichero")
        assert logged == []


def test_queue_embedding_queues_only_the_embed_stage_with_the_save(db, test_package, monkeypatch):
    """#5264: a workflow's saved page is embedded as a job written with its save, and gets no
    thumbnail or NLP pass (it has neither new pixels nor a new import). WHY: an embed queued
    before the save commits could read the page before its text exists; one queued after the
    commit could be lost to a crash in between."""
    import time

    from fichero_server.importers import derivatives

    ran = []
    monkeypatch.setattr(derivatives, "_embed_stage", lambda doc_id, library: ran.append(doc_id))
    monkeypatch.setattr(derivatives, "_progress_add", lambda *a, **k: None)

    with db.transaction():
        derivatives.queue_embedding("page-1", library_path=test_package, db=db)
        time.sleep(0.2)
        assert ran == []  # nothing runs before the commit

    deadline = time.time() + 30
    while not ran and time.time() < deadline:
        time.sleep(0.02)
    assert ran == ["page-1"]
    assert [row[0] for row in db.execute_fetchall("SELECT kind FROM jobs")] == ["embed"]


class TestAPageWithoutTextGetsNoEmbedJob:
    """`importer.scale.no-embed-job-for-a-page-without-text` and `importer.scale.prepare-pages-counts-what-lands` (#6833)."""

    def _queue(self, ingested_image, test_package, monkeypatch):
        from fichero_server.importers import derivatives

        derivatives._progress.pop(str(test_package), None)
        return queue_derivatives([ingested_image], library_path=test_package)

    def test_an_image_without_text_queues_a_thumbnail_and_no_embed(
        self, ingested_image, test_package, db, monkeypatch
    ):
        from fichero_server.importers import derivatives

        monkeypatch.setattr(derivatives, "_progress_add", lambda *a, **k: None)
        self._queue(ingested_image, test_package, monkeypatch)

        kinds = [r[0] for r in db.execute_fetchall(
            "SELECT kind FROM jobs WHERE subject = ?", (ingested_image.id,))]
        # a line-less image gets a thumbnail and no embed, and no segmentation (`importer.no-model-work-at-import`)
        assert kinds == [derivatives.THUMBNAIL_KIND]

    def test_the_thumbnail_job_alone_completes_the_page_and_moves_the_count(
        self, ingested_image, test_package, db, monkeypatch
    ):
        from fichero_server.importers import derivatives

        ticks: list[str] = []
        monkeypatch.setattr(derivatives, "_progress_tick", lambda library: ticks.append(library))
        futures = self._queue(ingested_image, test_package, monkeypatch)
        _drain(futures, timeout=60)

        assert db.get(Document, ingested_image.id).status == Status.completed
        assert len(ticks) == 1

    def test_a_failed_thumbnail_leaves_the_page_pending_and_still_counts(
        self, ingested_image, test_package, db, monkeypatch
    ):
        from fichero_server.importers import derivatives

        ticks: list[str] = []
        monkeypatch.setattr(derivatives, "_progress_tick", lambda library: ticks.append(library))
        Path(ingested_image.path).unlink()
        derivatives._thumbnail_stage(ingested_image.id, str(test_package))

        assert db.get(Document, ingested_image.id).status == Status.pending
        assert len(ticks) == 1

    def _with_text_after_the_thumbnail(self, ingested_image, test_package, db, monkeypatch):
        from fichero_server.importers import derivatives

        ingested_image.page_content = "some words on the page"
        db.save(ingested_image)
        ticks: list[str] = []
        monkeypatch.setattr(derivatives, "_progress_add", lambda *a, **k: None)
        monkeypatch.setattr(derivatives, "_progress_tick", lambda library: ticks.append(library))
        # The queued embed holds inside its work until the test lets go, so its job is still open when the
        # thumbnail lands (a job that ends first would let the thumbnail complete the page).
        let_the_embed_go = threading.Event()
        monkeypatch.setattr(derivatives, "_embed_document_tree", lambda *a, **k: let_the_embed_go.wait(30))
        self._queue(ingested_image, test_package, monkeypatch)
        kinds = {r[0] for r in db.execute_fetchall("SELECT kind FROM jobs WHERE subject = ?", (ingested_image.id,))}
        derivatives._thumbnail_stage(ingested_image.id, str(test_package))
        return derivatives, kinds, ticks, let_the_embed_go

    def test_a_page_with_text_keeps_its_embed_job_and_the_thumbnail_does_not_count_it(
        self, ingested_image, test_package, db, monkeypatch
    ):
        # The thumbnail does not finish the page: the embed job stays and the status stays pending. The count itself
        # moved to the thumbnail (next test), so the embed's own count is what this name's "count" no longer refers to.
        derivatives, kinds, _, let_the_embed_go = self._with_text_after_the_thumbnail(
            ingested_image, test_package, db, monkeypatch)

        assert kinds == {derivatives.THUMBNAIL_KIND, derivatives.EMBED_KIND}
        assert db.get(Document, ingested_image.id).status == Status.pending
        let_the_embed_go.set()

    def test_a_page_with_text_is_counted_once_when_its_thumbnail_lands(
        self, ingested_image, test_package, db, monkeypatch
    ):
        _, _, ticks, let_the_embed_go = self._with_text_after_the_thumbnail(
            ingested_image, test_package, db, monkeypatch)

        assert len(ticks) == 1
        let_the_embed_go.set()

    def test_the_embed_that_follows_does_not_count_the_page_again(self, ingested_image, test_package, db, monkeypatch):
        derivatives, _, ticks, let_the_embed_go = self._with_text_after_the_thumbnail(
            ingested_image, test_package, db, monkeypatch)
        let_the_embed_go.set()

        derivatives._embed_stage(ingested_image.id, str(test_package))

        assert len(ticks) == 1
        assert db.get(Document, ingested_image.id).status == Status.completed

    def test_an_embed_with_no_thumbnail_before_it_counts_the_page(self, ingested_image, test_package, db, monkeypatch):
        from fichero_server.importers import derivatives

        ticks: list[str] = []
        monkeypatch.setattr(derivatives, "_progress_tick", lambda library: ticks.append(library))
        monkeypatch.setattr(derivatives, "_embed_document_tree", lambda *a, **k: None)

        derivatives._embed_stage(ingested_image.id, str(test_package))

        assert len(ticks) == 1


class TestImportQueuesNoModelWork:
    """`importer.no-model-work-at-import` (#4822): import queues no segmentation; a recipe's segment step runs Kraken."""

    def test_a_page_image_gets_no_segmentation_job_at_import(
        self, ingested_image, test_package, db, monkeypatch
    ):
        """Import no longer queues the page's segmentation (it did before #4822): the page gets it only from a
        recipe's find-regions step, so the import's own jobs are the thumbnail alone."""
        from fichero_server.importers import derivatives
        from fichero_server.llm import kraken_runtime

        monkeypatch.setattr(derivatives, "_progress_add", lambda *a, **k: None)
        monkeypatch.setattr(kraken_runtime, "runtime_status", lambda *a, **k: {"loads": True})
        queue_derivatives([ingested_image], library_path=test_package, db=db)

        kinds = {r[0] for r in db.execute_fetchall("SELECT kind FROM jobs WHERE subject = ?", (ingested_image.id,))}
        assert kinds == {derivatives.THUMBNAIL_KIND}
        assert not hasattr(derivatives, "SEGMENT_KIND")

    def _kinds(self, ingested_image, test_package, db, monkeypatch):
        from fichero_server.importers import derivatives
        from fichero_server.llm import kraken_runtime

        monkeypatch.setattr(derivatives, "_progress_add", lambda *a, **k: None)
        monkeypatch.setattr(kraken_runtime, "runtime_status", lambda *a, **k: {"loads": True})
        queue_derivatives([ingested_image], library_path=test_package, db=db)
        return {r[0] for r in db.execute_fetchall("SELECT kind FROM jobs WHERE subject = ?", (ingested_image.id,))}

    def test_a_page_with_a_regions_artifact_gets_none(self, ingested_image, test_package, db, monkeypatch):
        from fichero_server.importers import derivatives
        from fichero_server.models import Artifact

        db.save(Artifact(document_id=ingested_image.id, source_document_id=ingested_image.id, artifact_type="regions", content=""))

        assert self._kinds(ingested_image, test_package, db, monkeypatch) == {derivatives.THUMBNAIL_KIND}

    def test_a_page_whose_import_made_lines_gets_none(self, ingested_image, test_package, db, monkeypatch):
        from fichero_server.importers import derivatives
        from fichero_server.models.anchors import SourceAnchor
        from fichero_server.models.knowledge import ProvenanceKind
        from fichero_server.models.segments import Segment, SegmentPass, bbox_and_tile_from_anchor

        made = SegmentPass(document_id=ingested_image.id, name="alto", provenance_kind=ProvenanceKind.workflow)
        db.save(made)
        anchor = SourceAnchor(document_id=ingested_image.id, rect=[0.1, 0.1, 0.5, 0.1])
        x, y, w, h, tile = bbox_and_tile_from_anchor(anchor)
        db.save(Segment(document_id=ingested_image.id, pass_id=made.id, kind="line", anchor=anchor, bbox_x=x, bbox_y=y,
                        bbox_w=w, bbox_h=h, tile=tile, doc_kind="page", provenance_kind=ProvenanceKind.workflow, version=1))

        assert self._kinds(ingested_image, test_package, db, monkeypatch) == {derivatives.THUMBNAIL_KIND}

    def test_without_kraken_the_import_queues_the_thumbnail_alone(self, ingested_image, test_package, db, monkeypatch):
        from fichero_server.importers import derivatives
        from fichero_server.llm import kraken_runtime

        monkeypatch.setattr(derivatives, "_progress_add", lambda *a, **k: None)
        monkeypatch.setattr(kraken_runtime, "runtime_status", lambda *a, **k: {"loads": False})
        queue_derivatives([ingested_image], library_path=test_package, db=db)
        kinds = {r[0] for r in db.execute_fetchall("SELECT kind FROM jobs WHERE subject = ?", (ingested_image.id,))}

        assert kinds == {derivatives.THUMBNAIL_KIND}

    def test_the_job_segments_the_page_with_krakens_segmenter(
        self, ingested_image, test_package, db, monkeypatch
    ):
        """A recipe's find-regions step that picks Kraken runs through the runner and segments the imported page."""
        from fichero_server.llm import kraken_runtime
        from fichero_server.recipes import runner

        opened: list[str] = []
        monkeypatch.setattr(kraken_runtime, "segment_lines", lambda path, **k: opened.append(path) or {
            "width": 100, "height": 100, "lines": [], "regions": []})
        monkeypatch.setattr(runner, "_stop_asked", lambda parent: False)
        monkeypatch.setattr(runner.jobs, "say", lambda *a, **k: None)
        step: dict = {}

        _, status, _ = runner._run_regions(
            db, {"model": "kraken:blla", "provider": "kraken"}, [ingested_image.id], "run-1", step)

        assert status == "done"
        assert step["regions_found"]["pages"] == 1 and len(opened) == 1


class TestAHundredThousandFileImportIsOneActivityRow:
    """`importer.bulk-import-activity-visible` (#3308): the import's Activity row is one that moves, not one per file."""

    def test_100000_pages_make_one_started_and_one_completed_activity_and_a_progress_frame_every_fifth(
        self, test_package, monkeypatch
    ):
        from fichero_server.importers import derivatives

        activities: list[str] = []
        frames: list[tuple[int, int]] = []
        monkeypatch.setattr(derivatives, "_emit_queue_activity", lambda path, **kw: activities.append(kw["message"]))
        monkeypatch.setattr(derivatives, "_emit_queue_progress", lambda library, done, total: frames.append((done, total)))
        monkeypatch.setattr(derivatives, "_arm_stall_watchdog", lambda library: None)
        monkeypatch.setattr(derivatives, "_disarm_stall_watchdog", lambda: None)
        library = str(test_package)
        derivatives._progress.pop(derivatives._key(library), None)

        derivatives._progress_add(library, 100_000)
        for _ in range(100_000):
            derivatives._progress_tick(library)

        assert activities == ["Processing imported pages started", "Processing imported pages completed (100000 pages)"]
        assert frames[-1] == (100_000, 100_000)
        assert len(frames) == 1 + 100_000 // 5


class TestAPdfsPagesAreCountedAsTheirPicturesLand:
    """`importer.scale.prepare-pages-counts-what-lands` (#3308): a PDF's pages are counted by its thumbnail job, one
    as each page's picture lands, and the embed that follows counts none of them."""

    @pytest.fixture()
    def pdf_with_three_pages(self, db, test_package, monkeypatch):
        from PIL import Image

        from fichero_server.importers import derivatives

        source = Path(test_package).parent / "letters.pdf"
        sheets = [Image.new("RGB", (60, 80), (200, 200, 40 * n)) for n in range(3)]
        sheets[0].save(source, format="PDF", save_all=True, append_images=sheets[1:])
        from fichero_server.importers.ingest import IngestMode, ingest_file

        parent = ingest_file(
            source, mode=IngestMode.LINK, db=db, package_path=Path(test_package), extract_text=False, auto_embed=False,
        )
        parent.page_content = "the whole text"
        db.save(parent)
        pages = sorted(db.query(Document, parent_id=parent.id), key=lambda page: page.sequence)
        assert [page.doc_type for page in pages] == [DocType.page] * 3
        for page in pages[:2]:  # the third page is blank
            page.page_content = "words"
            db.save(page)
        counted: list[str] = []
        grown: list[int] = []
        monkeypatch.setattr(derivatives, "_progress_tick", lambda library: counted.append(library))
        monkeypatch.setattr(derivatives, "_progress_expand", lambda library, extra: grown.append(extra))
        monkeypatch.setattr(derivatives, "_embed_job_is_open", lambda db, doc_id: True)
        monkeypatch.setattr(derivatives, "_embed_one", lambda db, target, library: True)
        derivatives._counted_at_thumbnail.discard(parent.id)
        return derivatives, parent, pages, counted, grown

    def test_the_thumbnail_job_makes_each_pages_picture_and_counts_it(self, pdf_with_three_pages, test_package):
        from fichero_server.db.storage import has_thumbnail

        derivatives, parent, pages, counted, grown = pdf_with_three_pages

        derivatives._thumbnail_stage(parent.id, str(test_package))

        assert [has_thumbnail(page.id, Path(test_package)) for page in pages] == [True, True, True]
        assert grown == [3], "the queue grows by the PDF's pages, the blank one included, before the first is counted"
        assert len(counted) == 4, "three pages and the PDF itself"

    def test_the_embed_that_follows_counts_no_page_again(self, pdf_with_three_pages, test_package, db):
        derivatives, parent, _, counted, grown = pdf_with_three_pages
        derivatives._thumbnail_stage(parent.id, str(test_package))

        derivatives._embed_stage(parent.id, str(test_package))

        assert (len(counted), grown) == (4, [3])
        assert db.get(Document, parent.id).status == Status.completed

    def test_a_page_whose_picture_fails_is_still_counted(self, pdf_with_three_pages, test_package, monkeypatch):
        from fichero_server.db import storage

        derivatives, parent, pages, counted, _ = pdf_with_three_pages
        real = storage.ensure_thumbnail

        def no_picture_for_page_two(doc, **kwargs):
            if doc.id == pages[1].id:
                raise OSError("page 2 could not be drawn")
            return real(doc, **kwargs)

        monkeypatch.setattr(storage, "ensure_thumbnail", no_picture_for_page_two)

        derivatives._thumbnail_stage(parent.id, str(test_package))

        assert len(counted) == 4
