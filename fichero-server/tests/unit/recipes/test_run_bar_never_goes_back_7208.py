"""`activity.run.bar-never-goes-back` (#7208): a recipe row's bar is (finished steps + the running step's fraction) / steps.
A test drives a three-step, 92-page run through every poll and asserts the bar never falls, though the step's own count restarts."""
from __future__ import annotations

from types import SimpleNamespace

from fichero_server.api.routes.system.activity import _recipe_bar_percent


def _step(state, done=0, total=92):
    return {"card": "workflow", "state": state, "account": SimpleNamespace(pages_done=done, pages_total=total)}


def test_the_bar_only_rises_while_a_three_step_run_goes_through_92_pages():
    bars, own_counts = [], []
    for running in range(3):
        for done in range(0, 93, 4):
            steps = [_step("done", 92, 92)] * running + [_step("running", done)] + [_step("waiting")] * (2 - running)
            bars.append(_recipe_bar_percent({"steps": steps}))
            own_counts.append(done)
    assert bars == sorted(bars), bars
    assert own_counts != sorted(own_counts), "the step's own count restarts per step"  # the words may; the bar may not
    assert bars[0] == 0.0 and bars[-1] == round((2 + 92 / 92) * 100 / 3, 1)


def test_a_finished_run_reads_full_and_a_run_without_steps_reads_zero():
    assert _recipe_bar_percent({"steps": [_step("done", 92, 92)] * 3}) == 100.0
    assert _recipe_bar_percent({"steps": []}) == 0.0


def test_a_partial_step_and_a_paused_step_never_lower_the_bar():
    before_partial = _recipe_bar_percent({"steps": [_step("running", 91), _step("waiting")]})
    after_partial = _recipe_bar_percent({"steps": [_step("partial", 91), _step("waiting")]})
    assert after_partial >= before_partial
    running = _recipe_bar_percent({"steps": [_step("running", 46), _step("waiting")]})
    for state in ("paused", "stopping", "retrying"):
        assert _recipe_bar_percent({"steps": [_step(state, 46), _step("waiting")]}) == running


def test_a_step_put_back_to_running_for_the_next_batch_never_lowers_the_bar():
    done = {"steps": [_step("done", 92, 92), _step("waiting")]}
    assert _recipe_bar_percent(done, "run-b") == 50.0
    next_batch = {"steps": [_step("running", 0, 10), _step("waiting")]}  # its account now covers the new batch's child
    assert _recipe_bar_percent(next_batch, "run-b") == 50.0
    assert _recipe_bar_percent({"steps": [_step("running", 5, 10), _step("waiting")]}, "run-b") == 50.0
    assert _recipe_bar_percent({"steps": [_step("done", 10, 10), _step("running", 5, 10)]}, "run-b") == 75.0
