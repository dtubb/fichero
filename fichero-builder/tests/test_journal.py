"""dev-workflows.run.records-are-truth: the journal is append-only JSON lines, intents without a done are open, one flock."""
from __future__ import annotations

import errno
import fcntl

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


def test_a_full_disk_in_the_journal_does_not_raise_into_the_tick_and_holds_new_work_with_one_alert(monkeypatch, capsys):
    """local.reliable.full-disk-does-not-kill-the-loop (#8717): ENOSPC on append is caught, one alert, the row is kept and written later."""
    journal.append("worker", task="before", window="w")
    real = journal.Path.open
    full = [True]

    def fake_open(self, mode="r", *a, **k):
        if "a" in mode and full[0]:
            raise OSError(errno.ENOSPC, "No space left on device")
        return real(self, mode, *a, **k)
    monkeypatch.setattr(journal.Path, "open", fake_open)
    journal.append("worker", task="held-1", window="w")  # does not raise
    journal.append("worker", task="held-2", window="w")
    assert [e.get("task") for e in journal.read()] == ["before"]
    assert capsys.readouterr().err.count("held in memory") == 1, "one alert, not one per row"
    full[0] = False
    journal.append("worker", task="after", window="w")
    rows = journal.read()
    assert [e.get("task") for e in rows if e["event"] == "worker"] == ["before", "held-1", "held-2", "after"]
    assert sum(e["event"] == "alert" for e in rows) == 1 and "full" in next(e for e in rows if e["event"] == "alert")["what"]
