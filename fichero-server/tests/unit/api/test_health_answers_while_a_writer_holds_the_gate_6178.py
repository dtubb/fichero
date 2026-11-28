"""Health answers while a writer holds the library's transaction gate (`engine.health-answers-under-load`, #6178).

WHY: the app's heartbeat carries the library header, and health counted the open library's documents through the gated
connection, so a long write (a Kraken save, an import's embeds) held the answer, the app counted missed pings and
restarted a working engine.
"""
from __future__ import annotations

import threading
import time

import pytest

from fichero_server.db import db_manager
from fichero_server.models import DocType, Document, Status


def test_health_with_a_library_answers_while_a_writer_holds_the_gate(client, test_package):
    db = db_manager.get_database(test_package)
    db.save(Document(name="letter.jpg", doc_type=DocType.file, status=Status.pending))
    held, release = threading.Event(), threading.Event()

    def writer():
        with db._transaction_gate:
            held.set()
            release.wait(60)  # released below; the ceiling only frees a broken run

    holder = threading.Thread(target=writer, name="test-gate-holder", daemon=True)
    holder.start()
    assert held.wait(5)
    answers: list = []
    asker = threading.Thread(target=lambda: answers.append(client.get("/api/health")), daemon=True)
    try:
        asker.start()
        asker.join(5)
        assert answers, "health waited on the writer's transaction gate"
    finally:
        release.set()
        holder.join(10)
        asker.join(10)
    body = answers[0].json()
    assert answers[0].status_code == 200 and body["status"] == "healthy"
    assert body["document_count"] == 1, "the count is the committed one, read beside the writer"


@pytest.mark.timing
@pytest.mark.slow
def test_health_answers_within_the_ping_deadline_all_through_a_ten_second_writer(client, test_package):
    """The measured answer `engine.run-account-reads-off-the-loop` owed (#6176): a writer holds the gate for 10 s (the
    review saw 17 s), health is asked once a second, and every answer comes back in under 2 s, the app's deadline for a
    ping (`EngineReadinessProbe.healthTimeout`). The control: a gated read
    asked during the hold does not answer until the writer lets go, so the hold is a real one."""
    db = db_manager.get_database(test_package)
    db.save(Document(name="letter.jpg", doc_type=DocType.file, status=Status.pending))
    held, release = threading.Event(), threading.Event()

    def writer():
        with db._transaction_gate:
            held.set()
            release.wait(60)  # released below; the ceiling only frees a broken run

    gated: list = []

    def gated_read():
        with db._transaction_gate:
            gated.append(time.monotonic())

    holder = threading.Thread(target=writer, name="test-gate-holder", daemon=True)
    reader = threading.Thread(target=gated_read, name="test-gated-reader", daemon=True)
    holder.start()
    assert held.wait(5)
    took: list[float] = []
    try:
        reader.start()
        started = time.monotonic()
        while time.monotonic() - started < 10:
            asked = time.monotonic()
            answer = client.get("/api/health")
            took.append(time.monotonic() - asked)
            assert answer.status_code == 200 and answer.json()["status"] == "healthy"
            assert took[-1] < 2.0, f"health took {took[-1]:.2f} s behind a writer (answer {len(took)})"
            time.sleep(1)
        assert not gated, "the control read got through the gate: the writer was not holding it"
    finally:
        release.set()
        holder.join(10)
        reader.join(10)
    assert gated, "the control read never ran once the writer let go"
    assert len(took) >= 5, f"health was asked {len(took)} times in 10 s"
