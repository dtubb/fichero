"""Runner speed (#8214, codex review findings 2 and 3): independent work is pipelined in page groups of 25-50 with
the whole-run steps still at the end, and an explicit "faster, now" beats the automatic provider batch."""
from __future__ import annotations

from fichero_server.recipes import runner
from fichero_server.recipes.start import goes_as_provider_batch

CLOUD = {"provider_override": "anthropic", "model_override": "m"}


def test_a_big_folder_runs_in_page_groups_of_at_most_fifty():
    assert 25 <= runner.BATCH_PAGE_LIMIT <= 50
    tree = {f"p{i}": ("f", "page", "image") for i in range(120)} | {"f": (None, "folder", "")}
    batches = runner._batches(tree, [f"p{i}" for i in range(120)], runner.BATCH_PAGE_LIMIT)
    sizes = [len(b["units"]) for b in batches]
    assert max(sizes) <= 50 and sum(sizes) == 120 and len(sizes) == 3
    assert [b["last"] for b in batches] == [False, False, True]


def test_faster_now_keeps_a_big_read_live_but_never_overrides_cheaper_later():
    read = {"job": "read-a-page", **CLOUD}
    assert goes_as_provider_batch(read, 500)
    assert not goes_as_provider_batch({**read, "faster_now": True}, 500)
    assert goes_as_provider_batch({**read, "faster_now": True, "cheaper_later": True}, 3)
