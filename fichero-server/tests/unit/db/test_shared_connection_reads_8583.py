"""#8583: a read on the library's one shared connection runs under the library's lock.

`_collect_folder_descendants_helper` ran `conn.execute(...).fetchall()` outside `db._lock`; a statement from
another thread replaced its result, so the document view got rows of the wrong shape (`too many values to
unpack`) and `query_in` got a hex id cast to INT32.
"""

from __future__ import annotations

import threading

import pytest

from fichero_server.db import Database
from fichero_server.models import DocType, Document
from fichero_server.models.knowledge import KnowledgeClaim


class _LockCheckingConnection:
    """Proxies a connection and records every statement run while the library's lock was NOT held."""

    def __init__(self, conn, db):
        self._conn, self._db, self.unlocked = conn, db, []

    def execute(self, sql, *args, **kwargs):
        if not self._db._lock._is_owned():
            self.unlocked.append(sql)
        return self._conn.execute(sql, *args, **kwargs)

    def __getattr__(self, name):
        return getattr(self._conn, name)


@pytest.fixture
def library(tmp_path):
    db = Database(tmp_path / "shared.duckdb")
    db.save(Document(id="root", name="root", doc_type=DocType.folder))
    db.save(Document(id="mid", name="mid", parent_id="root", doc_type=DocType.folder))
    db.save(Document(id="leaf", name="leaf", parent_id="mid", doc_type=DocType.file))
    yield db
    db.close()


def test_folder_descendants_come_from_nested_folders(library):
    assert library._collect_folder_descendants("root") == {"root", "mid", "leaf"}


def test_folder_descendants_read_under_the_library_lock(library):
    spy = _LockCheckingConnection(library.conn, library)
    library.conn = spy
    assert library._collect_folder_descendants("root") == {"root", "mid", "leaf"}
    assert spy.unlocked == []


def test_row_shape_of_the_library_connection_for_one_and_three_columns(library):
    one = library.execute_fetchall("SELECT id FROM documents WHERE id = $i", {"i": "leaf"})
    three = library.execute_fetchall("SELECT id, parent_id, name FROM documents WHERE id = $i", {"i": "leaf"})
    assert one == [("leaf",)]
    assert three == [("leaf", "mid", "leaf")]


def test_descendants_and_query_in_with_hex_ids_agree_across_threads(library):
    hex_ids = ["0a1b2c3d4e5f60718293a4b5c6d7e8f9", "123456789012345678901234567890ab"]
    errors: list[BaseException] = []

    def descendants():
        try:
            for _ in range(200):
                assert library._collect_folder_descendants("root") == {"root", "mid", "leaf"}
        except BaseException as exc:  # noqa: BLE001 - the test reports whatever a worker raised
            errors.append(exc)

    def claims():
        try:
            for _ in range(200):
                assert library.query_in(KnowledgeClaim, "source_document_id", hex_ids) == []
        except BaseException as exc:  # noqa: BLE001
            errors.append(exc)

    workers = [threading.Thread(target=f) for f in (descendants, claims, descendants, claims)]
    for worker in workers:
        worker.start()
    for worker in workers:
        worker.join()
    assert errors == []
