"""An interrupt inside db.transaction() rolls its writes back and frees the transaction (#9508).

A KeyboardInterrupt is a BaseException, not an Exception. A transaction that is left open by one would make the next
file's import start inside it, so the rollback must run for every exit, not only for Exception.

Guards `data.concurrency.transaction-always-ends` (data-layer.md): after an interrupt, a write from another thread gets the
gate and commits.
"""

from __future__ import annotations

import threading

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


def test_a_write_from_another_thread_after_an_interrupt_gets_the_gate_and_commits(db):
    """`data.concurrency.transaction-always-ends`: the interrupted transaction frees its gate, so a write on another
    thread is not blocked by it."""
    with pytest.raises(KeyboardInterrupt):
        with db.transaction():
            db.save(_doc("interrupted-9508-c"))
            raise KeyboardInterrupt("forced")

    errors: list[BaseException] = []

    def write_from_another_thread() -> None:
        try:
            with db.transaction():
                db.save(_doc("thread-after-9508"))
        except BaseException as exc:  # reported by the assert below, not lost on the thread
            errors.append(exc)

    writer = threading.Thread(target=write_from_another_thread)
    writer.start()
    writer.join(timeout=30)
    assert not writer.is_alive(), "a write from another thread waited on the gate the interrupt left held"
    assert not errors, f"the write from another thread failed: {errors}"

    ids = {d.id for d in db.all(Document)}
    assert "thread-after-9508" in ids
    assert "interrupted-9508-c" not in ids
