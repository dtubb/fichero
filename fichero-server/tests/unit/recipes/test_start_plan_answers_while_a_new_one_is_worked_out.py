"""A Start plan read that ran past the app's deadline showed the person a raw client error on Set Up (2026-12-10: the engine was
busy, the plan took longer than the request may). A poll that has an earlier plan to show gets it once the new one has taken
`PLAN_WAIT_S`; the new one is kept when it lands, so the next poll has it."""
from __future__ import annotations

import time

from fichero_server.api.change_stream import emit_change
from tests.unit.recipes.test_bakeoff_readers import _set_up, folder  # noqa: F401


def test_a_slow_new_plan_answers_with_the_earlier_one_and_the_next_poll_has_the_new_one(client, db, folder, with_material, monkeypatch):  # noqa: F811
    from fichero_server.api.routes.system import recipe_plan_flight as flight, recipes as routes

    with client:  # one event loop for the whole test, as in the server: a plan left running by a poll lands in the kept result
        _set_up(client)
        first = client.get("/api/recipes/project/start")
        assert first.status_code == 200 and first.headers["etag"]

        real = routes._start_plan
        monkeypatch.setattr(flight, "PLAN_WAIT_S", 0.2)
        monkeypatch.setattr(routes, "_start_plan", lambda *a, **k: (time.sleep(1.5), real(*a, **k))[1])
        emit_change(str(db.path.parent), type="document.created")  # the kept plan is no longer current

        answered_at: list[float] = []
        real_model = routes.StartPlan
        monkeypatch.setattr(routes, "StartPlan", lambda **plan: (answered_at.append(time.monotonic()), real_model(**plan))[1])
        started = time.monotonic()
        waited = client.get("/api/recipes/project/start")
        assert answered_at and answered_at[0] - started < 1.2, "the poll waited for the slow plan"
        assert waited.status_code == 200 and waited.json() == first.json()
        assert "etag" not in waited.headers, "an earlier plan is not current: the client must not keep it as the answer for this state"

        deadline = time.monotonic() + 15
        while time.monotonic() < deadline:  # the plan the poll left running lands in the kept result
            again = client.get("/api/recipes/project/start")
            if "etag" in again.headers:
                break
            time.sleep(0.2)
        assert again.status_code == 200 and again.headers["etag"]


def test_with_no_earlier_plan_the_poll_waits_for_the_first_one(client, db, folder, with_material, monkeypatch):  # noqa: F811
    from fichero_server.api.routes.system import recipe_plan_flight as flight, recipes as routes

    _set_up(client)
    flight._LAST_PLAN.clear()
    real = routes._start_plan
    monkeypatch.setattr(flight, "PLAN_WAIT_S", 0.1)
    monkeypatch.setattr(routes, "_start_plan", lambda *a, **k: (time.sleep(0.6), real(*a, **k))[1])
    answer = client.get("/api/recipes/project/start")
    assert answer.status_code == 200 and answer.headers["etag"] and answer.json()["estimate"]["pages"] >= 1
