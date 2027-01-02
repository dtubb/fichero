"""#9330: `queue.load()` parses queue.json once per change of the file, not once per call; a caller gets its own copy."""
from __future__ import annotations

import json

import pytest

from fichero_builder import journal, queue


@pytest.fixture
def state(tmp_path, monkeypatch):
    monkeypatch.setattr(journal, "STATE", tmp_path / "s")
    (tmp_path / "s").mkdir()
    return tmp_path


def _lanes(n: int) -> list[dict]:
    return [{"id": f"l{i}", "worktree": f"/w/l{i}", "seq": 0, "cursor": 0, "feed": "", "paused": False, "steps": []} for i in range(n)]


def test_a_tick_of_unchanged_lanes_parses_queue_json_once_and_a_store_parses_it_again(state, monkeypatch):
    queue.save(_lanes(15))
    parses, real = [], json.loads
    monkeypatch.setattr(queue.json, "loads", lambda s, *a, **k: parses.append(1) or real(s, *a, **k))
    for _ in range(40):  # the reads one tick makes through its helpers
        assert len(queue.load()) == 15
    assert len(parses) == 1
    lane = queue.load()[0]
    lane["seq"] = 7
    queue.store(lane)
    assert queue.load()[0]["seq"] == 7
    assert len(parses) == 2


def test_a_caller_editing_what_load_returned_changes_nothing_the_next_read_sees(state):
    queue.save(_lanes(2))
    first = queue.load()
    first[0]["steps"].append({"step": "9.9"})
    first[1]["paused"] = True
    assert queue.load()[0]["steps"] == [] and queue.load()[1]["paused"] is False
