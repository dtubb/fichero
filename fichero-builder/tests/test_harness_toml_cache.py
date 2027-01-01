"""#9331: harness.toml is parsed once per change of the file, and a lane's rules.json is rewritten only when its content changes."""
from __future__ import annotations

import tomllib
from pathlib import Path

import pytest

from fichero_builder import journal, queue


@pytest.fixture
def world(tmp_path, monkeypatch):
    monkeypatch.setattr(journal, "STATE", tmp_path / "s")
    (tmp_path / "s").mkdir()
    root, feed = tmp_path / "root", tmp_path / "feed"
    root.mkdir(), feed.mkdir()
    (root / "harness.toml").write_text('[models]\nfoo = "x"\n')
    queue.save([{"id": "l1", "worktree": "/w", "seq": 0, "cursor": 0, "feed": str(feed), "paused": False, "steps": []},
                {"id": "l2", "worktree": "/w2", "seq": 0, "cursor": 0, "feed": str(feed.parent / "feed2"), "paused": False, "steps": []}])
    (feed.parent / "feed2").mkdir()
    return root, feed


def test_three_ticks_over_an_unchanged_harness_toml_parse_and_write_nothing_after_the_first(world, monkeypatch):
    root, feed = world
    parses, writes, real_loads, real_replace = [], [], tomllib.loads, Path.replace
    monkeypatch.setattr(tomllib, "loads", lambda s, *a, **k: parses.append(1) or real_loads(s, *a, **k))
    monkeypatch.setattr(Path, "replace", lambda self, target: writes.append(str(target)) or real_replace(self, target))
    queue.publish_all(root)
    assert len(parses) >= 1 and len(writes) == 2  # the first tick: each lane gets its copy, the lane's file is new
    parses.clear(), writes.clear()
    queue.publish_all(root)
    queue.publish_all(root)
    assert parses == [] and writes == []


def test_an_edit_to_harness_toml_is_picked_up_on_the_next_tick(world):
    root, feed = world
    queue.publish_all(root)
    assert '"foo": "x"' in (feed / "rules.json").read_text()
    (root / "harness.toml").write_text('[models]\nfoo = "y"\n')
    queue.publish_all(root)
    assert '"foo": "y"' in (feed / "rules.json").read_text()
