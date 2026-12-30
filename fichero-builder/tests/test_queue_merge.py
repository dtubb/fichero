"""local.run.tick-keeps-outside-edits (#8755): a step dropped from outside survives the tick's save even when the tick changed one of its fields."""
from __future__ import annotations

import copy

from fichero_builder import queue_merge


def _lane(*names):
    return {"id": "m1", "cursor": 0, "steps": [{"step": n, "state": "queued", "why": ""} for n in names]}


def test_a_drop_survives_a_tick_that_edits_another_field_of_the_dropped_step():
    mine = _lane("1.1", "1.2")
    queue_merge.snapshot(mine)  # the tick took its copy
    fresh = copy.deepcopy(mine)
    fresh.pop("_base")
    fresh["steps"] = [x for x in fresh["steps"] if x["step"] != "1.2"]  # dropped under the lock
    mine["steps"][1]["why"] = "the tick touched 1.2"
    queue_merge._merge_outside(mine, fresh)
    assert [x["step"] for x in mine["steps"]] == ["1.1"]


def test_a_step_the_tick_added_and_a_tick_edit_of_a_kept_step_stay():
    mine = _lane("1.1")
    queue_merge.snapshot(mine)
    fresh = copy.deepcopy(mine)
    mine["steps"][0]["why"] = "edited"
    mine["steps"].append({"step": "new", "state": "queued", "why": ""})
    queue_merge._merge_outside(mine, fresh)
    assert [(x["step"], x["why"]) for x in mine["steps"]] == [("1.1", "edited"), ("new", "")]
