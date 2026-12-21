"""#8310: the synchronous start actions (Hugging Face auth and hardware prices, the ground-truth mark) run in the
thread pool, so the event loop answers health while they wait on the network; and one hardware catalogue is read per
submission, not one per price asked."""
from __future__ import annotations

import asyncio
import time
from types import SimpleNamespace

import pytest

from fichero_server.api.routes import reading_at_scale, training
from fichero_server.api.routes.document import segments
from fichero_server.training import hf_jobs
from fichero_server.training.hf_jobs import HfJobsTarget

BLOCK = 0.6


def _slow_invoke(_db, _name, _params, _ctx):
    time.sleep(BLOCK)  # a Hub round trip made on the loop's own thread
    return SimpleNamespace(result={})


async def _longest_stall(call) -> float:
    """The longest gap between two ticks of the loop while `call` runs."""
    worst, last, done = 0.0, time.perf_counter(), False

    async def tick():
        nonlocal worst, last
        while not done:
            await asyncio.sleep(0.01)
            now = time.perf_counter()
            worst, last = max(worst, now - last), now

    ticker = asyncio.create_task(tick())
    try:
        await call()
    except Exception:  # noqa: BLE001 -- only the loop's responsiveness is measured here, not the response model
        pass
    done = True
    await ticker
    return worst


@pytest.mark.parametrize("route", ["kraken", "vision_lora", "reading", "ground_truth"])
def test_a_start_route_leaves_the_event_loop_free_while_its_action_waits(monkeypatch, route):
    for module in (training, reading_at_scale, segments):
        monkeypatch.setattr(module.registry, "invoke", _slow_invoke)
    monkeypatch.setattr(segments, "_resolve_action_ctx", lambda **_k: None)
    request = SimpleNamespace(model_dump=lambda: {})
    calls = {
        "kraken": lambda: training.start_kraken_training(request, None, None),
        "vision_lora": lambda: training.start_vision_lora_training(request, None, None),
        "reading": lambda: reading_at_scale.start_reading_at_scale(request, None, None),
        "ground_truth": lambda: segments.set_pass_ground_truth(
            "p", SimpleNamespace(ground_truth=True), None, None, None, "tester"),
    }
    assert asyncio.run(_longest_stall(calls[route])) < BLOCK / 2


def test_one_hardware_catalogue_is_read_for_choosing_a_flavour_and_pricing_it():
    listed = []

    class Api:
        def list_jobs_hardware(self, **_kw):
            listed.append(1)
            return [SimpleNamespace(name="l4x1", unit_cost_usd=0.0133, unit_label="minute"),
                    SimpleNamespace(name="a10g-small", unit_cost_usd=0.0167, unit_label="minute")]

    target = HfJobsTarget(token="hf_x", api=Api())
    flavor = target.cheapest(hf_jobs.LORA_FLAVORS)
    assert target.price_per_hour(flavor) == round(0.0133 * 60, 4)
    assert len(listed) == 1
