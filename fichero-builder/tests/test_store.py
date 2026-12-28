"""builder-console.store.one-database: the one SQLite store is rebuilt from journal.jsonl; a crash between a journal write and a store write is repaired on the next open."""
from __future__ import annotations

import json

import pytest

from fichero_builder import store


def _line(event: str, **fields) -> bytes:
    return (json.dumps({"ts": "2026-12-27T10:00:00", "event": event, **fields}, sort_keys=True) + "\n").encode()


def test_a_store_built_live_equals_one_rebuilt_from_the_journal(tmp_path):
    journal = tmp_path / "journal.jsonl"
    live = store.Store(tmp_path / "live.sqlite")
    for i in range(5):
        with journal.open("ab") as f:
            f.write(_line("since", issue=i, key=f"k{i}"))
        live.sync(journal)  # one sync per journal write, as the live loop does
    rebuilt = store.rebuild(tmp_path / "rebuilt.sqlite", journal)
    assert live.rows() == rebuilt.rows()
    assert [r.event for r in rebuilt.rows()] == ["since"] * 5
    assert [r.line for r in rebuilt.rows()] == [1, 2, 3, 4, 5]


def test_a_journal_line_written_before_a_crash_is_applied_on_the_next_open(tmp_path):
    journal, db = tmp_path / "journal.jsonl", tmp_path / "s.sqlite"
    journal.write_bytes(_line("alert", id="a1"))
    store.Store(db).sync(journal)
    with journal.open("ab") as f:  # the journal write lands, then the process dies before the store write
        f.write(_line("alert", id="a2"))
    reopened = store.open_store(db, journal)  # the next open repairs the store from the journal
    assert [r.body["id"] for r in reopened.rows()] == ["a1", "a2"]


def test_a_torn_last_line_is_not_applied_until_it_is_complete(tmp_path):
    journal, db = tmp_path / "journal.jsonl", tmp_path / "s.sqlite"
    whole = _line("alert", id="a1")
    journal.write_bytes(whole + b'{"event": "alert", "id": "a')  # a half-written line, no newline
    s = store.Store(db)
    assert s.sync(journal) == 1
    assert [r.body["id"] for r in s.rows()] == ["a1"]
    with journal.open("ab") as f:
        f.write(b'2"}\n')
    assert s.sync(journal) == 1
    assert [r.body["id"] for r in s.rows()] == ["a1", "a2"]


def test_a_journal_that_shrank_refuses_and_says_to_rebuild(tmp_path):
    journal, db = tmp_path / "journal.jsonl", tmp_path / "s.sqlite"
    journal.write_bytes(_line("alert", id="a1") + _line("alert", id="a2"))
    store.Store(db).sync(journal)
    journal.write_bytes(_line("alert", id="a1"))  # rewritten shorter than what the store has applied
    with pytest.raises(store.StoreError, match="rebuild"):
        store.open_store(db, journal)


def test_rebuild_drops_rows_the_journal_does_not_have(tmp_path):
    journal, db = tmp_path / "journal.jsonl", tmp_path / "s.sqlite"
    journal.write_bytes(_line("alert", id="a1"))
    s = store.Store(db)
    s.sync(journal)
    s.db.execute("INSERT INTO events VALUES (99, 'x', 'stray', '{}')")  # a row the journal never wrote
    s.db.commit()
    s.close()
    rebuilt = store.rebuild(db, journal)
    assert [r.line for r in rebuilt.rows()] == [1]


def test_a_rotated_journal_refuses_even_when_the_new_file_has_grown_past_the_old_offset(tmp_path):
    journal, db = tmp_path / "journal.jsonl", tmp_path / "s.sqlite"
    journal.write_bytes(_line("alert", id="a1"))
    store.Store(db).sync(journal)
    journal.rename(tmp_path / "journal-2026-12-27.jsonl")  # rotated: a new file, new first bytes, larger than the old offset
    journal.write_bytes(b"".join(_line("since", issue=i, key=f"longer-key-{i}") for i in range(20)))
    with pytest.raises(store.StoreError, match="rotated"):
        store.open_store(db, journal)


def test_rebuild_replays_rotated_files_oldest_first_then_the_live_journal(tmp_path):
    import gzip
    (tmp_path / "journal-2026-12-25.jsonl.gz").write_bytes(gzip.compress(_line("alert", id="a1")))
    (tmp_path / "journal-2026-12-26.jsonl").write_bytes(_line("alert", id="a2"))
    journal = tmp_path / "journal.jsonl"
    journal.write_bytes(_line("alert", id="a3"))
    s = store.rebuild(tmp_path / "s.sqlite", journal)
    assert [(r.line, r.body["id"]) for r in s.rows()] == [(1, "a1"), (2, "a2"), (3, "a3")]
    with journal.open("ab") as f:  # and the rebuilt store goes on from the live file
        f.write(_line("alert", id="a4"))
    assert s.sync(journal) == 1
    assert s.rows()[-1].line == 4


def test_rebuild_commits_the_rotated_rows_in_batches(tmp_path, monkeypatch):
    """A long rotated history is applied every BATCH rows, never held whole."""
    monkeypatch.setattr(store, "BATCH", 2)
    (tmp_path / "journal-2026-12-26.jsonl").write_bytes(b"".join(_line("alert", id=f"a{i}") for i in range(5)))
    journal = tmp_path / "journal.jsonl"
    journal.write_bytes(_line("alert", id="live"))
    sizes = []
    real = store.Store._apply
    monkeypatch.setattr(store.Store, "_apply", lambda self, rows, lines, **m: (sizes.append(len(rows)), real(self, rows, lines, **m))[1])
    s = store.rebuild(tmp_path / "s.sqlite", journal)
    assert max(sizes) <= 2 and [r.body["id"] for r in s.rows()] == ["a0", "a1", "a2", "a3", "a4", "live"]
