"""#8505: a Stop on a recipe's id reaches the step run the recipe is parked on.

A recipe run (`run-a-recipe` job) is not a workflow thread: no registry entry and no workflow run row
carry its id. Its paused step run is a `workflow` job under it, and that job's id is the thread id a
Stop must reach. Before the fix, `cancel_workflow(recipe_job_id)` answered `not_running` and left the
recipe waiting forever.
"""

from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from fichero_server.api.routes.workflow_execution import threads

RECIPE_JOB = "recipe-job-8505"
STEP_RUN = "step-run-8505"


def _fake_db() -> SimpleNamespace:
    return SimpleNamespace(path="/nonexistent/library.duckdb")


@pytest.mark.asyncio
async def test_a_stop_on_a_paused_recipe_job_settles_the_step_run_it_waits_on():
    """The recipe's id answers `cancelled` (not `not_running`), and the paused step run under it is settled."""

    def state_for(thread_id: str):
        return {"status": "paused"} if thread_id == STEP_RUN else None

    settle = AsyncMock()
    tracker = MagicMock()
    tracker.store.get_workflow_run = AsyncMock(return_value=None)

    with (
        patch.object(threads, "_recipe_step_run", return_value=STEP_RUN),
        patch("fichero_server.execution.runner._get_workflow_state", side_effect=state_for),
        patch.object(threads, "_cancel_settled_run", settle),
        patch.object(threads, "get_activity_tracker", return_value=tracker),
    ):
        result = await threads.cancel_workflow(RECIPE_JOB, db=_fake_db())

    assert result.status == "cancelled", result
    assert result.thread_id == RECIPE_JOB
    settle.assert_awaited_once()
    assert settle.await_args.args[1] == STEP_RUN


@pytest.mark.asyncio
async def test_an_unknown_id_that_is_no_recipe_job_is_still_not_running():
    """Only a recipe job's id is looked through; any other unknown id keeps the honest `not_running`."""
    tracker = MagicMock()
    tracker.store.get_workflow_run = AsyncMock(return_value=None)

    with (
        patch.object(threads, "_recipe_step_run", return_value=None),
        patch("fichero_server.execution.runner._get_workflow_state", return_value=None),
        patch.object(threads, "get_activity_tracker", return_value=tracker),
    ):
        result = await threads.cancel_workflow("no-such-run", db=_fake_db())

    assert result.status == "not_running"
