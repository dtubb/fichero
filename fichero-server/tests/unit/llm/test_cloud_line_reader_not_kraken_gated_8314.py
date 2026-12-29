"""#8314 item 6: reading onto Kraken's lines with a hosted model takes remote slots, not the 1-2 page Kraken gate."""
from __future__ import annotations

import asyncio

from fichero_server.llm import LLMConfig
from fichero_server.workflows.builder import vision_slot
from fichero_server.workflows.tools.vision_base import _KRAKEN_PAGE_GATE
from fichero_server.workflows.tools.vision_page_gate import page_gate_and_slot_kind

CLOUD = LLMConfig(provider="anthropic", model="claude-sonnet-5-5")


def test_cloud_model_reading_onto_lines_is_not_held_to_the_kraken_gate_and_is_remote():
    gate, remote = page_gate_and_slot_kind("kraken", "model", None, CLOUD)
    assert remote is True
    assert gate() is not _KRAKEN_PAGE_GATE


def test_local_kraken_reads_keep_the_gate_and_local_slots():
    for lines_read_by, model in (("kraken", None), ("model", "kraken-mccatmus"), ("apple", None)):
        gate, remote = page_gate_and_slot_kind("kraken", lines_read_by, model, CLOUD)
        assert gate() is _KRAKEN_PAGE_GATE and remote is False, (lines_read_by, model)
    assert page_gate_and_slot_kind("kraken", "model", None, None)[0]() is _KRAKEN_PAGE_GATE


def test_eight_pages_run_more_than_four_at_once():
    async def run():
        gate, remote = page_gate_and_slot_kind("kraken", "model", None, CLOUD)
        live = high = 0

        async def page():
            nonlocal live, high
            async with gate(), vision_slot(remote=remote):
                live += 1
                high = max(high, live)
                await asyncio.sleep(0.05)
                live -= 1

        await asyncio.gather(*(page() for _ in range(8)))
        return high

    assert asyncio.run(run()) > 4
