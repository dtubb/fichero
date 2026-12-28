"""#8699: the tick starts lanes in GitHub build order. Each lane's cursor step's issues carry the Order that project_sync computed and
cached (project-sync.db, `orders`); the lane with the lowest Order goes first. [loop].priority only breaks ties."""
from __future__ import annotations

import pytest

from fichero_builder import journal, lane_priority, project_sync, queue
from test_queue_verb import Fake


@pytest.fixture
def state(tmp_path, monkeypatch):
    monkeypatch.setattr(journal, "STATE", tmp_path / "s")
    monkeypatch.setattr(queue, "ONLY", [()])
    monkeypatch.setattr(lane_priority, "PRIORITY", [()])
    monkeypatch.setattr(lane_priority, "STARVED_TOLD", set())
    monkeypatch.setattr(lane_priority, "DEMAND", [False])
    (tmp_path / "b").write_text("brief")
    return tmp_path


def test_the_lane_with_the_earlier_build_order_starts_first_whatever_priority_says(state):
    project_sync.Cache(journal.STATE / "project-sync.db").set_orders({1: 900, 2: 100})
    queue.add("late", "/w/late", "1.1", str(state / "b"), [1])
    queue.add("early", "/w/early", "1.1", str(state / "b"), [2])
    queue.apply_loop_cfg({"priority": ["late"]})
    fake = Fake()
    queue.tick(fake.procs, {}, workers_n=1, push=False, out=lambda s: None)
    assert [s[0] for s in fake.starts] == ["early"], "Order 100 beats Order 900 even though [loop].priority lists the other lane"


def test_priority_breaks_a_tie_between_equal_build_orders(state):
    project_sync.Cache(journal.STATE / "project-sync.db").set_orders({1: 500, 2: 500})
    queue.add("early", "/w/early", "1.1", str(state / "b"), [1])
    queue.add("late", "/w/late", "1.1", str(state / "b"), [2])
    queue.apply_loop_cfg({"priority": ["late"]})
    fake = Fake()
    queue.tick(fake.procs, {}, workers_n=1, push=False, out=lambda s: None)
    assert [s[0] for s in fake.starts] == ["late"], "equal Order: the priority lane goes first"


def test_the_cache_keeps_one_order_per_issue_and_a_sync_replaces_them(state):
    cache = project_sync.Cache(state / "p.db")
    cache.set_orders({1: 5, 2: 7})
    assert cache.orders() == {1: 5, 2: 7}
    cache.set_orders({2: 9})
    assert cache.orders() == {2: 9}, "a sync replaces the whole set: an issue with no Order now has none"
