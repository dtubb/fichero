"""One checkpointer per library per process for the run routes and the recovery sweep (#8413 item 1)."""
import asyncio

from fichero_server.workflows import checkpointer as cp
from fichero_server.workflows import run_account


def _count_opens(monkeypatch):
    opened = []
    real = cp.AsyncDuckDBCheckpointer.from_db_path.__func__

    def counting(cls, *args, **kwargs):
        opened.append(args)
        return real(cls, *args, **kwargs)

    monkeypatch.setattr(cp.AsyncDuckDBCheckpointer, "from_db_path", classmethod(counting))
    return opened


def test_a_recovery_sweep_and_the_routes_share_the_library_reader(db, monkeypatch):
    from fichero_server.workflows.completion import settle_documents_for_dead_run

    opened = _count_opens(monkeypatch)
    run_account._READERS.clear()
    assert run_account.shared_reader(db.path) is run_account.shared_reader(db.path)
    asyncio.run(run_account._checkpoint(db, "thread-x"))
    asyncio.run(settle_documents_for_dead_run(db, "thread-x", "failed", {}))
    asyncio.run(settle_documents_for_dead_run(db, "thread-y", "failed", {}))
    assert len(opened) == 1


def test_releasing_the_library_closes_the_shared_reader(db):
    run_account._READERS.clear()
    reader = run_account.shared_reader(db.path)
    run_account.release_readers(db.path)
    assert not run_account._READERS
    assert run_account.shared_reader(db.path) is not reader
    run_account.release_readers()
