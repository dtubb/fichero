"""#7211 (#7208): a two-model recipe over 20 pages loads each model exactly once. The pages of both steps are handed in
interleaved (step 2's page 1 arrives before step 1's page 2); the lane finishes one model's pages before it loads the
other's. Same clock-free harness as test_a_run_does_not_juggle_models_5939.py; a load is a change of the lane's loaded model."""
from __future__ import annotations

import time

from fichero_server.execution import jobs
from fichero_server.workflows.tools import vision_base
from tests.unit.jobs.test_a_run_does_not_juggle_models_5939 import KRAKEN, VLM, _finish, _hand_in, _lane_with


def test_a_two_model_recipe_over_20_pages_loads_exactly_two_models_7211(db, monkeypatch):
    monkeypatch.setattr(vision_base._KrakenPageGate, "in_flight", 0)  # a page another test left in the gate holds the lane for Kraken
    lane = _lane_with(db, monkeypatch)
    lane.loaded_model = None
    loads: list[str] = []
    done: list[str] = []

    def pick() -> str | None:
        found = jobs._scheduler._next(lane)
        if found is None:
            return None
        job_id, _kind, subject, model, *_ = found[2]
        if model != lane.loaded_model:
            loads.append(model)  # the lane would load `model` here
        lane.loaded_model, lane.loaded_used_at = model, time.monotonic()
        done.append(subject)
        _finish(db, job_id)
        return subject

    for n in range(20):
        _hand_in(db, KRAKEN if n % 2 == 0 else VLM, f"p{n}")  # interleaved, as two steps' pages arrive
    for _ in range(40):
        if pick() is None:
            lane.loaded_used_at -= 10.0  # the loaded model's quiet spell is over: the other's pages may take the lane
    assert len(done) == 20, done
    assert sorted(loads) == ["kraken:blla", "omlx:big-vlm"], f"each model loads exactly once: {loads}"
