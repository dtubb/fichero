"""dev-workflows.run.records-are-truth: the journal is append-only JSON lines, intents without a done are open, one flock."""
from __future__ import annotations

import errno
import fcntl
import os

import pytest

from fichero_builder import journal


@pytest.fixture(autouse=True)
def _state(tmp_path, monkeypatch):
    monkeypatch.setattr(journal, "STATE", tmp_path)


def test_lines_are_appended_and_read_back_in_order():
    journal.append("worker", task="t", window="w")
    journal.append("transition", issue=5, to="coding", why="a")
    assert [e["event"] for e in journal.read()] == ["worker", "transition"]
    assert journal.read()[1]["ts"]


def test_an_incomplete_item_line_is_refused():
    with pytest.raises(ValueError, match="lacks"):
        journal.append("item", issue=5)


def test_open_intents_are_those_without_a_done():
    journal.append("intent", task="t", what="worktree")
    journal.append("intent", task="t", what="tell")
    journal.append("done", task="t", what="tell")
    assert [i["what"] for i in journal.open_intents()] == ["worktree"]


def test_second_holder_waits_on_the_lock_and_it_is_a_real_flock():
    with journal.Lock("test-run") as lk, open(lk.p) as other:
        with pytest.raises(BlockingIOError):
            with journal.Lock("test-run", wait=False):
                pass
        with pytest.raises(BlockingIOError):
            fcntl.flock(other.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
    with journal.Lock("test-run", wait=False):
        pass  # free again


@pytest.fixture(autouse=True)
def _no_held_rows():
    journal._HELD.clear()
    journal._DROPPED[0] = 0
    yield
    journal._HELD.clear()
    journal._DROPPED[0] = 0


def _fill(monkeypatch, full, partial=False):
    real = os.write

    def fake(fd, data):
        if full[0]:
            if partial:
                real(fd, data[: len(data) // 2])
                return len(data) // 2
            raise OSError(errno.ENOSPC, "No space left on device")
        return real(fd, data)
    monkeypatch.setattr(journal.os, "write", fake)


def test_a_full_disk_in_the_journal_does_not_raise_into_the_tick_and_holds_new_work_with_one_alert(monkeypatch, capsys):
    """local.reliable.full-disk-does-not-kill-the-loop (#8717): ENOSPC on append is caught, one alert, the row is kept and written later."""
    journal.append("worker", task="before", window="w")
    full = [True]
    _fill(monkeypatch, full)
    journal.append("worker", task="held-1", window="w")  # does not raise
    journal.append("worker", task="held-2", window="w")
    assert [e.get("task") for e in journal.read()] == ["before"]
    assert capsys.readouterr().err.count("held in memory") == 1, "one alert, not one per row"
    full[0] = False
    journal.append("worker", task="after", window="w")
    rows = journal.read()
    assert [e.get("task") for e in rows if e["event"] == "worker"] == ["before", "held-1", "held-2", "after"]
    alerts = [e for e in rows if e["event"] == "alert"]
    assert len(alerts) == 1 and "full" in alerts[0]["what"]
    journal.append("alert", id="x-1", lane="l", step="s")
    assert alerts[0]["id"] == "harness-journal-1" and journal.next_alert_number() == 2, "the id ends in the alert's number"


def test_a_write_cut_short_by_a_full_disk_leaves_no_half_row_and_no_row_twice(monkeypatch):
    journal.append("worker", task="before", window="w")
    full = [True]
    _fill(monkeypatch, full, partial=True)
    journal.append("worker", task="held", window="w")
    assert [e.get("task") for e in journal.read()] == ["before"], "the half that got out was cut back"
    full[0] = False
    journal.append("worker", task="after", window="w")
    assert [e.get("task") for e in journal.read() if e["event"] == "worker"] == ["before", "held", "after"]


def test_the_held_rows_are_capped_and_the_drop_is_one_row_when_the_disk_frees(monkeypatch):
    monkeypatch.setattr(journal, "HELD_CAP", 5)
    full = [True]
    _fill(monkeypatch, full)
    for i in range(12):
        journal.append("worker", task=f"t{i}", window="w")
    assert len(journal._HELD) == 5 and journal._HELD[0]["event"] == "alert"
    full[0] = False
    journal.append("worker", task="after", window="w")
    rows = journal.read()
    assert [e["count"] for e in rows if e["event"] == "journal-dropped"] == [8]
    assert [e.get("task") for e in rows if e["event"] == "worker"][-1] == "after"


def test_a_row_another_process_appended_before_a_failed_write_survives(monkeypatch):
    """#8717 review: a write that raises wrote nothing, so growth since the size read is another process's row and is never cut back."""
    journal.append("worker", task="before", window="w")
    real = os.write

    def fake(fd, data):
        with open(journal.path(), "a") as other:  # another process appends between our fstat and our write
            other.write('{"event": "worker", "task": "theirs", "window": "w"}\n')
        monkeypatch.setattr(journal.os, "write", real)
        raise OSError(errno.ENOSPC, "No space left on device")
    monkeypatch.setattr(journal.os, "write", fake)
    journal.append("worker", task="held", window="w")
    assert [e.get("task") for e in journal.read()] == ["before", "theirs"]
