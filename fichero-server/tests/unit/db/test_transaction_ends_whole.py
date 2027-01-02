"""A transaction whose connection is invalidated part-way commits none of its writes (#8055).

A reconnect opens a fresh connection, and the transaction's BEGIN was on the old one. The writes that follow the reconnect
must not be committed without the writes before it: the transaction is all or nothing.
"""

from __future__ import annotations

import duckdb
import pytest
from fichero_server.models import Document, DocType


def _doc(doc_id: str) -> Document:
    return Document(id=doc_id, name=doc_id, doc_type=DocType.file)


def test_a_reconnect_after_the_second_of_four_writes_commits_none_of_them(db, monkeypatch):
    real = db.conn
    armed = {"on": False}

    class Conn:
        def __getattr__(self, name):
            return getattr(real, name)

        def execute(self, *args, **kwargs):
            if armed["on"]:
                armed["on"] = False
                raise duckdb.FatalException(
                    "FATAL Error: database has been invalidated because of a previous fatal error: Input/output error"
                )
            return real.execute(*args, **kwargs)

    names = [f"ends-whole-8055-{n}" for n in range(1, 5)]
    monkeypatch.setattr(db, "conn", Conn())
    # The invalidated write ends the transaction with an error that says it was rolled back; it is not retried on a
    # fresh connection, which would commit the writes after it without the ones before it.
    with pytest.raises(duckdb.FatalException, match="rolled back"):
        with db.transaction():
            db.save(_doc(names[0]))
            db.save(_doc(names[1]))
            armed["on"] = True
            db.save(_doc(names[2]))
            db.save(_doc(names[3]))

    ids = {d.id for d in db.all(Document)}
    committed = [n for n in names if n in ids]
    assert committed == [], f"writes committed after a reconnect inside one transaction: {committed}"
    assert not db.in_transaction
