"""An interrupt inside db.transaction() rolls its writes back and frees the transaction (#9508).

A KeyboardInterrupt is a BaseException, not an Exception. A transaction that is left open by one would make the next
file's import start inside it, so the rollback must run for every exit, not only for Exception.
"""

from __future__ import annotations

import pytest

from fichero_server.models import Document, DocType


def _doc(doc_id: str) -> Document:
    return Document(id=doc_id, name=doc_id, doc_type=DocType.file)


def test_a_keyboard_interrupt_in_the_body_rolls_back_and_releases_the_gate(db):
    with pytest.raises(KeyboardInterrupt):
        with db.transaction():
            db.save(_doc("interrupted-9508"))
            raise KeyboardInterrupt("forced: the process is interrupted mid-transaction")

    ids = {d.id for d in db.all(Document)}
    assert "interrupted-9508" not in ids, "the interrupted transaction's write was committed"
    assert not db.in_transaction, "the interrupted transaction left the connection in a transaction"


def test_the_next_transaction_works_after_an_interrupt(db):
    with pytest.raises(KeyboardInterrupt):
        with db.transaction():
            db.save(_doc("interrupted-9508-b"))
            raise KeyboardInterrupt("forced")

    with db.transaction():
        db.save(_doc("after-9508"))

    ids = {d.id for d in db.all(Document)}
    assert "after-9508" in ids
    assert "interrupted-9508-b" not in ids
