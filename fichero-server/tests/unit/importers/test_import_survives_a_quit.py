"""A folder import a quit cut off keeps its work and is offered again (#6829, #739).

Spec: docs/contributor_manual/specs/importer/importer.md -- `importer.resume.jobs-are-queued-with-each-batch`,
`importer.resume.an-interrupted-import-is-offered-again`. Driven through `import_folder_impl` (the body of
`POST /api/ingest/folder`), `jobs.resume`, `jobs.stopped_at_quit` and `jobs.continue_after_quit`, on the real jobs table.
"""
from __future__ import annotations

import time
from pathlib import Path

import pytest

from fichero_server.api.routes.ingest.core import IngestFolderRequest, import_folder_impl
from fichero_server.execution import jobs
from fichero_server.importers import derivatives, interrupted_import
from fichero_server.models import DocType, Document

FILES = 230  # more than two batches of `_INGEST_BATCH_SIZE` (100)


@pytest.fixture
def lib(db, monkeypatch, tmp_path):
    monkeypatch.setattr(jobs, "_scheduler", jobs._Scheduler())
    monkeypatch.setattr(derivatives, "auto_nlp_enabled", lambda: False)
    monkeypatch.setattr(derivatives, "_emit_queue_progress", lambda *a, **k: None)
    monkeypatch.setattr(derivatives, "_emit_queue_activity", lambda *a, **k: None)
    jobs.set_paused(True)  # nothing runs: the rows stay where the test puts them
    folder = tmp_path / "Box 3"
    folder.mkdir()
    for i in range(FILES):
        (folder / f"img{i:04d}.png").write_bytes(b"png-%d" % i)
    yield db, folder, Path(db.path).parent
    jobs.set_paused(False)


def _request(folder):
    return IngestFolderRequest(path=str(folder), mode="link", extract_text=False)


def _thumbnail_subjects(db):
    return {r[0] for r in db.execute_fetchall("SELECT subject FROM jobs WHERE kind = 'thumbnail'")}


def test_each_saved_batch_has_its_jobs_before_the_import_ends(lib):
    db, folder, library = lib
    seen = {"files": 0}

    def on_progress(current, total, fetching=0.0):
        seen["files"] = current

    # The import is cut off after the third batch's files would be next: no end-of-import queueing happens.
    with pytest.raises(RuntimeError, match="killed"):
        def kill():
            if seen["files"] >= 200:
                raise RuntimeError("killed")
            return False

        import_folder_impl(db, _request(folder), library, on_progress=on_progress, should_cancel=kill)

    saved = {d.id for d in db.query(Document) if d.path and d.doc_type != DocType.folder}
    assert len(saved) >= 200
    assert saved <= _thumbnail_subjects(db), "a saved page has no thumbnail job"


def test_a_cut_off_import_is_offered_again_and_makes_no_page_twice(lib):
    db, folder, library = lib
    request = _request(folder).model_dump(mode="json")
    row = interrupted_import.begin(db, request)
    state = {"n": 0}

    def on_progress(current, total, fetching=0.0):
        state["n"] = current
        interrupted_import.record_progress(db, row, current, total)

    import_folder_impl(db, _request(folder), library, on_progress=on_progress,
                       should_cancel=lambda: state["n"] >= 100)
    assert 0 < len(db.query(Document)) < FILES
    # the process dies here: the row stays running

    jobs.resume(db)
    stopped = jobs.stopped_at_quit(db)
    names = [s["name"] for s in stopped if s["kind"] == interrupted_import.IMPORT_KIND]
    assert len(names) == 1 and names[0].startswith("Import of Box 3 stopped at ") and names[0].endswith(f" of {FILES:,} files")

    own = [s["id"] for s in stopped if s["kind"] == interrupted_import.IMPORT_KIND]
    assert jobs.continue_after_quit(db, own) == own
    jobs.set_paused(False)  # the lane runs the import again from its stored request
    deadline = time.monotonic() + 60
    while time.monotonic() < deadline:
        state = db.execute_fetchone("SELECT state FROM jobs WHERE id = ?", [own[0]])[0]
        if state not in ("waiting", "running"):
            break
        time.sleep(0.2)
    assert state == "done", state

    paths = [d.path for d in db.query(Document) if d.path and d.doc_type != DocType.folder]
    assert len(paths) == FILES and len(set(paths)) == FILES


def test_the_synchronous_import_action_writes_and_ends_its_import_row(lib, monkeypatch):
    from fichero_server.actions.registry import ActionContext, registry
    from fichero_server.api.routes.ingest import core

    monkeypatch.setattr(core, "_is_allowed_local_path", lambda path: True)

    db, folder, library = lib
    seen: list[tuple[str, str]] = []

    def on_progress(current, total, fetching=0.0):
        seen.extend(db.execute_fetchall("SELECT kind, state FROM jobs WHERE kind = ?", [interrupted_import.IMPORT_KIND]))

    ctx = ActionContext(actor="cli", library_path=str(library), is_bootstrap=True, on_progress=on_progress)
    registry.invoke(db, "import.folder", _request(folder).model_dump(mode="json"), ctx)

    assert seen and set(seen) == {(interrupted_import.IMPORT_KIND, "running")}, seen
    rows = db.execute_fetchall("SELECT state, subject FROM jobs WHERE kind = ?", [interrupted_import.IMPORT_KIND])
    assert rows == [("done", str(folder))], rows


def test_a_synchronous_import_that_fails_ends_its_row_failed(lib, monkeypatch):
    from fichero_server.actions.registry import ActionContext, registry
    from fichero_server.api.routes.ingest import core

    monkeypatch.setattr(core, "_is_allowed_local_path", lambda path: True)

    db, folder, library = lib

    def on_progress(current, total, fetching=0.0):
        raise RuntimeError("disk gone")

    ctx = ActionContext(actor="cli", library_path=str(library), is_bootstrap=True, on_progress=on_progress)
    with pytest.raises(Exception):
        registry.invoke(db, "import.folder", _request(folder).model_dump(mode="json"), ctx)

    rows = db.execute_fetchall("SELECT state FROM jobs WHERE kind = ?", [interrupted_import.IMPORT_KIND])
    assert rows == [("failed",)], rows


def test_dismissing_the_offered_import_removes_it_and_it_is_not_offered_at_the_next_open(lib):
    db, folder, library = lib
    row = interrupted_import.begin(db, _request(folder).model_dump(mode="json"))
    interrupted_import.record_progress(db, row, 100, FILES)
    jobs.resume(db)  # the process died with the row running
    assert [s["id"] for s in jobs.stopped_at_quit(db) if s["kind"] == interrupted_import.IMPORT_KIND] == [row]

    deleted, skipped = jobs.delete_jobs(db, [row])

    assert (deleted, skipped) == ([row], [])
    assert jobs.stopped_at_quit(db) == []
    jobs.resume(db)  # the next open
    assert jobs.stopped_at_quit(db) == []
    assert not db.query(Document), "dismissing runs nothing"


def test_dismissing_a_cut_off_import_leaves_the_pages_it_made(lib):
    db, folder, library = lib
    row = interrupted_import.begin(db, _request(folder).model_dump(mode="json"))
    state = {"n": 0}

    def on_progress(current, total, fetching=0.0):
        state["n"] = current
        interrupted_import.record_progress(db, row, current, total)

    import_folder_impl(db, _request(folder), library, on_progress=on_progress, should_cancel=lambda: state["n"] >= 100)
    made = sorted(d.id for d in db.query(Document))
    assert 0 < len(made) < FILES
    jobs.resume(db)  # the process died with the row running

    assert jobs.delete_jobs(db, [row]) == ([row], [])

    assert sorted(d.id for d in db.query(Document)) == made, "Dismiss drops the offer, never a page"
    assert [s for s in jobs.stopped_at_quit(db) if s["kind"] == interrupted_import.IMPORT_KIND] == []


def test_a_running_import_is_named_by_its_count_and_not_as_stopped(lib):
    db, folder, library = lib
    detail = {"name": "Box 3", "done": 100, "total": FILES}
    assert interrupted_import._name(db, str(folder), detail) == f"Import of Box 3 · 100 of {FILES:,} files"
    assert interrupted_import._name(db, str(folder), {**detail, "stopped": True}) == f"Import of Box 3 stopped at 100 of {FILES:,} files"
