"""#7119: one source for every "working" indicator: the engine's live per-item state, a folder rolling up what is under it."""
from __future__ import annotations

from fichero_server.execution import jobs
from fichero_server.models import DocType, Document, FileType


def _folder_of_five(db):
    jobs._ensure(db)
    db.save(Document(id="folder", name="Box", doc_type=DocType.folder, metadata={}))
    db.save(Document(id="outer", name="Outer", doc_type=DocType.folder, metadata={}))
    db.execute("UPDATE documents SET parent_id = 'outer' WHERE id = 'folder'")
    for n in range(5):
        db.save(Document(id=f"p{n}", name=f"p{n}.jpg", doc_type=DocType.file, file_type=FileType.image, metadata={}))
        db.execute("UPDATE documents SET parent_id = 'folder' WHERE id = ?", [f"p{n}"])
    run = jobs._insert(db, "workflow", "run-7119", None, "owner")
    step = jobs._insert(db, "workflow-step", "run-7119:read", None, "owner")
    jobs.set_parent(db, step, run)
    db.execute("UPDATE jobs SET state = 'running' WHERE id IN (?, ?)", [run, step])
    return step


def _page(db, step, doc, state):
    leaf = f"leaf-{doc}"
    if db.execute_fetchall("SELECT 1 FROM jobs WHERE id = ?", [leaf]):
        db.execute("UPDATE jobs SET state = ? WHERE id = ?", [state, leaf])
    else:
        db.execute(
            "INSERT INTO jobs (id, kind, subject, state, parent_id, created_at, started_by) "
            "VALUES (?, 'read-a-page', ?, ?, ?, now(), 'owner')", [leaf, doc, state, step])


def test_a_page_spins_exactly_while_its_work_runs_and_its_folders_roll_up(db):
    step = _folder_of_five(db)
    for n in range(5):
        _page(db, step, f"p{n}", "waiting")
    assert jobs.item_states(db) == {}
    _page(db, step, "p0", "running")
    _page(db, step, "p1", "running")
    states = jobs.item_states(db)
    assert {k: v for k, v in states.items()} == {
        "p0": "running", "p1": "running", "folder": "running", "outer": "running"}
    _page(db, step, "p0", "done")
    assert "p0" not in jobs.item_states(db) and jobs.item_states(db)["folder"] == "running"
    _page(db, step, "p1", "done")
    assert jobs.item_states(db) == {}


def test_a_failed_page_shows_failed_and_a_folder_with_only_a_failure_under_it_shows_failed(db):
    step = _folder_of_five(db)
    for n, state in enumerate(["done", "done", "failed", "running", "waiting"]):
        _page(db, step, f"p{n}", state)
    states = jobs.item_states(db)
    assert states["p2"] == "failed" and states["p3"] == "running"
    assert states["folder"] == "running", "work still running under it wins over a failure"
    _page(db, step, "p3", "done")
    states = jobs.item_states(db)
    assert states == {"p2": "failed", "folder": "failed", "outer": "failed"}


def test_the_route_answers_with_the_engines_states(db):
    import asyncio

    from fichero_server.api.routes.system.activity import get_item_states

    step = _folder_of_five(db)
    _page(db, step, "p0", "running")
    got = asyncio.run(get_item_states.__wrapped__.__wrapped__(db=db))
    assert got.items == {"p0": "running", "folder": "running", "outer": "running"}


def test_the_roll_up_reads_the_database_twice_however_many_pages_run(db):
    step = _folder_of_five(db)
    for n in range(5):
        _page(db, step, f"p{n}", "running")
    reads = []
    real = db.execute_fetchall
    db.execute_fetchall = lambda *a, **k: (reads.append(a[0]), real(*a, **k))[1]
    try:
        states = jobs.item_states(db)
    finally:
        del db.execute_fetchall
    assert states["outer"] == "running" and len(reads) <= 3


def test_clearing_a_failed_page_takes_its_red_mark_and_its_folders_off(db):
    step = _folder_of_five(db)
    _page(db, step, "p2", "failed")
    assert jobs.item_states(db)["folder"] == "failed"
    jobs.clear_failed(db)
    assert jobs.item_states(db) == {}
